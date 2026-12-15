import capstone
from elftools.elf.elffile import ELFFile
f=open("prepared/cfw/app","rb"); e=ELFFile(f)
sec=[s for s in e.iter_sections() if s.name==".text"][0]
base=sec["sh_addr"]; data=sec.data()
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
ins=list(md.disasm(data, base))
print("insn", len(ins), "textbase", hex(base))
def tgt(op):
    o=op.strip().lstrip("#")
    try: return int(o,16)
    except: return None
hits=[]
for i,x in enumerate(ins):
    if x.mnemonic in ("bl","blx") and tgt(x.op_str)==0x66e4:
        hits.append(i)
print("ioctl calls", len(hits))
for i in hits:
    for j in range(i-1, max(i-10,0), -1):
        y=ins[j]
        if y.mnemonic=="mov" and y.op_str.replace(" ","").startswith("r1,#"):
            v=y.op_str.split("#")[1]
            print(hex(y.address), "cmd", v, "ioctl@", hex(ins[i].address))
            break
