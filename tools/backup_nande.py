# -*- ascii -*-
"""Pull a full /dev/nande image to a local backup dir before a nightly write.

Usage:
  python tools/backup_nande.py <label>
"""
import hashlib
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from write_app_patch import Dev, PART, ROOT


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "nightly"
    bdir = ROOT / "backups" / ("retro-%s-%s" % (label, time.strftime("%Y%m%d-%H%M%S")))
    bdir.mkdir(parents=True, exist_ok=False)

    dev = Dev()
    pre = {
        "df": dev.must("df -k %s | tail -1" % "/var/volatile/tmp/g2").strip(),
        "part_sha": dev.must("sha256sum %s" % PART).split()[0],
    }
    print("pre:", pre, flush=True)

    t0 = time.time()
    img = dev.pull_stream("dd if=%s bs=65536 2>/dev/null" % PART)
    print("pulled %d B in %.0fs" % (len(img), time.time() - t0), flush=True)

    (bdir / "nande.img").write_bytes(img)
    local_sha = sha_bytes(img)
    dev_sha = dev.must("sha256sum %s" % PART).split()[0]
    print("local  sha %s" % local_sha, flush=True)
    print("device sha %s" % dev_sha, flush=True)
    if local_sha != dev_sha:
        raise SystemExit("ABORT: backup mismatch, nothing written")

    (bdir / "manifest.json").write_text(json.dumps({
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "label": label,
        "partition": PART,
        "image": "nande.img",
        "image_size": len(img),
        "image_sha256": local_sha,
        "pre_state": pre,
        "restore": "python tools/write_app_patch.py --restore backups/%s" % bdir.name,
    }, indent=2), encoding="utf-8")
    print("backup OK:", bdir, flush=True)
    dev.close()


if __name__ == "__main__":
    main()
