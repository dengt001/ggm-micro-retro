# -*- ascii -*-
# Temporary: archive excess FC roms into rollback/removed-roms/fc on the device.
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from devsh import Dev

KEEP = {
    "fc_smb.nes.gz",
    "fc_tetris.nes.gz",
    "fc_kungfu.nes.gz",
    "fc_galaga.nes.gz",
    "fc_bubble.nes.gz",
    "fc_adv_island1.nes.gz",
}

SRC = "/tmp/ggm-e/retro/roms/fc"
DST = "/tmp/ggm-e/retro/rollback/removed-roms/fc"

d = Dev()
d.run("mkdir -p %s" % DST)
rc, out = d.run("ls %s" % SRC)
files = [x for x in out.splitlines() if x.strip().endswith(".nes.gz")]
print("total FC on device:", len(files))
moved = 0
for f in files:
    if f in KEEP:
        continue
    r, o = d.run("mv '%s/%s' '%s/%s'" % (SRC, f, DST, f))
    if r == 0:
        moved += 1
        print("moved", f)
    else:
        print("FAIL", f, o)
rc, out = d.run("ls %s" % SRC)
print("kept:", out)
rc, out = d.run("df -k %s | tail -1" % SRC)
print("space:", out)
d.t.close()
print("moved %d" % moved)
