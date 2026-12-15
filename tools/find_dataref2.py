import capstone, struct
from elftools.elf.elffile import ELFFile
raw=open("prepared/cfw/app","rb").read()
elf=ELFFile(open("prepared/cfw/app","rb"))
t=elf.get_section_by_name(".text"); base=t["sh_addr"]; blob=raw[t["sh_offset"]:t["sh_offset"]+t["sh_size"]]
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM); md.skipdata=True
ins=list(md.disasm(blob, base))
lo,hi=0x81640,0x816d0
hits=[]
for i,x in enumerate(ins):
    ops=x.op_str.replace(" ","")
    if x.mnemonic.startswith("ldr") and "[pc" in ops:
        try: imm=int(ops.split("#")[1].split("]")[0],0)
        except: continue
        off=x.address+8+imm-base
        if 0<=off<len(blob)-4:
            w=struct.unpack("<I",blob[off:off+4])[0]
            if lo<=0x81000+w<hi: hits.append((i,0x81000+w,x,"gotrel"))
            if lo<=w<hi: hits.append((i,w,x,"abs"))
    if x.mnemonic in("add","sub") and "pc" in ops:
        try: imm=int(ops.split("#")[-1],0)
        except: continue
        v=x.address+8+imm if x.mnemonic=="add" else x.address+8-imm
        if lo<=v<hi: hits.append((i,v,x,"pcrel"))
print("hits",len(hits))
for i,v,x,kind in hits:
    print("== %#x %s %s @ %#x" % (v,kind,x.op_str,x.address))
    for y in ins[max(i-4,0):i+22]:
        print("   %#010x %-8s %s" % (y.address,y.mnemonic,y.op_str))
