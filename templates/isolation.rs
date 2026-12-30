// Use a test-owned temporary directory and the production project open API.
// Give both projects the same logical key. Check reads again after reopening.
#[test]
fn projects_keep_independent_durable_state() {
    let root = scratch();
    let east = root.path().join("east");
    let west = root.path().join("west");
    {
        let a = open_project(&east);
        a.put("current", "east-value");
        let b = open_project(&west);
        assert_eq!(b.get("current"), None, "new project inherited data");
        b.put("current", "west-value");
        assert_eq!(a.get("current").as_deref(), Some("east-value"));
    }
    assert_eq!(
        open_project(&west).get("current").as_deref(),
        Some("west-value")
    );
    assert_eq!(
        open_project(&east).get("current").as_deref(),
        Some("east-value")
    );
}
