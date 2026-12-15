import struct, sys

d = open(sys.argv[1], "rb").read()
magic, tot, os, osx, rsv, blob, ver, last = struct.unpack_from(">IIIIIIII", d, 0)

def cstr(o):
    e = d.index(b"\0", osx + o)
    return d[osx + o:e].decode("latin1")

B = 1; EN = 2; P = 3; NOP = 4; END = 9
p = os; cur = []; rows = []
while p < len(d):
    t = struct.unpack_from(">I", d, p)[0]; p += 4
    if t == B:
        e = d.index(b"\0", p); name = d[p:e].decode(errors="replace"); p = e + 1
        p = (p + 3) & ~3; cur.append(name)
    elif t == EN:
        cur.pop()
    elif t == P:
        plen, noff = struct.unpack_from(">II", d, p); p += 8
        data = d[p:p+plen]; p += plen; p = (p + 3) & ~3
        rows.append(("/".join(cur), cstr(noff), data))
    elif t == END:
        break

for path, nm, data in rows:
    if "io_expand" in path or "twi@01c27000" in path or "expander" in nm.lower():
        n = len(data) // 4
        w = [hex(x) for x in struct.unpack_from(">" + "I" * n, data)] if n else []
        print(path, "::", nm, "=", data.hex(), w)
