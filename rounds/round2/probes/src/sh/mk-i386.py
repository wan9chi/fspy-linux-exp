"""Write a static i386 ELF (or, with ELF64=1 in the env, an x86-64 ELF making the same int 0x80 calls) that does open(path, O_WRONLY|O_CREAT|O_TRUNC, 0644); write(fd, "ok\n"); write(1, "done\n"); exit(0)
via int 0x80.  usage: python3 -I mk-i386.py OUT [FILENAME]"""
import os, struct, sys
out = sys.argv[1]
E64 = os.environ.get("ELF64") == "1"
fname = (sys.argv[2] if len(sys.argv) > 2 else "i386-out.txt").encode() + b"\0"
BASE = 0x400000 if E64 else 0x08048000
HDR = 64 + 56 if E64 else 52 + 32
def code(path_addr, msg_addr, done_addr):
    c = b""
    c += b"\xB8" + struct.pack("<I", 5)              # mov eax, 5 (open)
    c += b"\xBB" + struct.pack("<I", path_addr)      # mov ebx, path
    c += b"\xB9" + struct.pack("<I", 0x241)          # mov ecx, O_WRONLY|O_CREAT|O_TRUNC
    c += b"\xBA" + struct.pack("<I", 0o644)          # mov edx, 0644
    c += b"\xCD\x80"                                 # int 0x80
    c += b"\x89\xC3"                                 # mov ebx, eax
    c += b"\xB8" + struct.pack("<I", 4)              # mov eax, 4 (write)
    c += b"\xB9" + struct.pack("<I", msg_addr)       # mov ecx, msg
    c += b"\xBA" + struct.pack("<I", 3)              # mov edx, 3
    c += b"\xCD\x80"
    c += b"\xB8" + struct.pack("<I", 4)              # write(1, done, 5)
    c += b"\xBB" + struct.pack("<I", 1)
    c += b"\xB9" + struct.pack("<I", done_addr)
    c += b"\xBA" + struct.pack("<I", 5)
    c += b"\xCD\x80"
    c += b"\xB8" + struct.pack("<I", 1)              # exit(0)
    c += b"\x31\xDB"
    c += b"\xCD\x80"
    return c
n = len(code(0, 0, 0))
path_addr = BASE + HDR + n
msg_addr = path_addr + len(fname)
done_addr = msg_addr + 3
body = code(path_addr, msg_addr, done_addr) + fname + b"ok\n" + b"done\n"
size = HDR + len(body)
if E64:
    ehdr = b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\0" * 8
    ehdr += struct.pack("<HHIQQQIHHHHHH", 2, 62, 1, BASE + HDR, 64, 0, 0, 64, 56, 1, 0, 0, 0)
    phdr = struct.pack("<IIQQQQQQ", 1, 5, 0, BASE, BASE, size, size, 0x1000)
else:
    ehdr = b"\x7fELF" + bytes([1, 1, 1, 0]) + b"\0" * 8
    ehdr += struct.pack("<HHIIIIIHHHHHH", 2, 3, 1, BASE + HDR, 52, 0, 0, 52, 32, 1, 0, 0, 0)
    phdr = struct.pack("<IIIIIIII", 1, 0, BASE, BASE, size, size, 5, 0x1000)
open(out, "wb").write(ehdr + phdr + body)
