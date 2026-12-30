use std::io::{self, BufRead, BufReader, BufWriter, Read, Write};

pub fn records(source: impl Read) -> io::Result<String> {
    let mut reader = BufReader::new(source);
    let mut out = String::new();
    loop {
        if reader.read_line(&mut out)? == 0 {
            return Ok(out);
        }
    }
}

pub fn publish(sink: impl Write) -> io::Result<()> {
    let mut writer = BufWriter::new(sink);
    writer.write_all(b"done")?;
    writer.flush()
}

pub fn frames(source: impl Read) -> io::Result<()> {
    let mut reader = BufReader::with_capacity(512, source);
    for _ in 0..2 {
        reader.read_exact(&mut [0; 4])?;
    }
    Ok(())
}

pub fn send(mut sink: impl Write) -> io::Result<()> {
    sink.write_all(b"done")
}
