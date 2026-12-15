# -*- ascii -*-
"""Replace the three core binaries and the menu launcher inside nande /retro.

Does not touch /app. Safe to re-run: every file is sha256 checked on the device.

  python tools/install_bins.py            # check only
  python tools/install_bins.py --write    # upload
"""
import pathlib
import sys
import zipfile

from write_app_patch import Dev, MP, PART
from install_retro import push_verified

ZIP = pathlib.Path(__file__).resolve().parent.parent / "prepared" / "retro-bin-keys-20261212.zip"
TARGETS = {
    "nesapp_arm": "/retro/nesapp_arm",
    "gbapp_arm": "/retro/gbapp_arm",
    "mdapp_arm": "/retro/mdapp_arm",
    "menulauncher_arm": "/retro/menulauncher_arm",
    "names.txt": "/retro/names.txt",
}


def main():
    write = "--write" in sys.argv[1:]
    z = zipfile.ZipFile(str(ZIP))
    payload = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}

    dev = Dev()
    mounts = [l for l in dev.must("cat /proc/mounts").splitlines() if l.startswith(PART)]
    if not mounts:
        dev.must("mkdir -p %s" % MP)
        dev.must("mount -t ext4 %s %s" % (PART, MP))
    print("free: %s" % dev.must("df -k %s | tail -1" % MP), flush=True)

    for name, remote in TARGETS.items():
        data = payload.get(name)
        if data is None:
            raise SystemExit("missing payload %s" % name)
        try:
            cur = dev.must("sha256sum %s%s 2>/dev/null | cut -d' ' -f1" % (MP, remote)).strip()
        except SystemExit:
            cur = ""
        print("  %-18s payload %8d  device %s" % (name, len(data), cur[:16] or "(absent)"), flush=True)
        if not write:
            continue
        dev, want = push_verified(dev, "%s%s" % (MP, remote), data)
        if name.endswith("_arm"):
            dev.must("chmod 755 %s%s" % (MP, remote))
        print("    -> %s" % want[:16], flush=True)

    if write:
        dev.must("sync; sleep 1")
        print(dev.must("ls -l %s/retro/*_arm %s/retro/names.txt | tr -s ' '" % (MP, MP)), flush=True)
        print("  " + dev.must("df -k %s | tail -1" % MP), flush=True)
        print("  nande sha %s" % dev.must("sha256sum %s" % PART).split()[0], flush=True)
    else:
        print("CHECK ONLY.")
    dev.close()


if __name__ == "__main__":
    main()