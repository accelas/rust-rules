"""Check a Cargo package, Buck target or Rust source tree for direct host dependencies and named host types."""

import argparse
import ast
import json
import subprocess
import sys
from pathlib import Path


def cargo_package(manifest, name):
    metadata = json.loads(
        subprocess.check_output(
            [
                "cargo",
                "metadata",
                "--offline",
                "--locked",
                "--no-deps",
                "--format-version=1",
                "--manifest-path",
                manifest,
            ],
            text=True,
        )
    )
    for member in metadata["packages"]:
        path = Path(member["manifest_path"])
        matches = member["name"] == name if name is not None else path == manifest
        if matches:
            deps = {
                dep["name"] for dep in member["dependencies"] if dep["kind"] != "dev"
            }
            return path, member["name"], path.parent / "src", deps
    raise ValueError("Select an existing workspace member with --package NAME.")


def buck_package(manifest, name):
    # Parse literal declarations without executing Starlark or starting a daemon.
    targets = {}
    for node in ast.parse(manifest.read_text(), filename=str(manifest)).body:
        if not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call):
            continue
        call = node.value
        if not isinstance(call.func, ast.Name) or call.func.id not in {
            "rust_library",
            "rust_binary",
        }:
            continue
        attrs = {kw.arg: kw.value for kw in call.keywords}
        if call.args or None in attrs or "name" not in attrs:
            raise ValueError(
                "Computed Buck rule. Use a source directory with --deps-file."
            )
        target = ast.literal_eval(attrs["name"])
        if not isinstance(target, str) or target in targets:
            raise ValueError("Expected a unique literal Buck target name.")
        targets[target] = attrs
    if name is None and len(targets) == 1:
        name = next(iter(targets))
    if name not in targets:
        raise ValueError(
            "Select a literal rust_library or rust_binary with --package NAME."
        )
    attrs = targets[name]
    deps = set()
    for key in ("deps", "named_deps"):
        if key not in attrs:
            continue
        try:
            labels = ast.literal_eval(attrs[key])
        except ValueError as error:
            raise ValueError(
                f"Computed {key}. Use a source directory with --deps-file."
            ) from error
        if key == "named_deps" and isinstance(labels, dict):
            labels = list(labels.values())
        if not isinstance(labels, list) or not all(isinstance(x, str) for x in labels):
            raise ValueError(
                f"Unsupported {key}. Use a source directory with --deps-file."
            )
        for label in labels:
            deps.add(label)
            deps.add(label.rsplit(":", 1)[-1])
    return manifest, name, manifest.parent / "src", deps


def boundary(args):
    source = args.manifest.resolve()
    if source.is_dir():
        if args.package:
            raise ValueError("--package requires a manifest.")
        if args.deny_dep and not args.deps_file:
            raise ValueError(
                "Provide --deps-file for dependency checks on a source tree."
            )
        deps = set()
        if args.deps_file:
            deps = {
                line.strip()
                for line in args.deps_file.read_text().splitlines()
                if line.strip()
            }
        return source, source.name, source, deps
    if args.deps_file:
        raise ValueError("--deps-file requires a source directory.")
    if source.name in {"BUCK", "BUCK.v2"}:
        return buck_package(source, args.package)
    return cargo_package(source, args.package)


def type_sites(src, forbidden):
    if not src.is_dir():
        raise ValueError(f"Expected a Rust source directory at {src}")
    command = [
        "ast-grep",
        "scan",
        "-c",
        Path(__file__).with_name("sgconfig.yml"),
        "--json=stream",
        "--",
        src,
    ]
    sites = set()
    with subprocess.Popen(command, text=True, stdout=subprocess.PIPE) as scan:
        for line in scan.stdout:
            row = json.loads(line)
            if row["text"] in forbidden:
                sites.add((row["file"], row["range"]["start"]["line"] + 1, row["text"]))
    if scan.returncode:
        raise ValueError("ast-grep failed. Type check incomplete.")
    return sorted(sites)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "manifest", type=Path, help="Cargo.toml, BUCK or source directory"
    )
    parser.add_argument("--package", help="Cargo workspace member or Buck target name")
    parser.add_argument(
        "--deps-file",
        type=Path,
        help="direct dependencies, one per line, for a source directory",
    )
    parser.add_argument(
        "--deny-dep",
        action="append",
        default=[],
        help="dependency name or Buck label, repeatable",
    )
    parser.add_argument(
        "--deny-type", action="append", default=[], help="Rust type name, repeatable"
    )
    args = parser.parse_args()
    if not (args.deny_dep or args.deny_type):
        parser.error("Specify at least one --deny-dep or --deny-type.")
    manifest, name, src, deps = boundary(args)
    forbidden = sorted(deps.intersection(args.deny_dep))
    if forbidden:
        print(
            f"{manifest}: {name} directly depends on {', '.join(forbidden)}. "
            "Move adapter wiring to the host and pass the capability into the consumer."
        )
    if args.deny_type:
        sites = type_sites(src, set(args.deny_type))
        if sites:
            print(
                f"{name} mentions host types. "
                "Pass the required value, typed guard or callback. See templates/reservation.rs."
            )
        for file, line, name in sites:
            print(f"  {file}:{line}: {name}")


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        SyntaxError,
        ValueError,
        KeyError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"Boundary check incomplete: {error}", file=sys.stderr)
        sys.exit(2)
