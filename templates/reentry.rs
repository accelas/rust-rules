// Supply supervisor() and adapt launch and try_is_reserved to existing APIs.
// Inspection must be nonblocking so a retained guard fails instead of hanging.
#[test]
fn failed_launch_allows_reentry_and_retry() {
    let owner = supervisor();
    let result = owner.launch(|| {
        assert_eq!(
            owner.try_is_reserved(),
            Some(true),
            "slot inaccessible during launch"
        );
        Err("launch failed")
    });
    assert_eq!(result, Err("launch failed"));
    assert_eq!(owner.try_is_reserved(), Some(false), "reservation leaked");
    owner.launch(|| Ok(())).expect("retry failed");
}
