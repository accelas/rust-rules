// Supply queue(capacity) -> (producer, consumer). Adapt the nonblocking
// operations and error variants to your queue's delivery policy.
#[test]
fn stalled_consumer_bounds_work_and_recovers() {
    use std::sync::mpsc::TrySendError::{Disconnected, Full};

    let (tx, rx) = queue(2);
    tx.try_send(1).unwrap();
    tx.try_send(2).unwrap();
    assert_eq!(tx.try_send(3), Err(Full(3)), "accepted past capacity");
    assert_eq!(rx.try_recv(), Ok(1));
    tx.try_send(3).unwrap();
    assert_eq!(rx.try_recv(), Ok(2));
    assert_eq!(rx.try_recv(), Ok(3));
    drop(rx);
    assert_eq!(tx.try_send(4), Err(Disconnected(4)));
}
