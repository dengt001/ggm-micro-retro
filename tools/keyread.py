# -*- ascii -*-
"""Read the key capture that keycap.py starts on the device and decode it."""
import struct

from write_app_patch import Dev

NAMES = {
    103: "KEY_UP", 105: "KEY_LEFT", 106: "KEY_RIGHT", 108: "KEY_DOWN",
    310: "BTN_TL (button 1)", 311: "BTN_TR (button 2)", 315: "BTN_START",
}


def main():
    dev = Dev()
    print(dev.must("ls -l /tmp/keys.bin"), flush=True)
    data = dev.pull_stream("cat /tmp/keys.bin")
    print("pulled %d B = %d events" % (len(data), len(data) // 16), flush=True)
    seen = []
    for i in range(0, len(data) - 15, 16):
        sec, usec, typ, code, val = struct.unpack("<iiHHi", data[i:i + 16])
        if typ != 1:
            continue
        name = NAMES.get(code, "code %d" % code)
        seen.append((code, name))
        print("  %8d.%06d  %-22s value=%d" % (sec, usec, name, val), flush=True)
    uniq = sorted(set(seen))
    print("\ndistinct keys: %s" % ", ".join("%d(%s)" % (c, n) for c, n in uniq), flush=True)
    dev.close()


if __name__ == "__main__":
    main()