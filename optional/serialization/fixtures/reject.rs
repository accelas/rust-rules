fn convert() {
    let a = serde_json::from_str(&serde_json::to_string(&row)?)?;
    let b = serde_json::from_slice(&serde_json::to_vec(&row)?)?;
    let c = serde_json::from_value(serde_json::to_value(&row)?)?;
    let text = serde_json::to_string(&row)?;
    let d: Row = serde_json::from_str(&text)?;
    let buf = serde_json::to_vec(&row)?;
    let e = serde_json::from_slice(&buf)?;
    let value = serde_json::to_value(&row)?;
    let f = serde_json::from_value(value)?;
    let bytes = serde_json::to_vec(&row)?.len();
    let count = serde_json::to_string(&row)?.len();
    let g = serde_json::from_str::<Row>(&serde_json::to_string(&row)?)?;
}
