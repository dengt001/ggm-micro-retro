# -*- ascii -*-
"""Install the Game Boy player into nande (rootfs_data) and hook it in front of
the stock SEGA app with a boot launcher.

Layout after install:
  /app                    -> gblauncher (static ARM, 72 KB)
  /app.orig               -> the previous app (backed up first)
  /gb/gbapp               -> GB player (Peanut-GB core, static ARM)
  /gb/gb.cfg              -> config (scale/flush/romdir)
  /gb/roms/*.gb           -> ROMs
  /gb/save/*.sav          -> cartridge saves
  /gb/log.txt             -> runtime log

Usage:
  python tools/install_gb.py              # dry run: inventory only
  python tools/install_gb.py --write      # full install
"""
import hashlib
import json
import pathlib
import subprocess
import sys
import time

from write_app_patch import Dev, MP, PART, ROOT, sha_bytes

GBDIR = ROOT / "GB模拟器"
BUILD = GBDIR / "build"
ROMS = GBDIR / "roms-selected"


def inventory(dev):
    return {
        "app_sha": dev.must("sha256sum %s/app | cut -d' ' -f1" % MP).strip(),
        "app_size": dev.must("stat -c %%s %s/app" % MP).strip(),
        "app_mode": dev.must("stat -c %%a %s/app" % MP).strip(),
        "df": dev.must("df -k %s | tail -1" % MP).strip(),
        "part_sha": dev.must("sha256sum %s" % PART).split()[0],
        "has_gb": dev.must("test -d %s/gb && echo yes || echo no" % MP).strip(),
        "has_apporig": dev.must("test -f %s/app.orig && echo yes || echo no" % MP).strip(),
    }


def remote_mkdirp(dev, path):
    dev.must("mkdir -p %s" % path)


def push_file(dev, local, remote, expect_size=None):
    data = pathlib.Path(local).read_bytes()
    if expect_size is not None and len(data) != expect_size:
        raise SystemExit("ABORT: %s size %d != %d" % (local, len(data), expect_size))
    dev.must(": > %s" % remote)
    dev.push(remote, data)
    got = dev.must("sha256sum %s" % remote).split()[0]
    want = sha_bytes(data)
    if got != want:
        raise SystemExit("ABORT: hash mismatch for %s (%s != %s)" % (remote, got, want))
    return want, len(data)


def main():
    write = "--write" in sys.argv[1:]

    rom_files = sorted(p for p in ROMS.iterdir() if p.suffix.lower() in (".gb", ".gbc"))
    rom_total = sum(p.stat().st_size for p in rom_files)
    gbapp = BUILD / "gbapp"
    launcher = BUILD / "gblauncher"
    print("payload: gbapp=%d B launcher=%d B roms=%d files / %d B"
          % (gbapp.stat().st_size, launcher.stat().st_size, len(rom_files), rom_total), flush=True)

    dev = Dev()
    print("\n=== stage 0: mounts ===", flush=True)
    for line in dev.must("cat /proc/mounts").splitlines():
        if line.startswith(PART):
            print("  cleaning leftover mount", flush=True)
            dev.must("umount %s || umount -l %s" % (MP, MP))

    print("\n=== stage 1: read-only inventory ===", flush=True)
    dev.must("mkdir -p %s" % MP)
    dev.must("mount -t ext4 -o ro,noload %s %s" % (PART, MP))
    pre = inventory(dev)
    for k, v in pre.items():
        print("  %-11s: %s" % (k, v), flush=True)
    dev.must("sync; umount %s" % MP)

    free_kb = int(pre["df"].split()[3]) if pre["df"] else 0
    need_kb = (rom_total + 400 * 1024) // 1024
    print("  need ~%d KiB, free %d KiB" % (need_kb, free_kb), flush=True)
    if free_kb < need_kb:
        print("ABORT: not enough free space on nande", flush=True)
        dev.close()
        return

    if not write:
        print("\nCHECK ONLY. no writes.", flush=True)
        dev.close()
        return

    print("\n=== stage 2: full nande backup ===", flush=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bdir = ROOT / "backups" / ("gb-install-pre-%s" % stamp)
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
        raise SystemExit("ABORT: backup mismatch, no writes done")
    print("  backup byte-identical: OK", flush=True)

    print("\n=== stage 3: mount rw, create dirs ===", flush=True)
    dev.must("mount -t ext4 %s %s" % (PART, MP))
    post = inventory(dev)
    if post["app_sha"] != pre["app_sha"]:
        raise SystemExit("ABORT: /app changed after rw mount")
    free_kb = int(post["df"].split()[3])
    print("  free on rw mount: %d KiB" % free_kb, flush=True)
    if free_kb < need_kb:
        raise SystemExit("ABORT: not enough free space after rw mount")
    for d in ("gb", "gb/roms", "gb/save"):
        remote_mkdirp(dev, "%s/%s" % (MP, d))

    print("\n=== stage 4: upload player + config ===", flush=True)
    sha_app, sz_app = push_file(dev, gbapp, "%s/gb/gbapp" % MP)
    dev.must("chmod 755 %s/gb/gbapp" % MP)
    print("  gbapp    %d B sha=%s" % (sz_app, sha_app), flush=True)

    cfg = (
        "scale=150\n"
        "flush=1\n"
        "fps=60\n"
        "xoff=-1\n"
        "yoff=-1\n"
        "pause=3\n"
        "romdir=/mnt/UDISK/system/gb/roms\n"
    ).encode()
    dev.must(": > %s/gb/gb.cfg" % MP)
    dev.push("%s/gb/gb.cfg" % MP, cfg)
    print("  gb.cfg   %d B" % len(cfg), flush=True)

    print("\n=== stage 5: upload %d ROMs ===" % len(rom_files), flush=True)
    manifest = {}
    for p in rom_files:
        target = "%s/gb/roms/%s" % (MP, p.name)
        target_q = target.replace("'", "'\\''")
        h, n = push_file(dev, p, "'%s'" % target_q)
        manifest[p.name] = {"size": n, "sha256": h}
        print("  %-40s %8d" % (p.name, n), flush=True)

    print("\n=== stage 6: install launcher as /app ===", flush=True)
    sha_l, sz_l = push_file(dev, launcher, "%s/.app.new" % MP)
    print("  staged launcher sha=%s" % sha_l, flush=True)
    if post["has_apporig"] == "no":
        dev.must("cp -p %s/app %s/app.orig" % (MP, MP))
    dev.must("chmod 755 %s/app.orig" % MP)
    orig_sha = dev.must("sha256sum %s/app.orig" % MP).split()[0]
    print("  app.orig sha=%s (was /app %s)" % (orig_sha, pre["app_sha"]), flush=True)
    dev.must("mv %s/.app.new %s/app" % (MP, MP))
    dev.must("chmod 755 %s/app" % MP)
    dev.must("sync; sleep 1")
    got = dev.must("sha256sum %s/app" % MP).split()[0]
    if got != sha_l:
        raise SystemExit("ABORT: /app read-back mismatch")
    print("  /app installed, mode=%s" % dev.must("stat -c %%a %s/app" % MP), flush=True)

    print("\n=== stage 7: final verify ===", flush=True)
    summary = dev.must("ls -l %s/app %s/app.orig %s/gb/gbapp | tr -s ' '" % (MP, MP, MP))
    print(summary, flush=True)
    dev.must("sync; umount %s" % MP)
    part_after = dev.must("sha256sum %s" % PART).split()[0]
    print("  nande sha now: %s" % part_after, flush=True)

    (bdir / "gb-install.json").write_text(json.dumps({
        "created": stamp,
        "partition": PART,
        "image": "nande.img",
        "image_sha256": local_sha,
        "pre_state": pre,
        "gbapp_sha256": sha_app,
        "launcher_sha256": sha_l,
        "app_orig_sha256": orig_sha,
        "roms": manifest,
        "restore": "python tools/write_app_patch.py --restore backups/%s" % bdir.name,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nRESULT: INSTALL COMPLETE. backup dir: %s" % bdir, flush=True)
    dev.close()


if __name__ == "__main__":
    main()