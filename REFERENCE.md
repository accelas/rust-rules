# Maintainer reference

Run `python3 test.py` from this directory. The tests use Python 3, ast-grep, OpenGrep and a Rust 2024 toolchain with Cargo, Clippy and rustdoc. They run offline with no sibling checkouts. Tested with ast-grep 0.45.3, OpenGrep 2.1.0, Rust 1.97.0 and Python 3.13.5.

## Adopting checks

[review](review) selects one profile. The default combines focused ast-grep rules with the [core OpenGrep rules](opengrep/rules) and three checks shared with specialist profiles. `--profile broad` runs the full ast-grep set alone. Use `--help` to list profiles. Findings leave the exit code at zero. Tool failures return a nonzero status.

| Focused advisory | Also runs in | What to verify |
|---|---|---|
| [`rust-eager-optional-mutation`](optional/composition/eager-mutation.yml) | `composition` | Should the pending item survive if the result discards it? |
| [`rust-json-measure-allocation`](optional/serialization/measure.yml) | `serialization` | Could a counting writer preserve the exact byte limit? |
| [`rust-repeated-sql`](optional/sql/repeated-sql.yml) | `sql` | Can the connection reuse the statement and bind fresh values? |

[Review exceptions](EXCEPTIONS.md) apply after scanning. They can be audited and pruned separately for each profile.

**Scope.** Choose source files or directories explicitly. OpenGrep uses `--no-git-ignore`, so avoid build output. Production profiles exclude `tests/`, `tests.rs` and `*_tests.rs` by convention. Both engines share the [inline test module predicate](ast-grep/utils/test-region.yml). For files with OpenGrep hits the runner checks byte ranges with ast-grep, including nested modules and production code on the same line. Direct `cfg(test)` and `cfg(all(..., test, ...))` are excluded. Mixed `any(test, unix)` conditions can run in production and stay visible. This does not resolve external module declarations, arbitrary feature combinations or generated code. Running OpenGrep directly bypasses inline filtering.

The [lookup check](opengrep/rules/loop-key-scan.yml) recognizes one- and two-field predicates tied to a `for` item or to an `iter().map` or `par_iter().map` argument. The [digest check](opengrep/rules/whole-file-digest.yml) recognizes file and hash terms in snake_case names in either order. Both can miss aliases or helpers. The [string advisory](ast-grep/rules/string-dispatch.yml) skips command-line switches, common CLI matches, `Deserialize` and `FromStr` implementations, and simple parser matches returning typed variants. Review remaining literal comparisons in context.

### Real-time callbacks

```sh
./tools/rust-rules/review --profile realtime crates/audio/src
```

This opt-in profile checks [allocation](optional/realtime/rules/allocation.yml), [locks](optional/realtime/rules/lock.yml) and [blocking operations](optional/realtime/rules/blocking.yml) within [named callback bodies](optional/realtime/utils/callback.yml). Restrict it to callback code. Method spelling cannot establish receiver types, execution frequency or the behavior of callees. A clean result still needs runtime checks for allocations, contention and worst-case deadlines.

### Clippy

Merge [the baseline entries](clippy/workspace.toml) into the workspace manifest. Each participating member needs `workspace = true` under `[lints]`. For a standalone crate use `[lints.clippy]`. Preserve stricter settings. Check whether the consuming project promotes warnings to errors before adopting [optional entries](optional/clippy/review.toml) or [size thresholds](optional/clippy/clippy.toml).

The baseline leaves documentation policy to the project. Clippy itself warns about missing safety documentation by default. Choose the settings that fit the target crate.

| Policy | Cargo lint entries |
|---|---|
| Public API documentation | Use the three documentation warnings in [optional Clippy settings](optional/clippy/review.toml). |
| [Comment-free sources](optional/source-comments/rust.yml) | Merge [comment-free lint levels](optional/source-comments/cargo-lints.toml) into the applicable Clippy table. Skip the three documentation warnings above. |

Set each key once. Keep the settings scoped to the crates that use the policy. If the project requires item documentation alongside comment-free source, attach external Markdown with `#[doc = include_str!("contract.md")]` to the item. Keep macro inputs such as schema descriptions in explicit attributes.

## Dependency boundaries and composition

The focused [eager zip check](opengrep/rules/eager-zip-take.yml) flags `left.zip(pending.take())`. The same expression can return `None` while emptying the pending slot. [The conditional test](templates/conditional.rs) compares both the result and the next attempt. The check recognizes syntax, so confirm the receiver is an option and the mutation should be conditional.

For a known crate boundary, declare the forbidden package names and host types explicitly. Run these commands from the consuming project's root.

```sh
python3 tools/rust-rules/optional/architecture/check.py crates/worker/Cargo.toml \
    --deny-dep app-runtime --deny-type RuntimeState
```

Use `--package MEMBER` to choose a Cargo workspace member or Buck target. Repeat the selectors as needed. Cargo metadata supplies direct package names, including renamed, optional, build and target-specific dependencies. Dev-only and transitive dependencies are outside this check.

```sh
python3 tools/rust-rules/optional/architecture/check.py crates/worker/BUCK --deny-dep app-runtime
python3 tools/rust-rules/optional/architecture/check.py crates/worker/src --deny-type RuntimeState
```

The read-only Buck adapter parses literal `rust_library` and `rust_binary` declarations in `BUCK` or `BUCK.v2`. It checks `deps` and `named_deps` by literal label or target name and skips test targets. It does not execute Starlark. For computed dependencies, macros or other build systems, pass the source directory and `--deps-file PATH` with one exact direct dependency name per line from the build system. Missing dependency input is an error when using `--deny-dep` with a directory.

The [type scan](optional/architecture/rules/type-references.yml) covers the manifest's adjacent `src/` tree or the directory supplied. Targets sharing that tree share its type scan. Exact spelling can flag unrelated types or miss aliases. The [reservation template](templates/reservation.rs) checks acquisition and release behavior.

For optional composition review, run these on the affected modules.

```sh
./tools/rust-rules/review --profile composition crates/app/src
```

The ast-grep rules suggest pairing independent locals and reviewing three or more direct `ensure!` checks in configuration constructors. The OpenGrep rule looks for other eager mutations in `zip`, `or`, `and` and `unwrap_or`. These checks cannot prove independence, intent or the error-reporting contract. Use [validation.rs](templates/validation.rs) for inputs that should report multiple errors.

## Broader checks

Use these on selected modules. The full ast-grep profile adds [linear searches](ast-grep/rules/linear-lookup.yml), [string dispatch](ast-grep/rules/string-dispatch.yml) and [conditions with at least three logical operators](ast-grep/rules/complex-boolean.yml). Parsers, small priority lists and cohesive runtime checks routinely match. Load the config so the shared [test-module exclusion](ast-grep/utils/test-module.yml) is available.

```sh
./tools/rust-rules/review --profile broad src
ast-grep scan -c tools/rust-rules/ast-grep/sgconfig.yml --filter '^rust-string-dispatch$' src
```

| Optional policy | Example from the consuming project root |
|---|---|
| Check the extra byte in a dynamic read limit. Caller guarantees can make this arithmetic safe. | `./tools/rust-rules/review --profile read-limit src` |
| [Repeated SQL](optional/sql/repeated-sql.yml) in a `for` loop. Check connection reuse, driver caching and loop size before moving preparation. | `./tools/rust-rules/review --profile sql src` |
| [JSON round trips](optional/serialization/round-trip.yml) and [temporary buffers for byte counts](optional/serialization/measure.yml). Preserve deliberate format conversions and real output budgets. | `./tools/rust-rules/review --profile serialization src` |
| [Paired feature gates](optional/features/rules/paired-feature.yml). Confirm which builds have callers before dropping a branch. A supported no-backend build can legitimately return an unavailable error. | `ast-grep scan --report-style short -c tools/rust-rules/optional/features/sgconfig.yml src` |
| Require external test modules. Flags inline tests and conditional test hooks. | `ast-grep scan -c tools/rust-rules/optional/test-boundary/sgconfig.yml src` |
| Check only named, shared module constants across files. Repeat `--name` as needed. Associated constants and equal values with other names are allowed. Conditional definitions still need review. | `python3 tools/rust-rules/optional/shared-constants/check.py --name CACHE_LIMIT crates/*/src` |
| Review SQL escaping outside `sql_string`. The doubled-quote literal is visible even in `format!`. Limit this to SQL adapters. | `./tools/rust-rules/review --profile sql crates/storage/src` |
| Permit only a leading copyright notice in Rust, including doc comments in the checks. | `ast-grep scan --rule tools/rust-rules/optional/source-comments/rust.yml src` |
| Apply the matching lexical SQLite policy to explicit SQL files. | `opengrep scan --config tools/rust-rules/optional/source-comments/sql.yml --disable-nosem migrations/*.sql` |

## Verify a rule

Exercise each rule against a failure example and a legitimate use. Review findings on the source tree where you plan to run it.

The [buffered I/O tests](opengrep/tests/buffered-io.rs) compile and run the same examples that OpenGrep scans. They reproduce a lost second record and a hidden sink error, then verify both corrections. Clippy tests use an isolated crate.

## Further reading

- [Rust API Guidelines on type safety](https://rust-lang.github.io/api-guidelines/type-safety.html)
- [Rust API Guidelines on documentation](https://rust-lang.github.io/api-guidelines/documentation.html)
- [Microsoft’s guidance on allocation reuse and yield points](https://microsoft.github.io/rust-guidelines/guidelines/performance/)
- [The Rust Performance Book](https://nnethercote.github.io/perf-book/heap-allocations.html)
- [format_collect](https://clippy.rust-lang.org/stable/index.html#format_collect)
- [format_push_string](https://clippy.rust-lang.org/stable/index.html#format_push_string)
