// Supply transfer(&[u8]) with resume(&mut impl Write) -> io::Result<()>.
// Model an interrupted transfer that retains its offset until resumed.
#[test]
fn resume_writes_each_byte_once() {
    use std::io::{self, ErrorKind, Write};

    struct Paused(Vec<u8>, usize);
    impl Write for Paused {
        fn write(&mut self, data: &[u8]) -> io::Result<usize> {
            if self.0.len() == self.1 {
                return Err(ErrorKind::WouldBlock.into());
            }
            let count = data.len().min(self.1 - self.0.len());
            self.0.extend_from_slice(&data[..count]);
            Ok(count)
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    let payload = b"abcdef";
    for cut in 1..payload.len() {
        let mut op = transfer(payload);
        let mut sink = Paused(Vec::new(), cut);
        assert_eq!(
            op.resume(&mut sink).unwrap_err().kind(),
            ErrorKind::WouldBlock
        );
        assert_eq!(sink.0, &payload[..cut]);
        sink.1 = usize::MAX;
        op.resume(&mut sink).unwrap();
        assert_eq!(sink.0, payload, "incorrect resume at {cut}");
    }
}
