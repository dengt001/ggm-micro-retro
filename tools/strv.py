from elftools.elf.elffile import ELFFile
import struct
fh=open("prepared/cfw/app","rb"); elf=ELFFile(fh); raw=open("prepared/cfw/app","rb").read()
def f2v(off):
    for p in elf.iter_segments():
        if p["p_type"]=="PT_LOAD":
            if p["p_offset"]<=off<p["p_offset"]+p["p_filesz"]:
                return p["p_vaddr"]+(off-p["p_offset"])
    return None
for s in (b"/dev/disp\x00", b"screen_update", b"/dev/fb0\x00", b"update\x00", b"lcdporch"):
    i=raw.find(s)
    while i>=0:
        v=f2v(i)
        print(s, "file", hex(i), "vaddr", hex(v) if v else None)
        i=raw.find(s,i+1)
        if i>0x90000: break
