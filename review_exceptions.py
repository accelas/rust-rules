"""Explicit review exceptions. The scanners always run before exceptions apply."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    rule: str
    message: str
    path: str
    line: int
    column: int
    start: int
    end: int


def fingerprints(hits, owners):
    """Bind each ID to the rule, named Rust owners and exact matched bytes."""
    scopes = defaultdict(list)
    for row in owners:
        span = row["range"]["byteOffset"]
        kind, name = next(iter(row["metaVariables"]["single"].items()))
        scopes[Path(row["file"]).resolve()].append(
            (span["start"], span["end"], kind, name["text"])
        )
    files = defaultdict(list)
    for hit in hits:
        files[Path(hit.path).resolve()].append(hit)
    ids = {}
    for path, matches in files.items():
        source = path.read_bytes()
        spans = sorted(scopes[path])
        for hit in matches:
            if not 0 <= hit.start < hit.end <= len(source):
                raise ValueError(f"Invalid match range in {path}. Rerun review.")
            context = [
                (kind, name)
                for lo, hi, kind, name in spans
                if lo <= hit.start and hit.end <= hi
            ]
            code = source[hit.start : hit.end].replace(b"\r\n", b"\n")
            prefix = json.dumps([hit.rule, context], separators=(",", ":")).encode()
            ids[hit] = hashlib.sha256(prefix + b"\0" + code).hexdigest()[:24]
    return ids


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate exception name or key: {key}")
        result[key] = value
    return result


@dataclass(frozen=True)
class Exemption:
    name: str
    rule: str
    path: Path
    tree: bool
    reason: str
    fingerprint: str | None
    expires: date | None

    @classmethod
    def parse(cls, name, fields, root):
        if not name.strip() or not isinstance(fields, dict):
            raise ValueError("Expected a named exception object")
        unknown = fields.keys() - {"rule", "path", "reason", "fingerprint", "expires"}
        if unknown:
            raise ValueError(f"{name}: unknown fields {sorted(unknown)}")
        for key in ("rule", "path", "reason"):
            if not isinstance(fields.get(key), str) or not fields[key].strip():
                raise ValueError(f"{name}: supply a nonempty {key}")
        if not re.fullmatch(r"rust-[a-z0-9-]+", fields["rule"]):
            raise ValueError(f"{name}: supply one exact rule ID")
        raw = fields["path"]
        path = (root / raw).resolve()
        if (
            Path(raw).is_absolute()
            or ".." in Path(raw).parts
            or any(c in raw for c in "*?[]")
            or path == root
            or root not in path.parents
        ):
            raise ValueError(
                f"{name}: use a relative file or subdirectory inside {root}"
            )
        tree = raw.endswith("/")
        if path.exists() and tree != path.is_dir():
            raise ValueError(f"{name}: only directory paths must end with /")
        if "fingerprint" in fields and (
            tree
            or not isinstance(fields["fingerprint"], str)
            or not re.fullmatch(r"[0-9a-f]{24}", fields["fingerprint"])
        ):
            raise ValueError(f"{name}: use a file and the fingerprint from --show-ids")
        expiry = None
        if "expires" in fields:
            try:
                expiry = date.fromisoformat(fields["expires"])
                if expiry.isoformat() != fields["expires"]:
                    raise ValueError
            except (TypeError, ValueError) as error:
                raise ValueError(f"{name}: expires must be YYYY-MM-DD") from error
        return cls(
            name,
            fields["rule"],
            path,
            tree,
            fields["reason"].strip(),
            fields.get("fingerprint"),
            expiry,
        )


class Exceptions:
    def __init__(self, path):
        self.path = path.resolve()
        self.original = self.path.read_bytes()
        self.data = json.loads(self.original, object_pairs_hook=unique_object)
        if not isinstance(self.data, dict):
            raise TypeError("Expected a JSON object keyed by exception name")
        self.entries = [
            Exemption.parse(name, fields, self.path.parent)
            for name, fields in self.data.items()
        ]

    def remove(self, names, apply):
        if not names:
            print("No exceptions to remove.")
            return
        if apply:
            remaining = {k: v for k, v in self.data.items() if k not in names}
            with tempfile.TemporaryDirectory(dir=self.path.parent) as directory:
                tmp = Path(directory) / "exceptions.json"
                tmp.write_text(
                    json.dumps(remaining, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
                tmp.chmod(stat.S_IMODE(self.path.stat().st_mode))
                if self.path.read_bytes() != self.original:
                    raise ValueError("Exceptions changed during review. Rerun cleanup.")
                os.replace(tmp, self.path)
        for name in sorted(names):
            print("Removed" if apply else "Would remove", name)
        if not apply:
            print("Preview only. Repeat with --apply to update the file.")

    def evaluate(self, hits, ids, coverage):
        by_rule = defaultdict(list)
        for hit in hits:
            by_rule[hit.rule].append((Path(hit.path).resolve(), hit))
        today = datetime.now(timezone.utc).date()  # noqa: UP017 - Python 3.10
        # Native suppression comments can hide still-live matches. Keep the
        # file's entries if either scanner might have suppressed a result.
        suppressed = {}
        for entry in self.entries:
            matches = [
                hit
                for path, hit in by_rule[entry.rule]
                if (entry.path in path.parents if entry.tree else entry.path == path)
                and (not entry.fingerprint or entry.fingerprint == ids[hit])
            ]
            if not matches:
                if entry.tree or entry.path not in coverage.get(entry.rule, ()):
                    yield entry, "unverified", matches
                    continue
                if entry.path not in suppressed:
                    suppressed[entry.path] = (
                        re.search(
                            rb"\b(?:nosem(?:grep)?|ast-grep-ignore)\b",
                            entry.path.read_bytes(),
                            re.IGNORECASE,
                        )
                        is not None
                    )
                yield (
                    entry,
                    "unverified" if suppressed[entry.path] else "stale",
                    matches,
                )
            elif entry.fingerprint and len(matches) > 1:
                yield entry, "ambiguous", matches
            elif entry.expires and entry.expires < today:
                yield entry, "expired", matches
            else:
                yield entry, "applied", matches
