pub fn moved(s: String) -> String {
    s.clone()
}

pub fn first(xs: &[String]) -> Option<String> {
    xs.iter().cloned().next()
}

fn length(s: &str) -> usize {
    s.len()
}

pub fn size(s: &str) -> usize {
    length(&s.to_owned())
}

pub fn number(n: u64) -> u64 {
    n.clone()
}

pub fn copy(s: &String) -> String {
    s.to_string()
}

pub fn count(s: String) -> usize {
    s.len()
}

pub fn valid(n: usize) -> bool {
    n >= 0
}

pub struct Job {
    pub pending: bool,
    pub running: bool,
    pub failed: bool,
    pub finished: bool,
}

pub fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

pub fn append(out: &mut String, value: u64) {
    out.push_str(&format!("item {value}"));
}

pub fn head(input: &Vec<u8>) -> Result<u8, &'static str> {
    Ok(*input.first().expect("empty"))
}

pub unsafe fn raw() {}

pub async fn wait(lock: &std::sync::Mutex<u32>) {
    if let Ok(mut count) = lock.lock() {
        std::future::ready(()).await;
        *count += 1;
    }
}
