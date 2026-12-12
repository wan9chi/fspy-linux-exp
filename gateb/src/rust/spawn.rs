// usage: spawn PROG [ARGS...] — std::fs operations, then std::process::Command (clone3/posix_spawn in std).
use std::process::Command;
fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    std::fs::create_dir_all("rs/sub").unwrap();
    std::fs::write("rs/x.txt", b"rust\n").unwrap();
    let s = std::fs::read_to_string("rs/x.txt").unwrap();
    let n = std::fs::read_dir("rs").unwrap().count();
    let meta = std::fs::metadata("rs/x.txt").unwrap();
    let st = Command::new(&args[0]).args(&args[1..]).status().unwrap();
    let out = Command::new("/bin/sh").arg("-c").arg("cat rs/x.txt").output().unwrap();
    println!("rust read={} entries={} len={} child={:?} sh_out={}", s.trim(), n, meta.len(), st.code(),
             String::from_utf8_lossy(&out.stdout).trim());
}
