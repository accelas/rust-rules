# Behavioral test templates

Copy the matching file into a crate's `tests/` directory or an existing test module. The header names the operation to supply. Import it or write a small test adapter to the real API. Adjust the fixture and expected result to the project's contract. A copied test intentionally needs that binding before it compiles.

| Change under test | Open only this template |
|---|---|
| Public arguments that share a representation | [Accept the correct call and reject swapped units](types.md) |
| Host-issued capacity | [Check admission order, retention, discard and release](reservation.rs) |
| Independent configuration checks | [Report multiple errors without cascading failures](validation.rs) |
| State transitions | [Check every consumer against the same state and refusal matrix](state.rs) |
| Optional values with side effects | [Preserve pending work until prerequisites arrive](conditional.rs) |
| Record parser | [Split input at every byte and truncate the final record](frames.rs) |
| Stream delivery and billing | [Vary fragment sizes while preserving output, charges and byte limits](fragmentation.rs) |
| Buffered output | [Reject success when the destination fails](flush.rs) |
| Resumable transfer | [Interrupt at every prefix and check the exact output](resume.rs) |
| Queue | [Stall, fill, drain, resume and disconnect](backpressure.rs) |
| Pending async operation | [Cancel after admission and check released capacity](cancellation.rs) |
| Index | [Compare every update with an independent model](index.rs) |
| Worker launch | [Probe reentry, force failure and retry](reentry.rs) |
| Worker shutdown | [Hold capacity through cleanup and release retained data on exit](retirement.rs) |
| Project storage | [Write the same key in two projects and reopen both](isolation.rs) |
| Scratch storage | [Fail after allocation and verify cleanup](cleanup.rs) |
| Memory or copy budget | [Measure the production pipeline at increasing input sizes](budget.md) |

For example, copy `flush.rs` to `tests/flush.rs`, add `use my_crate::publish;` using the real crate name, and run `cargo test --test flush`. Exercise a known failure and the fixed operation. Keep production interfaces unchanged when adapting tests.

Use synthetic data and generic names in templates you share. Keep project-specific fixtures and reports with the project that owns them.

To maintain these templates, run `python3 test.py Rules.test_behavior_templates` from the rules directory. It runs [example adapters](examples.rs) with and without injected faults. Those adapters demonstrate wiring and belong only to this test suite.
