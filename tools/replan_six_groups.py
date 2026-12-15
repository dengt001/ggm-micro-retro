# -*- coding: utf-8 -*-
"""Re-plan all 6 groups: themed, one franchise per group, size + duplicate audit."""
from pathlib import Path
import zstandard as zstd

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'GG（103个）'
SLOT = 524288
BS = 4096

PLAN = {
    1: ('平台动作', ['L 洛克人', 'Q 蚯蚓战士', 'T 铁头小子', 'T 唐老鸭1', 'A 阿拉丁', 'L 蜡笔小新']),
    2: ('格斗/清版', ['Z 真人快打3', 'S 侍魂', 'E 饿狼传说特别版', 'N 怒之铁拳2', 'S 双截龙', 'R 忍者蛙']),
    3: ('射击', ['T 太空哈利', 'F-15飞鹰', 'F 飞龙', 'Y 异形特攻队', 'T 铁血战士2', 'X 星际旅行1']),
    4: ('竞速/体育', ['S 索尼克赛车1', 'S 索尼克赛车2', 'W 网球', 'G 灌篮高手', 'H 滑雪者', 'K 口袋台球']),
    5: ('解谜/休闲', ['C 仓库番', 'C 吃豆小精灵', 'M 猫捉老鼠', 'M 米老鼠_终极挑战', 'H 环游世界', 'W 舞王']),
    6: ('索尼克家族', ['S 索尼克1', 'S 索尼克2', 'S 索尼克3', 'T 塔尔斯大冒险', 'S 索尼克弹珠台', 'S 索尼克迷宫']),
}

SERIES = {
    '索尼克': ['索尼克1', '索尼克2', '索尼克3', '索尼克加强版1', '索尼克加强版2', '索尼克赛车1',
              '索尼克赛车2', '索尼克弹珠台', '索尼克迷宫', '塔尔斯大冒险'],
    '米老鼠': ['米老鼠_王国传说', '米老鼠_终极挑战', '米老鼠_魔法师'],
    '唐老鸭': ['唐老鸭1', '唐老鸭2'],
    '怒之铁拳': ['怒之铁拳1', '怒之铁拳2'],
    '真人快打': ['真人快打1', '真人快打2', '真人快打3'],
    '超级忍': ['超级忍1', '超级忍2'],
    '蝙蝠侠': ['蝙蝠侠1', '蝙蝠侠2', '蝙蝠侠3'],
    '蜘蛛侠': ['蜘蛛侠1', '蜘蛛侠2', '蜘蛛侠3'],
    '星球大战': ['星球大战1', '星球大战2'],
    '终结者': ['终结者1', '终结者2_审判日', '终结者2_街机'],
    '机械战警': ['机械战警3', '机械战警对终结者'],
    '海豚': ['海豚历险记1', '海豚历险记2'],
    '异形': ['异形3', '异形特攻队'],
    '光明力量': ['光明力量2', '光明力量3', '光明力量外传'],
    '忍空': ['忍空2', '忍空外传-藤泽大活剧'],
    '女神转生': ['女神転生外传1', '女神転生外传2'],
    '幽游白书': ['幽游白书1', '幽游白书2'],
    '星际旅行': ['星际旅行1', '星际旅行2'],
    '梦幻之星': ['梦幻之星冒险', '梦幻之星外传'],
    '猫鼠': ['猫和老鼠', '猫捉老鼠'],
}


def label(name):
    parts = name.split(' ', 1)
    return parts[1] if len(parts) == 2 else name


def series_of(name):
    title = label(name)
    for s, members in SERIES.items():
        if title in members:
            return s
    return title


def main():
    seen = {}
    total_payload = 0
    total_cover = 0
    for g in sorted(PLAN):
        theme, lst = PLAN[g]
        payload = 0
        print(f'--- group {g}  [{theme}] ---')
        for name in lst:
            data = (SRC / (name + '.gg')).read_bytes()
            assert len(data) <= SLOT, f'{name} too big'
            assert data.find(b'TMR SEGA', 0x7000) > 0, f'{name} no GG header'
            c = len(zstd.ZstdCompressor(level=9).compress(data))
            alloc = c + (-c) % BS
            payload += alloc
            s = series_of(name)
            dup = ''
            if s in seen and seen[s] != g:
                dup = f'  <-- series also in group {seen[s]}'
            seen.setdefault(s, g)
            print(f'  {label(name):14s} rom {len(data):>7d} comp {c:>7d} alloc {alloc:>7d} '
                  f'({c/SLOT*100:4.1f}%)  [{s}]{dup}')
        total_payload += payload
        total_cover += 235277
        print(f'  payload {payload} B = {payload/1024:.0f} KiB')
    print(f'\nALL payload {total_payload/1024:.0f} KiB + 6 covers {total_cover/1024:.0f} KiB '
          f'= {(total_payload+total_cover)/1024:.0f} KiB')
    free_now = 19083 - 14319
    print(f'partition usable ~19083 KiB; estimated free after rewrite: ~'
          f'{19083 - (total_payload+total_cover)//1024 - 1600} KiB (minus ~1.6 MiB fs overhead)')


main()