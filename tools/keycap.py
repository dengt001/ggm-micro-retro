# -*- ascii -*-
"""Capture evdev key codes from the handheld so the launcher can use the right ones.

Runs 60s of raw capture on the device and saves the decoded lines to
prepared/keycap-<stamp>.txt. Press every button on the handheld while it runs.
"""
import pathlib
import struct
import sys
import time

from write_app_patch import Dev, ROOT

SECS = int(sys.argv[1]) if len(sys.argv) > 1 else 60


def main():
    dev = Dev()
    dev.must("rm -f /tmp/keys.bin")
    rc, out = dev.run("timeout %d cat /dev/input/event0 > /tmp/keys.bin 2>/dev/null; "
                      "wc -c /tmp/keys.bin" % SECS, timeout=SECS + 60)
    print("capture done: %s" % out, flush=True)
    data = dev.pull_stream("cat /tmp/keys.bin")
    print("pulled %d B" % len(data), flush=True)

    rows = []
    for i in range(0, len(data) - 15, 16):
        sec, usec, typ, code, val = struct.unpack("<iiHHi", data[i:i + 16])
        if typ != 1:      # EV_KEY only
            continue
        rows.append("%8d  type=%d code=%3d value=%d" % (sec, typ, code, val))

    stamp = time.strftime("%Y%m%d-%H%M%S")
    out_path = ROOT / "prepared" / ("keycap-%s.txt" % stamp)
    out_path.write_text("\n".join(rows), encoding="ascii")
    print("events: %d -> %s" % (len(rows), out_path.name), flush=True)
    for r in rows[:60]:
        print("  " + r, flush=True)
    dev.close()


if __name__ == "__main__":
    main()