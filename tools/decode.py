import capstone, struct
raw=open("prepared/cfw/app","rb").read()
base=0x6b70; blob=raw[base:base+408428]
def poolw(a):
    return struct.unpack("<I",blob[a-base:a-base+4])[0]
# decode the two write payloads
for ldr_a, add_a in ((0x27824,0x2782c),(0x27838,0x27840)):
    # ldr r1,[pc,#imm]: need imm from disasm; recompute from instruction bytes
    wins=struct.unpack("<I",blob[ldr_a-base:ldr_a-base+4])[0]
    imm=wins&0xfff
    w=poolw(ldr_a+8+imm)
    s=add_a+8+w
    print("write payload at %#x:" % s, raw[s:s+16])
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM); md.skipdata=True
ins=list(md.disasm(blob, base))
seen=set()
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
            if 0x81600<=t<0x81700 and t not in seen:
                seen.add(t)
                print("dataref %#x at %#x" % (t,x.address))
