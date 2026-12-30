fn file_source_hash(mut file: File) -> Result<String> {
    let mut buf = [0; 4096];
    while let n @ 1.. = file.read(&mut buf)? {
        hash.update(&buf[..n]);
    }
    hash.finish()
}
fn input_file_digest(file: File) -> Result<String> {
    file.take(512).read_to_end(&mut data)?;
    digest(data)
}
fn read_config(path: &Path) -> Result<String> {
    Ok(std::fs::read_to_string(path)?)
}
fn batch() {
    requests.par_iter().map(|item| -> Result<Output> {
        let a = rows.iter().find(|r| r.note == other.note && r.layer == other.layer);
        let b = rows.iter().find(|r| r.note == item.note && r.layer == other.layer);
        combine(a, b)
    });
    requests.iter().map(|item| rows.get(&item.id));
    requests.par_iter().map(|item| rows.iter().any(|r| r.id == global));
    for item in requests {
        rows.iter().find(|r| r.group == item.group && r.id == another.id);
    }
}
