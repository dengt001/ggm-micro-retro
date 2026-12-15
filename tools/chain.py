import struct, capstone
raw=open("prepared/cfw/app","rb").read()
base=0x6b70; blob=raw[base:base+408428]
# who points to 0x815e0 / 0x815d4 / 0x815f4 ?
for a in (0x815e0,0x815d4,0x815f4,0x815e4):
    pat=struct.pack("<I",a); i=raw.find(pat); out=[]
    while i>=0 and i<0x72000: out.append(hex(i)); i=raw.find(pat,i+1)
    print(hex(a),out)
# gotrel literals for these
for w in (0x5e0,0x5d4,0x5f4,0x5e4,0x5c0,0x5b0):
    pat=struct.pack("<I",w); i=blob.find(pat); out=[]
    while i>=0: out.append(hex(base+i)); i=blob.find(pat,i+1)
    print("pool",hex(w),out[:10])
# dump data 0x815c0..0x81660
for f in range(0x715c0,0x71660,4):
    w=struct.unpack("<I",raw[f:f+4])[0]
    print("%#x: %#010x" % (0x81000+(f-0x71000),w))
