fn choose() {
    let item = selection.or_else(|| queue.pop());
    let pair = selection.and_then(|s| rows.next().map(|r| (s, r)));
    let _ = selected.zip(height);
    let _ = selected.zip(slot.take());
    let _ = selected.or(cache.get(key));
    let _ = selected.zip(rows.iter());
    let _ = selected.or(default_value.clone());
}
