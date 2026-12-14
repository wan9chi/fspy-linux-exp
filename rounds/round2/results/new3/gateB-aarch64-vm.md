# Gate B probe suite, aarch64 (VM `rwo`), NEW3 vs NEW2

- **Machine:** VM `rwo`, aarch64, Linux 7.0.0-48-generic, glibc 2.43, `taskset 4-7`. Run 2026-12-13 08:43–08:47Z, plus reruns up to about 09:05Z.
- **Builds:** NEW3 `fb9b87d8` (`fspy-cli-new3`, sha256 `4129056172ad04ef…`), NEW2 `03fbfbff`, main `1e28c757`.
- **Suite:** `round2/probes/` unchanged, copied to VM `~/exp/r2/new3vm/probes`, with its own TMPDIR/work dir.
- **Harness mapping:** in `results.jsonl` and `summary-table.md`, the mode `new1` is the NEW2 binary and `new2` is the NEW3 binary.

```
probes/env/rwo-new3.sh --bin-dir ~/exp/r2/new3vm/gbbin --modes untracked,main,new1,new2 --out ~/exp/r2/new3vm/gateB-out --repeat-failing 3
# rwo-new3.sh = env/rwo.sh with TMPDIR=~/exp/r2/tmp/new3vm/gateB; gbbin: fspy-cli-new1 -> NEW2, fspy-cli-new2 -> NEW3
```

## Counts (worst verdict per probe, repeats included)

| section | main | NEW2 | NEW3 |
|---|---|---|---|
| §4.1 (13 run + dotnet SKIP) | 13 PASS | 10 PASS, 3 D4 | 10 PASS, 3 D4 |
| §4.2 (16) | 14 PASS, 2 FAIL | 16 PASS | 16 PASS |
| §4.4 (12) | 12 PASS | 12 PASS | 12 PASS |
| §4.6 (29 run + i386 SKIP) | 27 PASS, 2 FAIL | 26 PASS, 1 FAIL, 2 KNOWN | 26 PASS, 1 FAIL, 2 KNOWN |

Every probe has the same verdict under NEW3 as under NEW2. There is no crash, hang or ERROR, and no maps-bound
violation. The one FAIL in both NEW columns is `m-chromium-sandbox`, a strace-timing artefact explained below. main's
FAILs are the known main-only ones: Chromium's preload SIGABRT, and the two §4.2 comm rows (shebang, fexecve).

## Rows where NEW3 differs from NEW2

No verdict differs. These observations differ:

| probe | NEW2 | NEW3 | bound / rule | explanation |
|---|---|---|---|---|
| altstack-race64 `maps_last` (20 runs each: suite + 3 reruns) | 176–195 | 197–216 | not judged; criterion-10 bound would be 230 (untracked 19–22) | Consistently about 20 more mappings with 64 threads. Probably #1117 (`3344ca65` + `fb9b87d8`): while a thread blocks every signal, it is lent one of the runtime's stacks. glibc blocks every signal around `clone` in `pthread_create` and during thread exit, so more runtime stacks are live, and kept mapped for reuse, while 64 threads churn. Not proven per mapping. All 640 handler checks pass, 0 query mismatches. |
| fork500 parent/child peak (4 runs each) | 102, 146, 143, 152 | 139, 144, 146, 153 | ≤ untracked × 1.5 + 200 (untracked 39–75 → ≥ 258) | Same range: NEW2's first run happened to be low. Untracked also varies (39 vs 73–75). 500/500 children ok. |
| altstack-churn peak (4 runs each) | 41–43 | 41–42 | ≤ 228 | Same. D4 = handlers on the runtime's stack (0/20000 on the registered stack), as before. |
| a9 spawnloop (Gate A A9, for reference) | maps 33–34 at start → 36–37 | 32 at start → 36 | flat over 500 spawns | #1106 rework: the initial thread no longer gets a pre-installed stack, so there are about 2 fewer maps at start. |
| m-chromium-sandbox, m-git-clone, m-pnpm-install access-set hash | | | same set sizes | Run-specific names: tmp packs, pnpm `_tmp_<pid>_…`, deleted-inode names, lock hashes. Reran both non-Chromium probes twice (`sets-rerun1/2`). After masking those names, git-clone NEW2 vs NEW3 differs in 0 lines (NEW2 vs NEW2: 0). pnpm-install NEW2 vs NEW3 differs in 142 lines, all inode/lock/tmp names, against 136 for NEW2 vs NEW2. All 26 other §4.6 sets have identical sizes and hashes in NEW2 and NEW3. |

### The §4.1 D4 rows

Same as NEW2, and as the round-2 reference `results/gateB/aarch64-vm`:
- **altstack-churn:** handlers run on the runtime's stack (0/20000 on the registered stack), exit 0, 20000/20000 handled.
- **vfork-sigaltstack:** the parent's next query reports the vfork child's stack B, against A untracked (the listed
  limit). The `child-disables` case matches untracked.
- **nested-autodisarm:** `sp_in_registered=0` inside h1/h2 (the frames are on the runtime's stack). The reported flags
  and stacks match untracked, as with NEW2.

### Extra: #1117 maps bound (`blocksig-threads`, from the newer `public/gateb` suite; 3 runs per mode)

N threads each block every signal, make a trapped call, and wait until the main thread has measured the peak.

| probe | untracked | main | NEW2 | NEW3 | bound |
|---|---|---|---|---|---|
| blocksig-threads64 maps peak | 18 | 27 | 38–42 | 38–43 | 227 |
| blocksig-threads512 maps peak | 18 | 27 | 41–43 | 41–47 | 227 |
| blocksig-threads512 VmRSS kB | 5536 | 6100–8044 | 7820–7824 | 7824–9800 | — |

All PASS: 64/64 and 512/512 ok, and maps stay flat as threads go from 64 to 512. Lending stacks to blocked threads
adds neither mappings nor RSS beyond noise (one NEW3 run at 9800 kB; one NEW2 64-thread run also hit 4308 kB against
2272 kB).

### m-chromium-sandbox FAIL (NEW2 and NEW3 alike; not a NEW3 regression; not an fspy gap)
- **The failure:** the one path "missing" from the CSV is `.org.chromium.Chromium.TransportSecurity.XXXXXX`. Chromium
  writes it only when strace slows it down: the strace runs take 2.3–2.6 s, the tracked runs 0.5 s.
- **Check:** ran strace outside fspy-cli, 2 runs each of NEW2 and NEW3. Each time strace saw Chromium create and
  rename the temp file, and the CSV recorded `ReadWrite(.org.chromium.Chromium.TransportSecurity.dIuaz4)` and
  `RenameTarget(TransportSecurity)`.
- **Same as before:** envs-vm's E4 triage at 18:15Z (DECISIONS) reached the same conclusion. The earlier `rwo` run
  passed by chance of timing.

## Files
- `results.jsonl`, `summary-table.md`, `gateB.log`: the main run.
- `maps-rerun{1,2,3}/results.jsonl`: `fork500,altstack-*`.
- `blocksig{1,2,3}/results.jsonl`: `blocksig-*`, from `public/gateb`.
- `sets-rerun{1,2}/results.jsonl`: `m-git-clone,m-pnpm-install`.

VM scratch was deleted after harvest.
