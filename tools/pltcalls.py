import capstone
from elftools.elf.elffile import ELFFile
f=open("prepared/cfw/app","rb"); elf=ELFFile(f)
dynsym=elf.get_section_by_name(".dynsym"); relplt=elf.get_section_by_name(".rel.plt")
pbase=elf.get_section_by_name(".plt")["sh_addr"]
names={}
for i,r in enumerate(relplt.iter_relocations()):
    names[pbase+20+12*i]=dynsym.get_symbol(r["r_info_sym"]).name
raw=open("prepared/cfw/app","rb").read()
base=0x6b70; blob=raw[base:base+408428]
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM); md.skipdata=True
ins=list(md.disasm(blob, base))
def tgt(op):
    o=op.strip().lstrip("#")
    try: return int(o,16)
    except: return None
want={a:n for a,n in names.items() if n in ("fwrite","fputs","fprintf","fputc","puts","printf","snprintf","open","fopen","ioctl","write","read","close")}
cnt={}
for i,x in enumerate(ins):
    if x.mnemonic.startswith("bl"):
        t=tgt(x.op_str)
        if t in want:
            cnt.setdefault(want[t],[]).append(x.address)
for n,addrs in cnt.items():
    print(n, len(addrs), [hex(a) for a in addrs if 0x26000<=a<0x29000][:20])
