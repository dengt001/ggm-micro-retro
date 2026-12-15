import struct, sys, collections

path = sys.argv[1]
d = open(path, "rb").read()
magic, totalsize, off_struct, off_strings, off_rsv, off_blob, version, lastcomp = struct.unpack_from(">IIIIIIII", d, 0)
print("magic=%08x size=%d struct=0x%x strings=0x%x version=%d" % (magic, totalsize, off_struct, off_strings, version))

FDT_BEGIN_NODE=1; FDT_END_NODE=2; FDT_PROP=3; FDT_NOP=4; FDT_END=9

def str_at(o):
    e=d.index(b'\0',off_strings+o)
    return d[off_strings+o:e].decode()

p=off_struct
cur=[]
props=[]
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
        props.append((list(cur),nm,data))
    elif tok==FDT_NOP:
        pass
    elif tok==FDT_END:
        break
    else:
        print("unknown token",tok,"@",p-4); break

def fmt(data):
    if not data: return "<empty>"
    # try strings
    if all(c==0 or 32<=c<127 for c in data):
        return data.rstrip(b'\0').decode(errors='replace')
    words=[struct.unpack_from(">I",data,i)[0] for i in range(0,len(data)-3,4)]
    return "bytes=%s words=%s" % (data.hex(), " ".join(hex(w) for w in words))

for path_,nm,data in props:
    if ('codec@0x01c23c00' in "/".join(path_)) or ('sound@' in "/".join(path_)):
        words=[struct.unpack_from(">I",data,i)[0] for i in range(0,len(data)-3,4)]
        print("/".join(path_), "::", nm, "len",len(data), "=", " ".join(hex(w) for w in words), fmt(data))
