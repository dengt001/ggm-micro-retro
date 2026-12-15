import struct, sys

d = open(sys.argv[1], "rb").read()
magic, = struct.unpack_from(">I", d, 0)
print("magic", hex(magic))
fdt_size, = struct.unpack_from(">I", d, 4)
off_str, = struct.unpack_from(">I", d, 12)
off_struct, = struct.unpack_from(">I", d, 16)
blocks, = struct.unpack_from(">I", d, 20)
print("struct", off_struct, "str", off_str, "strings", blocks)

def getstr(soff):
    e = d.index(b"\0", off_str + soff)
    return d[off_str+soff:e].decode("ascii", "ignore")

# walk struct block, collect nodes + properties
p = off_struct
depth = 0
nodes = []
cur = []
print("start walk p=", p, "end str=", off_str)
while p < off_str:
    tok, = struct.unpack_from(">I", d, p)
    if tok == 1:  # BEGIN_NODE
        ln, = struct.unpack_from(">I", d, p+4)
        end = d.index(b"\0", p+8)
        name = d[p+8:end].decode("ascii","ignore")
        cur.append(name)
        p = ((end+4) & ~3)
        depth += 1
    elif tok == 2:  # END_NODE
        if cur: cur.pop()
        p += 4
        depth -= 1
    elif tok == 3:  # PROP
        plen, noff = struct.unpack_from(">II", d, p+4)
        name = getstr(noff)
        val = d[p+12:p+12+plen]
        nodes.append(("/".join(cur), name, plen, val))
        p = ((p+12+plen+3) & ~3)
    elif tok == 0:
        p += 4
    else:
        p += 4

for path, name, plen, val in nodes:
    if any(k in name.lower() for k in ("spker","shdn","gpio","hp_","boot_init","volume","en","enable","amp","spk","mic","dac","line")):
        hexs = " ".join(f"{b:02x}" for b in val[:16])
        print(f"{path} :: {name} [{plen}] {hexs}")
