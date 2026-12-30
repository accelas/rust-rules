"""Report registered module constants defined in multiple Rust source files."""

import argparse
import json
import subprocess
from collections import defaultdict
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--name", action="append", required=True, help="shared name, repeatable"
    )
    parser.add_argument(
        "paths", nargs="+", type=Path, help="Rust source roots or files"
    )
    args = parser.parse_args()
    config = Path(__file__).with_name("sgconfig.yml")
    sites = defaultdict(set)
    command = ["ast-grep", "scan", "-c", config, "--json=stream", "--", *args.paths]
    with subprocess.Popen(command, text=True, stdout=subprocess.PIPE) as scan:
        for line in scan.stdout:
            row = json.loads(line)
            name = row["metaVariables"]["single"]["NAME"]["text"]
            if name in args.name:
                sites[name].add(
                    (Path(row["file"]).resolve(), row["range"]["start"]["line"] + 1)
                )
    if scan.returncode:
        raise SystemExit("ast-grep failed. Constant ownership could not be checked.")

    for name, definitions in sorted(sites.items()):
        if len({path for path, _ in definitions}) > 1:
            for path, line in sorted(definitions):
                print(
                    f"{path}:{line}: {name} has multiple definitions. Import it from one owner."
                )


if __name__ == "__main__":
    main()
