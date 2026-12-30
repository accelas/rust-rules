// Supply single_slot_runtime() with nonblocking try_start and request_stop.
// The worker observes cancellation, then pauses before cleanup. Adapt the stop
// notification to the production API. Timeouts only bound a failed test.
#[test]
fn stopping_holds_capacity_until_the_worker_exits() {
    use std::sync::{Arc, mpsc};
    use std::time::Duration;

    let timeout = Duration::from_secs(2);
    let runtime = single_slot_runtime();
    for _ in 0..2 {
        let (observed, stopped) = mpsc::channel();
        let (release, gate) = mpsc::channel();
        let payload = Arc::new(());
        let retained = Arc::downgrade(&payload);
        let job = runtime
            .try_start(move |stop| {
                stop.recv_timeout(timeout).expect("stop never arrived");
                observed.send(()).unwrap();
                gate.recv_timeout(timeout).expect("cleanup gate stalled");
                drop(payload);
            })
            .expect("previous slot never released");

        job.request_stop();
        stopped
            .recv_timeout(timeout)
            .expect("worker never observed stop");
        let live_during_cleanup = retained.upgrade().is_some();
        let premature = runtime.try_start(|_| {});
        release.send(()).unwrap();
        job.join().unwrap();
        if let Some(extra) = premature {
            extra.join().unwrap();
            panic!("slot reused before exit");
        }
        assert!(live_during_cleanup, "payload dropped before cleanup");
        assert!(retained.upgrade().is_none(), "retired payload still held");
    }
}
