import re, sys
d = open(sys.argv[1], "rb").read()
paths = sorted(set(m.group().decode() for m in re.finditer(rb"/sys/[A-Za-z0-9_./]+", d)))
for p in paths:
    print(p)
print("=== alsa/volume symbols ===")
for s in sorted(set(m.group().decode() for m in re.finditer(rb"snd_[A-Za-z0-9_]+", d))):
    print(s)
