import capstone, struct
from elftools.elf.elffile import ELFFile
raw=open("prepared/cfw/app","rb").read()
elf=ELFFile(open("prepared/cfw/app","rb"))
t=elf.get_section_by_name(".text"); base=t["sh_addr"]; blob=raw[t["sh_offset"]:t["sh_offset"]+t["sh_size"]]
got=0x81000
# find exact string addresses
targets={}
for s in (b"/sys/kernel/screen_update/update", b"/sys/kernel/screen_update/lcdporch", b"/dev/disp", b"/dev/fb0"):
    i=raw.find(s)
    if i>=0: targets[i]=s.decode()
print("targets:", {hex(k):v for k,v in targets.items()})
# scan literal pools: word w such that got+w == target
want={}
for a,s in targets.items():
    w=(a-got)&0xffffffff
    want[w]=(a,s)
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM); md.skipdata=True
ins=list(md.disasm(blob, base))
hits=[]
for i,x in enumerate(ins):
    if x.mnemonic.startswith("ldr") and "[pc" in x.op_str.replace(" ",""):
        try: imm=int(x.op_str.split("#")[1].split("]")[0],0)
        except: continue
        off=x.address+8+imm-base
        if 0<=off<len(blob)-4:
            w=struct.unpack("<I",blob[off:off+4])[0]
            if w in want: hits.append((i,want[w],x))
print("pool hits",len(hits))
for i,(a,s),x in hits:
    print("== %s (%#x) loaded at %#x" % (s,a,x.address))
    for y in ins[max(i-6,0):i+30]:
        print("   %#010x %-8s %s" % (y.address,y.mnemonic,y.op_str))
