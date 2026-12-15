import capstone
from elftools.elf.elffile import ELFFile
fh=open("prepared/cfw/app","rb"); elf=ELFFile(fh)
t=elf.get_section_by_name(".text"); base=t["sh_addr"]; fh.seek(t["sh_offset"]); blob=fh.read(t["sh_size"])
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM); md.skipdata=True
ins=list(md.disasm(blob, base))
lo,hi=0x6b600,0x6b800
hits=[]
for i,x in enumerate(ins):
    if x.mnemonic in ("add","sub") and "pc" in x.op_str:
        try: imm=int(x.op_str.split("#")[-1],0)
        except: continue
        for d in (8,4):
            v=x.address+d+imm if x.mnemonic=="add" else x.address+d-imm
            if lo<=v<hi: hits.append((i,v,x))
    elif x.mnemonic=="ldr" and "[pc" in x.op_str.replace(" ",""):
        try: imm=int(x.op_str.split("#")[1].split("]")[0],0)
        except: continue
        off=x.address+8+imm
        fidx=off-base
        if 0<=fidx<len(blob)-4:
            w=int.from_bytes(blob[fidx:fidx+4],"little")
            if lo<=w<hi: hits.append((i,w,x))
print("hits",len(hits))
for i,v,x in hits[:12]:
    print("== target %#x via %s @ %#x" % (v,x.mnemonic+" "+x.op_str,x.address))
    for y in ins[max(i-10,0):i+14]:
        print("   %#010x %-8s %s" % (y.address,y.mnemonic,y.op_str))
