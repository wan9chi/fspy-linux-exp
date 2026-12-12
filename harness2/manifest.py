"""Write MANIFEST (size, sha256, relative path) for every file under a directory.

  python3 -I manifest.py DIR [OUT]      (OUT defaults to DIR/MANIFEST; MANIFEST itself and __pycache__ are skipped)
Checked on the machine after every copy by verify-copy.sh.
"""
import hashlib
import os
import sys


def main():
    root = os.path.abspath(sys.argv[1])
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(root, "MANIFEST")
    lines = []
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x != "__pycache__")
        for f in sorted(files):
            p = os.path.join(d, f)
            rel = os.path.relpath(p, root)
            if rel == "MANIFEST" or os.path.abspath(p) == os.path.abspath(out) or f.endswith(".pyc"):
                continue
            with open(p, "rb") as fh:
                data = fh.read()
            lines.append(f"{len(data)} {hashlib.sha256(data).hexdigest()} {rel}")
    with open(out, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"{len(lines)} files -> {out}")


if __name__ == "__main__":
    main()
