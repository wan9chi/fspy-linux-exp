# R8: NEW4 on old kernels (lima r2-rocky8 4.18, r2-u2204 5.15)

- **Build under test:** NEW4 `5a449ad8`. Reference: NEW3 `fb9b87d8`, plus main `1e28c757` and untracked.
- **Harness mapping:** in `oldk/*/gateB*/results.jsonl` and the tables, slot `new1` = NEW3 and slot `new2` = NEW4.
- **Where:** lima VMs on the Mac, 2026-12-13 17:37–17:55Z, then stopped. **Both VMs are aarch64** (vz), not x86:
  - E2 `r2-rocky8`: Rocky 8.10, `4.18.0-553.197.1.el8.r2_4k.aarch64`, glibc 2.28.
  - E4 `r2-u2204`: Ubuntu 22.04, `5.15.0-203-generic`, glibc 2.35.
  - The x86 `rt_sigreturn` question can't be answered on these VMs. x86 4.18/5.15 would need the Actions KVM guests (`envs.yml`), which this task didn't budget.
- **Build:** the same way as NEW3: `git archive 5a449ad8` copied in, then `~/r2/build-cli.sh new4` (`cargo build --release -p fspy --example cli`, own target dir). Both builds rc 0. sha256 of `fspy-cli-new4`: E2 `47cad6c6…`, E4 `0d2cd6af…`. The NEW3 binaries are the same as in the NEW3 run (E2 `5347a783…`, E4 `9e061ac2…`).
- **Driver:** `oldk/n4-driver.sh`. It runs:
  - `~/r2/n3/probes` (the suite NEW3 used) with `--modes untracked,main,new1,new2 --cpus 0-3 --repeat-failing 3 --only <§4.1 + ident-*>`;
  - `public/gateb` `blocksig-threads64/512`;
  - the Boehm loops.
- **u2204 ran twice.** My launch loop started a second driver on u2204 while the first was running, so the two runs interleaved. That output is set aside in `u2204-overlap-discarded/` and isn't used. u2204's probes, blocksig and Boehm then ran once cleanly (`u2204/`). rocky8 ran only once (1 host record).

## §4.1: NEW4 against NEW3 and untracked (worst verdict per probe)

| probe | E2 4.18 NEW3 | E2 4.18 NEW4 | E4 5.15 NEW3 | E4 5.15 NEW4 | NEW4 vs untracked |
|---|---|---|---|---|---|
| rust-overflow-main / -thread | PASS | PASS | PASS | PASS | same |
| go-preempt, esbuild-bundle, tsgo-typecheck | PASS | PASS | PASS | PASS | same (main FAILs on E2, as before) |
| asan-clean, asan-overflow | PASS | PASS | PASS | PASS | same |
| altstack-churn | D4 (0/20000 handlers on the registered stack), maps 42 | **PASS**: 20000/20000 handlers on the registered stack, maps 38 (untracked 24) | D4, maps 42 | **FAIL 4/4: SIGSEGV = KNOWN_B6** | E2 same; E4 differs |
| altstack-race64 | PASS, maps 143 | PASS 5/5, maps 44 (untracked 30) | PASS, maps 182 | **FAIL 8/8: SIGSEGV = KNOWN_B6** | E2 same; E4 differs |
| fork500 (parent/child maps) | PASS 172/173 | PASS 101/102 (untracked 87) | PASS 167/167 | PASS 99/100 (untracked 82) | same |
| vfork-sigaltstack | D4 (parent query B) | **PASS** (parent query A, as untracked) | D4 | **PASS** | same |
| nested-autodisarm | D4 | **PASS** (sp in the registered stack, as untracked) | D4 | **PASS** | same |
| boehm-gc-altstack (1 run) | PASS | PASS | PASS | PASS | same |
| blocksig-threads64 / 512 (maps after) | PASS 44 / 74 | PASS 46 / 72 | PASS 45 / 45 | PASS 43 / 43 | same, 64/64 and 512/512 ok |
| dotnet-hello | SKIP (no dotnet) | SKIP | SKIP | SKIP | — |

On these kernels NEW4 makes the three D4 rows match untracked: handlers again run on the stack the program registered.
Maps are lower than NEW3's and close to main's. Every maps value is far inside the criterion-10 bound.

### The two E4 failures are KNOWN_B6
- **What the probes do:** both deliberately unmap an alternate stack that is still registered before the thread exits. Their source says "as Wasmtime".
  - altstack-churn: the even threads don't disable the stack first.
  - altstack-race64: thread ids divisible by 4.
- **Mechanism (strace under NEW4, `u2204/race-new4-strace.txt.gz`):** in the crashing thread, `munmap(<its altstack>) = 0` comes first. Then glibc's block-all at thread exit, `rt_sigprocmask(SIG_BLOCK, ~[RT_1])`, is trapped. The SIGSYS frame goes to the unmapped stack, and the thread dies with `SIGSEGV {si_code=SI_KERNEL}`. This is B6's signature: a SIGSEGV in a thread that is exiting.
- **Control:** an all-disable variant of churn (`if (1)` instead of `if (i & 1)`) under NEW4 gives exit 0 3/3, with 20000/20000 handlers on the registered stack.
- **Why E2 passes:** glibc 2.28 doesn't block signals in the thread-exit path, so no trapped call follows the `munmap`. glibc 2.34+ does (E4 2.35, and rwo 2.43). This depends on the **glibc version, not the kernel**. No old-kernel `rt_sigreturn` effect showed up.
- **Real trigger: yes, and it is B6 itself.** A4's Jest + Next 15.5.29 + `@swc/plugin-remove-console` (Wasmtime < 48) was run under NEW4, 5 runs each:

  | | untracked | NEW4 |
  |---|---|---|
  | E4 (glibc 2.35) | 1/1 ok | **5/5 SIGSEGV** |
  | E2 (glibc 2.28) | 1/1 ok | 5/5 ok |

  Logs: `{rocky8,u2204}/a4logs/`. This is the documented, out-of-scope KNOWN_B6 (Next.js ≤ 16.5.1), so it isn't a new blocker. It also tells the B6 docs that **glibc < 2.34 hosts don't hit B6** on this path.

## §4.2 identity: NEW4 = NEW3 on both kernels

| probe | E2 NEW3 | E2 NEW4 | E4 NEW3 | E4 NEW4 |
|---|---|---|---|---|
| ident-names-dynamic/static/shebang/longname | PASS | PASS | PASS | PASS |
| ident-names-fexecve | FAIL 4/4 | FAIL 4/4 (identical obs) | FAIL 4/4 | FAIL 4/4 (identical obs) |
| ident-cmdline-title/rewrite, environ, auxv-startstack, mm-denied | PASS | PASS | PASS | PASS |
| ident-exe-race (200 children; launcher window max/mean µs) | PASS 434/64 | PASS 133/59 | PASS 183/37 | PASS 102/36 |
| ident-exe-others, node-pslist, gdb-attach | PASS | PASS | PASS | PASS |
| ident-odd-paths, ident-nest20 | PASS (slot reference) | PASS | PASS (slot reference) | FAIL 4/4: probe artefact |

- **Observations:** NEW4's run-0 observations equal NEW3's field for field. The only differences are timing, the launcher-window numbers, and the per-run temp file names.
- **ident-names-fexecve:** the known pre-6.14 comm difference (`findings/E2E4-fexecve-comm-pre614.md`) is unchanged. Untracked gives `3`, NEW3 and NEW4 give `fexec-target`. This is cosmetic, and a documented limit (F3).
- **odd-paths / nest20 on E4:** the only differences are `Read ./pipe:[<inode>]` entries. These are unresolvable pseudo-paths, ignored by design, and the inode changes every run. NEW3 failed the same way against NEW2 on E4 in the NEW3 run, so this is not a NEW4 change.

## B9/B10 Boehm variants, 100 runs per mode per kernel

Each cell shows SIGSEGV out of 100, then where the handler ran (`h_sp`, summed over runs: alt / thread stack / other):

| variant | kernel | untracked | main | NEW3 | NEW4 |
|---|---|---|---|---|---|
| orig (probe, registered) | E2 4.18 | 0 | 0 | **1** | **0** |
| orig | E4 5.15 | 0 | 0 | 0 | **0** |
| sp (registered + sp record) | E2 4.18 | 0; 3200/0/0 | 0; 3200/0/0 | **4**; 0/0/3072 | **0; 3200/0/0** |
| sp | E4 5.15 | 0; 3200/0/0 | 0; 3200/0/0 | 0; 0/0/3200 | **0; 3200/0/0** |
| noalt (no altstack, main raises) | E2 4.18 | 0; 0/3600/0 | 0; 0/3600/0 | 0; 0/3600/0 | **0; 0/3600/0** |
| noalt | E4 5.15 | 0; 0/3600/0 | 0; 0/3600/0 | 0; 0/3600/0 | **0; 0/3600/0** |

- **NEW4: 0 crashes in 600 runs**, with checksums identical to untracked.
- Every SA_ONSTACK handler call runs on the registered altstack (`sp`), or on the thread stack (`noalt`), exactly as untracked. So B9's mechanism is gone.
- NEW3 shows B9 again on E2 (5/200 SIGSEGV, every handler off-stack).
- NEW3 `noalt` showed 0 off-stack calls on these VMs, so B10 didn't show here. B10 was measured in the x86 container. This doesn't matter for NEW4.
- Files: `{rocky8,u2204}/boehm/{summary.txt,<variant>-<mode>.txt}`.

## Verdict
- **Identity:** NEW4 = NEW3 on both kernels.
- **§4.1:** NEW4 behaves as untracked on 4.18 for every probe. It is closer to untracked than NEW3 was: the three D4 rows now pass, and maps are lower.
- **E4 failures:** on 5.15/glibc 2.35, altstack-churn and altstack-race64 crash under NEW4. Both are **KNOWN_B6**. The trigger is glibc ≥ 2.34's trapped block-all at thread exit after the program unmapped its altstack, not the kernel. The real trigger is B6 itself (Next.js SWC Jest 5/5).
- **Boehm:** 0 crashes for NEW4.
- **No candidate NEW4 blocker** on old kernels (aarch64). The x86 old-kernel check is not covered here.

## Files (under `results/new4/oldk/`)
- `n4-driver.sh`, `summarize.py`, `boehm-var.c` (copy of `public/b9/src/boehm-var.c`)
- `{rocky8,u2204}/`:
  - `driver.log`, `bins.sha256`
  - `logs/{build,gateB,blocksig}.log`
  - `gateB/{results.jsonl,summary-table.md}`, `gateB-blocksig/`
  - `boehm/`, `a4logs/`
- `u2204/race-new4-strace.txt.gz`
- `u2204-overlap-discarded/` (not used)
