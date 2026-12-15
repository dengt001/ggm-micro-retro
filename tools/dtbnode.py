import struct, sys

def parse_dtb(path):
    d = open(path, 'rb').read()
    (magic, totalsize, off_struct, off_strings, off_rsv, version, lastcomp,
     bootcpu, size_strings, size_struct) = struct.unpack('>10I', d[:40])
    assert magic == 0xd00dfeed
    p = off_struct
    strings = d[off_strings:off_strings + size_strings]
    stack, out = [], []
    while True:
        tok = struct.unpack('>I', d[p:p+4])[0]; p += 4
        if tok == 1:
            e = d.index(b'\0', p)
            stack.append(d[p:e].decode('utf-8', 'replace'))
            p = (e + 4) & ~3
            out.append(('NODE', '/'.join(x for x in stack if x)))
        elif tok == 2:
            stack.pop()
        elif tok == 3:
            ln, noff = struct.unpack('>II', d[p:p+8]); p += 8
            val = d[p:p+ln]; p = (p + ln + 3) & ~3
            nm = strings[noff:strings.index(b'\0', noff)].decode('utf-8', 'replace')
            out.append(('PROP', '/'.join(x for x in stack if x), nm, val))
        elif tok == 4:
            pass
        elif tok == 9:
            break
        else:
            raise SystemExit('bad token')
    return out

def show(val):
    if len(val) and all(32 <= b < 127 or b == 0 for b in val):
        return repr(val.rstrip(b'\0').decode('utf-8', 'replace'))
    if len(val) % 4 == 0 and len(val):
        return ' '.join('0x%x' % v for v in struct.unpack('>%dI' % (len(val)//4), val))
    return val.hex()

want = sys.argv[2] if len(sys.argv) > 2 else 'codec'
items = parse_dtb(sys.argv[1])
for it in items:
    if it[0] == 'PROP':
        _, node, nm, val = it
        if want in node.lower():
            print(node, '|', nm, '=', show(val))
