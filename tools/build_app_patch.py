# -*- ascii -*-
# Build a patched copy of prepared/cfw/app: fix SMSDriver::getWindow offsets.
#   mode offsets : (x,y) of SMS window 16,24 -> 0,0        [3 words]
#   mode scale   : window w,h 256,192 -> 240,192           [2 words, forces scale path]
#   mode both    : both of the above
import hashlib
import os
import struct
import sys
from elftools.elf.elffile import ELFFile

SRC = r"prepared\cfw\app"
ORIG_SHA = "ED6ADEEC0B75BE078966BF21EDD82C54D6417E58CE370EF96DC02F66E601F377"
OUTDIR = r"prepared\patch-display"

# word patch table: vaddr -> (original_word, patched_word)
P_OFFSETS = {
    0x343B8: (0xE3A0C010, 0xE3A0C000),  # mov ip, #0x10  -> mov ip, #0
    0x343C0: (0x13A01018, 0x13A01000),  # movne r1, #0x18 -> movne r1, #0
    0x343C4: (0x03A01030, 0x03A01000),  # moveq r1, #0x30 -> moveq r1, #0
}
P_SCALE = {
    0x343C8: (0xE3A02C01, 0xE3A020F0),  # mov r2, #0x100 (256) -> mov r2, #0xf0 (240)
}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "offsets"
    data = bytearray(open(SRC, "rb").read())
    sha = hashlib.sha256(data).hexdigest().upper()
    print("src  %s  %d bytes  sha256=%s" % (SRC, len(data), sha))
    if sha != ORIG_SHA:
        print("ABORT: source app hash does not match the archived original")
        return 1

    fh = open(SRC, "rb")
    elf = ELFFile(fh)
    t = elf.get_section_by_name(".text")
    tstart, toff = t["sh_addr"], t["sh_offset"]

    table = {}
    if mode in ("offsets", "both"):
        table.update(P_OFFSETS)
    if mode in ("scale", "both"):
        table.update(P_SCALE)
    if not table:
        print("unknown mode: %s" % mode)
        return 1

    changed = []
    for va, (old, new) in sorted(table.items()):
        off = toff + (va - tstart)
        cur = struct.unpack_from("<I", data, off)[0]
        if cur != old:
            print("ABORT: 0x%06x holds 0x%08x, expected 0x%08x" % (va, cur, old))
            return 1
        struct.pack_into("<I", data, off, new)
        changed.append((va, off, old, new))

    os.makedirs(OUTDIR, exist_ok=True)
    name = {"offsets": "app.patch-offsets", "scale": "app.patch-scale", "both": "app.patch-both"}[mode]
    out = os.path.join(OUTDIR, name)
    open(out, "wb").write(data)

    # self check: identical bytes except the patched words
    orig = open(SRC, "rb").read()
    diffs = [i for i in range(0, len(orig), 4) if orig[i:i + 4] != bytes(data[i:i + 4])]
    print("words changed: %d (expected %d)" % (len(diffs), len(changed)))
    for va, off, old, new in changed:
        print("  0x%06x file+0x%06x  %08x -> %08x" % (va, off, old, new))
    for d in diffs:
        if not any(d == off for _, off, _, _ in changed):
            print("UNEXPECTED diff at file+0x%x" % d)
            return 1
    newsha = hashlib.sha256(bytes(data)).hexdigest().upper()
    print("out  %s  sha256=%s" % (out, newsha))
    open(os.path.join(OUTDIR, name + ".sha256.txt"), "w").write(newsha + "  " + name + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())