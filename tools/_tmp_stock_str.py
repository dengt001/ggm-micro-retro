import sys, re
data = open(sys.argv[1], "rb").read()
strs = re.findall(rb"[\x20-\x7e]{3,}", data)
seen = {}
for s in strs:
    t = s.decode("ascii", "ignore")
    seen[t] = seen.get(t, 0) + 1
# device-like and rate/format strings
for t, c in seen.items():
    if re.search(r"(hw:|plughw|/dev|default|^[0-9]{4,5}$|stereo|mono|S16|S8|U8|S32|LE|BE|alsa|pcm|/dev/snd)", t, re.I):
        print(c, repr(t))
print("=== all short strings around alsa context (len 3-24) ===")
for t, c in sorted(seen.items()):
    if 3 <= len(t) <= 24 and re.match(r"^[A-Za-z0-9_.:/ -]+$", t):
        if re.search(r"(rate|chan|format|period|buffer|access|rw|mmap|stream|playback|capture|0,0|1,0|sunxi|codec)", t, re.I):
            print(c, repr(t))
