"""Show each matched reason once, followed by its locations."""

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from review_exceptions import Exceptions, Finding, fingerprints

ROOT = Path(__file__).resolve().parent
FOCUSED = "^rust-(variant-shortcut|repeated-state-guard|async-thread-sleep|select-restarted-io)$"
# (ast-grep config directory, OpenGrep config). Only the chosen profile runs.
PROFILES = {
    "focused": ("ast-grep", "opengrep/rules"),
    "broad": ("ast-grep", None),
    "realtime": ("optional/realtime", None),
    "composition": ("optional/composition", "optional/composition/eager-mutation.yml"),
    "serialization": (None, "optional/serialization"),
    "sql": (None, "optional/sql"),
    "read-limit": (None, "optional/io/read-limit.yml"),
}


def ast_rows(config, paths, selector=None, coverage=None):
    command = [
        "ast-grep",
        "scan",
        "-c",
        ROOT / config / "sgconfig.yml",
        "--json=stream",
    ]
    if selector:
        command.extend(["--filter", selector])
    if coverage is not None:
        # A zero-hit file is evidence only if every selected rule ran on it.
        result = subprocess.run(
            [*command, "--inspect=entity", "--", *paths],
            check=True,
            text=True,
            capture_output=True,
        )
        rules = re.findall(r"^sg: entity\|rule\|([^:]+):", result.stderr, re.MULTILINE)
        scanned = {
            Path(path).resolve()
            for path, count in re.findall(
                r"^sg: entity\|file\|(.+): .*appliedRuleCount=(\d+)\b",
                result.stderr,
                re.MULTILINE,
            )
            if int(count) == len(rules)
        }
        for rule in rules:
            coverage[rule] = scanned
        yield from map(json.loads, result.stdout.splitlines())
        return
    with subprocess.Popen(
        [*command, "--", *paths], stdout=subprocess.PIPE, text=True
    ) as scan:
        for line in scan.stdout:
            yield json.loads(line)
    if scan.returncode:
        raise SystemExit("ast-grep failed. Review incomplete.")


def production_matches(rows):
    # Resolve only files with findings. Byte ranges handle UTF-8 and production
    # expressions sharing the line of a test module's opening or closing brace.
    by_file = defaultdict(list)
    for row in rows:
        by_file[Path(row["path"]).resolve()].append(row)
    if not by_file:
        return
    excluded = defaultdict(list)
    for region in ast_rows("scope", sorted(by_file), "^rust-inline-test-region$"):
        span = region["range"]["byteOffset"]
        excluded[Path(region["file"]).resolve()].append((span["start"], span["end"]))
    for path, matches in by_file.items():
        for row in matches:
            if not any(
                lo <= row["start"]["offset"] and row["end"]["offset"] <= hi
                for lo, hi in excluded[path]
            ):
                yield row


def opengrep_ids(config):
    source = ROOT / config
    files = [source] if source.is_file() else source.glob("*.yml")
    for file in files:
        yield from re.findall(r"^\s*- id: ([\w-]+)$", file.read_text(), re.MULTILINE)


def opengrep_rows(config, paths, coverage=None):
    command = [
        "opengrep",
        "scan",
        "--config",
        ROOT / config,
        "--strict",
        "--quiet",
        "--no-autofix",
        "--no-rewrite-rule-ids",
        "--no-git-ignore",
        "--json",
        "--",
        *paths,
    ]
    result = subprocess.run(command, check=False, stdout=subprocess.PIPE, text=True)
    report = json.loads(result.stdout or "{}")
    if result.returncode or report.get("errors") or report.get("skipped_rules"):
        for error in report.get("errors", []):
            print(error["message"], file=sys.stderr)
        raise SystemExit("OpenGrep failed or skipped a rule. Review incomplete.")
    if coverage is not None:
        scanned = {Path(f).resolve() for f in report["paths"]["scanned"]}
        for rule in opengrep_ids(config):
            coverage[rule] = scanned
    yield from production_matches(report["results"])


def findings(paths, profile="focused", coverage=None):
    ast_config, og_config = PROFILES[profile]
    if ast_config:
        selector = FOCUSED if profile == "focused" else None
        for row in ast_rows(ast_config, paths, selector, coverage):
            start = row["range"]["start"]
            span = row["range"]["byteOffset"]
            yield Finding(
                row["ruleId"],
                row["message"],
                row["file"],
                start["line"] + 1,
                start["column"] + 1,
                span["start"],
                span["end"],
            )
    if og_config:
        for row in opengrep_rows(og_config, paths, coverage):
            yield Finding(
                row["check_id"],
                row["extra"]["message"],
                row["path"],
                row["start"]["line"],
                row["start"]["col"],
                row["start"]["offset"],
                row["end"]["offset"],
            )


def main():
    parser = argparse.ArgumentParser(prog="review.sh", description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, default="focused")
    parser.add_argument(
        "--show-ids", action="store_true", help="include stable finding fingerprints"
    )
    parser.add_argument(
        "--exceptions", type=Path, metavar="FILE", help="explicit JSON exceptions file"
    )
    parser.add_argument(
        "--show-exceptions",
        action="store_true",
        help="audit matches, reasons and expiry",
    )
    parser.add_argument(
        "--except-rule",
        action="append",
        default=[],
        metavar="RULE",
        help="waive this rule for this invocation",
    )
    parser.add_argument("--reason", help="reason for the one-time waiver")
    cleanup = parser.add_mutually_exclusive_group()
    cleanup.add_argument(
        "--prune",
        action="store_true",
        help="preview removal of verified stale file exceptions",
    )
    cleanup.add_argument(
        "--remove-exception", metavar="NAME", help="preview removal of one named entry"
    )
    parser.add_argument(
        "--apply", action="store_true", help="write the requested cleanup"
    )
    parser.add_argument("paths", nargs="*", metavar="SOURCE_PATH", type=Path)
    args = parser.parse_args()
    managing = args.prune or args.remove_exception is not None
    if managing and (not args.exceptions or args.except_rule):
        parser.error("Cleanup requires --exceptions FILE and cannot use --except-rule")
    if args.apply and not managing:
        parser.error("--apply requires --prune or --remove-exception")
    if args.except_rule and not (args.reason or "").strip():
        parser.error("--except-rule requires a nonempty --reason")
    if args.reason is not None and not args.except_rule:
        parser.error("--reason requires --except-rule")
    policy = Exceptions(args.exceptions) if args.exceptions else None
    if args.remove_exception is not None:
        if args.paths or args.remove_exception not in policy.data:
            parser.error(
                "--remove-exception requires an existing name and no source paths"
            )
        policy.remove({args.remove_exception}, args.apply)
        return
    if not args.paths:
        parser.error("Specify source files or directories to scan")
    for path in args.paths:
        if not path.is_file() and not path.is_dir():
            parser.error(f"Missing source path: {path}")

    coverage = {} if policy and (args.prune or args.show_exceptions) else None
    hits = set(findings(args.paths, args.profile, coverage))
    ids = {}
    if args.show_ids or (policy and any(e.fingerprint for e in policy.entries)):
        files = sorted({Path(h.path).resolve() for h in hits})
        if files:
            ids = fingerprints(hits, ast_rows("scope", files, "^rust-site-owner$"))
    hidden = {h for h in hits if h.rule in args.except_rule}
    if args.except_rule:
        for rule in args.except_rule:
            if not any(h.rule == rule for h in hits):
                print(f"No matching finding for --except-rule {rule}", file=sys.stderr)
        if args.show_exceptions:
            for h in sorted(hidden, key=lambda h: (h.path, h.line, h.column)):
                print(
                    f"one-time {h.rule} {h.path}:{h.line}:{h.column}  {args.reason}",
                    file=sys.stderr,
                )
    if policy:
        stale = set()
        for entry, status, matches in policy.evaluate(hits, ids, coverage or {}):
            if status == "applied":
                hidden.update(matches)
            if status == "stale":
                stale.add(entry.name)
            if args.show_exceptions or status in {"expired", "ambiguous"}:
                until = f" through {entry.expires}" if entry.expires else ""
                print(
                    f"{status} {entry.name} [{entry.rule}]{until}  {entry.reason}",
                    file=sys.stderr,
                )
                if args.show_exceptions:
                    for h in sorted(matches, key=lambda h: (h.path, h.line, h.column)):
                        print(f"  {h.path}:{h.line}:{h.column}", file=sys.stderr)
        if args.prune:
            policy.remove(stale, args.apply)
            return
    if hidden and not args.show_exceptions:
        print(
            f"Excepted {len(hidden)} finding(s). Use --show-exceptions to audit.",
            file=sys.stderr,
        )
    groups = defaultdict(set)
    for hit in hits - hidden:
        groups[hit.rule, hit.message].add(
            (hit.path, hit.line, hit.column, ids[hit] if args.show_ids else "")
        )
    for (rule, message), locations in sorted(groups.items()):
        print(f"{rule}  {message}")
        for path, line, column, fingerprint in sorted(locations):
            suffix = f"  {fingerprint}" if fingerprint else ""
            print(f"  {path}:{line}:{column}{suffix}")


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        subprocess.CalledProcessError,
    ) as error:
        raise SystemExit(f"Review incomplete: {error}") from error
