# envs-ctr — round 2 container environments (E1 musl, E3 stock seccomp)

`.github/workflows/envs-ctr.yml` runs four jobs on `ubuntu-24.04` (x86-64); `job.sh` is the runner side, the other
scripts run inside the container:

- `e1-main` / `e3-main`: build fspy-cli in the container (`build-in.sh`), step 2 checks (`step2.sh`: B6 C repro,
  B4 identity, PR_SET_MM_MAP, A9 rows, profile probe), A4 jest + Next SWC plugin (`a4-jest.sh`), the probe suite
  from `gateb/` (`probes-in.sh`), then the fspy tests at NEW2 (`step1-in.sh`).
- `e1-cases` / `e3-cases`: real cases through `harness2/` (`cases.py`, plans `plan-e1.json`, `plan-e3.json`), modes
  untracked,new1,new2 (E1) or untracked,main,new1,new2 (E3); `xcheck.py` cross-checks some E1 cases with strace.
