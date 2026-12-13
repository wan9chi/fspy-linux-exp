# gdb -batch -x gdb_sp.py PROGRAM CORE   (env CORE = the core path)
# For a Boehm stop-the-world crash: the fault address, every PT_LOAD segment of the core (all VMAs, PROT_NONE too),
# and for each thread stopped inside a signal handler the sp of the libgc frame right above the innermost
# "<signal handler called>" (= Boehm's suspend handler; its GC_approx_sp() is within a few hundred bytes), the segment
# holding it, and what Boehm would scan for that thread: [that sp, top of the thread's stack segment).
import gdb, os, re, subprocess

core = os.environ["CORE"]
segs = []
txt = subprocess.run(["readelf", "-lW", core], capture_output=True, text=True).stdout
for line in txt.splitlines():
    m = re.match(r"\s*LOAD\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+(.*?)\s*(0x[0-9a-f]+)$", line)
    if m:
        lo = int(m.group(2), 16); size = int(m.group(5), 16)
        segs.append((lo, lo + size, m.group(6).replace(" ", "") or "---"))
segs.sort()

def seg_of(a):
    for s in segs:
        if s[0] <= a < s[1]:
            return s
    return None

def fmt(s):
    return "unmapped" if s is None else "[%#x,%#x) %s size=%#x" % (s[0], s[1], s[2], s[1] - s[0])

def runtime_like(s):
    # fspy's stack::map: a 64 KiB PROT_NONE guard directly below the writable stack
    if s is None:
        return False
    i = segs.index(s)
    return i > 0 and segs[i - 1][1] == s[0] and segs[i - 1][2] == "---" and segs[i - 1][1] - segs[i - 1][0] == 0x10000

def globals_arr(name, n=9):
    try:
        v = gdb.parse_and_eval(name)
        return [int(v[i]) for i in range(n)]
    except Exception:
        return None

alts = globals_arr("alts"); stk_lo = globals_arr("stk_lo"); stk_sz = globals_arr("stk_sz")
fault = None
try:
    fault = int(gdb.parse_and_eval("$_siginfo._sifields._sigfault.si_addr"))
except Exception as e:
    pass
cur = gdb.selected_thread()
print("B9 fault_addr=%s fault_seg=%s faulting_lwp=%s" % (hex(fault) if fault is not None else "?", fmt(seg_of(fault)) if fault is not None else "?", cur.ptid[1] if cur else "?"))
none_count = sum(1 for s in segs if s[2] == "---")
print("B9 segments=%d prot_none=%d runtime_like_rw=%d" % (len(segs), none_count, sum(1 for s in segs if s[2] != "---" and runtime_like(s))))
if alts:
    print("B9 prog_alts=" + " ".join(hex(a) for a in alts))
for th in gdb.selected_inferior().threads():
    th.switch()
    frames = []
    f = gdb.newest_frame(); i = 0
    while f is not None and i < 80:
        try:
            sp = int(f.read_register("sp"))
        except Exception:
            sp = 0
        lib = ""
        try:
            lib = gdb.solib_name(f.pc()) or ""
        except Exception:
            pass
        frames.append((i, f.type(), f.name() or "??", sp, os.path.basename(lib)))
        try:
            f = f.older()
        except Exception:
            f = None
        i += 1
    tramps = [k for k, fr in enumerate(frames) if fr[1] == gdb.SIGTRAMP_FRAME]
    names = [fr[2] for fr in frames]
    outer_sp = frames[-1][3] if frames else 0
    stack_seg = seg_of(outer_sp)
    if not tramps:
        print("B9 thread lwp=%d no-handler top=%s stack_seg=%s" % (th.ptid[1], names[0] if names else "?", fmt(stack_seg)))
        continue
    k = tramps[0]
    gc = frames[k - 1] if k >= 1 else None
    gc_sp = gc[3] if gc else 0
    in_h = "h" in names
    sseg = seg_of(gc_sp)
    hi = stack_seg[1] if stack_seg else 0
    crossing = []
    if gc_sp and hi > gc_sp:
        prev_end = None
        for s in segs:
            if s[1] <= gc_sp or s[0] >= hi:
                continue
            if prev_end is not None and s[0] > prev_end:
                crossing.append("gap[%#x,%#x)" % (prev_end, s[0]))
            if s[2] == "---" or "R" not in s[2]:
                crossing.append("none[%#x,%#x)" % (s[0], s[1]))
            prev_end = s[1]
    in_alt = "?"
    if alts:
        in_alt = "yes" if any(a and a < gc_sp <= a + 0x10000 for a in alts) else "no"
    print("B9 thread lwp=%d handler_chain=%s gc_frame=%s(%s) gc_sp=%#x sp_seg=%s runtime_like=%s in_prog_alt=%s same_as_stack_seg=%s stack_seg=%s scan=[%#x,%#x) %s fault_in_scan=%s crossing=%s" % (
        th.ptid[1], ">".join(n for n in names[: k + 3]), gc[2] if gc else "?", gc[4] if gc else "?", gc_sp, fmt(sseg),
        runtime_like(sseg), in_alt, sseg == stack_seg, fmt(stack_seg), gc_sp, hi,
        ("scan_len=%#x" % (hi - gc_sp)) if hi > gc_sp else "EMPTY(lo>=hi)",
        (fault is not None and gc_sp <= fault < hi), ",".join(crossing[:8]) + ("..+%d" % (len(crossing) - 8) if len(crossing) > 8 else "")))
if cur:
    cur.switch()
