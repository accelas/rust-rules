"""Run offline controls using the tools on PATH. No sibling checkouts required."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REVIEW = ROOT / "review"


def run(*args, cwd=ROOT):
    return subprocess.check_output(args, cwd=cwd, text=True)


def opengrep(config, paths):
    report = json.loads(
        run(
            "opengrep",
            "scan",
            "--config",
            config,
            "--quiet",
            "--strict",
            "--json",
            "--no-rewrite-rule-ids",
            "--no-git-ignore",
            "--disable-nosem",
            "--no-autofix",
            "--",
            *paths,
        )
    )
    if report["errors"] or report.get("skipped_rules"):
        raise ValueError((report["errors"], report.get("skipped_rules")))
    scanned = {Path(p).resolve() for p in report["paths"]["scanned"]}
    if scanned != set(paths):
        raise ValueError(f"Unexpected OpenGrep coverage: {scanned ^ set(paths)}")
    return [
        (row["check_id"], Path(row["path"]).name, row["start"]["line"])
        for row in report["results"]
    ]


class Rules(unittest.TestCase):
    def test_focused_review(self):
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory) / "src"
            src.mkdir()
            (src / "lib.rs").write_text(
                "fn state() -> bool { changed || matches!(event, A | B) }\n"
                'fn parse() -> bool { text == "stop" }\n'
                "fn queue() { map.entry(id).or_insert(data.clone()); }\n"
                "fn consume() { evidence.zip(live.frame.take()); }\n"
                "async fn worker() { thread::sleep(delay); loop { tokio::select! { "
                "r = io.read_exact(&mut buf) => done(r), _ = tick() => {} } } }\n"
            )
            (src / "tests.rs").write_text(
                "fn fingerprint() { fs::read(path); }\n"
                "fn state() -> bool { changed || matches!(event, C | D) }\n"
            )
            output = run(REVIEW, "src", cwd=directory)
            self.assertIn("rust-variant-shortcut", output)
            self.assertIn("rust-eager-entry-clone", output)
            self.assertIn("rust-eager-zip-take", output)
            self.assertIn("templates/conditional.rs", output)
            self.assertIn("rust-async-thread-sleep", output)
            self.assertIn("rust-select-restarted-io", output)
            self.assertNotIn("rust-string-dispatch", output)
            self.assertNotIn("tests.rs", output)
            self.assertNotIn("rust-whole-file-digest", output)

    def test_review_context(self):
        clean = subprocess.run(
            [REVIEW, "opengrep/fixtures/accept.rs"],
            text=True,
            check=True,
            capture_output=True,
            cwd=ROOT,
        )
        self.assertEqual((clean.stdout, clean.stderr), ("", ""))
        output = run(REVIEW, "opengrep/fixtures/io-reject.rs")
        self.assertEqual(output.count("rust-temporary-bufwriter"), 1)
        self.assertEqual(output.count("propagate flush errors"), 1)
        self.assertEqual(output.count("templates/flush.rs"), 1)
        self.assertNotIn("templates/index.rs", output)
        self.assertIn("io-reject.rs:13:5", output)
        self.assertIn("io-reject.rs:24:5", output)
        self.assertNotIn("rust-variant-shortcut", output)
        self.assertNotIn("BufWriter::new", output)
        error = subprocess.run(
            [REVIEW, "missing-source.rs"],
            check=False,
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(error.returncode, 0)
        self.assertIn("missing-source.rs", error.stderr)

    def test_test_regions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code = "async fn worker() { thread::sleep(delay); evidence.zip(pending.take()); }"
            for name in ["tests.rs", "record_tests.rs", "tests/fixture.rs"]:
                file = root / name
                file.parent.mkdir(exist_ok=True)
                file.write_text(code)
            (root / "lib.rs").write_text(
                'const NOTE: &str = "λ音"; #[cfg(test)] mod a { '
                + code
                + " } "
                + code
                + "\n"
                "#[cfg(all(test, unix))] mod b { mod nested { " + code + " } }\n"
                "#[cfg(all(unix, test))] mod c { " + code + " }\n"
                "#[cfg(test)] /* gap */ #[allow(dead_code)] mod d { " + code + " }\n"
                "#[cfg(any(test, unix))] mod e { " + code + " }\n"
                "#[cfg(not(test))] mod f { " + code + " }\n"
                "mod production { " + code + " }\n"
            )
            out = run(REVIEW, ".", cwd=root)
            self.assertCountEqual(
                re.findall(r"lib.rs:(\d+):", out), ["1", "5", "6", "7"] * 2, out
            )
            self.assertNotIn("tests.rs", out)
            self.assertNotIn("fixture.rs", out)
            self.assertIn("rust-eager-zip-take", out)
            self.assertIn("rust-async-thread-sleep", out)

    def test_profile_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "lib.rs"
            run_scan = [REVIEW, "--profile"]
            shared = {
                "composition": "rust-eager-optional-mutation",
                "serialization": "rust-json-measure-allocation",
                "sql": "rust-repeated-sql",
            }
            examples = {
                "composition": "fn f() { choice.or(rows.pop()); }",
                "serialization": "fn f() { let n = serde_json::to_vec(&row)?.len(); }",
                "sql": 'fn f() { for key in keys { db.execute("DELETE FROM items WHERE id=?", [key]); } }',
                "read-limit": "fn f() { reader.take(limit + 1).read_to_end(&mut buf); }",
                "broad": 'fn f() { if status == "open" {} }',
                "realtime": "fn process() { let out = vec![0.0; n]; lock.lock(); rx.recv(); }",
            }
            for profile, body in examples.items():
                with self.subTest(profile=profile):
                    source.write_text("#[cfg(test)] mod checks { " + body + " }")
                    self.assertEqual(run(*run_scan, profile, source), "")
                    source.write_text(body)
                    focused = run(REVIEW, source)
                    selected = run(*run_scan, profile, source)
                    self.assertIn("lib.rs:1:", selected)
                    if profile in shared:
                        self.assertEqual(focused, selected)
                        self.assertEqual(focused.count(shared[profile]), 1)
                        self.assertEqual(
                            opengrep("opengrep/rules", [source.resolve()]),
                            [(shared[profile], "lib.rs", 1)],
                        )
                    else:
                        self.assertEqual(focused, "")

            source.write_text(
                "fn f() { choice.or_else(|| rows.pop()); "
                "left.and_then(|a| right.map(|b| (a, b))); "
                "let saved = serde_json::to_vec(&row)?; "
                "serde_json::from_value(serde_json::to_value(&row)?)?; "
                'for key in keys { db.prepare_cached("SELECT 1")?; } '
                "escape(\"''\"); }"
            )
            self.assertEqual(run(REVIEW, source), "")
            for profile, rule in [
                ("composition", "rust-independent-option-pair"),
                ("serialization", "rust-json-round-trip"),
                ("sql", "rust-sql-string-quoting"),
            ]:
                self.assertIn(rule, run(*run_scan, profile, source))

    def test_ast_grep(self):
        for folder in [
            "ast-grep",
            "optional/test-boundary",
            "optional/composition",
            "optional/features",
            "optional/realtime",
        ]:
            config = ROOT / folder
            rules = sorted((config / "rules").glob("*.yml"))
            output = run(
                "ast-grep",
                "test",
                "-c",
                config / "sgconfig.yml",
                "--skip-snapshot-tests",
                "--color",
                "never",
            )
            self.assertTrue(rules)
            for path in rules:
                rule_id = re.search(r"^id: (.+)$", path.read_text(), re.MULTILINE)[1]
                self.assertIn(f"PASS {rule_id} ", output)

    def test_rust_opengrep(self):
        paths = list((ROOT / "opengrep/fixtures").glob("*.rs"))
        hits = opengrep("opengrep/rules", paths)
        self.assertCountEqual(
            hits,
            [
                *(("rust-whole-file-digest", "reject.rs", n) for n in (2, 5, 10)),
                *(("rust-eager-entry-clone", "reject.rs", n) for n in (23, 24)),
                *(("rust-loop-key-scan", "reject.rs", n) for n in (28, 31, 32)),
                *(("rust-start-under-lock", "reject.rs", n) for n in (37, 55)),
                *(("rust-sorted-insert-loop", "reject.rs", n) for n in (42, 48)),
                *(("rust-front-removal", "reject.rs", n) for n in (60, 63)),
                *(("rust-discarded-flush", "reject.rs", n) for n in (71, 75)),
                *(
                    ("rust-whole-file-digest", "extended-reject.rs", n)
                    for n in (2, 5, 20)
                ),
                *(
                    ("rust-loop-key-scan", "extended-reject.rs", n)
                    for n in (9, 10, 13, 14, 16)
                ),
                ("rust-unbounded-producer", "reject.rs", 81),
                *(("rust-eager-zip-take", "composition-reject.rs", n) for n in (2, 5)),
                *(("rust-allocating-sort-key", "reject.rs", n) for n in (67, 68)),
                *(("rust-rebuilt-bufreader", "io-reject.rs", n) for n in (6, 18)),
                *(("rust-temporary-bufwriter", "io-reject.rs", n) for n in (13, 24)),
            ],
        )
        self.assertIn(ROOT / "opengrep/fixtures/accept.rs", paths)
        self.assertCountEqual(
            opengrep("optional/io/read-limit.yml", paths),
            [("rust-unchecked-read-limit", "reject.rs", 85)],
        )
        self.assertCountEqual(
            opengrep("optional/sql/sql-string-quoting.yml", paths),
            [("rust-sql-string-quoting", "reject.rs", n) for n in (14, 17, 20)],
        )

    def test_optional_mutation(self):
        folder = ROOT / "optional/composition"
        self.assertCountEqual(
            opengrep(
                "opengrep/rules/eager-mutation.yml",
                [folder / "accept.rs", folder / "reject.rs"],
            ),
            [("rust-eager-optional-mutation", "reject.rs", n) for n in range(2, 8)],
        )

    def test_repeated_sql(self):
        folder = ROOT / "optional/sql"
        self.assertCountEqual(
            opengrep(
                "opengrep/rules/repeated-sql.yml",
                list((folder / "fixtures").glob("*.rs")),
            ),
            [("rust-repeated-sql", "reject.rs", n) for n in (3, 6, 7, 8)],
        )

    def test_json_conversions(self):
        paths = list((ROOT / "optional/serialization/fixtures").glob("*.rs"))
        self.assertCountEqual(
            opengrep("optional/serialization/round-trip.yml", paths),
            [("rust-json-round-trip", "reject.rs", n) for n in (2, 3, 4, 5, 7, 9, 13)],
        )
        self.assertCountEqual(
            opengrep("opengrep/rules/measure.yml", paths),
            [("rust-json-measure-allocation", "reject.rs", n) for n in (11, 12)],
        )

    def test_architecture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "Cargo.toml"
            manifest.write_text(
                '[workspace]\nmembers = ["core-lib", "host", "test-host"]\nresolver = "3"\n'
            )
            for name in ("core-lib", "host", "test-host"):
                crate = root / name
                (crate / "src").mkdir(parents=True)
                (crate / "Cargo.toml").write_text(
                    f'[package]\nname = "{name}"\nversion = "0.1.0"\nedition = "2024"\n'
                )
                (crate / "src/lib.rs").write_text("pub enum Owner { Worker, Model }\n")
            core = root / "core-lib"
            with (core / "Cargo.toml").open("a") as member:
                member.write(
                    '[dependencies]\nrenamed = { package = "host", path = "../host" }\n'
                    '[dev-dependencies]\ntest-host = { path = "../test-host" }\n'
                )
            run("cargo", "generate-lockfile", "--offline", cwd=root)
            lib = core / "src/lib.rs"
            lib.write_text(
                "pub enum Owner { Worker, Model }\n"
                "fn hold(leases: &RunLeases) {\n"
                "    ensure!(leases.owner() == Owner::Model);\n"
                "    leases.acquire(Owner::Worker);\n"
                "}\n"
                "#[cfg(test)] mod checks { use renamed::Owner; }\n"
            )
            (core / "src/tests.rs").write_text("use renamed::Owner;\n")
            check = [sys.executable, ROOT / "optional/architecture/check.py"]
            denies = ["--deny-type", "Owner", "--deny-type", "RunLeases"]
            output = run(
                *check,
                manifest,
                "--package",
                "core-lib",
                "--deny-dep",
                "host",
                "--deny-dep",
                "test-host",
                *denies,
            )
            self.assertIn("directly depends on host.", output)
            self.assertNotIn("test-host", output)
            self.assertEqual(output.count("templates/reservation.rs"), 1)
            self.assertEqual(len(output.splitlines()), 6, output)
            for number in range(1, 5):
                self.assertIn(f"lib.rs:{number}:", output)
            lib.write_text(
                "pub trait ModelReservation {}\n"
                "fn hold(reservation: impl ModelReservation) {}\n"
                'const NOTE: &str = "Owner::Worker";\n'
                "#[cfg(test)] mod checks { use renamed::Owner; }\n"
            )
            self.assertEqual(
                run(*check, core / "Cargo.toml", "--deny-dep", "test-host", *denies), ""
            )
            with self.assertRaises(subprocess.CalledProcessError):
                subprocess.run(
                    [*check, manifest, "--package", "unknown", *denies],
                    check=True,
                    capture_output=True,
                )

    def test_non_cargo_boundaries(self):
        check = [sys.executable, ROOT / "optional/architecture/check.py"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            src = root / "src"
            src.mkdir()
            (src / "lib.rs").write_text("fn run(slot: HostSlot) {}\n")
            buck = root / "BUCK"
            buck.write_text(
                'load(":defs.bzl", "FLAGS")\n'
                'rust_library(name="core", deps=["//crates/model:model", ":clock"], '
                'named_deps={"db":"//storage:adapter"}, rustc_flags=FLAGS)\n'
                'rust_test(name="test", deps=["//crates/ui:ui"])\n'
            )
            self.assertEqual(run(*check, buck, "--deny-dep", "ui"), "")
            output = run(
                *check,
                buck,
                "--package",
                "core",
                "--deny-dep",
                "model",
                "--deny-dep",
                ":clock",
                "--deny-dep",
                "//storage:adapter",
                "--deny-type",
                "HostSlot",
            )
            self.assertIn(
                "directly depends on //storage:adapter, :clock, model.", output
            )
            self.assertIn("lib.rs:1: HostSlot", output)
            self.assertIn(
                "lib.rs:1: HostSlot", run(*check, src, "--deny-type", "HostSlot")
            )
            deps = root / "dependencies"
            deps.write_text("model\nclock\n")
            self.assertIn(
                "directly depends on model.",
                run(*check, src, "--deps-file", deps, "--deny-dep", "model"),
            )
            buck.write_text(
                'rust_library(name="core", deps=select({"DEFAULT": [":clock"]}))'
            )
            for path in (src, buck):
                result = subprocess.run(
                    [*check, path, "--deny-dep", "clock"],
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 2, result)
                self.assertIn("--deps-file", result.stderr)

    def test_behavior_templates(self):
        templates = ROOT / "templates"
        cases = {p.stem for p in templates.glob("*.rs") if p.name != "examples.rs"}
        with tempfile.TemporaryDirectory() as directory:
            env = {**os.environ, "TMPDIR": directory}
            subprocess.run(
                ["rustdoc", "--test", "--edition=2024", templates / "types.md"],
                check=True,
                env=env,
                stdout=subprocess.PIPE,
            )
            binary = Path(directory) / "examples"
            command = [
                "rustc",
                "--test",
                "--edition=2024",
                templates / "examples.rs",
                "-o",
                binary,
            ]
            for broken in (False, True):
                run(*command, *(["--cfg", "broken"] if broken else []))
                result = subprocess.run(
                    [binary, "--test-threads=1"],
                    env=env,
                    text=True,
                    capture_output=True,
                    check=False,
                    timeout=10,
                )
                report = result.stdout + result.stderr
                self.assertEqual(result.returncode, 101 if broken else 0, report)
                status = "FAILED" if broken else "ok"
                observed = re.findall(
                    rf"^test (\w+)::.* \.\.\. {status}$", report, re.MULTILINE
                )
                self.assertEqual(set(observed), cases, report)
                if broken:
                    for cause in (
                        "accounting changed at chunk width",
                        "commit Stale",
                        "slot reused before exit",
                        "new project inherited data",
                    ):
                        self.assertIn(cause, report)

    def test_buffered_io(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "buffered-io"
            run(
                "rustc",
                "--edition=2024",
                "--test",
                "opengrep/tests/buffered-io.rs",
                "-o",
                binary,
            )
            subprocess.run([binary], check=True)

    def test_source_comments(self):
        folder = ROOT / "optional/source-comments"
        fixtures = folder / "fixtures"
        rust = list(fixtures.glob("*.rs"))
        scan = subprocess.run(
            [
                "ast-grep",
                "scan",
                "--rule",
                folder / "rust.yml",
                "--inspect=entity",
                "--json=stream",
                "--",
                *rust,
            ],
            text=True,
            check=True,
            capture_output=True,
        )
        scanned = re.findall(
            r"^sg: entity\|file\|(.+): .*appliedRuleCount=1\b",
            scan.stderr,
            re.MULTILINE,
        )
        self.assertCountEqual(map(Path, scanned), rust)
        hits = [
            (row["ruleId"], Path(row["file"]).name, row["range"]["start"]["line"] + 1)
            for row in map(json.loads, scan.stdout.splitlines())
        ]
        hits.extend(opengrep(folder / "sql.yml", list(fixtures.glob("*.sql"))))
        expected = {
            "reject.rs": [1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12],
            "reject-late.rs": [2, 3],
            "reject-after-header.rs": [2],
            "reject-block.rs": [1],
            "reject.sql": [1, 2, 3, 4, 6],
            "reject-late.sql": [2, 3, 4],
            "reject-after-header.sql": [2],
            "reject-block.sql": [1],
        }
        self.assertCountEqual(
            hits,
            [
                (
                    "rust-no-src-comments"
                    if name.endswith(".rs")
                    else "sqlite-no-src-comments",
                    name,
                    n,
                )
                for name, lines in expected.items()
                for n in lines
            ],
        )

    def test_shared_constants(self):
        folder = ROOT / "optional/shared-constants"
        fixtures = folder / "fixtures"
        cmd = [
            sys.executable,
            folder / "check.py",
            "--name",
            "BATCH_LIMIT",
            fixtures / "owner.rs",
            fixtures / "accept.rs",
        ]
        self.assertEqual(run(*cmd), "")
        hits = run(*cmd, fixtures / "reject.rs").splitlines()
        self.assertCountEqual(
            [line.split(": BATCH_LIMIT")[0] for line in hits],
            [f"{fixtures}/owner.rs:1", f"{fixtures}/reject.rs:1"],
        )

    def test_comment_free_clippy(self):
        baseline = (ROOT / "clippy/workspace.toml").read_text()
        self.assertNotIn("missing_safety_doc", baseline)
        policy = ROOT / "optional/source-comments"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Cargo.toml").write_text(
                '[package]\nname="contracts"\nversion="0.1.0"\nedition="2024"\n'
                '[lib]\npath="lib.rs"\n[workspace]\n[lints]\nworkspace=true\n'
                + baseline
                + (policy / "cargo-lints.toml").read_text()
            )
            (root / "lib.rs").write_text(
                "pub unsafe fn raw(n: i32) -> Result<i32, i32> { "
                "assert!(n != 0); if n > 0 { Ok(n) } else { Err(n) } }"
            )
            run("cargo", "clippy", "--offline", "--quiet", "--", "-Dwarnings", cwd=root)
            self.assertEqual(
                run(
                    "ast-grep",
                    "scan",
                    "--rule",
                    policy / "rust.yml",
                    "lib.rs",
                    cwd=root,
                ),
                "",
            )

    def test_clippy(self):
        policy = ROOT / "clippy"
        optional = ROOT / "optional/clippy"
        lints = (policy / "workspace.toml").read_text() + (
            optional / "review.toml"
        ).read_text()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Cargo.toml").write_text(
                '[package]\nname="controls"\nversion="0.1.0"\nedition="2024"\n'
                '[lib]\npath="lib.rs"\n[workspace]\n[lints]\nworkspace=true\n' + lints
            )
            (root / "clippy.toml").write_bytes((optional / "clippy.toml").read_bytes())
            expected = {
                "clippy::" + name
                for name in re.findall(
                    r'^(\w+) = "warn"$',
                    lints,
                    re.MULTILINE,
                )
            }
            for case in ["reject", "accept"]:
                source = (policy / "fixtures" / f"{case}.rs").read_text()
                if case == "reject":
                    source += "pub fn long() {\n" + "    println!();\n" * 101 + "}\n"
                (root / "lib.rs").write_text(source)
                output = run(
                    "cargo",
                    "clippy",
                    "--offline",
                    "--quiet",
                    "--message-format=json",
                    cwd=root,
                )
                codes = {
                    row["message"]["code"]["code"]
                    for row in map(json.loads, output.splitlines())
                    if row["reason"] == "compiler-message"
                    and row["message"].get("code")
                }
                self.assertEqual(
                    codes & expected, expected if case == "reject" else set()
                )


if __name__ == "__main__":
    from test_exceptions import ExceptionTests  # noqa: F401 - discovered by unittest.main

    unittest.main(verbosity=2)
