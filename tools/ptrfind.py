import struct
raw=open("prepared/cfw/app","rb").read()
for name,a in (("update",0x6b620),("disp",0x6b75c),("fb0",0x6b768)):
    pat=struct.pack("<I",a)
    i=raw.find(pat)
    while i>=0 and i<0x72000:
        print(name,"ptr at file",hex(i))
        i=raw.find(pat,i+1)
# also GOT-relative word
for name,a in (("update",0x6b620),("disp",0x6b75c),("fb0",0x6b768)):
    pat=struct.pack("<I",(a-0x81000)&0xffffffff)
    i=raw.find(pat)
    while i>=0 and i<0x72000:
        print(name,"gotrel at file",hex(i))
        i=raw.find(pat,i+1)
