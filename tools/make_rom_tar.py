# -*- ascii -*-
"""Pack staged roms/gb and roms/gbc into one tar.gz for device upload."""
import os
import tarfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STAGE = os.path.join(ROOT, "prepared", "rom_stage")
OUT = os.path.join(STAGE, "roms_add.tar.gz")

with tarfile.open(OUT, "w:gz", compresslevel=9) as tf:
    for group in ("gb", "gbc"):
        gdir = os.path.join(STAGE, group)
        for name in sorted(os.listdir(gdir)):
            if not name.endswith(".gz"):
                continue
            p = os.path.join(gdir, name)
            tf.add(p, arcname="%s/%s" % (group, name))
print("wrote", OUT, os.path.getsize(OUT), "bytes")
