fn file_source_hash(path: &Path) -> Result<String> {
    Ok(digest(&std::fs::read(path)?))
}
fn input_file_digest(path: &Path) -> Result<String> {
    digest(fs::read_to_string(path)?)
}
fn batch() {
    requests.par_iter().map(|item| -> Result<Output> {
        let a = rows.iter().find(|r| r.note == item.note && r.layer == item.layer);
        let b = rows.iter().find(|r| r.note == item.note && r.layer == item.layer && !r.hidden);
        combine(a, b)
    });
    requests.iter().map(|item| rows.iter().position(|r| r.id == item.id));
    requests.par_iter().map(|item| rows.iter().any(|r| r.id == item.id));
    for item in requests {
        let found = rows.iter().find(|r| r.group == item.group && r.id == item.id);
    }
}
fn hash_input_file(path: &Path) -> Result<String> {
    digest(fs::read(path)?)
}
