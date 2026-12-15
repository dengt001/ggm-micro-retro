# -*- ascii -*-
"""Put the framebuffer menu launcher in front of the stock SEGA app.

  /app        -> menulauncher_arm   (menu: FC/GB/GBC/SMS/MD + stock app + reboot)
  /app.orig   -> the SEGA app that used to be /app (kept, never deleted)
  /retro/names.txt -> display names

Usage:
  python tools/install_launcher.py            # inspect only
  python tools/install_launcher.py --write    # install (nande already backed up)
"""
import json
import pathlib
import sys
import time
import zipfile

from write_app_patch import Dev, MP, PART, ROOT
from install_retro import push_verified, sha_bytes

ZIP = ROOT / "prepared" / "retro-ui-final.zip"


def main():
    write = "--write" in sys.argv[1:]
    z = zipfile.ZipFile(str(ZIP))
    payload = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    for n, b in payload.items():
        print("payload %-22s %8d" % (n, len(b)), flush=True)

    dev = Dev()
    mounts = [l for l in dev.must("cat /proc/mounts").splitlines() if l.startswith(PART)]
    if not mounts:
        dev.must("mkdir -p %s" % MP)
        dev.must("mount -t ext4 %s %s" % (PART, MP))
        print("mounted rw", flush=True)
    else:
        print("already mounted: %s" % mounts[0].split()[1], flush=True)

    print(dev.must("ls -l %s/app %s/app.orig %s/retro/menulauncher_arm 2>&1 | tr -s ' '" % (MP, MP, MP)),
          flush=True)
    print(dev.must("df -k %s | tail -1" % MP), flush=True)

    if not write:
        print("CHECK ONLY.", flush=True)
        dev.close()
        return

    print("\n=== upload launcher + names ===", flush=True)
    dev, sha_l = push_verified(dev, "%s/retro/launcher.new" % MP, payload["menulauncher_arm"])
    dev.must("chmod 755 %s/retro/launcher.new" % MP)
    dev, sha_n = push_verified(dev, "%s/retro/names.txt" % MP, payload["names.txt"])
    print("  launcher sha %s" % sha_l, flush=True)
    print("  names    sha %s" % sha_n, flush=True)

    print("\n=== keep the SEGA app as /app.orig ===", flush=True)
    app_sha = dev.must("sha256sum %s/app" % MP).split()[0]
    has_orig = dev.must("test -f %s/app.orig && echo yes || echo no" % MP).strip()
    print("  current /app sha %s, app.orig exists: %s" % (app_sha, has_orig), flush=True)
    if has_orig == "no":
        dev.must("cp -p %s/app %s/app.orig" % (MP, MP))
    dev.must("chmod 755 %s/app.orig" % MP)
    orig_sha = dev.must("sha256sum %s/app.orig" % MP).split()[0]
    print("  /app.orig sha %s" % orig_sha, flush=True)

    print("\n=== swap /app ===", flush=True)
    dev.must("mv %s/retro/launcher.new %s/app" % (MP, MP))
    dev.must("chmod 755 %s/app" % MP)
    dev.must("sync; sleep 1")
    got = dev.must("sha256sum %s/app" % MP).split()[0]
    if got != sha_l:
        raise SystemExit("ABORT: /app readback mismatch")
    print("  /app installed sha %s mode=%s" % (got, dev.must("stat -c %%a %s/app" % MP)), flush=True)

    print("\n=== smoke 1: list entries on device ===", flush=True)
    out = dev.must("%s/app --list --root %s 2>&1 | tail -5" % (MP, MP))
    print(out, flush=True)
    n = int(dev.must("%s/app --list --root %s 2>&1 | wc -l" % (MP, MP)).strip())
    print("  entries: %d" % n, flush=True)

    print("\n=== smoke 2: draw on the real framebuffer ===", flush=True)
    rc, out = dev.run("%s/app --fbshot /tmp/menu.ppm --root %s --index 11; echo rc=$?" % (MP, MP))
    print("  %s" % out, flush=True)
    rc, out = dev.run("fbset 2>/dev/null | head -4; ls -l /tmp/menu.ppm")
    print(out, flush=True)

    print("\n=== stage: leave the fs clean ===", flush=True)
    dev.must("sync; umount %s" % MP)
    print("  unmounted, nande sha now %s" % dev.must("sha256sum %s" % PART).split()[0], flush=True)

    stamp = time.strftime("%Y%m%d-%H%M%S")
    rec = ROOT / "backups" / ("launcher-%s.json" % stamp)
    rec.write_text(json.dumps({
        "created": stamp,
        "launcher_sha256": sha_l,
        "names_sha256": sha_n,
        "app_before_sha256": app_sha,
        "app_orig_sha256": orig_sha,
        "entries": n,
        "restore": "python tools/write_app_patch.py --restore backups/retro-pre-20261211-080547",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nRESULT: LAUNCHER INSTALLED. record: %s" % rec.name, flush=True)
    dev.close()


if __name__ == "__main__":
    main()
