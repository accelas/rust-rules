// Supply run_job(callback) through a real failing dependency or subprocess.
// Capture the owned scratch path while live. Return only after all workers exit.
#[test]
fn failed_job_releases_its_scratch_directory() {
    let mut observed = None;
    let result = run_job(|path: &std::path::Path| {
        assert!(path.is_dir());
        observed = Some(path.to_owned());
        Err(std::io::Error::other("injected failure"))
    });
    assert_eq!(result.unwrap_err().to_string(), "injected failure");
    let path = observed.expect("job never reached the dependency");
    assert!(!path.try_exists().unwrap(), "scratch directory leaked");
}
