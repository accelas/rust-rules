use std::io::{self, BufRead, BufReader, BufWriter, Read, Write};

pub fn records(mut source: impl Read) -> io::Result<String> {
    let mut out = String::new();
    loop {
        if BufReader::new(&mut source).read_line(&mut out)? == 0 {
            return Ok(out);
        }
    }
}

pub fn publish(sink: impl Write) -> io::Result<()> {
    BufWriter::new(sink).write_all(b"done")
}

pub fn frames(mut source: impl Read) -> io::Result<()> {
    for _ in 0..2 {
        std::io::BufReader::with_capacity(512, &mut source).read_exact(&mut [0; 4])?;
    }
    Ok(())
}

pub fn send(sink: impl Write) -> io::Result<()> {
    std::io::BufWriter::with_capacity(512, sink).write_all(b"done")
}
