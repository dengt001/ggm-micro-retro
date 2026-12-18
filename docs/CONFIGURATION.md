# 按键、组合键与 `retro.cfg` 配置

本文以 v0.10.0 的 `gbsrc/retro/retroapp.c` 为准（`keymap_load()`、`select_chord_frame()`、输入扫描与退出组合逻辑）。
配置文件位于设备 `retro/retro.cfg`，`key=value` 文本；画面/边框/调色等可在机内设置菜单修改并自动写回，按键与音量高级项目前需手动编辑。

## 1. 物理按键与键位映射

本机物理上只有 **7 个按键：BTN1、BTN2、START、十字方向（上下左右）**，**没有独立 SELECT 键**。

| 配置键 | 代码默认 | 本机实测配置 | 说明 |
| --- | --- | --- | --- |
| `btn1` | `A` | `B` | 面板 1 号键映射到的 libretro 按钮 |
| `btn2` | `B` | `A` | 面板 2 号键映射到的 libretro 按钮（真机键位与常见标注相反，已按手感校准为 1=B、2=A） |
| `start` | `START` | `START` | START 键映射 |
| `dpad` | `normal` | `normal` | `invert` 翻转上下方向；也可用 `dpadmin=1` 单独翻转上下 |
| `dpadlr` | `normal` | `normal` | `invert` 或 `dpadlr=1` 单独翻转左右 |

可映射名：`B Y SELECT START UP DOWN LEFT RIGHT A X L R`；`NONE`/`OFF` 表示不映射。

## 2. SELECT 合成与 chord 手势

因为没有物理 SELECT，固件用软件组合合成 SELECT。当前保留旧版长按模式，并在 v0.10.0 新增短按 chord 状态机。

### 2.1 旧版长按模式（保持兼容）

由 `select=` 选择：

| 取值 | 触发方式 | 备注 |
| --- | --- | --- |
| `STARTDIR`（也写作 `START+DIR`，**代码默认**） | 按住 **START + 任一方向键**约 30 帧（约 0.5 秒） | 旧逻辑不抑制原键，长按期间 START/方向可能先被游戏响应 |
| `START` | 按住 START 约 0.5 秒 | 合成 SELECT（START 通路同时存在，部分游戏有副作用） |
| `BOTH`（也写作 `AB`） | 同时按住 **BTN1 + BTN2** 约 0.5 秒 | 短按 A+B 不触发，避免误触 |
| `NONE` / `OFF` | 关闭 SELECT 合成 | 不产生 SELECT |

### 2.2 短按 chord 模式（v0.10.0 新增，实验性）

`select=CHORD`（或 `COMBO`）启用短按组合状态机 `select_chord_frame()`。

| 配置键 | 代码默认 | 说明 |
| --- | --- | --- |
| `selectcombo` | `START+LEFT` | 触发组合；`+` 连接同一组的键，`|` 分隔最多 4 组。键名：`START/UP/DOWN/LEFT/RIGHT/A/B/1/2`；其中 `A`=物理 BTN1、`B`=物理 BTN2（按面板物理键，而非重映射后的 libretro 目标） |
| `selectwindow` | `5` | 以 START 按下为锚的判定窗（核心帧；60fps 下 5 帧约 83ms），允许 0–60，越界回退 5 |
| `selectswallow` | `1` | 判定窗内屏蔽 START 与组合成员，避免 START 菜单、光标移动先泄漏给游戏 |
| `selectsend` | `select` | `select`（或 `0`）只发 SELECT；`startselect`（或 `start+select`、`1`）同时发 START+SELECT |

机制要点：

- 以 START 为锚计时；窗口内组合成立则持续输出合成键，未成立则在 START 松开时补发 3 帧 START 脉冲，普通点按 START 不丢。
- 组合成员只在 START 按住且未超时的窗口内被屏蔽；窗口外的正常方向/动作操作不增加延迟。
- 旧 `BOTH/START/STARTDIR/NONE` 模式与独立退出组合不受影响；不设置 `select=CHORD` 时行为与 v0.9.0 一致。

> **真机现状（2026-12-15，设备二进制 `ff19d616…`，`select=CHORD`）**：SELECT 注入链路已验证可用（START 子画面切页、按键测试 ROM 计数均正常）。
> 但 `START+方向` 与“START 菜单内用方向导航”天然共用按键，且 5 帧窗口对两键先后顺序敏感（实测**先按住方向、再按 START** 更容易在 START 首帧凑齐组合），因此这不是最终手势方案。
>
> 后续方向：把触发动作与输出动作拆开（纯 SELECT / START+SELECT / 原生存档四键宏 / 即时存档分别绑定），候选不占方向时序的短组合（如短按 A+B），支持按 GB/GBC/FC 或单 ROM 区分，并做进机内可视化 SETTINGS。当前 SELECT 配置仍只能手动改 `retro.cfg` 后重进游戏。

### 2.3 常见游戏的存档 / SELECT 操作（手册与真机核对）

- **塞尔达 时空之章 / 大地之章（Oracle）**：可在可操控主画面用 `START+SELECT` 直接呼出存档框（**SAVE & CONTINUE** 保存继续、**SAVE & QUIT** 保存回标题）；也可 START 开菜单后用 SELECT 切到 Essence（精华/心之碎片）页选 **SAVE**。注意 `START+SELECT+A+B` 是软复位，不要顺带按 A/B。
- **塞尔达 梦见岛 / 梦见岛 DX**：游戏中存档是 **`A+B+START+SELECT` 四键同按**（屏幕闪白后选择保存项；英文版多为 **SAVE & QUIT**，部分版本有 SAVE & CONTINUE）。它**没有** Oracle 的 `START+SELECT` 快捷存档；SELECT 单键在本作用于打开地图。
  - 在当前 `selectcombo=START+LEFT`、`selectsend=startselect` 的固件上，可先按住**左键**（仅作触发锚，组合期被屏蔽、不会移动）与 **A、B**，最后按下 **START** 并保持约半秒：A/B/START 原样下发，固件补出 SELECT，即凑成四键。2026-12-15 真机用该手法成功呼出存档菜单。
  - 阵亡后的 Game Over 菜单同样提供 Save and Continue / Save and Quit。
  - 存档点是最后进入的建筑或迷宫入口，而非当前原地。
- **宝可梦 金/银/水晶**：可把自行车、钓竿、探宝机等重要道具注册到 SELECT，在地图按 SELECT 一键使用。
- 电池存档由前端写入 `save/<rombase>.srm`，交互循环每 15 秒及退出时落盘；游戏内存档后停留片刻或正常退出，避免立刻硬断电。即时存档（save state）是另一套独立文件，见下一节。

### 2.4 按键测试 ROM

开源按键测试程序 `bbbbbr/gameboy_button_test`（`rom/buttontest.gb`，DMG，65536B；gzip 部署件 3876B，SHA256 `77217c6f24d257703f30c1571d844cd6179fcb41e9ee924c09a6020d6dc5de47`）开机即显示各键计数，可用于核对 SELECT 合成与方向屏蔽。设备菜单名为 `BUTTON TEST`，对应 `roms/gb/gb_btntest.gb.gz`。

## 3. 即时存档 save state（master `7c492f6`，实验性，已真机存读验证）

即时存档是把模拟器当前完整状态（CPU/显存/内存/音频等）快照到 `save/<rombase>.state`，可在任意时刻回到快照；它与游戏自带的电池存档 `.srm` 相互独立，写状态时会顺带刷一次 `.srm`，但读状态不会覆盖电池档文件。

### 3.1 默认热键

| 动作 | 默认组合 | 屏上反馈 |
| --- | --- | --- |
| 存档 | **START + 面板 1 键（物理 BTN1，即游戏内 B）+ 下方向**，三键一起短按 | 顶部**绿色条** |
| 读档 | **START + 面板 1 键 + 上方向**，三键一起短按 | 顶部**蓝色条** |
| 该游戏还没有状态档时按读档 | — | **黄色条** |
| 序列化 / 校验 / 写盘失败 | — | **红色条**，原因写 `retro/log.txt`（`state:` 开头） |

触发期间组合成员键（含本帧 latch）会被屏蔽，尽量不把 START/方向/B 漏给游戏。**不需要长按**；与退出组合的区别：退出是 `START + 面板 2 键（游戏 A）+ 上` 按住约 1.6 秒，读档是 `面板 1 键 + 上` 短按。

> 时序限制（实验版）：三键仍建议**几乎同时按下**；若先单独按住方向或 B、停顿较久才按 START，先按下的键可能在判定前短暂进入游戏。后续会把即时存档并入 SELECT 那套“START 锚定窗口 + 点按补发”状态机，并支持多槽与机内可视化改键。

### 3.2 配置项（`retro.cfg`）

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `stateenable` | `1` | `1` 启用即时存档热键；`0` 关闭 |
| `statecombo` | `START+1+DOWN` | 存档组合，`+` 连接；键名同 SELECT（`START/UP/DOWN/LEFT/RIGHT/A/B/1/2`，`1`=物理 BTN1、`2`=物理 BTN2）；`NONE`/空 禁用该侧 |
| `loadcombo` | `START+1+UP` | 读档组合；`NONE`/空 禁用该侧 |

两组不要配置成完全相同的按键（上下方向互斥时默认不会冲突）。改完保存后退出并重进游戏生效。

### 3.3 文件格式、容量与兼容性

- 单槽文件 `save/<rombase>.state`：32 字节头（魔数 `GGMST01`、版本、载荷长度）+ gambatte `retro_serialize()` 原始缓冲；先写 `.state.tmp` 再 `rename` 原子替换，避免断电产生半截档。
- 状态大小由核心按当前 ROM 运行时计算（`gb.stateSize()`，含卡带 SRAM/RTC 等缓冲），不同游戏不同，通常为几十到一两百 KB 量级；精确字节数以设备 `ls -l save/*.state` 或 `log.txt` 的 `state: saved N bytes` 为准。
- 设备 NAND 仅约 23MB，部署当前程序后可用空间约 1.5MB（93%）。**每个常玩游戏一个槽足够；不建议给全部 ROM 开多槽**。多存档槽、状态压缩与容量配额为后续待办。
- 状态与模拟器核心版本/机型绑定：升级核心后若序列化尺寸或结构变化，旧 `.state` 会因头/尺寸校验不符被拒绝（红条，日志 `size mismatch`），不会崩溃，也不影响 `.srm` 电池档；此时用游戏内存档继续即可。
- 2026-12-16 设备二进制 `964db779d627c421ad49400a30adafc9a5df6a56854c984a5eb70597552ce85e`（1772816B）经用户真机确认存档、读档成功。该功能在 master 源码中，**尚未单独发 Release 二进制**；可用 `docs/BUILD-WSL.md` 自行构建。

## 4. 退出游戏组合（硬编码，独立于 SELECT）

游戏内按住：

```text
物理 START + BTN2 + 上方向   约 96 帧（约 1.6 秒）
```

（若上下轴被 `dpadmin` 翻转，则对应为“下”。）

触发后退出当前游戏回到游戏列表。选用“START + 一个功能键 + 方向”的三键组合，是因为没有游戏会长期使用这种组合；早期的 `START+2`、`1+2` 方案都曾在正常游戏中被误触发，已弃用。该组合当前不可通过配置更改（属于按键动作可配置化的后续范围）。

## 5. 画面、边框与调色

| 键 | 取值 | 说明 |
| --- | --- | --- |
| `view` | `fit` / `100` 等 | `fit` 自动等比适配并居中；`100` 为原始 1:1（此时可配合外框） |
| `border` | `on` / 其它（`off`） | 是否显示外框贴图 |
| `palette` | `disabled` / `gray` / `green` / `auto` / `custom` 等 | GB 调色档；GBC 游戏不受影响、始终彩色。具体可选值以设置菜单与 `retroapp.c` 解析为准 |

这些项可在机内设置菜单切换并写回 `retro.cfg`，不需要重新刷机。

## 6. 声音与音量滚轮

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `audio` | `1` | 是否启用音频 |
| `vol` | `50` | 基础音量（PCM 软件增益体系） |
| `wheel` | `1` | 启用音量轮线程 |
| `wheelauto` | `1` | 用本次运行期观测到的 ADC min/max 自动学习滚轮量程 |
| `adcinv` | `0` | 方向反转；本机物理方向需要 `1` |
| `adcmin` / `adcmax` | `200` / `4000` | 手动 ADC 量程（关闭自动学习时使用） |
| `adcspan` | `80` | 判定有效行程的最小跨度，未建立量程前给保守增益 |
| `boost` | `500` | 最大数字增益百分比（500 = 5×，带削波钳制）；设备当前 `retro.cfg` 显式 `boost=300` |
| `adcpath` | `/sys/devices/soc/1c24800.tp_adc/value` | 音量轮 ADC 节点 |

运行期会周期性覆盖写 `retro/wheel.txt`（`raw/lo/hi/span/ready/x/gq/inv/boost/auto`），FEL 拉取即可免重编标定。声音方案根因（不能打开 ALSA mixer，只能 PCM 侧增益）见 `../README.md` 与 `声音问题移交-20261215.md`。

## 7. 性能与游戏列表

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `frameskip` | `0` | 前端显示抽稀：`0` 每帧都画，`1` 每两帧画一次（只省 blit，不省核心仿真） |
| `stretch` | `0` | 拉伸相关开关（默认 0） |
| `coreframeskip` | PCE=`1`，其它=`0` | 核心视频跳帧：`0` 关闭 / `1` auto（音频水位驱动）/ `2` manual（occupancy 阈值）；beetle 补丁把连续跳帧上限降为 1 |
| `pcehalf` | PCE=`1` | 固定隔帧出画：核心按 59.82Hz 连续跑逻辑与音频，每两帧只渲染/刷新一帧（稳定 30fps 屏幕刷新）；`0` 关闭回到水位迟滞自动策略 |
| `audperiod` | PCE=`1024` | ALSA hw period（帧），同时作为默认低水位（约 21ms@48kHz） |
| `audbuf` | PCE=`4096` | ALSA 缓冲帧数（约 85ms@48kHz） |
| `audunder` | `0` | 可选显式低水位（输出采样帧）；0/缺省按 period 自动；释放水位为 low + 2×period |

> PCE 之所以默认固定隔帧：微基准实测 `/sys/kernel/screen_update/update` 每次写入约 6.7ms（CPU 5.3ms），加上 PCE 仿真约 10–12ms，满帧 60Hz 无法塞进 16.7ms 帧预算；固定隔帧可避免自动跳帧在“满帧→掉速→缓冲耗尽→跳帧回血”间震荡导致的周期性声音卡顿。详见 `docs/PCE移植与性能调优-20261218.md`。

- `retro/names.txt`：`roms/<fc|gb|gbc|ngp|pce>/<slug>.<ext>.gz=ASCII 显示名`，菜单不支持中文字形；菜单扫描时按实际相对路径（含 `.gz`）精确匹配，每组按显示名排序，`names.txt` 最多 128 行。
- `retro/log.txt` 的 `perf` 行（每 120 帧一条）包含 `avg/run/max/avgblit/bmax/vid/vnull/bskip/und/aud=last/min`，可用于区分核心仿真、写屏、刷新与音频水位瓶颈；启动时还有 `audskip:`（核心跳帧策略参数）与 `fb:`（分辨率/bpp/stride）。

## 8. 生效方式

- 机内菜单修改：即时生效并写回配置。
- 手动改 `retro.cfg`：保存后退出并重新进入游戏（或重启自制 app）。
- FEL recovery 下分区挂载、回读与重启步骤见 `FEL连接与刷机SOP.md`；写入前先备份分区与 `save/` 存档。
