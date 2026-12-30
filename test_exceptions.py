"""Exercise the review CLI against isolated consumer workspaces."""

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REVIEW = Path(__file__).resolve().with_name("review.sh")
ZIP = "rust-eager-zip-take"
SLEEP = "rust-async-thread-sleep"
BODY = "pending.zip(queue.take());"
SAMPLE = f"fn process() {{ {BODY} }}\n"


class ExceptionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = self.root / "src"
        self.src.mkdir()
        self.file = self.src / "lib.rs"
        self.file.write_text(SAMPLE)
        self.policy = self.root / "exceptions.json"
        self.entry = {"rule": ZIP, "path": "src/lib.rs", "reason": "bounded example"}

    def scan(self, *args, check=True, env=None):
        return subprocess.run(
            [REVIEW, *args],
            cwd=self.src,
            check=check,
            capture_output=True,
            text=True,
            env=env,
        )

    def review(self, *args, **options):
        return self.scan("--exceptions", self.policy, *args, **options)

    def ids(self):
        result = self.scan("--show-ids", "lib.rs")
        return re.findall(r"  ([a-f0-9]{24})$", result.stdout, re.MULTILINE)

    def test_shifted_site_and_different_function(self):
        (original,) = self.ids()
        self.policy.write_text(
            json.dumps({"prototype": dict(self.entry, fingerprint=original)})
        )
        self.file.write_text("// λ\n\n" + SAMPLE + SAMPLE.replace("process", "another"))
        first, second = self.ids()
        self.assertEqual(first, original)
        self.assertNotEqual(first, second)
        result = self.review("--show-exceptions", "lib.rs")
        self.assertIn("applied prototype", result.stderr)
        self.assertIn("lib.rs:3:", result.stderr)
        self.assertNotIn("lib.rs:3:", result.stdout)
        self.assertIn("lib.rs:4:", result.stdout)
        self.file.write_text(SAMPLE.replace("queue", "another"))
        self.assertIn(ZIP, self.review("lib.rs").stdout)

    def test_ast_site_survives_an_edit_above_it(self):
        self.file.write_text("async fn pause() { thread::sleep(delay); }\n")
        (original,) = self.ids()
        self.policy.write_text(
            json.dumps({"wait": dict(self.entry, rule=SLEEP, fingerprint=original)})
        )
        self.file.write_text("\n" + self.file.read_text())
        self.assertEqual(self.review("lib.rs").stdout, "")
        self.review("--prune", "--apply", ".")
        self.assertIn("wait", json.loads(self.policy.read_text()))

    def test_ambiguous_sites_reappear_and_are_retained(self):
        (original,) = self.ids()
        self.policy.write_text(
            json.dumps({"one": dict(self.entry, fingerprint=original)})
        )
        self.file.write_text(SAMPLE.replace(BODY, BODY + " " + BODY))
        result = self.review("lib.rs")
        self.assertIn("ambiguous one", result.stderr)
        self.assertEqual(result.stdout.count("lib.rs:"), 2)
        self.review("--prune", "--apply", "lib.rs")
        self.assertIn("one", json.loads(self.policy.read_text()))

    def test_prune_removes_only_confirmed_stale_entries(self):
        (original,) = self.ids()
        self.file.write_text(SAMPLE.replace("queue", "other"))
        self.policy.write_text(
            json.dumps(
                {
                    "stale-site": dict(self.entry, fingerprint=original),
                    "stale-file": dict(self.entry, rule=SLEEP),
                    "live": self.entry,
                    "directory": dict(self.entry, path="src/", rule=SLEEP),
                    "missing": dict(self.entry, path="src/gone.rs"),
                    "elsewhere": dict(self.entry, path="src/other.rs"),
                    "ignored": dict(self.entry, path="src/tests.rs"),
                    "other-profile": dict(self.entry, rule="rust-realtime-lock"),
                }
            )
        )
        (self.src / "other.rs").write_text("fn clean() {}")
        (self.src / "tests.rs").write_text("fn clean() {}")
        original_bytes = self.policy.read_bytes()
        preview = self.review("--prune", "lib.rs", "tests.rs")
        self.assertEqual(self.policy.read_bytes(), original_bytes)
        self.assertIn("Would remove stale-site", preview.stdout)
        self.assertIn("Would remove stale-file", preview.stdout)
        self.assertEqual(preview.stdout.count("Would remove"), 2)
        self.review("--prune", "--apply", "lib.rs", "tests.rs")
        expected = json.loads(original_bytes)
        del expected["stale-site"], expected["stale-file"]
        self.assertEqual(json.loads(self.policy.read_text()), expected)
        self.assertIn(
            "No exceptions to remove",
            self.review("--prune", "--apply", "lib.rs").stdout,
        )

    def test_expiration_and_named_removal(self):
        data = {
            "old": dict(self.entry, expires="2001-01-01"),
            "other": dict(self.entry, rule=SLEEP),
        }
        self.policy.write_text(json.dumps(data))
        result = self.review("lib.rs")
        self.assertIn("expired old", result.stderr)
        self.assertIn(ZIP, result.stdout)
        self.review("--prune", "--apply", "lib.rs")
        self.assertEqual(json.loads(self.policy.read_text()), {"old": data["old"]})
        self.policy.write_text(json.dumps(data))
        self.review("--remove-exception", "old")
        self.assertEqual(json.loads(self.policy.read_text()), data)
        self.review("--remove-exception", "old", "--apply")
        self.assertEqual(json.loads(self.policy.read_text()), {"other": data["other"]})

    def test_directory_and_one_time_scope(self):
        vendor = self.src / "vendor"
        vendor.mkdir()
        (vendor / "copy.rs").write_text(SAMPLE)
        self.file.write_text(SAMPLE + "async fn pause() { thread::sleep(delay); }")
        self.policy.write_text(
            json.dumps({"external": dict(self.entry, path="src/vendor/")})
        )
        out = self.review("lib.rs", "vendor")
        self.assertIn("lib.rs", out.stdout)
        self.assertNotIn("copy.rs", out.stdout)
        self.assertIn("Excepted 1", out.stderr)
        once = self.scan(
            "--except-rule",
            ZIP,
            "--reason",
            "throwaway demo",
            "--show-exceptions",
            "lib.rs",
        )
        self.assertNotIn(ZIP, once.stdout)
        self.assertIn(SLEEP, once.stdout)
        self.assertIn("throwaway demo", once.stderr)
        self.assertIn(ZIP, self.scan("lib.rs").stdout)
        self.assertNotEqual(
            self.scan("--except-rule", ZIP, "lib.rs", check=False).returncode, 0
        )

    def test_vendor_file_skipped_when_scanning_parent(self):
        vendor = self.src / "vendor"
        vendor.mkdir()
        (vendor / "copy.rs").write_text("fn clean() {}")
        data = json.dumps({"one": dict(self.entry, path="src/vendor/copy.rs")})
        self.policy.write_text(data)
        self.review("--prune", "--apply", ".")
        self.assertEqual(self.policy.read_text(), data)
        self.assertIn("Would remove one", self.review("--prune", "vendor").stdout)

    def test_scanner_suppression_does_not_prove_removal(self):
        data = json.dumps({"one": self.entry})
        self.policy.write_text(data)
        self.file.write_text("// nosemgrep\n" + SAMPLE)
        self.review("--prune", "--apply", "lib.rs")
        self.assertEqual(self.policy.read_text(), data)

    def test_no_rewrite_on_failure(self):
        data = json.dumps({"one": dict(self.entry, rule=SLEEP)})
        self.policy.write_text(data)
        scanner = self.root / "opengrep"
        scanner.write_text("#!/bin/sh\nexit 2\n")
        scanner.chmod(0o755)
        env = dict(os.environ, PATH=str(self.root) + os.pathsep + os.environ["PATH"])
        result = self.review("--prune", "--apply", "lib.rs", check=False, env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.policy.read_text(), data)
        for invalid in [
            {"reason": ""},
            {"path": "../"},
            {"line": 2},
            {"expires": "never"},
            {"fingerprint": ""},
        ]:
            data = json.dumps({"one": self.entry | invalid})
            self.policy.write_text(data)
            self.assertNotEqual(
                self.review("--prune", "--apply", "lib.rs", check=False).returncode, 0
            )
            self.assertEqual(self.policy.read_text(), data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
