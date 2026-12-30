// Supply publish(impl Write) -> io::Result<()> for a small, nonempty payload.
#[test]
fn publish_reports_sink_failure() {
    use std::io::{self, ErrorKind, Write};

    struct BrokenSink;

    impl Write for BrokenSink {
        fn write(&mut self, _: &[u8]) -> io::Result<usize> {
            Err(ErrorKind::BrokenPipe.into())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    let err = publish(BrokenSink).expect_err("lost sink error");
    assert_eq!(err.kind(), ErrorKind::BrokenPipe);
}
