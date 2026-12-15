# -*- ascii -*-
"""Prune names.txt entries whose ROM file is gone; keep only live mappings."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from devsh import Dev

NAMES = "/tmp/ggm-e/retro/names.txt"
RETRO = "/tmp/ggm-e/retro"

d = Dev()
rc, cur = d.run("cat %s" % NAMES)
live = []
for ln in cur.splitlines():
    if "=" not in ln:
        continue
    rel, title = ln.split("=", 1)
    rel = rel.strip()
    rc, out = d.run("test -f %s/%s && echo y" % (RETRO, rel))
    if "y" in out:
        live.append("%s=%s" % (rel, title.strip()))
    else:
        print("drop", rel, flush=True)

payload = "\n".join(live) + "\n"
sf = d.t.open_sftp_client()
with sf.open(NAMES, "wb") as f:
    f.write(payload.encode("utf-8"))
sf.close()
d.run("sync")
rc, out = d.run("wc -l %s" % NAMES)
print(out, flush=True)
d.t.close()
