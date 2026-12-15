import re, sys
d = open(sys.argv[1], "rb").read()
strs = re.findall(rb"[\x20-\x7e]{4,}", d)
keys = ("Volume","Switch","source","Source","Mux","Line","Head","Speaker","Dac","DAC",
        "HPOR","HPLOR","SPK","OUT","Input","Capture","Playback","Sidetone","Preamp",
        "Digital","Analog","PGA","Mic","HPOUT","SPK","Mix","Left","Right")
seen = set()
for s in strs:
    t = s.decode("ascii", "ignore")
    if any(k in t for k in keys) and t not in seen and "snd_" not in t:
        seen.add(t); print(t)
