# -*- ascii -*-
"""Merge base names.txt with manifest additions -> staged names.txt."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "prepared", "nightly", "pack", "retro", "names.txt")
MAN = os.path.join(ROOT, "prepared", "rom_manifest.tsv")
OUT = os.path.join(ROOT, "prepared", "rom_stage", "names.txt")

existing = set()
lines = []
for ln in open(BASE, encoding="utf-8"):
    ln = ln.rstrip("\n")
    if ln.strip():
        lines.append(ln)
        existing.add(ln.split("=")[0])

with open(MAN, encoding="utf-8") as f:
    for ln in f:
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        group, slug, src, disp = ln.split("\t")
        ext = ".gb.gz" if group == "gb" else ".gbc.gz"
        key = "roms/%s/%s%s" % (group, slug, ext)
        if key in existing:
            continue
        lines.append("%s=%s" % (key, disp))
        existing.add(key)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines) + "\n")
print("wrote %d entries" % len(lines))
for ln in lines:
    print(ln)
