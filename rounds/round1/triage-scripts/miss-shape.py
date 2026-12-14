"""For each case dir: of the MISS paths (result.json miss_sample, up to 200), how many have the same *shape* as a path
new1/new2 recorded once random-looking tokens are folded (per-run temp names, content hashes, timestamps, pids).
  python3 -I miss-shape.py HARNESS_DIR CASE_DIR ...
Prints per case: n_sample, n_shape_matched, unmatched sample."""
import json, os, re, sys
sys.path.insert(0, sys.argv[1])
import analyze  # noqa: E402

TOK = re.compile(r"[A-Za-z0-9_]+")


def fold_token(t):
    if re.fullmatch(r"\d{3,}", t):
        return "#"
    if len(t) >= 5 and re.search(r"\d", t) and re.search(r"[A-Za-z]", t):
        return "#"
    if len(t) >= 6 and re.search(r"[a-z]", t) and re.search(r"[A-Z]", t):
        return "#"
    if len(t) == 6 and t.islower() and not re.search(r"[aeiou]{2}", t) and t not in {"public", "script", "client", "server", "styles", "assets", "plugin", "vendor", "chunks", "module", "source", "output", "events", "lambda"}:
        return "#"  # tempfile-style 6 lowercase letters (mkdtemp XXXXXX)
    return t


def shape(p):
    p = p.upper().lower() if p.isupper() else p
    return "/".join(TOK.sub(lambda m: fold_token(m.group(0)), seg) for seg in p.split("/"))


for cdir in sys.argv[2:]:
    res = analyze.read_json(os.path.join(cdir, "result.json"), {}) or {}
    sample = (res.get("cmp") or {}).get("miss_sample") or []
    rdir = os.path.dirname(cdir)
    ctx = analyze.read_json(os.path.join(rdir, "ctx.json"), {})
    norm = analyze.Normalizer(ctx.get("tmp"), ctx.get("repo"), ctx.get("tools"), ctx.get("home"), ctx.get("real"))
    sets = analyze.access_sets(cdir, norm)
    union = {p for p, _ in sets["new1"] | sets["new2"]}
    ushapes = {shape(analyze.generic(p)) for p in union} | {shape(p) for p in union}
    un = []
    for item in sample:
        k, p = item.split(" ", 1)
        if shape(analyze.generic(p)) in ushapes or shape(p) in ushapes:
            continue
        un.append(item)
    print(json.dumps({"case": cdir.split("/")[-2] + "/" + cdir.split("/")[-1], "miss": (res.get("cmp") or {}).get("miss"),
                      "sample": len(sample), "shape_matched": len(sample) - len(un), "unmatched": un[:8]}))
