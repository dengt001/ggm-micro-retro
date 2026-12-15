import re, sys
d = open(sys.argv[1], "rb").read()
# squashfs inode/name strings: list interesting ascii names
names = set()
for m in re.finditer(rb"[\x20-\x7e]{3,}", d):
    t = m.group().decode("ascii", "ignore")
    if re.search(r"(amixer|mixer|alsa|asound|/init|rcS|inittab|init.d|\.sh|speaker|headphone|dac|audio|sound|amp|pwm)", t, re.I):
        names.add(t)
for t in sorted(names):
    print(t)
