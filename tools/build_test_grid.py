# -*- coding: utf-8 -*-
"""Build a coordinate test SMS ROM and pack it into a ROM05 variant.

Test frame 256x224 (SMS mode 4, 32x28 tiles of 8x8):
  rows 0-1   : red band   (16 px)
  rows 26-27 : green band (16 px)
  cols 0-1   : blue band  (16 px)
  cols 30-31 : yellow band(16 px)
  interior   : 8 px checkerboard (white / black)

Slot 1 gets the test ROM, slots 2..6 keep the current SMS test games.
Output: prepared/test-grid/ROM05 (+ IMG05 copy, manifest.json)
"""
import hashlib
import json
import shutil
from pathlib import Path

import zstandard as zstd

ROOT = Path(__file__).resolve().parent.parent
PORT = ROOT / 'SMS移植测试'
SMS = ROOT / 'SMS（107个）'
SRC = ROOT / 'prepared' / 'sms-test'
OUT = ROOT / 'prepared' / 'test-grid'
SLOT = 524288
ROM_SIZE = 262144

GAMES = [
    (PORT / 'smb.sms', '超级马里奥兄弟'),
    (SMS / 'S 神奇男孩3.sms', '神奇男孩3'),
    (SMS / 'C 超级忍.sms', '超级忍'),
    (SMS / 'Z 战斧.sms', '战斧'),
    (SMS / 'Q 强力战机2.sms', '强力战机2'),
    (SMS / 'L 雷霆之刃.sms', '雷霆之刃'),
]


def build_rom():
    code = bytearray()
    label = {}
    patch = []          # (operand_offset, label_name)

    def emit(*bs):
        code.extend(bs)

    def emit16(op, name):
        emit(op)
        patch.append((len(code), name))
        code.extend((0, 0))

    def mark(name):
        label[name] = len(code)

    emit(0xF3)                 # di
    emit(0x31, 0xF0, 0xDF)     # ld sp,0xDFF0
    emit(0x06, 22)             # ld b,22
    emit16(0x21, 'regtbl')     # ld hl,regtbl
    emit(0x0E, 0xBF)           # ld c,0xBF
    emit(0xED, 0xB3)           # otir
    emit16(0x21, 'tiles')
    emit(0x11, 0x00, 0x00)     # ld de,0x0000
    emit(0x01, 0x00, 0x20)     # ld bc,0x2000
    emit16(0xCD, 'vw')
    emit16(0x21, 'ntbl')
    emit(0x11, 0x00, 0x38)     # ld de,0x3800
    emit(0x01, 0x00, 0x07)     # ld bc,0x0700
    emit16(0xCD, 'vw')
    emit16(0x21, 'cram')
    emit(0x11, 0x00, 0x80)     # ld de,0x8000 -> latch 0xC0 (CRAM)
    emit(0x01, 0x20, 0x00)     # ld bc,32
    emit16(0xCD, 'vw')
    emit(0x18, 0xFE)           # jr $
    mark('vw')
    emit(0x7B)                 # ld a,e
    emit(0xD3, 0xBF)           # out (0xBF),a
    emit(0x7A)                 # ld a,d
    emit(0xF6, 0x40)           # or 0x40
    emit(0xD3, 0xBF)           # out (0xBF),a
    loop = len(code)
    emit(0x7E)                 # ld a,(hl)
    emit(0xD3, 0xBE)           # out (0xBE),a
    emit(0x23)                 # inc hl
    emit(0x0B)                 # dec bc
    emit(0x78)                 # ld a,b
    emit(0xB1)                 # or c
    emit(0x20, (loop - (len(code) + 2)) & 0xFF)   # jr nz,loop
    emit(0xC9)                 # ret

    regs = [(0x04, 0), (0xE0, 1), (0xFF, 2), (0xFF, 3), (0xFF, 4),
            (0xFF, 5), (0xFF, 6), (0x00, 7), (0x00, 8), (0x00, 9), (0xFF, 10)]
    mark('regtbl')
    for v, r in regs:
        emit(v, 0x80 | r)

    tiles = bytearray(0x2000)

    def solid(idx, planes):
        base = idx * 32
        for p in planes:
            tiles[base + p * 8: base + p * 8 + 8] = b'\xFF' * 8

    solid(1, [0])        # white  (index 1)
    solid(2, [1])        # red    (index 2)
    solid(3, [0, 1])     # green  (index 3)
    solid(4, [2])        # blue   (index 4)
    solid(5, [0, 2])     # yellow (index 5)
    mark('tiles')
    code.extend(tiles)

    nt = bytearray()
    for r in range(28):
        for c in range(32):
            if r < 2:
                t = 2
            elif r > 25:
                t = 3
            elif c < 2:
                t = 4
            elif c > 29:
                t = 5
            else:
                t = 1 if ((r + c) & 1) else 0
            nt.extend((t, 0))
    mark('ntbl')
    code.extend(nt)

    cram = bytearray(32)
    cram[0:6] = bytes((0x00, 0x3F, 0x03, 0x0C, 0x30, 0x0F))
    mark('cram')
    code.extend(cram)

    for off, name in patch:
        target = label[name]
        code[off] = target & 0xFF
        code[off + 1] = (target >> 8) & 0xFF

    rom = bytearray(ROM_SIZE)
    rom[:len(code)] = code
    ref = bytearray((PORT / 'smb.sms').read_bytes()[:0x8000])
    rom[0x7FF0:0x8000] = ref[0x7FF0:0x8000]
    chk = sum(rom[0:0x7FF0]) & 0xFFFF
    rom[0x7FFA] = chk & 0xFF
    rom[0x7FFB] = (chk >> 8) & 0xFF
    return bytes(rom), label, bytes(code[:0x60])


def load_game(p):
    b = Path(p).read_bytes()
    if b.find(b'TMR SEGA') != 0x7FF0 and b.find(b'TMR SEGA', 512) == 512 + 0x7FF0:
        b = b[512:]
    return b


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rom, label, head = build_rom()
    (OUT / 'testgrid.sms').write_bytes(rom)
    print('labels:', {k: hex(v) for k, v in label.items()})
    print('code head:', ' '.join('%02x' % c for c in head))
    print('sha256', hashlib.sha256(rom).hexdigest())

    bank = bytearray(SLOT * 6)
    man = []
    for i in range(6):
        data, lab = (rom, 'TESTGRID') if i == 0 else (load_game(GAMES[i][0]), GAMES[i][1])
        comp = zstd.ZstdCompressor(level=9).compress(data)
        if len(comp) > SLOT:
            comp = zstd.ZstdCompressor(level=19).compress(data)
        if zstd.ZstdDecompressor().decompress(comp) != data:
            raise SystemExit('roundtrip mismatch slot %d' % (i + 1))
        bank[i * SLOT:i * SLOT + len(comp)] = comp
        man.append({'slot': i + 1, 'label': lab, 'raw': len(data),
                    'compressed': len(comp), 'sha256': hashlib.sha256(data).hexdigest()})
        print('  slot%d %-8s raw %7d comp %7d' % (i + 1, lab, len(data), len(comp)))
    (OUT / 'ROM05').write_bytes(bytes(bank))
    shutil.copyfile(SRC / 'IMG05', OUT / 'IMG05')
    (OUT / 'manifest.json').write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    print('wrote', OUT / 'ROM05', len(bank))


if __name__ == '__main__':
    main()