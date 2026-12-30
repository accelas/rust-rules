# Swapped arguments

Use a positive doctest next to a compile-fail doctest on the public API. Replace the hidden example definitions in both blocks with the same import from the crate. Change only the call order. Run `cargo test --doc`.

```rust
# struct Frame(u64);
# struct Offset(u64);
# fn seek(_: Frame, _: Offset) {}
seek(Frame(2), Offset(4096));
```

```compile_fail,E0308
# struct Frame(u64);
# struct Offset(u64);
# fn seek(_: Frame, _: Offset) {}
seek(Offset(4096), Frame(2));
```

Confirm the failure is a type mismatch. An unrelated compile error can also satisfy a compile-fail test.
