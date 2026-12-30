// Replace the matrix with every domain state and the expected refusal.
// Exercise separate consumers on fresh instances so one operation cannot mask another.
#[test]
fn consumers_agree_on_liveness_and_refusal() {
    use Reason::*;
    let expected = [
        (State::Running, 7, Ok(())),
        (State::Running, 8, Err(Replaced)),
        (State::Pending, 7, Err(Pending)),
        (State::Finished, 7, Err(Finished)),
        (State::Stopped, 7, Err(Stopped)),
        (State::Failed, 7, Err(Failed)),
        (State::Stale, 7, Err(Stale)),
        (State::Omitted, 7, Err(Omitted)),
    ];

    for (state, requested, outcome) in expected {
        let mut dispatch = assignment(7, state);
        let mut commit = assignment(7, state);
        assert_eq!(dispatch.dispatch(requested), outcome, "dispatch {state:?}");
        assert_eq!(commit.commit(requested), outcome, "commit {state:?}");
        assert_eq!(
            commit.commits(),
            usize::from(outcome.is_ok()),
            "effects {state:?}"
        );
    }
}
