# -*- coding: utf-8 -*-
"""Smoke test the GB player inside the FEL recovery system (RAM), before touching nande.

  python tools/gb_smoke.py            # stage A: flush=0 (no sysfs write), then dump fb
  python tools/gb_smoke.py --flush    # stage B: flush=1 (tests /sys/kernel/screen_update/update)

Nothing is written to flash: everything lands in /tmp (ramdisk).
"""
import pathlib
import subprocess
import sys
import time

from write_app_patch import Dev, ROOT, sha_bytes

T = "/tmp/gbt"
BUILD = ROOT / "GB模拟器" / "build"
ROMS = ROOT / "GB模拟器" / "roms-selected"


def push(dev, local, remote):
    data = pathlib.Path(local).read_bytes()
    dev.must(": > %s" % remote)
    dev.push(remote, data)
    got = dev.must("sha256sum %s" % remote).split()[0]
    if got != sha_bytes(data):
        raise SystemExit("ABORT: %s hash mismatch" % remote)
    return len(data)


def main():
    flush = "--flush" in sys.argv[1:]
    rom = sorted(ROMS.glob("*.gb"))[0]
    dev = Dev()

    print("=== stage 0: env ===", flush=True)
    print("  fb: %s" % dev.must("cat /sys/class/graphics/fb0/virtual_size /sys/class/graphics/fb0/stride "
                                 "/sys/class/graphics/fb0/bits_per_pixel | tr '\\n' ' '"), flush=True)
    print("  mem: %s" % dev.must("free | tr -s ' ' | sed -n '2p'"), flush=True)

    print("=== stage 1: upload to /tmp ===", flush=True)
    dev.must("mkdir -p %s/roms" % T)
    n = push(dev, BUILD / "gbapp", "%s/gbapp" % T)
    dev.must("chmod 755 %s/gbapp" % T)
    print("  gbapp %d B" % n, flush=True)
    rn = push(dev, rom, "%s/roms/test.gb" % T)
    print("  rom %s %d B" % (rom.name, rn), flush=True)
    cfg = ("scale=150\nflush=%d\nfps=60\nxoff=-1\nyoff=-1\nromdir=%s/roms\n" % (1 if flush else 0, T)).encode()
    dev.must(": > %s/gb.cfg" % T)
    dev.push("%s/gb.cfg" % T, cfg)
    print("  cfg flush=%d" % (1 if flush else 0), flush=True)

    print("=== stage 2: run 12s ===", flush=True)
    dev.must("cd %s && (nohup ./gbapp > %s/out.txt 2>&1 &) ; sleep 1" % (T, T), timeout=60)
    for i in range(6):
        time.sleep(2)
        rc, out = dev.run("pidof gbapp || echo none")
        print("  t=%2ds pid=%s" % ((i + 1) * 2, out.strip()), flush=True)
        if "none" in out:
            break

    print("=== stage 3: fb dump ===", flush=True)
    dev.must("dd if=/dev/fb0 of=%s/fb.raw bs=1024 count=1024 2>/dev/null" % T, timeout=120)
    sz = dev.must("stat -c %%s %s/fb.raw" % T)
    print("  fb.raw %s B" % sz, flush=True)
    try:
        raw = dev.pull_stream("cat %s/fb.raw" % T, timeout=180)
        outdir = ROOT / "GB模拟器" / "out"
        outdir.mkdir(parents=True, exist_ok=True)
        name = "fb-flush%d.raw" % (1 if flush else 0)
        (outdir / name).write_bytes(raw)
        nz = sum(1 for b in raw[:400000] if b not in (0, 255))
        print("  saved %s (%d B), non-uniform bytes in first 400KB: %d" % (name, len(raw), nz), flush=True)
    except Exception as e:  # noqa: BLE001
        print("  fb pull failed: %s" % e, flush=True)

    print("=== stage 4: logs ===", flush=True)
    rc, out = dev.run("cat %s/out.txt" % T)
    print(out[:2000], flush=True)
    rc, out = dev.run("ls -l /mnt/UDISK/system/gb 2>/dev/null | head -3")
    print("gb dir: %s" % out.strip(), flush=True)

    print("=== stage 5: cleanup process ===", flush=True)
    print(dev.must("killall gbapp 2>/dev/null; sleep 1; pidof gbapp || echo stopped"), flush=True)
    dev.close()


if __name__ == "__main__":
    main()