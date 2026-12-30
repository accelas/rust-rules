// Use an existing capacity provider and the real admission path. Adapt the
// command, counters and terminal operation to your host's reservation contract.
#[test]
fn reserve_only_after_parsing_and_release_on_each_exit() {
    let host = capacity_one();
    assert!(prepare("invalid", || host.reserve()).is_err());
    assert_eq!(host.acquisitions(), 0, "reserved before parsing");

    let pending = prepare("valid", || host.reserve()).unwrap();
    assert_eq!(host.acquisitions(), 1);
    assert_eq!(host.available(), 0, "released while queued");
    drop(pending);
    assert_eq!(host.available(), 1, "leaked on discard");

    let pending = prepare("valid", || host.reserve()).unwrap();
    pending.invoke(|| assert_eq!(host.available(), 0, "released before invocation"));
    assert_eq!(host.available(), 1, "leaked after invocation");
    assert_eq!(host.acquisitions(), 2);
}
