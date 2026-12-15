import capstone
raw=open("prepared/cfw/app","rb").read()
base=0x6b70; blob=raw[base:base+408428]
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM); md.skipdata=True
ins=list(md.disasm(blob, base))
def tgt(op):
    o=op.strip().lstrip("#")
    try: return int(o,16)
    except: return None
wr=[i for i,x in enumerate(ins) if x.mnemonic.startswith("bl") and tgt(x.op_str)==0x68ac]
print("write calls",len(wr))
for i in wr:
    ctx=ins[max(i-8,0):i+2]
    # look for small mov r2,#len
    lens=[y.op_str for y in ctx if y.mnemonic=="mov" and y.op_str.replace(" ","").startswith("r2,#")]
    print(hex(ins[i].address), lens)
