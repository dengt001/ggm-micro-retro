# -*- ascii -*-
"""Verify staged gz decompresses back to source raw bytes."""
import gzip
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GB_DIR = os.path.join(ROOT, "GB-游戏大全（766个）")
GBC_DIR = os.path.join(ROOT, "GBC-精选合集（194个）")
STAGE = os.path.join(ROOT, "prepared", "rom_stage")


def main():
    manifest = sys.argv[1]
    bad = 0
    with open(manifest, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            group, slug, src, disp = line.split("\t")
            src_dir = GB_DIR if group == "gb" else GBC_DIR
            ext = ".gb" if group == "gb" else ".gbc"
            raw = open(os.path.join(src_dir, src), "rb").read()
            gz = open(os.path.join(STAGE, group, slug + ext + ".gz"), "rb").read()
            back = gzip.decompress(gz)
            if back == raw:
                print("OK\t%s\t%s\t%d" % (group, slug, len(raw)))
            else:
                bad += 1
                print("MISMATCH\t%s\t%s" % (group, slug))
    print("BAD=%d" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
