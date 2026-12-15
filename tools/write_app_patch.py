# -*- ascii -*-
"""Replace /app inside /dev/nande with a patched build, with full-partition backup first.

Usage:
  python tools/write_app_patch.py                 # dry run: inventory only
  python tools/write_app_patch.py --write offsets # write prepared/patch-display/app.patch-offsets
  python tools/write_app_patch.py --write scale
  python tools/write_app_patch.py --write both
  python tools/write_app_patch.py --restore <backupdir>   # put nande image back

Requires the FEL recovery system running (tools/fel_boot_safe.bat + tools/wait_device.py).
"""
import hashlib
import json
import pathlib
import socket
import subprocess
import sys
import time

import paramiko

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEVICE_IP = "169.254.215.100"
MP = "/tmp/ggm-e"
PART = "/dev/nande"
ORIG_SHA = "ED6ADEEC0B75BE078966BF21EDD82C54D6417E58CE370EF96DC02F66E601F377"
BS = 4096

PS = ("$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match "
      "'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; "
      "if (@($a).Count -ne 1) { exit 1 }; "
      "(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
      "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)")


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


class Dev:
    def __init__(self):
        local_ip = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", PS], text=True).strip()
        s = socket.socket()
        s.bind((local_ip, 0))
        s.settimeout(30)
        s.connect((DEVICE_IP, 22))
        self.t = paramiko.Transport(s)
        self.t.start_client(timeout=25)
        self.t.auth_none("root")
        print("[conn] local %s -> %s" % (local_ip, DEVICE_IP), flush=True)

    def run(self, cmd, timeout=600):
        c = self.t.open_session()
        c.settimeout(timeout)
        c.exec_command(cmd)
        out = c.makefile("rb").read()
        c.makefile_stderr("rb").read()
        return c.recv_exit_status(), out.decode(errors="replace").strip()

    def must(self, cmd, timeout=600):
        rc, out = self.run(cmd, timeout)
        if rc != 0:
            raise SystemExit("ABORT: rc=%d: %s\n%s" % (rc, cmd, out))
        return out

    def push(self, target, data, bs=BS, seek_blocks=0, timeout=900):
        cmd = "dd of=%s bs=%d seek=%d conv=notrunc 2>/dev/null" % (target, bs, seek_blocks)
        c = self.t.open_session()
        c.settimeout(timeout)
        c.exec_command(cmd)
        stdin = c.makefile("wb")
        stdin.write(data)
        stdin.flush()
        stdin.close()
        c.shutdown_write()
        rc = c.recv_exit_status()
        c.makefile("rb").read()
        c.makefile_stderr("rb").read()
        if rc != 0:
            raise SystemExit("ABORT: dd into %s rc=%d" % (target, rc))

    def pull_stream(self, cmd, timeout=1800):
        c = self.t.open_session()
        c.settimeout(timeout)
        c.exec_command(cmd)
        data = c.makefile("rb").read()
        c.recv_exit_status()
        c.makefile_stderr("rb").read()
        return data

    def close(self):
        self.t.close()


def inventory(dev):
    return {
        "app_sha": dev.must("sha256sum %s/app | cut -d' ' -f1" % MP).strip(),
        "app_size": dev.must("stat -c %%s %s/app" % MP).strip(),
        "df": dev.must("df -k %s | tail -1" % MP).strip(),
        "part_sha": dev.must("sha256sum %s" % PART).split()[0],
    }


def main():
    args = sys.argv[1:]

    if "--fixmode" in args:
        dev = Dev()
        dev.must("umount %s 2>/dev/null || true" % MP)
        dev.must("mkdir -p %s" % MP)
        dev.must("mount -t ext4 %s %s" % (PART, MP))
        print("before: %s" % dev.must("ls -l %s/app" % MP), flush=True)
        dev.must("chmod 755 %s/app" % MP)
        dev.must("sync")
        print("after : %s" % dev.must("ls -l %s/app" % MP), flush=True)
        print("sha   : %s" % dev.must("sha256sum %s/app" % MP).split()[0], flush=True)
        dev.must("sync; umount %s" % MP)
        dev.close()
        return

    if "--restore" in args:
        src = pathlib.Path(args[args.index("--restore") + 1])
        img = src if src.suffix == ".img" else next(src.glob("*.img"))
        raw = img.read_bytes()
        print("restoring %s (%d B)" % (img, len(raw)), flush=True)
        dev = Dev()
        dev.must("umount %s 2>/dev/null || true" % MP)
        dev.push(PART, raw, bs=65536)
        dev.must("sync")
        got = dev.must("sha256sum %s" % PART).split()[0]
        want = sha_bytes(raw)
        print("device sha %s\nlocal  sha %s" % (got, want), flush=True)
        print("RESTORE", "OK" if got == want else "MISMATCH", flush=True)
        dev.close()
        return

    write = "--write" in args
    variant = None
    if write:
        idx = args.index("--write")
        if idx + 1 >= len(args):
            raise SystemExit("need a variant: offsets | scale | both")
        variant = args[idx + 1]

    dev = Dev()
    print("\n=== stage 0: mounts ===", flush=True)
    for line in dev.must("cat /proc/mounts").splitlines():
        if line.startswith(PART):
            print("cleaning leftover mount: %s" % line, flush=True)
            dev.must("umount %s || umount -l %s" % (MP, MP))

    print("\n=== stage 1: read-only inventory ===", flush=True)
    dev.must("mkdir -p %s" % MP)
    dev.must("mount -t ext4 -o ro,noload %s %s" % (PART, MP))
    pre = inventory(dev)
    print("  app sha256 : %s" % pre["app_sha"], flush=True)
    print("  app size   : %s" % pre["app_size"], flush=True)
    print("  df         : %s" % pre["df"], flush=True)
    print("  nande sha  : %s" % pre["part_sha"], flush=True)
    dev.must("sync; umount %s" % MP)

    if not write:
        if pre["app_sha"].upper() == ORIG_SHA:
            print("  state: ORIGINAL app present", flush=True)
        else:
            print("  state: app differs from archived original", flush=True)
        print("\nCHECK ONLY. no writes.", flush=True)
        dev.close()
        return

    newfile = ROOT / "prepared" / "patch-display" / ("app.patch-%s" % variant)
    if not newfile.exists():
        raise SystemExit("ABORT: %s not found (run build_app_patch.py %s)" % (newfile, variant))
    newbytes = newfile.read_bytes()
    newsha = sha_bytes(newbytes)
    print("\nvariant %s  %d B  sha256=%s" % (variant, len(newbytes), newsha), flush=True)
    if len(newbytes) != 466080:
        raise SystemExit("ABORT: unexpected size")

    print("\n=== stage 2: full nande backup ===", flush=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bdir = ROOT / "backups" / ("app-patch-pre-%s" % stamp)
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

    print("\n=== stage 3: swap /app ===", flush=True)
    dev.must("mount -t ext4 %s %s" % (PART, MP))
    post_mount = inventory(dev)
    if post_mount["app_sha"] != pre["app_sha"] or post_mount["app_size"] != pre["app_size"]:
        raise SystemExit("ABORT: /app changed after rw mount")
    print("  rw mount: /app unchanged (%s); raw part sha differs by journal, expected"
          % pre["app_sha"][:16], flush=True)

    free_kb = int(dev.must("df -k %s | tail -1 | tr -s ' ' | cut -d' ' -f4" % MP))
    need_kb = len(newbytes) // 1024 + 200
    print("  need %d KiB, free %d KiB" % (need_kb, free_kb), flush=True)
    if free_kb < need_kb:
        raise SystemExit("ABORT: not enough free space on nande")

    tmp = "%s/.app.tmp" % MP
    dev.must(": > %s" % tmp)
    dev.push(tmp, newbytes, bs=BS)
    h = dev.must("sha256sum %s" % tmp).split()[0]
    if h != newsha:
        raise SystemExit("ABORT: temp copy hash %s != %s" % (h, newsha))
    print("  temp copy verified: OK", flush=True)

    dev.must("mv %s %s/app" % (tmp, MP))
    dev.must("chmod 755 %s/app" % MP)
    dev.must("sync; sleep 1")
    got = dev.must("sha256sum %s/app" % MP).split()[0]
    if got != newsha:
        raise SystemExit("ABORT: read-back hash mismatch")
    print("  mode after write: %s" % dev.must("ls -l %s/app | tr -s ' ' | cut -d' ' -f1" % MP), flush=True)
    print("  app replaced, read-back OK: %s" % got, flush=True)

    print("\n=== stage 4: final check ===", flush=True)
    dev.must("sync; umount %s" % MP)
    part_after = dev.must("sha256sum %s" % PART).split()[0]
    print("  nande sha now: %s" % part_after, flush=True)
    print("  (expected to differ from %s only in the app blocks)" % pre["part_sha"], flush=True)
    (bdir / "manifest.json").write_text(json.dumps({
        "created": stamp,
        "purpose": "app patch %s (SMS window offsets)" % variant,
        "partition": PART,
        "image": "nande.img",
        "image_size": len(img),
        "image_sha256": local_sha,
        "pre_state": pre,
        "patched_app": str(newfile.relative_to(ROOT)),
        "patched_app_sha256": newsha,
        "restore": "python tools/write_app_patch.py --restore backups/%s" % bdir.name,
    }, indent=2), encoding="utf-8")
    print("\nRESULT: WRITE COMPLETE. back up dir: %s" % bdir, flush=True)
    print("Device NOT rebooted - power cycle to test.", flush=True)
    dev.close()


if __name__ == "__main__":
    main()