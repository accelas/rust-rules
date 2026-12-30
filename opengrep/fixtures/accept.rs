fn fingerprint(path: &Path) -> Result<String> {
    let mut file = File::open(path)?;
    sha256_reader(&mut file)
}
fn sha256_reader(reader: &mut dyn Read) -> Result<String> {
    let mut buffer = [0; 65536];
    loop {
        let count = reader.read(&mut buffer)?;
        if count == 0 { break; }
        hash.update(&buffer[..count]);
    }
    Ok(hash.finish())
}
fn hash_file(file: File) -> Result<String> {
    let mut bytes = Vec::new();
    file.take(LIMIT + 1).read_to_end(&mut bytes)?;
    ensure!(bytes.len() <= LIMIT as usize, "too large");
    digest(bytes)
}
fn load_config(path: &Path) -> Result<String> {
    Ok(fs::read_to_string(path)?)
}
fn sql_string(value: &str) -> String {
    format!("'{}'", value.replace('\'', "''"))
}
fn predicate(value: &str) -> String {
    sql_string(value)
}
fn text(value: &str) -> String {
    value.replace("'", "")
}
fn queue() {
    map.entry(item.key.clone()).or_insert((value, id));
    map.entry(id).or_insert_with(|| data.clone());
}
fn lookup() {
    for task in tasks {
        let row = rows.get(&task.id);
        let first = rows.iter().find(|row| row.id == other.id);
    }
    let row = rows.iter().find(|row| row.id == task.id);
}
fn admit() {
    let mut slot = self.slot.lock().unwrap();
    slot.reserve();
    drop(slot);
    let worker = start();
    self.publish(worker);
}
fn publish() {
    let worker = start();
    let mut slot = self.slot.lock().unwrap();
    *slot = Some(worker);
}
fn observe() {
    for observation in observations {
        rows.push(observation.symbol);
    }
    rows.sort();
    rows.dedup();
    if let Err(i) = rows.binary_search(&key) {
        rows.insert(i, key);
    }
    for key in keys {
        if let Err(i) = rows.binary_search(&key) {
            positions.insert(i, key);
        }
    }
}
fn reacquire() {
    let mut slot = state.lock().unwrap();
    slot.reserve();
    drop(slot);
    let worker = start();
    let mut slot = state.lock().unwrap();
    *slot = Some(worker);
}
fn drain() {
    while let Some(task) = queue.pop_front() {
        handle(task);
    }
    while !queue.is_empty() {
        handle(queue.pop());
        spare.remove(0);
    }
    let header = rows.remove(0);
}
fn order() {
    rows.sort_by_key(|row| row.sequence);
    rows.sort_by_cached_key(|row| row.name.to_lowercase());
    values.sort_by_key(|v| v.len());
}
fn publish(mut writer: impl Write) -> io::Result<()> {
    writer.flush()?;
    Ok(())
}
fn finish(writer: BufWriter<File>) -> io::Result<()> {
    let file = writer.into_inner()?;
    file.sync_all()
}
fn produce() {
    let (tx, rx) = std::sync::mpsc::sync_channel(10);
    let (done, status) = std::sync::mpsc::channel();
    for row in rows {
        tx.send(row)?;
    }
    let _ = done.send(());
}
fn document() {
    source.take(limit.checked_add(1).ok_or(Error::Overflow)?).read_to_end(&mut bytes)?;
}
