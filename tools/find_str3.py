import capstone, struct
raw=open("prepared/cfw/app","rb").read()
base=0x6b70; blob=raw[base:base+408428]
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM); md.skipdata=True
ins=list(md.disasm(blob, base))
targets={0x6b620:"UPDATE",0x6b75c:"DISP",0x6b768:"FB0",0x81698:"PATHTAB",0x816b4:"UPD_ENTRY"}
for i,x in enumerate(ins):
    ops=x.op_str.replace(" ","")
    if x.mnemonic.startswith("ldr") and "[pc" in ops and i+1<len(ins):
        try: imm=int(ops.split("#")[1].split("]")[0],0)
        except: continue
        off=x.address+8+imm-base
        if not(0<=off<len(blob)-4): continue
        w=struct.unpack("<I",blob[off:off+4])[0]
        y=ins[i+1]
        if y.mnemonic=="add" and ",pc," in y.op_str.replace(" ",""):
            t=y.address+8+w
            if t in targets:
                print("== %s via ldr+addpc at %#x" % (targets[t],x.address))
                for z in ins[max(i-6,0):i+24]:
                    print("   %#010x %-8s %s" % (z.address,z.mnemonic,z.op_str))
