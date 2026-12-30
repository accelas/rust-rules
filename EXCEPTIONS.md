# Review exceptions

Exceptions apply only to `review.sh` profiles. The runner reads a file only when you pass `--exceptions`. It still runs the scanners. Raw scanner commands, standalone policy scripts and Clippy retain their own behavior.

Run the commands below from your project root after [installing the rule set](README.md#install).

## Quick prototype

Limit the command to the prototype. The exception lasts for this invocation only.

```sh
./tools/rust-rules/review.sh --except-rule rust-loop-key-scan \
  --reason "Prototype uses six fixed slots" examples/demo.rs
```

## Pending change or external source

Run `./tools/rust-rules/review.sh --show-ids src` to get the fingerprint printed beside each location. Put a file such as `exceptions.json` in the project root. Use your own names, paths and fingerprints.

```json
{
  "pending-index": {
    "rule": "rust-loop-key-scan",
    "path": "src/catalog.rs",
    "fingerprint": "5ad4a10f6daf0d652ece175b",
    "reason": "Remove when the index in issue 42 lands",
    "expires": "2027-03-01"
  },
  "external-codec": {
    "rule": "rust-whole-file-digest",
    "path": "third_party/codec/",
    "reason": "Kept verbatim from the upstream release"
  }
}
```

- Each entry requires one exact rule ID, a relative path and a nonempty reason. Paths resolve from the JSON file's directory. Wildcards and parent traversal are rejected.
- A fingerprint selects one finding by rule, enclosing Rust item names and matched bytes. Inserting lines above it is safe. Editing the matched expression, including its internal whitespace, or renaming its owner can change the ID. Ambiguous matches stay visible.
- Omitting the fingerprint covers **every current and future hit of that rule** in the file or, with a trailing slash, the directory tree. Use a directory only for a deliberate ongoing policy.
- Optional expiry is inclusive through the given UTC date. After expiry the finding returns. Expiry alone never deletes an entry.

```sh
./tools/rust-rules/review.sh --exceptions exceptions.json src third_party/codec
./tools/rust-rules/review.sh --exceptions exceptions.json --show-exceptions src third_party/codec
```

The first command reports ordinary findings and a short count of exceptions used. The second shows names, reasons, expiry and matching locations on stderr. With a partial scan, unverified entries may belong to another file or profile.

## Remove only stale entries

Use the same profile and paths as the review. Preview first, then rerun with `--apply` to scan again and replace the JSON file atomically.

```sh
./tools/rust-rules/review.sh --exceptions exceptions.json --prune src
./tools/rust-rules/review.sh --exceptions exceptions.json --prune --apply src
```

Cleanup uses the findings **before** project exceptions are applied. It removes a file or fingerprint entry only when its file and rule were covered and the original finding is absent. A different finding in the same file stays visible. Live, ambiguous, unscanned, skipped, missing-file and directory entries stay in the file. Native suppression markers prevent automatic cleanup for that file. Scanner failures abort the update.

To retire a directory policy or an entry for a deleted file, remove that name explicitly. Omit `--apply` for a preview.

```sh
./tools/rust-rules/review.sh --exceptions exceptions.json --remove-exception external-codec --apply
```
