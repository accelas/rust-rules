fn fingerprint(path: &Path) -> Result<Vec<u8>> {
    Ok(std::fs::read(path)?)
}
pub fn sha256_file(path: &Path) -> Result<String> {
    let contents = fs::read_to_string(path)?;
    digest(contents)
}
fn sha256_reader(reader: &mut dyn Read) -> Result<String> {
    let mut bytes = Vec::new();
    reader.read_to_end(&mut bytes)?;
    digest(bytes)
}
fn predicate(value: &str) -> String {
    value.replace('\'', "''")
}
fn query(value: &str) -> String {
    value.replace("'", "''")
}
fn quote(value: &str) -> String {
    format!("'{}'", value.replace('\'', "''"))
}
fn queue() {
    map.entry(item.key.clone()).or_insert((item.data.clone(), id));
    map.entry(id).or_insert(data.clone());
}
fn lookup() {
    for task in tasks {
        let row = rows.iter().find(|row| row.id == task.id);
    }
    for key in keys {
        let pos = rows.iter().position(|row| row.key == *key);
        let seen = rows.iter().any(|row| row.key == key);
    }
}
fn admit() {
    let mut slot = self.slot.lock().unwrap();
    let worker = start();
    *slot = Some(worker);
}
fn observe() {
    for observation in observations {
        match self.present.binary_search(&observation.symbol) {
            Ok(_) => {}
            Err(position) => self.present.insert(position, observation.symbol.clone()),
        }
    }
    for key in keys {
        if let Err(i) = rows.binary_search(&key) {
            rows.insert(i, key);
        }
    }
}
fn launch_worker() {
    let mut slot = state.try_lock().expect("available");
    let worker = launch()?;
    *slot = Some(worker);
}
fn drain() {
    while !queue.is_empty() {
        handle(queue.remove(0));
    }
    while self.work.len() > 0 {
        handle(self.work.remove(0));
    }
}
fn order() {
    rows.sort_by_key(|row| row.name.to_lowercase());
    values.sort_by_key(|v| v.to_string());
}
fn publish(mut writer: impl Write) -> io::Result<()> {
    let _ = writer.flush();
    Ok(())
}
fn finish(mut writer: impl Write) -> io::Result<()> {
    writer.flush().ok();
    Ok(())
}
fn produce() {
    let (tx, rx) = std::sync::mpsc::channel();
    for row in rows {
        tx.send(row)?;
    }
}
fn document() {
    source.take(limit + 1).read_to_end(&mut bytes)?;
}
