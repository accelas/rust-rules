#[path = "../fixtures/io-accept.rs"]
mod accept;
#[path = "../fixtures/io-reject.rs"]
mod reject;

use std::io::{self, ErrorKind, Write};

#[test]
fn read_ahead_belongs_to_the_reader() {
    let input = b"first\nsecond\n".as_slice();
    assert_eq!(reject::records(input).unwrap(), "first\n");
    assert_eq!(accept::records(input).unwrap(), "first\nsecond\n");

    let frames = b"12345678".as_slice();
    assert_eq!(
        reject::frames(frames).unwrap_err().kind(),
        ErrorKind::UnexpectedEof
    );
    accept::frames(frames).unwrap();
}

struct BrokenSink;

impl Write for BrokenSink {
    fn write(&mut self, _: &[u8]) -> io::Result<usize> {
        Err(ErrorKind::BrokenPipe.into())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

#[test]
fn buffered_success_can_hide_a_failed_write() {
    reject::publish(BrokenSink).unwrap();
    reject::send(BrokenSink).unwrap();
    assert_eq!(
        accept::publish(BrokenSink).unwrap_err().kind(),
        ErrorKind::BrokenPipe
    );
    assert_eq!(
        accept::send(BrokenSink).unwrap_err().kind(),
        ErrorKind::BrokenPipe
    );
}
