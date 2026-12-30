pub fn deliver(evidence: Option<u8>, pending: &mut Option<u8>) -> Option<(u8, u8)> {
    evidence.zip(pending.take())
}
pub fn answer(evidence: Option<u8>, live: &mut Live) -> Option<(u8, u8)> {
    evidence.zip(live.frame.take())
}
pub struct Live {
    pub frame: Option<u8>,
}
