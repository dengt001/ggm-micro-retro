import struct, sys

path = sys.argv[1]
d = open(path, "rb").read()
magic, totalsize, off_struct, off_strings, off_rsv, off_blob, version, lastcomp = struct.unpack_from(">IIIIIIII", d, 0)

FDT_BEGIN_NODE=1; FDT_END_NODE=2; FDT_PROP=3; FDT_NOP=4; FDT_END=9

def str_at(o):
    e=d.index(b'\0',off_strings+o)
    return d[off_strings+o:e].decode()

p=off_struct
cur=[]
rows=[]
while p<len(d):
    tok=struct.unpack_from(">I",d,p)[0]; p+=4
    if tok==FDT_BEGIN_NODE:
        e=d.index(b'\0',p); name=d[p:e].decode(errors='replace'); p=e+1
        p=(p+3)&~3
        cur.append(name)
    elif tok==FDT_END_NODE:
        cur.pop()
    elif tok==FDT_PROP:
        plen, noff=struct.unpack_from(">II",d,p); p+=8
        data=d[p:p+plen]; p+=plen; p=(p+3)&~3
        nm=str_at(noff) if noff>=0 else "?"
        rows.append((list(cur),nm,data))
    elif tok==FDT_END:
        break

targets={105,132,106,133}
for path_,nm,data in rows:
    words=[struct.unpack_from(">I",data,i)[0] for i in range(0,len(data)-3,4)]
    joined="/".join(path_)
    hit = any(w in targets for w in words) or "gpio" in nm.lower() or "pin" in nm.lower()
    if hit:
        print(joined, "::", nm, "=", " ".join(hex(w) for w in words))
