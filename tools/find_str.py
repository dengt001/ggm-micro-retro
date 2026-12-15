import capstone
from elftools.elf.elffile import ELFFile
fh=open("prepared/cfw/app","rb"); elf=ELFFile(fh)
t=elf.get_section_by_name(".text"); base=t["sh_addr"]; fh.seek(t["sh_offset"]); blob=fh.read(t["sh_size"])
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM); md.skipdata=True
ins=list(md.disasm(blob, base))
targets={0x868b0:"UPDATE",0x869ec:"DISP",0x869f8:"FB0"}
found=[]
for i,x in enumerate(ins):
    if x.mnemonic in ("add","sub") and "pc" in x.op_str:
        try:
            imm=int(x.op_str.split("#")[-1],0)
        except: continue
        for d in (8,4):
            v=x.address+d+imm if x.mnemonic=="add" else x.address+d-imm
            if v in targets: found.append((i,targets[v],x))
for i,name,x in found:
    print("=== %s ref by %s at %#x" % (name, x.mnemonic+" "+x.op_str, x.address))
    for y in ins[max(i-14,i-14):i+16]:
        print("  %#010x %-8s %s" % (y.address,y.mnemonic,y.op_str))
