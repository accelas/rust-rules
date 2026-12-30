// Supply index() with insert, remove and get. This example assumes replacement
// on duplicate keys. Change the oracle if your API rejects duplicates.
#[test]
fn index_agrees_with_reference_after_each_change() {
    let mut actual = index();
    let mut expected = std::collections::BTreeMap::new();
    for (key, value) in [
        (2, Some(20)),
        (1, Some(10)),
        (2, Some(21)),
        (1, None),
        (1, None),
        (1, Some(11)),
        (2, None),
    ] {
        if let Some(value) = value {
            actual.insert(key, value);
            expected.insert(key, value);
        } else {
            actual.remove(&key);
            expected.remove(&key);
        }
        for probe in [1, 2, 3] {
            assert_eq!(
                actual.get(&probe),
                expected.get(&probe),
                "stale index for {probe} after updating {key}"
            );
        }
    }
}
