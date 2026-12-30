fn convert() {
    let typed = Operation::try_from(raw)?;
    let bytes = serde_json::to_vec(&row)?;
    let rebuilt = serde_json::from_slice(&other)?;
    socket.write_all(&bytes)?;
    let text = serde_json::to_string(&row)?;
    store(&text)?;
    let restored = serde_json::from_str(&text)?;
    let json = serde_json::to_value(&row)?;
    let len = bytes.len();
    let count = serde_json::to_value(&other)?.as_array()?.len();
    serde_json::to_writer(&mut counter, &row)?;
}
