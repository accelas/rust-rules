# Rust rules

Install Rust rules in your Rust project to share source checks, review guidance, and regression test templates.

## Install

Download the [source archive](https://github.com/accelas/rust-rules/archive/refs/heads/main.tar.gz) and extract it into an empty `tools/rust-rules/` directory at your Rust project root.

```sh
mkdir -p tools/rust-rules
tar -xzf ~/Downloads/rust-rules-main.tar.gz --strip-components=1 -C tools/rust-rules
```

The archive contains source files and carries no Git history. Commit the copied files with your project so contributors and CI use the same version.

## Run the checks

The default scan includes eager mutations in optional values, temporary JSON buffers used to count bytes and repeated SQL in loops. The `composition`, `serialization` and `sql` profiles retain these checks and add related advisories.

The focused scan needs Python 3, ast-grep, and OpenGrep. Scan your source tree and run Clippy from your Rust project root.

```sh
./tools/rust-rules/review src
cargo clippy --workspace --all-targets
```

You can also invoke Python directly with `python3 tools/rust-rules/review src`.

In a workspace, pass the files or member source directories you changed, such as `crates/*/src`. Use `./tools/rust-rules/review --help` for optional profiles, including `--profile realtime` for callback code.

The scanner prints one explanation per matching rule and all matching locations. Clean scans are silent. Findings are advisory. Scanner failures return a nonzero status. Clippy uses your project's settings. To adopt the shared Clippy settings, see the [Clippy setup instructions](REFERENCE.md#clippy).

## Run automatically with Cargo

Add `tests/rust_rules.rs` to your crate so `cargo test` runs the scan automatically. This test fails on findings or scanner errors and shows the scanner output on failure.

```rust
use std::{path::Path, process::Command};

#[test]
fn rust_rules() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"));
    check(Command::new(root.join("tools/rust-rules/review"))
        .current_dir(root)
        .arg("src"));
}

fn check(command: &mut Command) {
    let output = command.output().expect("run source check");
    assert!(
        output.status.success() && output.stdout.is_empty(),
        "{command:?} exited with {}\n{}{}",
        output.status,
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr),
    );
}
```

For a virtual workspace, put the test in a member crate. Set `root` to the workspace root, for example with `Path::new(env!("CARGO_MANIFEST_DIR")).join("../..")` for a member under `crates/my-crate/`. Pass that path to `current_dir` by reference and use the member source directories as scan arguments. Run `cargo test --workspace` to include that member. See [Cargo integration tests](https://doc.rust-lang.org/cargo/reference/cargo-targets.html#integration-tests).

## Use optional checks

Use `--profile` to select checks for the code you want to review. Each invocation selects one profile, so run the focused and optional scans as separate commands if you want both.

```sh
./tools/rust-rules/review --profile realtime crates/audio/src
```

Some checks in `optional/` use their own scanner or script. For example, run the external test module policy with ast-grep.

```sh
ast-grep scan -c tools/rust-rules/optional/test-boundary/sgconfig.yml src
```

See the [optional check commands](REFERENCE.md#broader-checks) for more examples.

## Add a project-specific rule

Keep your ast-grep config and rule files in your project. Create `checks/ast-grep/sgconfig.yml` with the following content.

```yaml
ruleDirs: [rules]
```

For example, a project that routes time reads through its own clock can add `checks/ast-grep/rules/use-clock.yml`.

```yaml
id: project-use-clock
language: Rust
severity: error
message: Read time through the project clock.
ignores: [src/clock.rs]
rule:
  pattern: std::time::SystemTime::now()
```

Run the project rules directly with `ast-grep scan -c checks/ast-grep/sgconfig.yml src`. To run them alongside the shared rules during `cargo test`, add this call inside `rust_rules()`.

```rust
check(Command::new("ast-grep").current_dir(root).args([
    "scan", "-c", "checks/ast-grep/sgconfig.yml", "src",
]));
```

## Make an exception

For a one-time waiver, pass the rule ID and a reason.

```sh
./tools/rust-rules/review --except-rule rust-loop-key-scan \
    --reason "The prototype uses six fixed slots" examples/demo.rs
```

For a recurring exception, commit a file such as `rust-review-exceptions.json` at your project root. This example waives one shared rule in one file.

```json
{
  "bounded-catalog": {
    "rule": "rust-loop-key-scan",
    "path": "src/catalog.rs",
    "reason": "The catalog has at most six entries."
  }
}
```

```sh
./tools/rust-rules/review --exceptions rust-review-exceptions.json src
```

Pass the same `--exceptions` arguments in the Cargo test to apply the waiver there. See [Exceptions](EXCEPTIONS.md) for individual findings, expiry, and auditing.

## Review guidance

- Reviewing a change? Use [RUST.md](RUST.md) for decisions requiring judgment.
- Adding a regression test? Choose one [behavioral template](templates/README.md).
- Selecting optional checks or maintaining rules? See [REFERENCE.md](REFERENCE.md).
