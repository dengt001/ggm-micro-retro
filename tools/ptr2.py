import struct
raw=open("prepared/cfw/app","rb").read()
for a in (0x81698,0x816b4,0x81680,0x81660,0x81690):
    pat=struct.pack("<I",a)
    i=raw.find(pat); out=[]
    while i>=0 and i<0x72000:
        out.append(hex(i)); i=raw.find(pat,i+1)
    print(hex(a), out)
