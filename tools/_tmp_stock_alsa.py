import sys, re
from elftools.elf.elffile import ELFFile

path = sys.argv[1]
f = open(path, "rb")
e = ELFFile(f)

print("=== machine/type ===")
print(e.header.e_machine, e.header.e_type)

# dynamic needed + soname
deps = []
ds = None
for sec in e.iter_sections():
    if sec["sh_type"] == "SHT_DYNAMIC":
        ds = sec
        break
if ds:
    for tag in ds.iter_tags():
        if tag.entry.d_tag in ("DT_NEEDED", "DT_SONAME"):
            deps.append((tag.entry.d_tag, tag.needed))
for d in deps:
    print(d)

# dynamic symbols (UND = imported)
print("\n=== imported ALSA / audio symbols ===")
dsym = e.get_section_by_name(".dynsym")
if dsym:
    for sym in dsym.iter_symbols():
        if sym.name and ("snd_" in sym.name or "alsa" in sym.name.lower()):
            print(hex(sym["st_value"]), sym["st_size"], sym.name)
else:
    print("no .dynsym")
    for sym in e.iter_symbols() if hasattr(e, "iter_symbols") else []:
        if sym.name and ("snd_" in sym.name or "alsa" in sym.name.lower()):
            print(sym["st_value"], sym["st_size"], sym.name)

# strings: device names, rate, codec-ish
print("\n=== audio-ish strings ===")
data = open(path, "rb").read()
strs = re.findall(rb"[\x20-\x7e]{4,}", data)
seen = set()
for s in strs:
    t = s.decode("ascii", "ignore")
    if re.search(r"(hw:|plughw|default|/dev/snd|pcm|alsa|48000|44100|32000|22050|16000|8000|stereo|mono|S16|U8|float|rate|channel|period|buffer|mixer|volume|speaker|head|lineout|dac|codec|sunxi|i2s)", t, re.I):
        if t not in seen:
            seen.add(t)
            print(repr(t))
