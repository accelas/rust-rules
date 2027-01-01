# Rust review

Run the project's Clippy command and `review` on changed Rust sources. Read the diagnostics for matches. Use [a behavioral template](templates/README.md) when a change needs a regression test.

Only apply [exceptions](EXCEPTIONS.md) authorized by the project or user.

Follow the project's source-comment policy. Prefer types, ownership and lifetimes that express the constraints directly. Put remaining caller obligations and test assumptions in the project's chosen documentation. See [Clippy settings](REFERENCE.md#clippy) for comment-free crates.

Apply only the questions relevant to the change.

- **Domain** — Which type owns each invariant? Which inputs, permissions or stored facts can change after construction? Preserve distinct errors and snapshot boundaries.
- **Dependencies** — What must the consumer know? Keep policy and accounting with the host. Pass the narrowest value, guard or callback that suffices. Require a production reason for a new interface.
- **Composition** — Combine independent inputs directly. Report independent errors together when useful. Preserve short-circuiting for dependent work and conditional effects.
- **Ownership** — Who needs independent data, and for how long? A small copy can release a large backing allocation.
- **Resources** — What bounds live bytes across workers, queues and retries? Measure allocation and copying separately under representative load.
- **Failure** — What remains visible after partial output, cancellation or reentry? Verify recovery and cleanup through the production API.
- **Collections** — Which order, duplicate and invalidation semantics must survive a change? Check the actual workload before adding an index.
