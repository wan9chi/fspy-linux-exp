// usage: overflow main|thread — unbounded recursion; std's SIGSEGV handler (on its alternate stack) prints
// "thread '<name>' has overflowed its stack" and aborts.
use std::hint::black_box;
#[inline(never)]
fn rec(n: u64) -> u64 {
    let buf = black_box([n as u8; 256]);
    rec(n + 1) + buf[n as usize % 256] as u64
}
fn main() {
    match std::env::args().nth(1).as_deref() {
        Some("thread") => {
            let h = std::thread::Builder::new().name("gateb-worker".into()).spawn(|| rec(0)).unwrap();
            println!("{}", h.join().unwrap());
        }
        _ => println!("{}", rec(0)),
    }
}
