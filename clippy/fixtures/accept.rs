use std::sync::Arc;

pub fn pair(s: String) -> (String, String) {
    (s.clone(), s)
}

pub fn shared(service: &Arc<String>) -> Arc<String> {
    Arc::clone(service)
}

pub fn first(xs: &[String]) -> Option<String> {
    xs.first().cloned()
}

pub fn size(s: &str) -> usize {
    s.len()
}

pub fn valid(n: usize) -> bool {
    n > 0
}

pub enum Job {
    Pending,
    Running,
    Failed,
    Finished,
}

/// # Panics
/// Panics if formatting a byte into a String fails.
pub fn hex(bytes: &[u8]) -> String {
    use std::fmt::Write;
    let mut out = String::new();
    for byte in bytes {
        write!(out, "{byte:02x}").unwrap();
    }
    out
}

/// # Errors
/// Propagates a formatting error from the destination.
pub fn append(out: &mut String, value: u64) -> std::fmt::Result {
    use std::fmt::Write;
    write!(out, "item {value}")
}

/// # Errors
/// Returns an error if the slice is empty.
pub fn head(input: &[u8]) -> Result<u8, &'static str> {
    input.first().copied().ok_or("empty")
}

/// # Safety
/// The caller must hold the external resource.
pub unsafe fn raw() {}

pub async fn wait(lock: &std::sync::Mutex<u32>) {
    if let Ok(mut count) = lock.lock() {
        *count += 1;
    }
    std::future::ready(()).await;
}
