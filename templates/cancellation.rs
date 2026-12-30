// Supply stalled_pipeline() whose next operation waits on a closed test gate.
// Observe capacity through an existing reservation counter or a nonblocking probe.
#[test]
fn cancelling_a_pending_operation_releases_capacity() {
    use std::future::Future;
    use std::task::{Context, Waker};

    let pipeline = stalled_pipeline();
    let available = pipeline.available();
    let mut op = Box::pin(pipeline.start());
    let mut cx = Context::from_waker(Waker::noop());
    assert!(op.as_mut().poll(&mut cx).is_pending());
    assert!(pipeline.available() < available, "never reserved capacity");
    drop(op);
    assert_eq!(pipeline.available(), available, "capacity leaked on cancel");
}
