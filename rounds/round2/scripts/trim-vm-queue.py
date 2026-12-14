import json, fcntl, datetime, os
os.chdir(os.path.expanduser("~/exp/r2"))
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
with open("queue.lock", "w") as lk:
    fcntl.flock(lk, fcntl.LOCK_EX)
    q = [json.loads(l) for l in open("queue.jsonl") if l.strip()]
    claims = [json.loads(l) for l in open("claims.jsonl") if l.strip()]
    taken = {c.get("key", c["repo"]) for c in claims}
    trim = [e for e in q if not e.get("variant") and e["repo"] not in taken and e.get("prio") in (2, 4)]
    with open("claims.jsonl", "a") as f:
        for e in trim:
            f.write(json.dumps({"repo": e["repo"], "key": e["repo"], "lane": "trimmed", "at": now, "attempt": 1}) + "\n")
    with open("TRIMMED.txt", "w") as f:
        for e in trim:
            f.write("%s\t%s\n" % (e["repo"], e["prio"]))
    left = [e for e in q if (e.get("variant") and ((e["repo"].replace("/", "__") + "~" + e["variant"]) not in taken)) ]
print("trimmed", len(trim))
