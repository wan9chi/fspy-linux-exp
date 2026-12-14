"""Gate B probe driver.

usage (through ../run-probes.sh):
  run-probes.sh --bin-dir DIR --modes untracked,main,new1,new2 --out DIR [--only NAME,...] [--work DIR]
                [--cpus LIST] [--repeat-failing N] [--cc CC] [--keep] [--list]

Writes OUT/results.jsonl (one line per probe, mode, run), OUT/summary-table.md, OUT/logs/, OUT/sets/.
"""
import argparse
import datetime
import json
import os
import shutil
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import BuildError, Ctx, Skip, short  # noqa: E402
import p41  # noqa: E402
import p42  # noqa: E402
import p44  # noqa: E402
import p46  # noqa: E402

ALL = p41.PROBES + p42.PROBES + p44.PROBES + p46.PROBES


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin-dir", required=False, default=".")
    ap.add_argument("--modes", default="untracked,main,new1,new2")
    ap.add_argument("--out", required=False, default="gateB-out")
    ap.add_argument("--work", default=None)
    ap.add_argument("--only", default=None)
    ap.add_argument("--skip", default=None)
    ap.add_argument("--cpus", default=None, help="taskset CPU list for every run, e.g. 4-7")
    ap.add_argument("--repeat-failing", type=int, default=3)
    ap.add_argument("--cc", default="cc")
    ap.add_argument("--keep", action="store_true", help="keep run dirs")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for p in ALL:
            print("%-26s %-5s %s\n%26s rule: %s" % (p.name, p.section, p.why, "", p.rule))
        return 0
    a.modes = [m for m in a.modes.split(",") if m]
    if "untracked" not in a.modes:
        a.modes.insert(0, "untracked")
    a.work = a.work or os.path.join(os.environ.get("TMPDIR", "/tmp"), "gateB-work")
    ctx = Ctx(a)
    sel = ALL
    if a.only:
        names = a.only.split(",")
        sel = [p for p in ALL if any(p.name == n or (n.endswith("*") and p.name.startswith(n[:-1])) for n in names)]
    if a.skip:
        names = a.skip.split(",")
        sel = [p for p in sel if not any(p.name == n or (n.endswith("*") and p.name.startswith(n[:-1])) for n in names)]
    jl = open(os.path.join(ctx.out, "results.jsonl"), "a")
    host = {"arch": ctx.arch, "kernel": ctx.kernel, "libc": ctx.libc, "modes": a.modes,
            "fspy": {m: ctx.fspy(m) for m in a.modes if m != "untracked"}, "cpus": a.cpus}
    jl.write(json.dumps({"type": "host", "ts": now(), **host}) + "\n")
    t_all = time.time()
    rows = []
    for p in sel:
        t0 = time.time()
        ctx.probe = p.name
        print("[%s] %s (%s) ..." % (now(), p.name, p.section), flush=True)
        try:
            p.prepare(ctx)
        except Skip as s:
            rec = {"type": "run", "probe": p.name, "section": p.section, "mode": "*", "run": 0, "verdict": "SKIP",
                   "note": str(s), "ts": now()}
            jl.write(json.dumps(rec) + "\n")
            jl.flush()
            rows.append((p, {"*": [rec]}))
            print("   SKIP: %s" % s, flush=True)
            continue
        except Exception as e:  # noqa: BLE001
            rec = {"type": "run", "probe": p.name, "section": p.section, "mode": "*", "run": 0, "verdict": "ERROR",
                   "note": "prepare: " + short(str(e), 2000), "ts": now()}
            if not isinstance(e, BuildError):
                rec["traceback"] = traceback.format_exc()
            jl.write(json.dumps(rec) + "\n")
            jl.flush()
            rows.append((p, {"*": [rec]}))
            print("   ERROR in prepare: %s" % short(str(e), 300), flush=True)
            continue
        modes = [m for m in a.modes if p.only_modes is None or m in p.only_modes]
        if p.strace and ctx.strace_bin:
            modes.append("strace")
        res = {m: [] for m in modes}
        skipped = {}

        def do_run(m, i):
            rd = ctx.rundir(p.name, m, i)
            try:
                obs = p.run(ctx, m, i, rd)
            except Skip as s:
                skipped[m] = str(s)
                return None
            except Exception as e:  # noqa: BLE001
                obs = {"status": "harness-error", "error": short(str(e), 1000), "traceback": traceback.format_exc()}
            obs["_rd"] = rd
            return obs

        for m in modes:
            for i in range(getattr(p, "strace_runs", 1) if m == "strace" else p.runs):
                obs = do_run(m, i)
                if obs is None:
                    break
                res[m].append(obs)
        verdicts = {}
        base_list = []

        def judge_all():
            # judge against untracked runs that behaved as designed (a transient failure untracked is retried)
            good = [o for o in res.get("untracked") or [] if not p.judge_base(ctx, o)]
            base_list[:] = good or (res.get("untracked") or [])
            for m in modes:
                verdicts[m] = []
                for i, obs in enumerate(res[m]):
                    if m == "untracked":
                        bad = p.judge_base(ctx, obs)
                        v = ("BASE-BAD", bad) if bad else ("BASE", "")
                    elif m == "strace":
                        v = ("REF", "")
                    elif not base_list:
                        v = ("NO-BASE", "untracked run missing")
                    elif obs.get("status") == "harness-error":
                        v = ("ERROR", obs.get("error", ""))
                    else:
                        try:
                            v = p.judge(ctx, m, obs, base_list[min(i, len(base_list) - 1)], res)
                        except Exception as e:  # noqa: BLE001
                            v = ("ERROR", "judge: %s" % e)
                    verdicts[m].append(v)

        judge_all()
        if ctx.repeat:
            again = [m for m in modes if m not in ("untracked", "strace") and any(v[0] in ("FAIL", "ERROR") for v in verdicts[m])]
            if again and "untracked" in modes and all(v[0] == "BASE-BAD" for v in verdicts["untracked"]):
                again.insert(0, "untracked")
            for m in again:
                print("   repeating %s x%d (failed)" % (m, ctx.repeat), flush=True)
                n0 = len(res[m])
                for k in range(ctx.repeat):
                    obs = do_run(m, n0 + k)
                    if obs is not None:
                        res[m].append(obs)
            if again:
                judge_all()
        per_mode = {}
        for m in modes:
            per_mode[m] = []
            for i, obs in enumerate(res[m]):
                v, note = verdicts[m][i]
                rd = obs.pop("_rd", None)
                rec = {"type": "run", "probe": p.name, "section": p.section, "mode": m, "run": i, "verdict": v,
                       "note": note, "obs": obs, "ts": now()}
                jl.write(json.dumps(rec, default=str) + "\n")
                per_mode[m].append(rec)
            if m in skipped and not res[m]:
                rec = {"type": "run", "probe": p.name, "section": p.section, "mode": m, "run": 0, "verdict": "SKIP",
                       "note": skipped[m], "ts": now()}
                jl.write(json.dumps(rec) + "\n")
                per_mode[m].append(rec)
        jl.flush()
        rows.append((p, per_mode))
        summ = "  ".join("%s:%s" % (m, ",".join(sorted(set(r["verdict"] for r in per_mode[m])))) for m in per_mode)
        print("   %s  (%.0fs)" % (summ, time.time() - t0), flush=True)
        if hasattr(p, "cleanup"):
            try:
                p.cleanup(ctx)
            except Exception as e:  # noqa: BLE001
                print("   cleanup failed: %s" % e, flush=True)
        if not ctx.keep:
            shutil.rmtree(os.path.join(ctx.runs, p.name), ignore_errors=True)
    jl.write(json.dumps({"type": "end", "ts": now(), "elapsed_s": round(time.time() - t_all)}) + "\n")
    jl.close()
    write_table(ctx, rows, a.modes, host, time.time() - t_all)
    return 0


def cell(recs, p):
    if not recs:
        return "–"
    vs = [r["verdict"] for r in recs]
    order = ["FAIL", "ERROR", "BASE-BAD", "D4", "KNOWN", "PASS", "BASE", "REF", "INFO", "SKIP", "NO-BASE"]
    top = sorted(set(vs), key=lambda v: order.index(v) if v in order else 99)
    txt = " ".join("%s %d/%d" % (v, vs.count(v), len(vs)) if len(vs) > 1 else v for v in top)
    obs = recs[0].get("obs") or {}
    b = p.brief(obs) if obs else ""
    notes = sorted(set(r.get("note") or "" for r in recs if r.get("note")))
    s = txt + (": " + b if b else "") + ((" — " + short("; ".join(notes), 220)) if notes else "")
    return s.replace("|", "\\|")


def write_table(ctx, rows, modes, host, elapsed):
    with open(os.path.join(ctx.out, "summary-table.md"), "w") as f:
        f.write("# Gate B probes — %s %s, kernel %s, %s\n\n" % (host["arch"], host["libc"], host["kernel"], now()))
        f.write("Modes: %s. Elapsed %.0f s. Verdicts: PASS = meets the probe's rule against untracked; D4 = differs "
                "only as #1106's listed limits (accepted); KNOWN = expected failure (K1, noexec, TSYNC by design); "
                "BASE = untracked reference; REF = strace reference.\n\n" % (", ".join(modes), elapsed))
        sections = []
        for p, _ in rows:
            if p.section not in sections:
                sections.append(p.section)
        for sec in sections:
            ms = list(modes)
            if any("strace" in pm for p, pm in rows if p.section == sec):
                ms.append("strace")
            f.write("## §%s\n\n| probe | rule | %s |\n|---|---|%s\n" % (sec, " | ".join(ms), "---|" * len(ms)))
            for p, pm in rows:
                if p.section != sec:
                    continue
                if "*" in pm:
                    f.write("| %s | %s | %s |\n" % (p.name, p.rule.replace("|", "\\|"), cell(pm["*"], p) + " |" * (len(ms) - 1)))
                    continue
                f.write("| %s | %s | %s |\n" % (p.name, p.rule.replace("|", "\\|"), " | ".join(cell(pm.get(m), p) for m in ms)))
            f.write("\n")


if __name__ == "__main__":
    sys.exit(main())
