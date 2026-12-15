import struct, capstone
raw=open("prepared/cfw/app","rb").read()
base=0x6b70; blob=raw[base:base+408428]
for w in (0x698,0x6b4,0x680,0x690):
    pat=struct.pack("<I",w)
    i=blob.find(pat); out=[]
    while i>=0:
        out.append(hex(base+i)); i=blob.find(pat,i+1)
    print(hex(w), out[:12])
