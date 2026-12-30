// Supply deliver(evidence, &mut pending). Check state as well as the result.
#[test]
fn missing_evidence_preserves_pending_work() {
    let mut pending = Some(7);
    assert_eq!(deliver(None, &mut pending), None);
    assert_eq!(pending, Some(7), "work consumed without evidence");
    assert_eq!(deliver(Some(3), &mut pending), Some((3, 7)));
    assert_eq!(pending, None);
    assert_eq!(deliver(Some(3), &mut pending), None);
}
