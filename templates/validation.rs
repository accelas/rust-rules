// Supply validate(limit, chunk, workers) -> Result<Config, Vec<Field>>.
// Use the public error fields. Here chunk must fit a valid, nonzero limit.
#[test]
fn report_independent_errors_without_cascades() {
    let mut fields = validate(0, 8, 0).expect_err("invalid limit and worker count");
    fields.sort();
    assert_eq!(fields, ["limit", "workers"], "missing or cascading errors");
    assert_eq!(validate(4, 8, 1).unwrap_err(), ["chunk"]);
    assert!(validate(8, 8, 1).is_ok());
}
