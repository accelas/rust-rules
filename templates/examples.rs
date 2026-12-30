// Standalone adapters for testing the templates. Copy only the selected
// template into a consuming crate and bind it to the real operation.
// Compiling these adapters with --cfg broken injects one defect per scenario.
mod frames {
    use std::io::{self, Read};

    fn decode(mut source: impl Read) -> io::Result<Vec<u16>> {
        let mut records = Vec::new();
        let mut pair = [0; 2];
        // A single read can return part of a record, even before EOF.
        let first = if cfg!(broken) { 2 } else { 1 };
        while source.read(&mut pair[..first])? != 0 {
            if !cfg!(broken) {
                source.read_exact(&mut pair[1..])?;
            }
            records.push(u16::from_be_bytes(pair));
        }
        Ok(records)
    }

    include!("frames.rs");
}

#[path = "../opengrep/fixtures/io-accept.rs"]
#[allow(dead_code)]
mod accepted;

#[path = "../opengrep/fixtures/io-reject.rs"]
#[allow(dead_code)]
mod rejected;

mod flush {
    #[cfg(not(broken))]
    use super::accepted::publish;
    #[cfg(broken)]
    use super::rejected::publish;
    include!("flush.rs");
}

mod backpressure {
    fn queue(
        capacity: usize,
    ) -> (
        std::sync::mpsc::SyncSender<u8>,
        std::sync::mpsc::Receiver<u8>,
    ) {
        std::sync::mpsc::sync_channel(capacity + usize::from(cfg!(broken)))
    }
    include!("backpressure.rs");
}

mod index {
    fn index() -> std::collections::HashMap<u8, u8> {
        let mut map = std::collections::HashMap::new();
        if cfg!(broken) {
            map.insert(3, 30); // stale entry
        }
        map
    }
    include!("index.rs");
}

mod resume {
    use std::io::{self, Write};

    struct Transfer<'a>(&'a [u8]);

    fn transfer(data: &[u8]) -> Transfer<'_> {
        Transfer(data)
    }

    impl Transfer<'_> {
        fn resume(&mut self, sink: &mut impl Write) -> io::Result<()> {
            if cfg!(broken) {
                return sink.write_all(self.0); // forget partial progress
            }
            while !self.0.is_empty() {
                let written = sink.write(self.0)?;
                if written == 0 {
                    return Err(io::ErrorKind::WriteZero.into());
                }
                self.0 = &self.0[written..];
            }
            Ok(())
        }
    }
    include!("resume.rs");
}

mod reentry {
    use std::sync::Mutex;

    struct Supervisor(Mutex<bool>);

    fn supervisor() -> Supervisor {
        Supervisor(Mutex::new(false))
    }

    impl Supervisor {
        fn try_is_reserved(&self) -> Option<bool> {
            self.0.try_lock().ok().map(|slot| *slot)
        }

        fn launch(
            &self,
            start: impl FnOnce() -> Result<(), &'static str>,
        ) -> Result<(), &'static str> {
            {
                let mut slot = self.0.lock().unwrap();
                if *slot {
                    return Err("busy");
                }
                *slot = true;
            }
            let result = start();
            if result.is_err() && !cfg!(broken) {
                *self.0.lock().unwrap() = false;
            }
            result
        }
    }
    include!("reentry.rs");
}

mod cleanup {
    use std::{fs, io, path::Path};

    fn run_job(step: impl FnOnce(&Path) -> io::Result<()>) -> io::Result<()> {
        let scratch = std::env::temp_dir().join(format!("job-{}", std::process::id()));
        fs::create_dir(&scratch)?;
        let result = step(&scratch);
        if !cfg!(broken) {
            fs::remove_dir(scratch)?;
        }
        result
    }
    include!("cleanup.rs");
}

mod cancellation {
    use std::cell::Cell;

    struct Pipeline(Cell<usize>);
    struct Permit<'a>(&'a Cell<usize>);

    impl Drop for Permit<'_> {
        fn drop(&mut self) {
            if !cfg!(broken) {
                self.0.set(self.0.get() + 1);
            }
        }
    }

    fn stalled_pipeline() -> Pipeline {
        Pipeline(Cell::new(1))
    }

    impl Pipeline {
        fn available(&self) -> usize {
            self.0.get()
        }

        async fn start(&self) {
            self.0.set(self.0.get() - 1);
            let _permit = Permit(&self.0);
            std::future::pending::<()>().await;
        }
    }

    include!("cancellation.rs");
}

#[cfg(not(broken))]
#[path = "../opengrep/fixtures/composition-accept.rs"]
#[allow(dead_code)]
mod composition;

#[cfg(broken)]
#[path = "../opengrep/fixtures/composition-reject.rs"]
#[allow(dead_code)]
mod composition;

mod conditional {
    use super::composition::deliver;
    include!("conditional.rs");
}

mod validation {
    fn validate(limit: u32, chunk: u32, workers: u32) -> Result<(), Vec<&'static str>> {
        let mut errors = Vec::new();
        if limit == 0 {
            errors.push("limit");
            if cfg!(broken) {
                return Err(errors);
            }
        } else if chunk > limit {
            errors.push("chunk");
        }
        if workers == 0 {
            errors.push("workers");
        }
        if errors.is_empty() {
            Ok(())
        } else {
            Err(errors)
        }
    }

    include!("validation.rs");
}

mod reservation {
    use std::cell::Cell;

    struct Host {
        held: Cell<bool>,
        count: Cell<usize>,
    }

    fn capacity_one() -> Host {
        Host {
            held: Cell::new(false),
            count: Cell::new(0),
        }
    }

    struct Guard<'a>(&'a Host);

    impl Host {
        fn reserve(&self) -> Guard<'_> {
            assert!(!self.held.replace(true));
            self.count.set(self.count.get() + 1);
            Guard(self)
        }
        fn available(&self) -> usize {
            usize::from(!self.held.get())
        }
        fn acquisitions(&self) -> usize {
            self.count.get()
        }
    }

    impl Drop for Guard<'_> {
        fn drop(&mut self) {
            self.0.held.set(false);
        }
    }

    struct Pending<G>(G);
    impl<G> Pending<G> {
        fn invoke(self, operation: impl FnOnce()) {
            operation();
        }
    }

    fn prepare<G>(command: &str, reserve: impl FnOnce() -> G) -> Result<Pending<G>, &'static str> {
        if command != "valid" {
            if cfg!(broken) {
                drop(reserve());
            }
            return Err("invalid command");
        }
        Ok(Pending(reserve()))
    }

    include!("reservation.rs");
}

mod fragmentation {
    #[derive(Debug, PartialEq)]
    enum Failure {
        Truncated,
        TooLarge,
        Invalid,
    }

    fn receive(chunks: &[&[u8]], budget: usize) -> Result<(String, usize), Failure> {
        let mut bytes = chunks.iter().flat_map(|chunk| chunk.iter().copied());
        let length = usize::from(bytes.next().ok_or(Failure::Truncated)?);
        if length > budget {
            return Err(Failure::TooLarge);
        }
        let payload: Vec<_> = bytes.by_ref().take(length).collect();
        if payload.len() != length {
            return Err(Failure::Truncated);
        }
        if bytes.next().is_some() {
            return Err(Failure::Invalid);
        }
        let text = String::from_utf8(payload).map_err(|_| Failure::Invalid)?;
        let charge = if cfg!(broken) { chunks.len() } else { length };
        Ok((text, charge))
    }
    include!("fragmentation.rs");
}

mod state {
    #[derive(Debug, Clone, Copy)]
    enum State {
        Running,
        Pending,
        Finished,
        Stopped,
        Failed,
        Stale,
        Omitted,
    }

    #[derive(Debug, Clone, Copy, PartialEq)]
    enum Reason {
        Replaced,
        Pending,
        Finished,
        Stopped,
        Failed,
        Stale,
        Omitted,
    }

    struct Assignment {
        id: u32,
        state: State,
        count: usize,
    }

    fn assignment(id: u32, state: State) -> Assignment {
        Assignment {
            id,
            state,
            count: 0,
        }
    }

    impl Assignment {
        fn check(&self, requested: u32) -> Result<(), Reason> {
            if requested != self.id {
                return Err(Reason::Replaced);
            }
            match self.state {
                State::Running => Ok(()),
                State::Pending => Err(Reason::Pending),
                State::Finished => Err(Reason::Finished),
                State::Stopped => Err(Reason::Stopped),
                State::Failed => Err(Reason::Failed),
                State::Stale => Err(Reason::Stale),
                State::Omitted => Err(Reason::Omitted),
            }
        }

        fn dispatch(&mut self, id: u32) -> Result<(), Reason> {
            self.check(id)
        }

        fn commit(&mut self, id: u32) -> Result<(), Reason> {
            if !cfg!(broken) || !matches!(self.state, State::Stale) {
                self.check(id)?;
            }
            self.count += 1;
            Ok(())
        }

        fn commits(&self) -> usize {
            self.count
        }
    }
    include!("state.rs");
}

mod retirement {
    use std::sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
        mpsc,
    };
    use std::thread;

    struct Runtime(Arc<AtomicBool>);
    struct Job {
        busy: Arc<AtomicBool>,
        stop: mpsc::Sender<()>,
        worker: thread::JoinHandle<()>,
    }

    fn single_slot_runtime() -> Runtime {
        Runtime(Arc::new(AtomicBool::new(false)))
    }

    impl Runtime {
        fn try_start(&self, run: impl FnOnce(mpsc::Receiver<()>) + Send + 'static) -> Option<Job> {
            if self.0.swap(true, Ordering::AcqRel) {
                return None;
            }
            let (stop, signal) = mpsc::channel();
            let worker = thread::spawn(move || run(signal));
            Some(Job {
                busy: Arc::clone(&self.0),
                stop,
                worker,
            })
        }
    }

    impl Job {
        fn request_stop(&self) {
            self.stop.send(()).unwrap();
            if cfg!(broken) {
                self.busy.store(false, Ordering::Release);
            }
        }
        fn join(self) -> thread::Result<()> {
            let result = self.worker.join();
            self.busy.store(false, Ordering::Release);
            result
        }
    }
    include!("retirement.rs");
}

mod isolation {
    use std::{
        fs,
        io::ErrorKind,
        path::{Path, PathBuf},
    };

    struct Scratch(PathBuf);

    fn scratch() -> Scratch {
        let root = std::env::temp_dir().join(format!("projects-{}", std::process::id()));
        fs::create_dir(&root).unwrap();
        Scratch(root)
    }
    impl Scratch {
        fn path(&self) -> &Path {
            &self.0
        }
    }
    impl Drop for Scratch {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    struct Project(PathBuf);
    fn open_project(root: &Path) -> Project {
        fs::create_dir_all(root).unwrap();
        let store = if cfg!(broken) {
            root.parent().unwrap()
        } else {
            root
        };
        Project(store.to_owned())
    }
    impl Project {
        fn put(&self, key: &str, value: &str) {
            fs::write(self.0.join(key), value).unwrap();
        }
        fn get(&self, key: &str) -> Option<String> {
            match fs::read_to_string(self.0.join(key)) {
                Ok(value) => Some(value),
                Err(e) if e.kind() == ErrorKind::NotFound => None,
                Err(e) => panic!("{e}"),
            }
        }
    }
    include!("isolation.rs");
}
