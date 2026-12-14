# B4: other processes see fspy's launcher as a traced program's executable and name

Design note, 2026-12-12. Base: top of the fspy Linux stack, PR #1106 (`3d53f050`, on #1105 `e6699521`).
Old backend for comparison: main `1e28c757` (`LD_PRELOAD` + `seccomp_unotify`).
Prototype: [`b4-prototype.patch`](b4-prototype.patch) (applies to `3d53f050`).

## Summary

- **Root cause.** The kernel execs fspy's launcher file for every traced program, and the launcher then loads
  the program in-process. So the kernel's per-process records stay the launcher's:
  - `/proc/<pid>/exe` names the launcher file;
  - `comm` is the launcher's name;
  - `start_code`, `cmdline`/`environ` and `auxv` point into the launcher's text and its initial stack.

  Nothing updates these after loading. Fix D corrects only the program's own view of its own `exe` link.
- **Recommended fix, in three parts, one PR each** (see [PR plan](#pr-plan)). All three are unprivileged and
  work on every kernel `vp run` supports.
  1. Set `comm` and `AT_EXECFN` to what the kernel's exec would have set, from what the exec named (usually
     the base name of the path it was given). Use `PR_SET_NAME`, and carry what the exec named in
     `FSPY_LAUNCH`. This covers every observer.
  2. Before entering the program, the loader points the kernel's per-process records at the program, with
     `PR_SET_MM_MAP` (no `exe_fd`). The records are `start_code`/`end_code`, the argv/env string ranges,
     `start_stack` and `auxv`. This call needs no capability.
  3. The `SIGSYS` handler names the program for traced observers that read or follow another traced process's
     `exe` link. It finds the program file as the mapping that contains that process's `startcode`.
- **Before part 1, in #1029:** `FSPY_LAUNCH`'s `MODE:SIGMASK:BOOTSTRAP:PROGRAM` value becomes a base64 wincode
  `Launch` struct whose types admit only valid launches: the signal mask exists only for nested launchers, and
  paths are `fspy_nostd` thin C strings. #1029 introduced the format and main doesn't have it, so the change belongs in
  #1029 and is merged up the stack, rather than added as a new PR.
- **Prototype result** (x86-64, kernel 6.8). Every check behaves as it does untracked:
  - a palot-style `/proc` scan finds the process;
  - `pgrep -x`, `pidof /usr/bin/sleep`, `killall sleep` and `killall /usr/bin/sleep` match;
  - `ps` shows the program's name;
  - `process.title` reaches `cmdline`;
  - `FSPY_LAUNCH` is gone from `environ`;
  - exec through a sibling's `/proc/<pid>/exe` works (today it crashes).

  The access sets are identical to new's, and the default fspy test suites pass.
- **What can't be fixed unprivileged: an untracked observer still sees the launcher as `/proc/<pid>/exe`.**
  - Changing `mm->exe_file` needs `CAP_SYS_ADMIN` or `CAP_CHECKPOINT_RESTORE` (`CAP_SYS_RESOURCE` for the older
    prctl).
  - Only the kernel exec'ing the program itself fixes it fully. That means a `seccomp_unotify` supervisor or
    ptrace, which is a backend redesign.
  - This is the same boundary as B5. Because the kernel executes the launcher, Landlock checks the launcher,
    and no B4 option changes that. B5 needs its own fix (sketched below).

## Reproduction

Machine: GitHub Codespace, x86-64 (AMD EPYC), kernel 6.8.0-1070-azure, Ubuntu 24.04.3, glibc 2.39, Node 24.24.0.
I used the codespace because the VM `rwo` was busy with the timing experiment.

The checks are `fspy-cli-<mode> -o /dev/null observe.sh`. The script starts `sleep 30 &` and inspects it from the
same (traced) shell. "Untracked observer" means the observer runs outside fspy while `sleep` runs under it.

| Check on the child `sleep` | untracked | main | new `3d53f050` | prototype |
|---|---|---|---|---|
| `readlink /proc/<pid>/exe` | `/usr/bin/sleep` | `/usr/bin/sleep` | `/tmp/vp_run-1000/fspy_preload_a3e1…` | `/usr/bin/sleep` |
| `/proc/<pid>/comm`, `stat` field 2, `ps -o comm` | `sleep` | `sleep` | `fspy_preload_a3` | `sleep` |
| `pgrep -x sleep` | found | found | **missing** | found |
| `pidof sleep` (also matches argv[0]) | found | found | found | found |
| `pidof /usr/bin/sleep` | found | found | **missing** | found |
| `killall -0 sleep` | match | match | **no match** | match |
| `killall -0 /usr/bin/sleep` (`stat` of the link) | match | match | **no match** | match |
| palot-style Node scan: `/proc/*` where `readlinkSync(exe) === exe` | found | found | **not found** | found |
| untracked observer: `exe` | – | `/usr/bin/sleep` | launcher | launcher (residual) |
| untracked observer: `comm` | – | `sleep` | `fspy_preload_a3` | `sleep` |

Adjacent leaks from the same cause, found while reproducing:

| Check | untracked | main | new | prototype |
|---|---|---|---|---|
| Node `process.title = "my-title"` → `/proc/<pid>/cmdline` | `my-title` | `my-title` | original argv | `my-title` |
| `FSPY_LAUNCH` entries in a sibling's `/proc/<pid>/environ` | 0 | 0 | 1 | 0 |
| exec `/proc/<sibling>/exe 0.01` | rc 0 | rc 0 | panic `cannot reserve fixed ELF address range: Error(17)`, rc 101 | rc 0 |
| `./hello.sh` (`#!/bin/sh`): `comm` | `hello.sh` | `sh` | `fspy_preload_a3` | `sh` (needs part 1's filename) |
| `./hello.sh`: `AT_EXECFN` | `./hello.sh` | `/bin/sh` | `/bin/sh` | `/bin/sh` (same) |

About the exec crash: the nested launcher loads the launcher file as the program. Its fixed-address image collides
with the running launcher, which then panics.

Scripts and probes: `observe.sh`, `adjacent.sh`, `palot.mjs`, `mmprobe.c`, `landlock-exec.c` (in the codespace,
not kept). The B4 commands from the report reproduce exactly as written.

## Root cause in the current code

1. **The kernel execs the launcher.** fspy replaces the program with the launcher for the root exec
   (`crates/fspy/src/linux/mod.rs:88`, `exec.program = …launcher_path`). The `SIGSYS` exec handler does the same
   for every traced `execve`/`execveat` (`crates/fspy_preload_linux/src/exec.rs:139`). The program travels as
   `FSPY_LAUNCH=MODE:SIGMASK:BOOTSTRAP:PROGRAM` (`crates/fspy_shared_unix/src/linux.rs:36`). `PROGRAM` is the
   file to load, with `#!` already resolved, so the filename the caller exec'd is lost.
2. **The kernel's exec sets the identity from the file it ran.** It sets:
   - `mm->exe_file`: the launcher file (`/proc/<pid>/exe`, `map_files`, audit `exe=`);
   - `comm`: `kbasename(bprm->filename)`, i.e. `fspy_preload_<hash>` cut to 15 bytes (`comm`, `stat`,
     `status` `Name:`);
   - `start_code`/`end_code`/`start_data`/`end_data`: the launcher's segments;
   - `arg_start..env_end`: the launcher's initial stack (argv is the program's, the environment still holds
     `FSPY_LAUNCH`);
   - `start_stack` and `saved_auxv` (`/proc/<pid>/auxv`): also the launcher's.
3. **The loader keeps all of that.** `fspy_elf_loader::exec_elf` builds a new stack and enters the program. It
   documents that it retains "kernel process metadata (including `/proc` identity and `brk`)"
   (`crates/fspy_elf_loader/src/lib.rs:58`). The program's own argv/environ live on the new stack, so a
   `setproctitle` writes memory the kernel never shows.
4. **Fix D virtualizes only the process's own link.**
   - `names_exe` (`crates/fspy_elf_loader/src/sigsys/mod.rs:765`) accepts a path only if its descriptor's
     `/proc/self/fd` entry lies under the caller's own `/proc/<pid>/` (line 823).
   - `read_exe_path` (line 834) and `follow_exe` (line 711) then substitute the static `EXE_PATH`.
   - A traced process reading another pid's `exe` link falls through to the raw syscall, and untracked
     observers never reach the handler.

Why the launcher must be what the kernel execs: once fspy's `SECCOMP_RET_TRAP` filter is installed, it is
inherited and can't be removed. Exec resets signal handlers to `SIG_DFL`. `force_sig_seccomp` also resets a
blocked or ignored `SIGSYS` to the default, which kills the process. So a freshly exec'd image is killed by its
first trapped syscall unless that syscall comes from code the filter exempts, which is the launcher's
fixed-address text (`0x550000000000`, `ET_EXEC`). `TRAP` also outranks `USER_NOTIF` in seccomp's action
precedence, so a notifying filter can't catch these syscalls first.

## Constraints that shape the options

### Kernel facilities

Checked against the kernel sources at v4.18, v5.8, v5.9 and v6.8 (`kernel/sys.c`, `kernel/fork.c`), and run on
6.8 with `mmprobe.c`.

| Facility | Changes | Privilege | Kernels | Checked |
|---|---|---|---|---|
| `execve` | everything above | none | all | – |
| `prctl(PR_SET_NAME)` | calling thread's `comm` | none | all | 6.8: works |
| `prctl(PR_SET_MM, PR_SET_MM_MAP)`, `exe_fd = -1` | `start_code`…`env_end`, `saved_auxv` | none; needs `CONFIG_CHECKPOINT_RESTORE` (on in Ubuntu, Debian, RHEL) | ≥ 3.18. 4.18 also requires `start_data < end_data` and `start_brk`, `brk` > `end_data`; ≥ 5.x requires only ordered pairs and addresses in range | 6.8: works unprivileged |
| `PR_SET_MM_MAP` with `exe_fd` | `mm->exe_file` | 4.18–5.8: `CAP_SYS_ADMIN` in the current user ns. ≥ 5.9: `CAP_SYS_ADMIN` or `CAP_CHECKPOINT_RESTORE`. The old exe must not be mapped any more (`EBUSY`) | ≥ 3.18 | 6.8: `EPERM` |
| `PR_SET_MM_EXE_FILE` | `mm->exe_file` | `CAP_SYS_RESOURCE` (init ns); same `EBUSY` rule | ≥ 3.5 | 6.8: `EPERM` |
| `PR_SET_MM_MAP` `exe_fd` after `unshare(CLONE_NEWUSER)` | `mm->exe_file` | none, but the process stays in the child user ns | ≥ 3.18, where unprivileged userns are allowed | 6.8: works. The codespace's overlayfs hid the `EBUSY` check |

`prctl_set_mm` fails with `EINVAL` unless the fifth argument is 0. The prototype first used a four-argument
syscall and hit this.

The launcher's own values pass 4.18's stricter rules. Its last `RW` segment has file bytes
(`0x550000199110 + 0x68`), and `start_brk` lies above `end_data`. I haven't run this on a real 4.18 kernel.

### Permissions for observers

The kernel shows `/proc/<pid>/exe`, `maps`, `environ` and the `startcode`/`endcode`/`startstack` fields of `stat`
under the same check, `PTRACE_MODE_READ_FSCREDS`. Yama restricts only `PTRACE_MODE_ATTACH`, so `ptrace_scope=1`
doesn't affect any of them. A traced observer that reads `stat` and `maps` to name another process's program
therefore fails exactly when the `exe` link itself would.

### musl and glibc

Everything recommended lives in the freestanding launcher and loader (`no_std`, raw syscalls). It is the same
for glibc, musl and static programs. The prototype was checked with dynamic glibc programs, a static glibc
program, Node and dash.

BusyBox `pgrep`, `pidof` and `killall` (Alpine) match `comm` first and fall back to argv[0] or the `exe` base
name. They work after part 1 even for untracked observers, unless the name is longer than 15 bytes and argv[0]
differs.

## Options considered

| # | Option | Untracked observers | Traced observers | Cost / risk | B5 |
|---|---|---|---|---|---|
| 1 | `PR_SET_NAME` from the exec'd filename | `comm` ✓, `exe` ✗ | `comm` ✓ | trivial | no change |
| 2 | Change `mm->exe_file` (`PR_SET_MM_MAP` `exe_fd` / `PR_SET_MM_EXE_FILE`) | ✓ only with `CAP_SYS_ADMIN` / `CAP_CHECKPOINT_RESTORE` | same | privileged on every kernel; launcher must unmap its file first | no change |
| 2b | Option 2 inside a fresh user namespace | ✓ where it works | ✓ | changes the process's uid view and setuid behaviour, often blocked | no change |
| 3 | Handler names the program for traced observers, found via the published `startcode` | ✗ | ✓ (`readlink` and following calls) | moderate; needs part 2 | no change |
| 3′ | Same, found another way (environ, shm registry, files, VMA names) | ✗ | ✓ | each has a flaw (below) | no change |
| 4a | Kernel execs the program; tracking by a `seccomp_unotify` supervisor | ✓ | ✓ | backend redesign; per-syscall round trips; one listener per filter chain | fixed |
| 4b | Kernel execs the program; ptrace injects or traces | ✓ | ✓ | conflicts with debuggers and crash reporters; injection impossible under the trap filter | fixed |
| 4c | `LD_PRELOAD` for dynamic programs, launcher for static ones | ✓ dynamic only | ✓ dynamic only | impossible with an inherited trap filter | partly |
| 4d | Launcher as the program's `PT_INTERP` (kernel maps the program) | ✓ | ✓ | needs a rewritten program file (wrong `exe` again) or root `binfmt_misc` | fixed |
| 5 | Per-program launcher copies named after the program | base name only | base name only | file churn; full path still wrong | no change |

**1 — `PR_SET_NAME`.** The kernel sets `comm` from `kbasename(bprm->filename)`, the path as passed to `execve`.
That is the script's name for a `#!` script. For a relative `execveat` it is `"/dev/fd/N/name"`. For
`AT_EMPTY_PATH`, newer kernels (6.14, if I recall the change correctly) use the file's dentry name and older ones
the descriptor number. The launcher can do the same if it gets that filename. `PR_SET_NAME` affects only the
calling thread, and the launcher is single-threaded until it enters the program. This option covers `pgrep`,
`pkill`, `killall NAME`, `ps -C`, `top`, `status` `Name:` and BusyBox tools for every observer. Alone it leaves
palot, `pidof /path` and `killall /path` broken.

**2 — change the `exe` link.** This is the only way to fix untracked observers in place, and it is privileged
everywhere (table above). GitHub Actions runs `vp` as an unprivileged user. Docker's default capability set
includes neither `CAP_SYS_ADMIN` nor `CAP_CHECKPOINT_RESTORE`. So this would help only real root and privileged
containers. On a normal filesystem it also needs every launcher-file mapping gone first (`EBUSY`), i.e. the
launcher would have to copy its own segments into anonymous memory with `mremap`. Not worth it now. It could be
an opportunistic extra later.

**2b — user namespace.** It works mechanically: on 6.8, `unshare(CLONE_NEWUSER)` followed by `PR_SET_MM_MAP`
`exe_fd` changed `/proc/self/exe` to `/usr/bin/true`. But the traced program would then live in a child user
namespace for good:
- unmapped owners show as `nobody`;
- setuid and file capabilities never apply;
- nested sandboxes lose a userns level.

It is also often unavailable: Docker's default seccomp profile blocks `unshare(CLONE_NEWUSER)` without
`CAP_SYS_ADMIN`, Ubuntu's `apparmor_restrict_unprivileged_userns=1` leaves the new namespace without
capabilities, and some distributions set `user.max_user_namespaces=0`. Rejected.

**3 — name the program to traced observers.** The handler already traps `readlink`/`readlinkat` and the calls
that follow a path. Fix D proved that substitution works for the process's own link. The extension:
- recognise another process's `exe` link;
- see that it names a launcher;
- answer with that process's program.

The only design question is where the observer learns the program's path. The prototype uses the kernel's own
record: part 2 sets the target process's `start_code` to its program's text. The observer reads `startcode`
(`stat` field 26) and finds the `maps` line that contains it. That line's path is `d_path` of the same file
object the kernel would have named, so a deleted program even shows `" (deleted)"`, as the kernel's link does.
The check needs no shared state, survives pid reuse, and works across fspy sessions. Where `PR_SET_MM_MAP` is
unavailable, `startcode` stays in the launcher's text, the lookup returns the launcher, and the call is replayed
unchanged: no worse than today.

**3′ — other sources for the program path, rejected:**
- `FSPY_LAUNCH` in the target's `/proc/<pid>/environ`: it is the unresolved, possibly relative `#!`-resolved
  path, and the leak is a bug that part 2 removes.
- A registry in the shared-memory channel: per session only, and a pid can be reused.
- Per-pid files under `vp_run-<uid>`: stale files and cleanup.
- `PR_SET_VMA_ANON_NAME`: 5.17+, 80-byte names.

**4a — `seccomp_unotify` supervisor for everything** (main's mechanism for static programs). The kernel execs the
real program, so `exe`, `comm`, Landlock, LSM exec transitions and audit are all naturally right. The costs:
- every trapped syscall is a round trip to the supervisor;
- paths are read with `process_vm_readv`, which needs ptrace attach rights, so Yama `ptrace_scope` 2 or 3 breaks
  it;
- a filter chain allows one listener (`EBUSY`), which breaks nested listeners: programs or sandboxes that use
  notifications themselves;
- `SECCOMP_USER_NOTIF_FLAG_CONTINUE` needs 5.5.

It undoes the reason for the new backend (#1029: one in-process mechanism for dynamic and static, glibc and
musl). This is a different backend, not a B4 fix.

**4b — ptrace.** A process has only one tracer, so gdb, strace, rr and crash reporters that ptrace their own
children fail, and `TracerPid` becomes visible. Injecting the runtime at `PTRACE_EVENT_EXEC` doesn't work under
fspy's inherited trap filter either: the injected `mmap` runs from the new image's address range, so it traps
too. Rejected.

**4c — preload hybrid.** After a real exec, `ld.so`'s first trapped `openat` raises `SIGSYS` with the default
disposition and kills the process (see Root cause). It would work only with a non-trapping inherited filter,
which is 4a again.

**4d — launcher as `PT_INTERP`.** This is the ideal shape: the kernel maps the program, so `exe` is right, and
enters the launcher with `AT_ENTRY` pointing at the program. But `PT_INTERP` comes from the program file.
Changing it means exec'ing a modified copy (whose path then shows as `exe`) or registering a `binfmt_misc`
handler, which needs root (per user namespace only since 6.7). Rejected.

**5 — launcher copies named after programs.** `comm` and the `exe` base name would come out right with no
prctl, but the full `exe` path would still be wrong (palot compares it). It also creates files per program and
races with them. Option 1 is simpler.

## Recommended design

Parts 1–3 together. Each is best effort and degrades to today's behaviour.

### Before part 1: `FSPY_LAUNCH` as a base64 wincode struct (in #1029)

Today `FSPY_LAUNCH` holds `MODE:SIGMASK:BOOTSTRAP:PROGRAM`:
- `SIGMASK` is hex;
- `BOOTSTRAP` is itself base64 wincode of the channel's `AccessChannelConf`;
- `PROGRAM` must come last, because only it may contain `:`.

The format came with #1029 (`fspy-linux/4-linux-elf-sigsys-tracker`, in `crates/fspy_shared_unix/src/linux.rs`),
and #1099 added a third mode, `MODE_NESTED_TARGET_FILTER`. main doesn't have it: its old backend passes
`FSPY_PAYLOAD`, already base64 wincode. So the replacement goes into #1029 itself and is merged up the stack, as
the stack already does for fixes that belong to a lower PR.

Proposed shape, in `fspy_shared_unix::linux`. Its types admit only states the launcher can run: every value
that type-checks, and every value that decodes, is a valid launch. `CStr` and `Thin` are `fspy_nostd`'s.

```rust
/// What a launcher runs. [`LAUNCH_ENV_NAME`] holds its wincode serialization in
/// base64 (standard alphabet, no padding), as `crate::codec` encodes it.
#[derive(SchemaWrite, SchemaRead)]
pub struct Launch<'a> {
    pub mode: Mode,
    /// The access channel, formerly the separately encoded `BOOTSTRAP`.
    pub channel: AccessChannelConf<'a>,
    /// The ELF file to load, with `#!` already resolved.
    pub program: CStr<'a, Thin>,
}

#[derive(SchemaWrite, SchemaRead, Clone, Copy, PartialEq, Eq)]
pub enum Mode {
    /// fspy spawned the launcher. It installs the seccomp filter and keeps
    /// the signal mask it inherited.
    Root,
    /// A tracked process exec'd the launcher, which inherits the filter.
    Nested {
        /// The exec'ing thread's signal mask. The launcher starts with the
        /// mask of the `SIGSYS` handler that exec'd it and restores this one.
        sigmask: u64,
    },
}
```

- **States the old format allowed and the struct rules out:**

  | Old format allows | Struct |
  |---|---|
  | any `MODE` string; the launcher treats an unknown one as nested | `Mode` has exactly the modes; an unknown tag fails to decode |
  | `root` with a `SIGMASK`, or a nested mode without one (`Option<u64>` beside `mode`) | `sigmask` exists only in `Mode::Nested`, and there it is required |
  | a `BOOTSTRAP` that doesn't decode: `from_env_entry` accepts it, and the launcher fails later with `invalid bootstrap` | `channel` is decoded with the rest, so a bad channel fails the whole decode |
  | (a wincode `&[u8]` `program` could hold a NUL inside, or lack the final one; the old format avoids this only because the NUL ends the environment entry) | `CStr<'_, Thin>` is a C string by construction, and decoding accepts exactly one NUL, at the end |
  | (#1099) `nested-filtered` beside the other modes | `Mode::Nested` gains `target_filter: bool`, so a root launcher can't have a target filter |

- **`CStr<'a, Thin>` from `fspy_nostd`.**
  - The launcher already passes `program` as a thin `CStr` (to `openat` and `exec_elf`), so
    `program` needs no conversion.
  - `fspy_nostd` implements `SchemaWrite` and `SchemaRead` for `CStr<'_, Thin>`. They have to live there: the
    traits are wincode's and the type is `fspy_nostd`'s.
    - They delegate to wincode's own `[u8]` and `&'de [u8]` schemas, over the string's bytes including its NUL.
      The wire form is wincode's length-prefixed bytes.
    - Reading borrows those bytes in place and accepts them only through `CStr::<Fat>::from_units_with_nul`
      (exactly one NUL, at the end). Anything else is `ReadError::InvalidValue`. So decoding neither copies nor
      trusts the bytes, and the launcher no longer copies `program` into a C string.
    - Writing counts the string twice, once for `size_of` and once for `write`. Paths are short.
    - Implemented: commit `cce05ba2` on the local branch `claude/b4-design` (on `3d53f050`), also as
      [`b4-cstr-wincode.patch`](b4-cstr-wincode.patch). It applies unchanged to #1029's current head
      (`342cdd6c`), apart from `Cargo.lock`.
    - Its tests: round trips (empty, ASCII, `:`, non-UTF-8, with the decoded pointer inside the serialized
      buffer) and rejections (no bytes, no NUL, a NUL inside, two NULs).
    - Checked: `fspy_nostd` tests, clippy with `--deny warnings` on macOS, Linux and Windows, and a Linux build
      of `fspy`, including the launcher for `x86_64-unknown-none`. A scratch test (not kept) confirmed wincode's
      derive accepts a `CStr<'a, Thin>` field next to an enum with fields.
  - Dependencies: `fspy_nostd` gains `wincode` (workspace settings, no extra features).
    `fspy_shared_unix` gains `fspy_nostd` on Linux and `target_os = "none"` (today only on macOS). Both crates
    are already in the launcher's build.
  - The empty string stays representable. No exec produces it: the kernel fails `execve("")` with `ENOENT`
    before any launcher starts, and the launcher's `openat` of an empty `program` fails the same way.
- **Decoding stays strict.** `codec::decode` already uses `wincode::deserialize_exact`, which rejects trailing
  bytes.
- **Encoding.** `Launch::encode_in(&self, allocator)` and `Launch::from_env_entry(entry, allocator)` wrap the
  existing `codec::encode` and `codec::decode`. `encode_bootstrap`/`decode_bootstrap`, the hex `SIGMASK` and the
  `:` splitting go away.
- **The crate already supports this.** `fspy_shared_unix` depends on `base64` and `wincode` with `derive` (the
  workspace's wincode 0.6). The launcher (`target_os = "none"`, no global allocator) already decodes the bootstrap
  through `codec::decode` into its startup bump. wincode's derive handles enums with fields, and `&'de` data
  deserializes zero-copy.
- **Launcher (`fspy_preload_linux/src/main.rs`).**
  - It decodes `Launch` into the startup bump.
  - `Runtime` keeps the decoded `AccessChannelConf` instead of `bootstrap` bytes.
  - It matches on `mode`: `Root` installs the filter, and `Nested { sigmask }` restores `sigmask`.
- **Nested exec (`exec.rs`).** The handler serializes a fresh `Launch` into its pooled bump on each exec, instead
  of splicing the saved `bootstrap` bytes.
- **Root spawn (`fspy/src/linux/mod.rs`).** It builds the struct from `tracker.conf()`. `exec.program` is a byte
  vector without a NUL, so it copies the program with a NUL into `bump` and takes a thin `CStr` of it. By then
  `exec.resolve` (through `fspy_exec`'s `c_path`) has already rejected a program with a NUL inside.
- **Size.** About the same as now: the channel was already base64, and only `program` grows by base64's 4/3.
  That is far below the kernel's 128 KiB limit per environment string.
- **Tests.**
  - `launch_round_trips_a_program_with_colons` becomes a round trip over `Root` and `Nested` with several masks,
    with a program that contains `:` and non-UTF-8 bytes.
  - Decoding rejects an unknown mode tag, trailing bytes, and invalid base64. `FSPY_LAUNCHED=…` is not matched.
    `fspy_nostd`'s own tests cover the C-string rejections.
  - The launcher keeps panicking with its usage message on an entry that doesn't decode.
- **Merge-up conflicts.** These later PRs edit the same sites and will conflict:
  - #1093 (root exec records into the channel);
  - #1094 (spawn returns a child and a tracker);
  - #1098 (fix D);
  - #1099 (target filter);
  - #1105 (vfork exec reclaim).

  In #1099, `MODE_NESTED_TARGET_FILTER` becomes `Mode::Nested { sigmask, target_filter: bool }`.
- Part 1 then adds an `exec_name` field to the struct, with no format work.

### Part 1: `comm` and `AT_EXECFN` from the exec'd filename

- Add what the kernel's exec would have named the process to `Launch`, as one more field beside `program`
  (possible without format work now that `FSPY_LAUNCH` is a wincode struct, section above):

  ```rust
  pub struct Launch<'a> {
      // mode, channel, program as above
      pub exec_name: ExecName<'a>,
  }

  #[derive(SchemaWrite, SchemaRead, Clone, Copy)]
  pub enum ExecName<'a> {
      /// The exec named a path. This is the kernel's `bprm->filename`:
      /// `AT_EXECFN`, and `comm` is its last component.
      Path(CStr<'a, Thin>),
      /// `execveat(fd, "", AT_EMPTY_PATH)`. `AT_EXECFN` is `/dev/fd/<fd>`, and
      /// `comm` is the program file's name.
      EmptyPath { fd: u32 },
  }
  ```

  An enum instead of a filename plus a flag, so `Launch` still can't hold a combination the kernel never
  produces. The exec site fills it from the call it trapped, by the kernel's rules (`alloc_bprm`):

  | Caller | `exec_name` | `AT_EXECFN` | `comm` |
  |---|---|---|---|
  | root exec | `Path`: the path `fspy::Command` passes to `execve`, taken before `exec.resolve` resolves `#!` | that path | its last component |
  | `execve`, or `execveat` with `AT_FDCWD` or an absolute path | `Path`: the path argument as given | same | same |
  | `execveat(dirfd, rel)` | `Path`: `/dev/fd/<dirfd>/<rel>` | same | `rel`'s last component |
  | `execveat(fd, "", AT_EMPTY_PATH)` | `EmptyPath { fd }` | `/dev/fd/<fd>` | the program file's name (6.14+, see option 1; older kernels show `<fd>`) |

  For a `#!` script, `Path` is the script's path, so `comm` is the script's name and `AT_EXECFN` its path, as
  untracked. `program` stays the interpreter.
- `exec_elf` takes the resulting `AT_EXECFN` string and `comm` from the launcher.
  - It sets `comm` with `PR_SET_NAME`, which keeps the first 15 bytes, as the kernel's exec does.
  - It writes the string as `AT_EXECFN`.
  - For `EmptyPath`, the launcher formats `/dev/fd/<fd>` itself, and takes the file name from the program path
    it already resolves for `/proc/self/exe` (`report::fd_path`).
  - This also fixes `AT_EXECFN` for scripts (untracked `./hello.sh`, new and main `/bin/sh`), which main gets
    wrong too.
- `AT_EMPTY_PATH` follows the 6.14+ `comm` rule on every kernel, since the file's name is what process-finding
  tools look for. On older kernels this is the one case where `comm` differs from untracked.
- To shrink the window in which observers see the launcher's name, the launcher may also call `PR_SET_NAME` as
  its first action. The prototype sets it just before entering the program.

### Part 2: publish the program in the kernel's per-process records

In `exec_elf`, after building the stack and before entering, make one `PR_SET_MM_MAP` call:

| Field | Value | Effect |
|---|---|---|
| `start_code`, `end_code` | bias + lowest `p_vaddr` .. highest `p_vaddr + p_filesz` of the program's `PF_X` `PT_LOAD`s (as `binfmt_elf`) | the anchor for part 3; `stat` fields 26–27 |
| `arg_start`, `arg_end` = `env_start`, `env_end` | the new stack's strings, contiguous as the kernel lays them out (`stack::args_envs` already keeps them so) | `cmdline` follows `setproctitle` / `process.title`; `environ` is the program's, without `FSPY_LAUNCH` |
| `start_stack` | the program's initial stack pointer | `stat` field 28 and the `[stack]` label in `maps` match an untracked run (Boehm GC reads field 28 when `__libc_stack_end` is absent; unverified) |
| `auxv`, `auxv_size` | the program's auxv from the new stack | `/proc/<pid>/auxv` describes the program, e.g. for `gdb <program> -p <pid>` (unverified) |
| `start_data`, `end_data`, `start_brk`, `brk` | unchanged: `/proc/self/stat` fields 45–47 and `brk(0)` | the heap stays where the program already uses it; passes 4.18's ordering rules |
| `exe_fd` | `-1` | no privilege needed |

- The fifth prctl argument must be 0.
- Errors are ignored. They occur without `CONFIG_CHECKPOINT_RESTORE` (`EPERM`) or under a sandbox filter that
  denies the call (with `target_filter` set, that filter is the program's own; the launcher already issues
  other syscalls such a filter could deny).
- Reading `/proc/self/stat` relies on `/proc`, as the launcher already does.
- The prototype publishes `start_code` and the strings. `start_stack` and `auxv` are a small addition.

### Part 3: name the program to traced observers

- **Recognise the link.** Generalise `names_exe` into a classifier with three results: this process's link,
  another process's link, neither.
  - It applies only when the path's last component is `exe`.
  - It opens the directory that holds the link with `O_PATH | O_DIRECTORY`: the path's parent, resolved against
    the caller's `dirfd`, or the caller's `dirfd` itself for a bare `exe`.
  - It reads that descriptor's `/proc/self/fd` entry:
    - `/proc/<self>` or `/proc/<self>/task/<T>` is this process (fix D's substitution, unchanged);
    - `/proc/<N>` or `/proc/<N>/task/<T>` is another process;
    - anything else is neither.

  This covers `/proc/<N>/exe`, the `task` form, `//` and `.` spellings, symlinked parents, and `exe` relative to
  a `/proc/<N>` descriptor, the same forms fix D handles today by opening the link itself with
  `O_PATH | O_NOFOLLOW`. Part 3 needs the directory for step 1.
- **Name another process's program.** "Give up" below always means: replay the call unchanged, so the kernel
  answers as it does today.
  1. **Pin the process and read its link.**
     - Keep the classifier's directory descriptor open. It is bound to that process's `struct pid`, so every
       later read goes through it with `readlinkat`/`openat`, never through a `/proc/<N>` path (3e explains
       why).
     - Read the link with a raw `readlinkat(dir, "exe")`.
  2. **Check that the link names a launcher.** Continue only if its base name starts with `fspy_preload_`.
     Optionally also require the same device and inode as this process's own launcher, if launchers from other
     `vp` versions should count as foreign (open question 1).
  3. **Find the mapping that holds the target's `startcode`.**
     - **3a. Read `startcode`.**
       - Read `stat` once into a 2 KiB buffer and require a complete line (ending in `\n`). The line is under
         1.2 KiB: 52 decimal fields of at most 20 digits, plus `pid (comm) `, where `comm` is at most 64 bytes
         even for kernel threads.
       - The kernel prints `comm` unescaped between parentheses (`proc_task_name(m, task, false)` in both 4.18
         and 6.8), so it may contain spaces, `)` or a newline. Parse from the last `)`: the space-separated
         fields after `) ` are fields 3, 4, …, so `startcode`, field 26, is the 24th of them.
       - The kernel prints 0 for a process without an `mm` (a zombie, or one exiting) and 1 to a reader without
         `PTRACE_MODE_READ_FSCREDS`. Give up on both. The replay then gets the kernel's own answer, such as
         `ENOENT` for a zombie's link.
     - **3b. Scan `maps`.**
       - Stream it through a fixed buffer of 2 × `PATH_MAX` from the lookup's scratch allocation. Handle the
         complete lines, and carry a trailing partial line to the next read. Give up on a line longer than the
         buffer.
       - Each line is `start-end perms offset major:minor inode`, then, for a file mapping, spaces up to a fixed
         column and the path (`show_vma_header_prefix` and `show_map_vma`). Addresses are lowercase hex without
         `0x`, padded to at least 8 digits.
       - Lines come in ascending address order. Skip lines with `end <= startcode`. Give up at the first line
         with `start > startcode`: no mapping holds it.
       - The line with `start <= startcode < end` is the target's text, which `exec_elf` mapped from the program
         file. Part 2 set `startcode` to the first byte of the program's lowest executable segment, which need
         not be page-aligned, so test containment, not equality.
     - **3c. Take the path from that line.**
       - Skip the five header fields and the padding; the rest of the line is the path.
       - Give up unless it starts with `/`. That excludes anonymous memory (no path) and the kernel's bracketed
         names (`[heap]`, `[anon:…]`, `[anon_shmem:…]`). A memfd program (`/memfd:name (deleted)`) passes, as it
         does in the kernel's own link.
       - Undo the kernel's escaping. `seq_path(…, "\n")` (`mangle_path`) escapes only a newline, as `\012`, so
         turn every `\012` back into `\n`. A name that really contains the four characters `\012` is ambiguous;
         accept that.
       - Keep a trailing ` (deleted)`. `d_path` appends it for an unlinked file in both `maps` and the `exe`
         link, so `readlink` returns what the kernel would.
       - Give up if the path equals the link target from step 1. The launcher's own text holds `startcode` while
         the target is still loading, or where part 2 was unavailable.
     - **3d. Why this string is what the kernel's `exe` link would show.**
       - Both are `d_path` of the same file, computed while the observer reads and relative to the observer's
         root, so chroots and mount namespaces render the same.
       - On overlayfs (containers), the `exe` link names the overlay file, and `maps` prints the overlay path
         too: 6.8+ through `file_user_path`, older kernels through overlayfs's substituted `f_path`. I ran the 6.8
         container case; the older one is from reading the source.
       - Don't match by device and inode instead. Before 6.8, `maps` prints the underlying file's (`file_inode`
         in 4.18), which differ from `stat` of the overlay path; 6.8 prints the overlay's (`file_user_inode`).
     - **3e. Races.**
       - *The process exits, or its pid is reused.* The step 1 descriptor holds that process's `struct pid`.
         After the process exits, opens under the descriptor fail. A new process with the same pid number gets
         a new `struct pid`, so the reads never reach it. Give up.
       - *The process execs between the `stat` and `maps` reads.* `startcode` would then come from the old image
         and `maps` from the new one. After finding the line, read `stat` again and accept only an unchanged
         `startcode`. Otherwise retry 3a–3c once, then give up.
       - *The process maps or unmaps memory while `maps` streams.* Mappings can change between two `read` calls,
         so the scan may see a mix of states. But the program's text mapping doesn't change while its image
         lives, so the line that holds `startcode` stays the same.
     - **3f. Cost.**
       - One `readlinkat`, two short `stat` reads, and `maps` up to the program's text. The classifier's
         directory open is shared with fix D.
       - A non-PIE program sits at its fixed address below the launcher, so its line comes first. The loader
         maps a PIE program with `mmap(NULL, …)` at the top of the mmap area, before `ld.so` maps the
         libraries. The scan then passes the launcher, the heap, and the libraries and anonymous mappings below
         the program. My estimate, not measured: a few dozen lines for a small dynamic program, hundreds to
         about a thousand for Node.
       - It only runs for `exe` links that name a launcher.
  4. **Answer.** If 3c found a path, `readlink` gets it and the following calls get it substituted (next
     bullet). A deleted program (` (deleted)`) has no path to substitute, so the following calls give up for it.
- **Which calls.**
  - `readlink` and `readlinkat` return the path, truncated without a NUL as `readlink` does.
  - The calls fix D already rewrites, which follow the link (`open`, `openat`, `openat2` without `RESOLVE_*`,
    the `stat` family without `AT_SYMLINK_NOFOLLOW`, `statx`, `faccessat`, `faccessat2`, `execve`, `execveat`),
    get the program's path substituted. They then see, and report, the program file.
  - The substituted buffer must live until the replay returns. Take it from an allocator or a scratch mapping,
    not the stack (the prototype uses a 16 KiB anonymous mapping per lookup).
- **Cost.** Nothing for paths that don't end in `exe`. For those that do, it costs as much as fix D. The `stat`
  and `maps` reads happen only when the link names a launcher.
- **Side fix.** exec through a sibling's `/proc/<pid>/exe` now runs the sibling's program instead of crashing
  the nested launcher.

### What stays different from untracked

- **An untracked observer's `readlink` or `stat` of `/proc/<pid>/exe` names the launcher.** Affected:
  palot-style checks, `pidof /path` and `killall /path` run outside `vp run`; `lsof` and `fuser` `txt` entries;
  debuggers and profilers that take the binary from the `exe` link (`gdb -p`, `perf`, eBPF profilers; those
  that use `maps` are fine); audit `exe=`; EDR rules on "exec from /tmp".

  Document this in `crates/fspy/README.md`'s Linux section next to the seccomp-unavailable note.
- **A short window.** Between the kernel's exec of the launcher and its `PR_SET_NAME`/`PR_SET_MM_MAP` (launcher
  startup, well under a millisecond), observers see the launcher. Untracked runs have a similar window between
  `fork` and `exec`, where `comm` is still the parent's.
- **Kernels or sandboxes without `PR_SET_MM_MAP`.** Only part 1 applies.
- **The process's own `/proc/self/exe`** keeps fix D's static `EXE_PATH`, captured at load. A traced observer
  gets the live mapping path, which can differ after a rename or delete.

### Security notes

- `PR_SET_NAME` and `PR_SET_MM_MAP` without `exe_fd` are unprivileged by design (CRIU restores processes with
  them). They point the records at the process's own memory and change no credentials and no `exe_file`.
- Part 3 reads only what the kernel already shows the observer, under the same permission as the `exe` link.
- Its trust model: a same-uid process whose `exe` really is a file named `fspy_preload_*` could make *traced*
  observers believe it runs any file it has mapped. That crosses no boundary, since it is the same user, and the
  kernel itself notes that a same-uid ptracer can masquerade the `exe` link. The device/inode check narrows it to
  this `vp`'s launcher.

## PR plan

One change inside #1029, then one PR per part, stacked on #1106 in this order. Each PR carries the tests for its
own behaviour (CI coverage per PR is in [Testing on Linux CI](#testing-on-linux-ci)).

| | Where | Title | Depends on |
|---|---|---|---|
| 0 | inside #1029, merged up | (no new PR) | – |
| B4-1 | new, on #1106 | `fix(fspy): name tracked Linux processes after the files they exec` | 0 |
| B4-2 | new, on B4-1 | `fix(fspy): point a tracked Linux process's /proc records at its program` | B4-1 (shared code only) |
| B4-3 | new, on B4-2 | `fix(fspy): show other tracked processes' programs in their exe links` | B4-2 |

- **0 — `FSPY_LAUNCH` as a wincode struct, in #1029.**
  - Changes: `fspy_nostd` (wincode impls for `CStr<'_, Thin>`), `fspy_shared_unix::linux` (`Launch`, `Mode`),
    the launcher's decoding and `Runtime`, `exec.rs`, and the root spawn in `fspy/src/linux/mod.rs` (details
    in the section above).
  - Merged up through every later PR, resolving the conflicts listed there. In #1099, `Mode::Nested` gains
    `target_filter: bool`.
  - No behaviour change, so no changelog change and no new integration test.
- **B4-1 — `comm` and `AT_EXECFN` (part 1).**
  - `Launch` gains `exec_name: ExecName`. The root spawn and `exec.rs` fill it by the table in part 1.
  - `exec_elf` takes the `AT_EXECFN` string and `comm`, calls `PR_SET_NAME`, and writes `AT_EXECFN`.
  - Covers `pgrep`, `pkill`, `killall NAME`, `ps` and `top` for every observer, untracked ones included.
- **B4-2 — `PR_SET_MM_MAP` (part 2).**
  - `image.rs` records the program's code range; `stack.rs` returns the argv/env string ranges and the initial
    stack pointer.
  - `exec_elf` reads `/proc/self/stat` and `brk(0)`, then makes the one `PR_SET_MM_MAP` call; errors are
    ignored.
  - Visible on its own: `cmdline` follows `process.title`, `environ` loses `FSPY_LAUNCH`, and `stat`, `maps`
    and `auxv` describe the program.
  - Independent of B4-1 in behaviour. It sits on B4-1 only because both change `exec_elf`.
- **B4-3 — traced observers (part 3).**
  - `names_exe` becomes the three-way classifier; a new `sigsys` module does steps 1–4 of "Name another
    process's program"; `readlink`, `readlinkat` and the following calls use it.
  - Needs B4-2: without the published `startcode`, every lookup finds the launcher and gives up.
  - Adds the "What stays different" note to `crates/fspy/README.md`.
  - Appends its link to #1029's changelog entry for the residual (untracked observers still see the launcher as
    `exe`), as #1104 did for its constraint.

B4-1 and B4-2 fix behaviour that only exists in the unreleased new backend, so they don't touch the changelog.

## Implications for B5 (Landlock exec restriction)

- Options 1, 3 and 3′ don't change what the kernel executes, so they don't affect B5.
- Option 2 doesn't either: Landlock checks `LANDLOCK_ACCESS_FS_EXECUTE` when the file is opened for exec, which
  is the launcher's exec, before any prctl could run.
- Only option 4 (the kernel execs the program) removes the B5 class.
- Within the in-process design, B5 needs its own change. I checked feasibility by simulation: `landlock-exec.c`
  with extra rules, under new.
  - Allowing `EXECUTE | READ_FILE` on the launcher file alone: the nested launcher then panics with
    `cannot open the shared-memory channel: Error(13)`. The channel file in `$TMPDIR` is opened by path.
  - Allowing the launcher plus `READ_FILE` on the channel file: the sandboxed `cat /etc/hostname` runs, and its
    read of `/etc/hostname` is tracked.
  - So a B5 fix could trap `landlock_restrict_self` (5.13+) and first add path-beneath rules to the target's
    ruleset: the launcher file (`EXECUTE | READ_FILE`) and the channel file (`READ_FILE | WRITE_FILE`), each
    intersected with the ruleset's handled rights. Alternatively the channel could be passed as an inherited
    descriptor.
- **Hazard, verified.** Once the launcher may execute, it runs programs that the sandbox lets the process read
  but not execute. Landlock doesn't check `mmap(PROT_EXEC)`. With `READ_FILE` but no `EXECUTE` on a static
  program, untracked gives `execv: Permission denied`, while new plus the launcher rule ran it.

  A B5 fix must therefore check exec permission for the program itself before loading it. `execveat(…,
  AT_EXECVE_CHECK)` (6.14+) gives the kernel's exact answer, including LSMs. Older kernels have no such check,
  so the handler would have to refuse (`EACCES`) whenever the domain handles `EXECUTE`. That design belongs to
  B5.
- **Other kernel-side identity uses with B5's cause**, none fixable in-process:
  - a `noexec` temp dir (PR #1031 falls back to the user cache dir);
  - AppArmor profile attachment and SELinux domain transitions by the executed file;
  - IMA and fapolicyd appraisal;
  - audit `exe=`;
  - EDR "binary executed from /tmp" rules.

## Testing on Linux CI

CI runs the fspy tests on Linux in `Test (linux-gnu)` (x86-64, glibc) and `Test (musl)` (Alpine container), so a
new test covers both libcs on x86-64. The tests are Linux-only by nature (`#![cfg(target_os = "linux")]`, like
`proc_self_exe.rs`). Windows and macOS have no `/proc`, so the cross-platform rule has nothing to exercise there.

All three PRs share one new integration test, `crates/fspy/tests/proc_identity.rs`, in the style of
`proc_self_exe.rs`. It runs each scenario untracked and tracked and compares what each observer sees. B4-1
creates it, and B4-2 and B4-3 add cases.
- A *traced observer* is a parent run under fspy (via `command_for_fn`) that starts a child and inspects it.
- An *untracked observer* is the test process itself, outside fspy, inspecting a tracked child.
- Children: a dynamic glibc program, a static program (the existing static test binaries), a `#!` script,
  `fexecve`, and a program whose name is longer than 15 bytes.
- The process-finding tools (`procps`, `psmisc`) aren't guaranteed in the CI images (Alpine has BusyBox), so the
  test does in Rust what `pgrep -x` and `killall /path` do: scan `/proc`, compare `comm`, `stat` the link.

**0 (in #1029).** Unit tests in `fspy_shared_unix::linux`: round trips, and the rejected decodes listed in its
section. The existing fspy suites cover the rest, since nothing visible changes.

**B4-1 (`comm`, `AT_EXECFN`).**
- `proc_identity.rs`, both observers, every child: `comm`, the `stat` comm field and `status` `Name:` match
  untracked. That is the script's name for the `#!` script, and the first 15 bytes for the long name. For
  `fexecve` it is the program's file name, which matches untracked only on 6.14+; the test expects the file
  name on every kernel.
- `AT_EXECFN`: each child reports `getauxval(AT_EXECFN)`, which must match untracked (the script path for the
  script, the `/dev/fd/N` form for `fexecve`).
- The `pgrep -x`-style scan finds each child by name, for both observers.
- Unit tests for the `exec_name` rules in `exec.rs`: `execve`, and `execveat` with `AT_FDCWD`, an absolute
  path, a relative path and `AT_EMPTY_PATH`.
- `Launch` round trips cover both `ExecName` variants.

**B4-2 (`PR_SET_MM_MAP`).**
- `proc_identity.rs`, both observers:
  - `cmdline` after the child overwrites its argv in place (`setproctitle`-style);
  - `environ` has no `FSPY_LAUNCH` and equals the child's own environment;
  - `stat` `startcode` lies in a `maps` line that names the program;
  - `startstack` lies in the `[stack]` mapping;
  - `/proc/<child>/auxv` equals what the child reads with `getauxval` for the entries the loader sets.
- Degraded environment: spawn under a seccomp filter that fails `prctl(PR_SET_MM, …)` with `EPERM`, as a
  sandbox would. The child must still run with the right `comm`.
- Unit tests:
  - `image`: the code range of PIE, `ET_EXEC` and multi-`PF_X` images;
  - `stack`: extend `args_and_envs_are_contiguous_in_forward_order` to check the returned string ranges and stack
    pointer, including no args or no envs.

**B4-3 (traced observers' `exe` links).**
- `proc_identity.rs`, traced observer: `readlink`, `realpath`, `stat`/`statx` (device and inode against the
  program file), and open+read of `/proc/<child>/exe`, `/proc/<child>/task/<tid>/exe`, and `exe` relative to a
  `/proc/<child>` descriptor, all as untracked.
- An exec through `/proc/<child>/exe` runs the child's program (today it crashes).
- The palot and `killall /path`-style scans find each child.
- The untracked observer's `readlink` of `exe` names the launcher. The test asserts that residual, so a later
  change to it shows up in review.
- The degraded case from B4-2 gains: the traced observer gets the launcher path, unchanged from today.
- A zombie child (exited, not yet reaped; the observer waits for state `Z` in its `stat`): `readlink` of its
  `exe` fails with `ENOENT`, as untracked. This hits the "no `mm`" path in 3a without a timing race.
- `sigsys` unit tests for the `stat` and `maps` parsers: a `comm` with spaces and `)`, the 0 and 1
  `startcode` values, long paths, `\012`, ` (deleted)`, lines without a path, and bracketed names.

- **Beyond CI:**
  - aarch64: run the suite on the lima VM; there is no aarch64 Linux CI job.
  - Kernel 4.18 (stricter `PR_SET_MM_MAP` validation): boot a real Rocky 8 image, as the old-kernel policy says.
  - `CONFIG_CHECKPOINT_RESTORE` on the CI runners: the new test fails loudly if `PR_SET_MM_MAP` is unavailable.
    Give that assertion a message naming the config option, rather than skipping.
  - Docker's default seccomp profile allows `prctl`; one run in a stock container confirms it.
- **Regression check used for the prototype** (repeat on the real change):
  - `cargo test -p fspy -p fspy_elf_loader -p fspy_elf_loader_tests` gave identical results on `3d53f050` and
    with the prototype: all pass, and the same Node-dependent tests are ignored;
  - a nested-exec workload (sh, ls, cat, a `#!` script, Node, a static binary) recorded identical access sets
    under new and the prototype (69 unique accesses).

## Prototype

[`b4-prototype.patch`](b4-prototype.patch), on `3d53f050`, about 390 lines in `fspy_elf_loader`. Feasibility
only, not PR-ready. It predates the PR split and the `Launch` struct, and covers parts 1–3 in one patch. What it
does:
- `image.rs` records the program's code range; `stack.rs` returns the argv/env string ranges;
- `exec_elf` calls `PR_SET_NAME` from the filename it already gets (the resolved program) and `PR_SET_MM_MAP` (`start_code`/`end_code`, `arg_*`/`env_*`);
- `sigsys/other_exe.rs` does part 3 for `readlink`, `readlinkat` and the following calls.

Not done:
- the `Launch` struct in #1029 and part 1's `ExecName` (so scripts show `sh`, not the script's name);
- in part 3: the directory pin (it opens `/proc/<pid>/stat` and `maps` by path), the second `stat` read, and
  undoing `\012`;
- `start_stack` and `auxv`;
- the device/inode launcher check;
- tests and documentation;
- aarch64 and 4.18 runs.

Its buffers are a fixed 1 KiB stack read for `/proc/self/stat` and per-lookup scratch mappings.

## Open questions

1. Should launchers from other `vp` versions count, matched by name prefix only, or only this process's launcher,
   matched by device and inode? Nested `vp` runs reuse the outer launcher, so the difference only matters for
   independent sessions of different versions watching each other.
2. Should part 2 include `start_stack` and `auxv`, beyond what B4 needs? Both move `/proc` closer to an untracked
   run, which matters for debuggers and some GCs.
3. Is the residual (untracked observers see the launcher as `exe`) acceptable for shipping, given that the only
   complete fixes are backend redesigns (4a/4b)? If not, the decision is about the backend, not about B4.
