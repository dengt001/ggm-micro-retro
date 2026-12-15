import struct
raw=open("prepared/cfw/app","rb").read()
# .data file off 0x712bc vaddr 0x812bc
for f in range(0x71660,0x71700,4):
    w=struct.unpack("<I",raw[f:f+4])[0]
    v=0x81000+(f-0x71000)
    tag=""
    if 0x6a700<=w<0x6d400:
        s=raw[w:w+40].split(b"\x00")[0]
        try: tag=s.decode("ascii",errors="replace")
        except: pass
    print("%#x: %#010x %s" % (v,w,tag))
