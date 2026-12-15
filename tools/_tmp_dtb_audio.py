# -*- coding: utf-8 -*-
# Parse the live DTB and dump every property of codec/sound/audio nodes,
# focusing on gpio-spk / shutdown / speaker / headphone pins and values.
import struct, sys, pathlib

DTB = pathlib.Path(r"C:\Users\dengt\Documents\ChatGPT\gamegaer micro 刷机\tools\GGMCFW-archive\bin\bootkit\devicetree.dtb")
data = DTB.read_bytes()

MAGIC = 0xD00DFEED
be = lambda o: struct.unpack(">I", data[o:o+4])[0]

# header: magic(0) totalsize(4) off_dt_struct(8) off_dt_strings(12)
#         size_dt_struct(16) size_dt_strings(20) version(24) last(28)
off_struct = be(8)
off_strings = be(12)
size_struct = be(16)
size_strings = be(20)

FDT_BEGIN_NODE=1; FDT_END_NODE=2; FDT_PROP=3; FDT_NOP=4; FDT_END=9

def align4(x):
    return (x + 3) & ~3

def get_string(o):
    e = data.index(b"\0", off_strings+o)
    return data[off_strings+o:e].decode("latin1")

def prop_bytes(o, plen):
    # property value starts right after the 8-byte prop header
    return data[o:o+plen]

def fmt_prop(name, raw):
    if name in ("compatible","status","model","gpio-shdn","hp_dirused",
                "hp_detect_case","boot_init_gpio","spkervol","headphonevol",
                "maingain","pa_sleep_time","pwm-number"):
        # treat as text or small int list
        if all(b==0 or 32<=b<127 for b in raw):
            return "text=" + raw.rstrip(b"\0").decode("latin1")
    if len(raw) % 4 == 0 and len(raw) in (4,8,12,16):
        words=[struct.unpack(">I",raw[i:i+4])[0] for i in range(0,len(raw),4)]
        return "words=" + " ".join("0x%08x(%d)"%(w,w) for w in words)
    return "hex=" + raw.hex()

print("off_struct=%#x off_strings=%#x size_struct=%#x size_strings=%#x" % (off_struct,off_strings,size_struct,size_strings))
path=[]
o=off_struct
nodes=[]
while True:
    tok=be(o); o+=4
    if tok==FDT_BEGIN_NODE:
        e=data.index(b"\0",o); name=data[o:e].decode("latin1"); o=align4(e+1)
        path.append(name)
        nodes.append("/".join(path))
    elif tok==FDT_END_NODE:
        path.pop()
    elif tok==FDT_PROP:
        plen=be(o); poff=be(o+4); o+=8
        name=get_string(poff); raw=prop_bytes(o,plen); o=align4(o+plen)
        full="/".join(path)
        if any(k in full.lower() or k in name.lower() for k in
               ("codec","sound","audio","spk","hp","headphone","gpio","pwm","dac","adc")):
            print("%s\n   %-28s %s" % (full, name, fmt_prop(name, raw)))
    elif tok==FDT_NOP:
        pass
    elif tok==FDT_END:
        break
    else:
        print("unknown token",tok,"at",o-4); break
