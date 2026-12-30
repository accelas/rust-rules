// Copy into a test module. Supply decode(impl Read) -> io::Result<Vec<u16>>.
// Replace the two big-endian records and their expected values with your format.
#[test]
fn records_survive_every_split() {
    use std::io::Read;
    let bytes = [0x01, 0x02, 0x03, 0x04];
    for split in 0..=bytes.len() {
        let (left, right) = bytes.split_at(split);
        let actual = decode(left.chain(right)).unwrap();
        assert_eq!(actual, [258, 772], "input split at byte {split}");
    }
}

#[test]
fn reject_truncated_record() {
    let err = decode(&[0x01, 0x02, 0x03][..]).unwrap_err();
    assert_eq!(err.kind(), std::io::ErrorKind::UnexpectedEof);
}
