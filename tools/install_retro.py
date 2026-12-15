# -*- ascii -*-
"""Install the retro multi-core pack into nande /retro (with full nande backup).

Usage:
  python tools/install_retro.py            # dry run: inventory + space check
  python tools/install_retro.py --write    # backup, then upload pack

Payload source: GGMICRO-retro-pack-20261212.zip (manifest.json has per-file sha256).
"""
import hashlib
import json
import pathlib
import sys
import time
import zipfile

from write_app_patch import Dev, MP, PART, ROOT, sha_bytes

ZIP = ROOT / "GGMICRO-retro-pack-20261212.zip"
DEST = "/retro"


def inventory(dev):
    return {
        "app_sha": dev.must("sha256sum %s/app | cut -d' ' -f1" % MP).strip(),
        "df": dev.must("df -k %s | tail -1" % MP).strip(),
        "has_retro": dev.must("test -d %s%s && echo yes || echo no" % (MP, DEST)).strip(),
        "part_sha": dev.must("sha256sum %s" % PART).split()[0],
    }


def load_payload():
    z = zipfile.ZipFile(str(ZIP))
    man = json.loads(z.read("manifest.json").decode("utf-8"))
    files = {}
    for name in z.namelist():
        if name.endswith("/"):
            continue
        files[name] = z.read(name)
    return man, files


def push_verified(dev, target, data):
    """Upload one file and verify sha256; reconnect and retry if the link drops."""
    want = sha_bytes(data)
    for attempt in range(5):
        try:
            dev.must(": > %s" % target)
            dev.push(target, data)
            got = dev.must("sha256sum %s" % target).split()[0]
            if got == want:
                return dev, want
            print("  hash mismatch, retrying %s" % target, flush=True)
        except (Exception, SystemExit) as e:
            print("  link error (%s) on %s, retry %d" % (type(e).__name__, target, attempt + 1),
                  flush=True)
        try:
            dev.close()
        except Exception:
            pass
        time.sleep(3)
        dev = Dev()
    raise SystemExit("ABORT: cannot upload %s" % target)


def main():
    write = "--write" in sys.argv[1:]
    man, files = load_payload()
    total = sum(len(v) for v in files.values())
    print("payload: %d files / %d B from %s" % (len(files), total, ZIP.name), flush=True)

    # local integrity: compare against manifest entries if present
    checked = 0
    for ent in man.get("files", []):
        p = ent.get("path") or ent.get("name")
        if p in files and "sha256" in ent:
            if sha_bytes(files[p]) != ent["sha256"]:
                raise SystemExit("ABORT: local payload corrupt: %s" % p)
            checked += 1
    print("manifest-verified files: %d" % checked, flush=True)

    dev = Dev()
    print("\n=== stage 0: clean leftover mounts ===", flush=True)
    for line in dev.must("cat /proc/mounts").splitlines():
        if line.startswith(PART):
            mp = line.split()[1]
            print("  umount leftover %s" % mp, flush=True)
            dev.must("umount %s || umount -l %s" % (mp, mp))
    dev.must("mkdir -p %s" % MP)

    print("\n=== stage 1: read-only inventory ===", flush=True)
    dev.must("mount -t ext4 -o ro,noload %s %s" % (PART, MP))
    pre = inventory(dev)
    for k, v in pre.items():
        print("  %-10s: %s" % (k, v), flush=True)
    dev.must("sync; umount %s" % MP)

    free_kb = int(pre["df"].split()[3])
    need_kb = (total + 512 * 1024) // 1024
    print("  need ~%d KiB, free %d KiB" % (need_kb, free_kb), flush=True)
    if free_kb < need_kb:
        print("ABORT: not enough space on nande", flush=True)
        dev.close()
        return

    if not write:
        print("\nCHECK ONLY. no writes.", flush=True)
        dev.close()
        return

    print("\n=== stage 2: full nande backup ===", flush=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    reuse = None
    args = sys.argv[1:]
    if "--reuse-backup" in args:
        reuse = ROOT / "backups" / args[args.index("--reuse-backup") + 1]
    if reuse is not None and (reuse / "nande.img").exists():
        img = (reuse / "nande.img").read_bytes()
        if len(img) != 25 * 1024 * 1024 or img[0x438:0x43A] != b"\x53\xef":
            raise SystemExit("ABORT: reused image is not a full ext4 nande copy")
        bdir = reuse
        local_sha = sha_bytes(img)
        print("  reusing %s: %d B ext4 OK" % (reuse.name, len(img)), flush=True)
        print("  local  sha %s" % local_sha, flush=True)
    else:
        bdir = ROOT / "backups" / ("retro-pre-%s" % stamp)
        bdir.mkdir(parents=True, exist_ok=False)
        t0 = time.time()
        img = dev.pull_stream("dd if=%s bs=65536 2>/dev/null" % PART)
        print("  downloaded %d B in %.0fs" % (len(img), time.time() - t0), flush=True)
        (bdir / "nande.img").write_bytes(img)
        local_sha = sha_bytes(img)
        dev_sha = dev.must("sha256sum %s" % PART).split()[0]
        print("  local  sha %s" % local_sha, flush=True)
        print("  device sha %s" % dev_sha, flush=True)
        if local_sha != dev_sha:
            raise SystemExit("ABORT: backup mismatch, nothing written")

    print("\n=== stage 3: mount rw ===", flush=True)
    mounted = any(l.startswith(PART + " ") and " ro," not in l and " ro " not in l
                  for l in dev.must("cat /proc/mounts").splitlines())
    if mounted:
        print("  already mounted rw, reusing", flush=True)
    else:
        dev.must("mount -t ext4 %s %s" % (PART, MP))
    post = inventory(dev)
    if post["app_sha"] != pre["app_sha"]:
        raise SystemExit("ABORT: /app changed after rw mount")
    print("  free on rw mount: %d KiB" % int(post["df"].split()[3]), flush=True)

    for d in ("", "/roms", "/roms/fc", "/roms/gb", "/roms/gbc", "/roms/sms",
              "/roms/md", "/save", "/log"):
        dev.must("mkdir -p %s%s%s" % (MP, DEST, d))

    print("\n=== stage 4: upload %d files ===" % len(files), flush=True)
    manifest = {}
    for name in sorted(files):
        data = files[name]
        rel = name.split("/", 1)[1] if name.startswith("retro/") else name
        target = "%s%s/%s" % (MP, DEST, rel)
        dev, want = push_verified(dev, target, data)
        manifest[rel] = {"size": len(data), "sha256": want}
        print("  %-42s %8d" % (rel, len(data)), flush=True)

    print("\n=== stage 5: permissions + final verify ===", flush=True)
    for exe in ("nesapp_arm", "mdapp_arm", "gbapp_arm"):
        t = "%s%s/%s" % (MP, DEST, exe)
        if manifest.get(exe):
            dev.must("chmod 755 %s" % t)
    dev.must("sync; sleep 1")
    print(dev.must("ls -l %s%s | tr -s ' '" % (MP, DEST)), flush=True)
    print(dev.must("du -sk %s%s" % (MP, DEST)), flush=True)
    print("  " + dev.must("df -k %s | tail -1" % MP), flush=True)

    (bdir / "retro-install.json").write_text(json.dumps({
        "created": stamp,
        "partition": PART,
        "image": "nande.img",
        "image_sha256": local_sha,
        "pre_state": pre,
        "files": manifest,
        "restore": "python tools/write_app_patch.py --restore backups/%s" % bdir.name,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nRESULT: UPLOAD COMPLETE. backup dir: %s" % bdir, flush=True)
    dev.close()


if __name__ == "__main__":
    main()