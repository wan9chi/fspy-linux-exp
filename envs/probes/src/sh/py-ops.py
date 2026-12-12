# Python for the mechanism matrix. usage: python3 -I py-ops.py FILEOPS
import os, subprocess, sys, threading
fo = sys.argv[1]
os.makedirs("py/sub", exist_ok=True)
with open("py/x.txt", "w") as f: f.write("py")
s = open("py/x.txt").read(); n = len(os.listdir("py")); st = os.stat("py/x.txt").st_size
a = subprocess.run([fo, "pyspawn"], stdout=subprocess.PIPE).stdout.decode().strip()
b = subprocess.run(["/bin/sh", "-c", "cat py/x.txt"], stdout=subprocess.PIPE).stdout.decode().strip()
res = []
t = threading.Thread(target=lambda: res.append(len(os.listdir("."))>0)); t.start(); t.join()
print(f"py read={s} entries={n} size={st} run={a} sh={b} thread={res[0]}")
