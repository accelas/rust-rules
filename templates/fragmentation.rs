// Adapt receive(chunks, byte_budget) to return (decoded value, charged payload bytes).
// Example protocol: one length byte followed by that many UTF-8 bytes.
#[test]
fn transport_boundaries_do_not_change_delivery_or_charges() {
    let wire = b"\x04a\xc3\xa9z";
    for width in 1..=wire.len() {
        let chunks: Vec<_> = wire.chunks(width).collect();
        let (text, charge) = receive(&chunks, 4).expect("valid message was rejected");
        assert_eq!(text, "aéz", "chunk width {width}");
        assert_eq!(charge, 4, "accounting changed at chunk width {width}");
        assert_eq!(receive(&chunks, 3), Err(Failure::TooLarge));
        let incomplete: Vec<_> = wire[..wire.len() - 1].chunks(width).collect();
        assert_eq!(receive(&incomplete, 4), Err(Failure::Truncated));
    }
}
