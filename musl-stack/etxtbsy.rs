//! Repro: the first traced spawn in a process fails with ETXTBSY when another
//! thread forks while fspy materializes its Linux launcher.
//! usage: etxtbsy <spawn|fork|none> <threads>
use std::{
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    thread,
    time::Duration,
};

#[tokio::main]
async fn main() {
    let mut args = std::env::args().skip(1);
    let mode = args.next().unwrap();
    let threads: usize = args.next().unwrap().parse().unwrap();
    let stop = Arc::new(AtomicBool::new(false));
    let mut handles = Vec::new();
    for _ in 0..threads {
        let stop = stop.clone();
        let mode = mode.clone();
        handles.push(thread::spawn(move || {
            while !stop.load(Ordering::Relaxed) {
                match mode.as_str() {
                    // Ordinary concurrent spawns, as in a test suite or a task runner.
                    "spawn" => {
                        let _ = std::process::Command::new("/bin/true").status();
                    }
                    // A fork whose child takes a while before exec/exit.
                    "fork" => unsafe {
                        let pid = libc::fork();
                        if pid == 0 {
                            libc::usleep(20_000);
                            libc::_exit(0);
                        }
                        let mut st = 0;
                        libc::waitpid(pid, &mut st, 0);
                    },
                    _ => thread::sleep(Duration::from_millis(1)),
                }
            }
        }));
    }
    thread::sleep(Duration::from_millis(5));
    let res = fspy::Command::new("/bin/true").spawn();
    let out = match res {
        Ok((mut child, tracker)) => {
            let st = child.wait().await;
            let _ = tracker.finish();
            format!("OK {st:?}")
        }
        Err(e) => format!("ERR {e:?}"),
    };
    stop.store(true, Ordering::Relaxed);
    for h in handles {
        let _ = h.join();
    }
    println!("{out}");
}
