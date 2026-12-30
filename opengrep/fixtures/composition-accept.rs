pub fn deliver(evidence: Option<u8>, pending: &mut Option<u8>) -> Option<(u8, u8)> {
    evidence.and_then(|item| pending.take().map(|frame| (item, frame)))
}
pub fn area(width: Option<u32>, height: Option<u32>) -> Option<u32> {
    width.zip(height).map(|(w, h)| w * h)
}
pub fn pairs(left: &[u8], right: &[u8]) -> usize {
    left.iter().zip(right.iter().take(3)).count()
}
