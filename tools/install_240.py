"""Install the 240x240 retro payload (kernels + launcher) onto the handheld.

Usage:
  python tools/install_240.py --write

Steps:
  1. download prepared\\retro-240.zip if needed (already downloaded by hand)
  2. mount /dev/nande rw on the device
  3. copy kernels + launcher into /retro, copy launcher over /app
  4. verify sha256 on the device
"""
import hashlib
import os
import sys
import time
import zipfile

from devsh import Dev

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ZIP = os.path.join(ROOT, "prepared", "retro-240.zip")
STAGE = "/tmp/p240"

WANT = {
    "menulauncher_arm": "/mnt/UDISK/system/retro/menulauncher_arm",
    "nesapp_arm": "/mnt/UDISK/system/retro/nesapp_arm",
    "mdapp_arm": "/mnt/UDISK/system/retro/mdapp_arm",
    "gbapp_arm": "/mnt/UDISK/system/retro/gbapp_arm",
    "names.txt": "/mnt/UDISK/system/retro/names.txt",
}
APP_TARGET = "/mnt/UDISK/system/app"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()


def main():
    write = "--write" in sys.argv
    if not os.path.exists(ZIP):
        print("missing", ZIP)
        return 1

    d = Dev()
    d.run("mkdir -p " + STAGE)
    d.run("umount /tmp/ggm-e /mnt/UDISK/system 2>/dev/null; true")
    sf = d.t.open_sftp_client()
    with zipfile.ZipFile(ZIP) as z:
        for name in z.namelist():
            base = os.path.basename(name)
            if base not in WANT and base != "MD5SUMS.txt":
                continue
            data = z.read(name)
            remote = STAGE + "/" + base
            with sf.open(remote, "wb") as f:
                f.write(data)
            print("[up] %-22s %8d %s" % (base, len(data), hashlib.sha256(data).hexdigest()[:16]))
    sf.close()

    d.run("mount -t ext4 /dev/nande /mnt/UDISK/system")
    if not write:
        d.run("ls -l /mnt/UDISK/system/retro | head")
        print("dry run; add --write")
        return 0

    for base, target in WANT.items():
        d.run("cp %s/%s %s.tmp && mv %s.tmp %s && chmod +x %s"
              % (STAGE, base, target, target, target, target))
    d.run("cp %s/menulauncher_arm %s" % (STAGE, APP_TARGET))
    d.run("chmod 755 %s" % APP_TARGET)
    d.run("sync")

    print("--- verify on device")
    out = d.run("cd /mnt/UDISK/system && sha256sum app retro/menulauncher_arm retro/nesapp_arm "
                "retro/mdapp_arm retro/gbapp_arm retro/names.txt; ls -l app retro/*_arm; df -h /mnt/UDISK/system")
    print(out)
    d.run("umount /mnt/UDISK/system")
    return 0


if __name__ == "__main__":
    sys.exit(main())