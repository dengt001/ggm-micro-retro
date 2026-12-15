# -*- coding: ascii -*-
# Resolve ARM/Thumb PIC references (ldr reg,[pc,#x] + add reg,pc,reg) to absolute targets.
# Reports code sites that reference GOT slots, .data, or rodata strings.
import sys, struct, collections
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN

APP = r"prepared\cfw\app"

f = open(APP, "rb")
data = f.read()
elf = ELFFile(f)

secs = []
for s in elf.iter_sections():
    if s['sh_addr'] and s['sh_size']:
        secs.append((s.name, s['sh_addr'], s['sh_addr'] + s['sh_size'], s['sh_offset'], s['sh_type']))

def find_sec(addr):
    for n, a, b, off, t in secs:
        if a <= addr < b:
            return n
    return None

def rd32(addr):
    for n, a, b, off, t in secs:
        if a <= addr <= b - 4:
            return struct.unpack_from("<I", data, off + (addr - a))[0]
    return None

def rdstr(addr, maxlen=72):
    for n, a, b, off, t in secs:
        if a <= addr < b:
            p = off + (addr - a)
            out = bytearray()
            while p < len(data) and len(out) < maxlen:
                c = data[p]
                if c == 0:
                    break
                if c < 0x20 or c > 0x7e:
                    return None
                out.append(c)
                p += 1
            if out:
                return out.decode("ascii")
            return None
    return None

text = [s for s in secs if s[0] == ".text"][0]
tname, tstart, tend, toff, ttype = text
textbytes = data[toff:toff + (tend - tstart)]
print("text: 0x%x - 0x%x (%d bytes)" % (tstart, tend, tend - tstart))
print("sections:", ", ".join("%s@0x%x" % (n, a) for n, a, b, o, t in secs))

GOT_LO, GOT_HI = 0x81000, 0x812bc
DATA_LO, DATA_HI = 0x812bc, 0x81704
RO_LO, RO_HI = 0x6a700, 0x6d400
KEEP = (".got", ".data", ".bss", ".data.rel.ro", ".rodata")

hits = []          # (site, mode, target, kind, detail)
accesses = []      # (site, mode, base, imm, addr)

def base_of(addr):
    n = find_sec(addr)
    return n

def run(mode_name, md, step):
    state = {}
    addr = tstart
    while addr < tend:
        code = data[toff + (addr - tstart): toff + (addr - tstart) + 4]
        if len(code) < 4:
            break
        insns = list(md.disasm(code, addr, count=1))
        if not insns:
            state.clear()
            addr += step
            continue
        i = insns[0]
        mn = i.mnemonic
        ops = i.op_str.replace(" ", "").split(",")
        pcval = addr + (8 if mode_name == "ARM" else 4)
        if mode_name == "THUMB":
            pcval = ((addr + 4) & ~3)
        # pc-relative literal load
        if mn == "ldr" and len(ops) == 2 and ops[1].startswith("[pc,"):
            try:
                imm = int(ops[1].split("#")[1].rstrip("]"), 0)
            except Exception:
                imm = None
            if imm is not None:
                lit = pcval + imm
                if tstart <= lit < tend:
                    state[ops[0]] = ("lit", lit)
                else:
                    state.pop(ops[0], None)
                addr += i.size
                continue
        if mn == "add" and len(ops) == 3:
            rd, rn, rm = ops
            if rn == "pc" and rm in state and state[rm][0] == "lit":
                v = rd32(state[rm][1])
                if v is not None:
                    st = state[rm][1]
                    # addend stored may be (target - pcval) or absolute
                    for cand in (v + pcval, v + pcval + 4, v):
                        if tstart <= cand < 0x90000 or cand < 0x100000:
                            pass
                    target = (v + pcval) & 0xFFFFFFFF
                    if target < 0x1000000:
                        state[rd] = ("abs", target)
                        k = base_of(target)
                        if k in KEEP:
                            hits.append((addr, mode_name, target, k, rdstr(target)))
                addr += i.size
                continue
            if rm == "pc" and rn in state and state[rn][0] == "lit":
                v = rd32(state[rn][1])
                if v is not None:
                    target = (v + pcval) & 0xFFFFFFFF
                    if target < 0x1000000:
                        state[rd] = ("abs", target)
                        k = base_of(target)
                        if k in KEEP:
                            hits.append((addr, mode_name, target, k, rdstr(target)))
                addr += i.size
                continue
            # add rd, rn, #imm  -> pointer arithmetic on known abs
            if rn in state and state[rn][0] == "abs" and rm.startswith("#"):
                try:
                    imm = int(rm[1:], 0)
                except Exception:
                    imm = 0
                state[rd] = ("abs", (state[rn][1] + imm) & 0xFFFFFFFF)
                addr += i.size
                continue
            if rm in state and state[rm][0] == "abs" and rn.startswith("#"):
                try:
                    imm = int(rn[1:], 0)
                except Exception:
                    imm = 0
                state[rd] = ("abs", (state[rm][1] + imm) & 0xFFFFFFFF)
                addr += i.size
                continue
        # ldr rd, [rn, #imm] -> memory access
        if mn in ("ldr", "ldrb", "str", "strb", "ldrh", "strh") and len(ops) == 2 and ops[1].startswith("[") and "#" in ops[1]:
            rn = ops[1][1:].split(",")[0]
            if rn in state and state[rn][0] == "abs":
                try:
                    imm = int(ops[1].split("#")[1].rstrip("]"), 0)
                except Exception:
                    imm = None
                if imm is not None:
                    a = (state[rn][1] + imm) & 0xFFFFFFFF
                    k = base_of(a)
                    if k in KEEP:
                        accesses.append((addr, mode_name, state[rn][1], imm, a))
            addr += i.size
            continue
        if mn in ("bl", "b", "bx", "blx", "pop", "b.w", "cbz", "cbnz", "ret", "mov" ) and mn in ("bl", "b", "bx", "blx", "pop"):
            state.clear()
        addr += i.size

md_arm = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
md_thumb = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
run("ARM", md_arm, 4)
run("THUMB", md_thumb, 2)

print("\n=== direct ABS refs into GOT/DATA/RODATA: %d ===" % len(hits))
seen = set()
for site, mode, target, kind, s in hits:
    key = (site, target)
    if key in seen:
        continue
    seen.add(key)
    print("  0x%06x %-5s -> 0x%06x %-7s %s" % (site, mode, target, kind, repr(s) if s else ""))

print("\n=== GOT/DATA accesses via base reg: %d ===" % len(accesses))
ag = collections.Counter()
for site, mode, base, imm, a in accesses:
    print("  0x%06x %-5s base=0x%06x +0x%x -> 0x%06x %s" % (site, mode, base, imm, a, base_of(a)))