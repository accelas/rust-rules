fn choose() {
    let item = selection.or(queue.pop());
    let pair = selection.zip(rows.next());
    let _ = selected.and(slot.take());
    let _ = preferred.unwrap_or(cache.remove(key));
    let _ = selected.or(items.swap_remove(0));
    let _ = selected.or(slot.replace(new_value));
}
