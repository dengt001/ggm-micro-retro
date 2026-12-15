# -*- ascii -*-
"""Stage selected GB/GBC ROMs to the device, verify sha256, and update names.txt.

Usage:
  python tools/_tmp_stage_gbgbc.py            # push + verify + names
  python tools/_tmp_stage_gbgbc.py --names    # refresh names.txt only
"""
import hashlib
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from devsh import Dev

ROOT = pathlib.Path(__file__).resolve().parent.parent
GB_DIR = "/tmp/ggm-e/retro/roms/gb"
GBC_DIR = "/tmp/ggm-e/retro/roms/gbc"
NAMES = "/tmp/ggm-e/retro/names.txt"

# (local_path, remote_relpath, display_name)
PICK = [
    # rom_stage gb
    ("prepared/rom_stage/gb/gb_bkat.gb.gz",       "roms/gb/gb_bkat.gb.gz",       "BATTLETOADS"),
    ("prepared/rom_stage/gb/gb_bom1.gb.gz",       "roms/gb/gb_bom1.gb.gz",       "BOMBERMAN GB"),
    ("prepared/rom_stage/gb/gb_bubble.gb.gz",    "roms/gb/gb_bubble.gb.gz",     "BUBBLE BOBBLE"),
    ("prepared/rom_stage/gb/gb_contra.gb.gz",     "roms/gb/gb_contra.gb.gz",      "CONTRA"),
    ("prepared/rom_stage/gb/gb_dd1.gb.gz",       "roms/gb/gb_dd1.gb.gz",         "DOUBLE DRAGON"),
    ("prepared/rom_stage/gb/gb_dkong.gb.gz",      "roms/gb/gb_dkong.gb.gz",       "DONKEY KONG"),
    ("prepared/rom_stage/gb/gb_metro2.gb.gz",     "roms/gb/gb_metro2.gb.gz",      "METROID II"),
    ("prepared/rom_stage/gb/gb_mm1.gb.gz",         "roms/gb/gb_mm1.gb.gz",         "MEGA MAN"),
    ("prepared/rom_stage/gb/gb_mm3.gb.gz",       "roms/gb/gb_mm3.gb.gz",         "MEGA MAN 3"),
    ("prepared/rom_stage/gb/gb_ng3.gb.gz",       "roms/gb/gb_ng3.gb.gz",         "NINJA GAIDEN"),
    ("prepared/rom_stage/gb/gb_pac.gb.gz",       "roms/gb/gb_pac.gb.gz",         "PAC-MAN"),
    ("prepared/rom_stage/gb/gb_prince.gb.gz",     "roms/gb/gb_prince.gb.gz",      "PRINCE OF PERSIA"),
    ("prepared/rom_stage/gb/gb_snow.gb.gz",       "roms/gb/gb_snow.gb.gz",        "SNOW BROS JR"),
    ("prepared/rom_stage/gb/gb_tmnt1.gb.gz",      "roms/gb/gb_tmnt1.gb.gz",       "TMNT FOOT CLAN"),
    ("prepared/rom_stage/gb/gb_wario1.gb.gz",      "roms/gb/gb_wario1.gb.gz",       "WARIO LAND"),
    # pack gz gb
    ("prepared/pack-20261212/gz/gb_castlevania2.gb.gz", "roms/gb/gb_castlevania2.gb.gz", "CASTLEVANIA II"),
    ("prepared/pack-20261212/gz/gb_dk_land.gb.gz",      "roms/gb/gb_dk_land.gb.gz",      "DONKEY KONG LAND"),
    ("prepared/pack-20261212/gz/gb_harvest_moon.gb.gz", "roms/gb/gb_harvest_moon.gb.gz", "HARVEST MOON GB"),
    ("prepared/pack-20261212/gz/gb_nettou.gb.gz",       "roms/gb/gb_nettou.gb.gz",       "BIKKURI NEKKETSU"),
    # rom_stage gbc
    ("prepared/rom_stage/gbc/gbc_wario3.gbc.gz",  "roms/gbc/gbc_wario3.gbc.gz",  "WARIO LAND 3"),
    # pack gz gbc
    ("prepared/pack-20261212/gz/gbc_metal_gear.gbc.gz", "roms/gbc/gbc_metal_gear.gbc.gz", "METAL GEAR"),
]


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def main():
    names_only = "--names" in sys.argv
    d = Dev()

    # back up current names.txt once
    d.run("cp -a %s %s.bak-stage-gbgbc 2>/dev/null" % (NAMES, NAMES))

    if not names_only:
        d.run("mkdir -p %s %s" % (GB_DIR, GBC_DIR))
        sf = d.t.open_sftp_client()
        chunk = 2048 * 1024
        for local_rel, remote_rel, title in PICK:
            local = ROOT / local_rel
            remote = "/tmp/ggm-e/retro/" + remote_rel
            data = local.read_bytes()
            want = sha256_bytes(data)
            d.run("rm -f %s" % remote)
            with sf.open(remote, "wb") as f:
                off = 0
                while off < len(data):
                    f.write(data[off:off + chunk])
                    off += chunk
            sf.close()
            rc, out = d.run("sha256sum %s" % remote)
            got = out.split()[0] if out.split() else ""
            ok = got == want
            print("[%s] %s (%d B)" % ("ok" if ok else "FAIL", remote_rel, len(data)), flush=True)
            if not ok:
                print("  want", want, "got", got, flush=True)
                sys.exit(1)
            sf = d.t.open_sftp_client()
        sf.close()
        d.run("sync")

    # rebuild names.txt: keep existing, add/overwrite picked entries
    rc, cur = d.run("cat %s" % NAMES)
    lines = [ln for ln in cur.splitlines() if ln.strip()]
    mapping = {}
    for ln in lines:
        if "=" in ln:
            k, v = ln.split("=", 1)
            mapping[k.strip()] = v.strip()
    for _local, remote_rel, title in PICK:
        mapping["" + remote_rel] = title
    ordered = []
    for k, v in mapping.items():
        ordered.append("%s=%s" % (k, v))
    payload = "\n".join(ordered) + "\n"
    # write via sftp to preserve bytes
    sf = d.t.open_sftp_client()
    with sf.open(NAMES, "wb") as f:
        f.write(payload.encode("utf-8"))
    sf.close()
    d.run("sync")
    rc, out = d.run("ls /tmp/ggm-e/retro/roms/gb | wc -l; ls /tmp/ggm-e/retro/roms/gbc | wc -l; df -k /tmp/ggm-e | tail -1")
    print(out, flush=True)
    d.t.close()


if __name__ == "__main__":
    main()
