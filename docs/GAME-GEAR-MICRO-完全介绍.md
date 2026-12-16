# Game Gear Micro 完全介绍：硬件、原厂系统、FEL 通道与自制模拟器项目

> 整理日期：2026-12-16。
> 内容分三类：**厂商公开规格**、**社区公开研究**、以及本项目在红色版实机上的**实测/逆向结论**。
> 不同颜色版本、生产批次与刷过的社区固件会改变分区与启动行为；涉及写入时，一律以当时实机的 `/proc/mtd`、`/dev/nand*`、挂载表和备份为准，不要照搬旧地址。

---

## 1. 产品背景

Game Gear Micro（ゲームギアミクロ）是 SEGA 为纪念 Game Gear / 公司 60 周年，于 **2020 年 10 月 6 日**在日本发售的超小型复刻掌机，每色含税不含价 **4,980 日元**，共黑/蓝/黄/红四色，每色内置 4 款游戏，单人游玩（未再现联机对战）。

官方公开的共同规格：

- 机身约 **80 × 43 × 20 mm**，约为原版 Game Gear 的 40% 不到。
- **1.15 英寸**液晶屏。
- 内置单声道扬声器与音量调节，带立体声耳机插孔。
- 供电：2 节 7 号电池，或 Micro-USB **5V/1A** 供电（USB 线/电池并非随附）。
- 原厂内置“中断存档”等迷你机常见功能；硬件整合由 Zuiki 等参与，模拟框架为闭源方案（社区资料称模拟由 M2 等完成）。

官方资料：

- 发售决定与尺寸/声音/供电概要：<https://www.sega.jp/topics/detail/200604_1/>
- 官方规格页：<https://www.sega.jp/ggmicro/outline.html>
- 红色版收录作品介绍：<https://www.sega.jp/topics/detail/200702_1/>

本项目接手的是一台**红色版**，机身标注 DC 5V 1A；机器曾被刷入社区多组固件（GGMCFW 体系），也出现过 `GG Aleste 3` 相关系统标识。当前主线不是维护原厂多组 ROM 槽，而是在用户分区上运行**自研图形菜单 + libretro 模拟器前端**，聚焦 GB/GBC（FC 仅保留少量游戏）。

---

## 2. 硬件：公开拆解与本机实测

### 2.1 主控、内存与系统

| 项目 | 公开资料常见说法 | 本项目实机 / 软件识别 |
| --- | --- | --- |
| SoC | 拆解多标注 **Allwinner F1C200s**（ARM926EJ-S，ARMv5TEJ，内置 DDR 的 SIP 方案） | FEL 枚举为 **Allwinner F1C100s**；设备树/平台为 `sun3iw1p1`；内核 **Linux 3.10.65**，用户态为 **ARMv5TE、musl 静态链接** |
| 存储 | 早期拆解有 SPI Flash 的记录；不同批次/资料存在 SPI NOR 与 NAND 差异 | 本机为 **NAND**，启动后可见 `nanda`…`nandh` 等多个 MTD/块分区；用户数据分区 `/dev/nande` 为约 **25 MB ext4** |
| 屏幕 | 1.15 英寸小型 LCD | 前端 framebuffer 按 **240×240** 绘制；GB 原生 160×144，模拟器核心画布按 256×224（含边框）做缩放/居中 |
| 音频 | 单声道喇叭、3.5mm 耳机 | 喇叭与耳机均验证有声；音量滚轮接到 ADC（`tp_adc`，节点 `1c24800.tp_adc/value`），音频 codec 为 `1c23c00.codec` |
| 按键 | 十字键、1/2 两个动作键、START | 共 **7 个输入位，没有物理 SELECT**；输入设备为 `gpio-keys`（event0） |
| USB | Micro-USB（数据/供电） | FEL 下载模式、recovery RNDIS 网卡 + SSH；正常系统枚举为游戏手柄 HID（`VID_1F3A PID_EFE8`）或 Android 复合设备（`VID_18D1 PID_0001`），默认无 SSH |

> F1C100s/F1C200s 属于同系列、内置存储/内存配置与丝印存在差异；“SPI 还是 NAND”“容量多大”在不同资料中并不一致。**刷机前必须在 recovery 中重新确认分区表与容量**，不要把其他批次的分区镜像直接写入本机。

### 2.2 按键

本机输入事件（历史实测）：

- `BTN_TL=310`（面板 1）、`BTN_TR=311`（面板 2）、`BTN_START=315`。
- 方向：`KEY_UP=103 / DOWN=108 / LEFT=105 / RIGHT=106`。
- 方向与 START 的内核位图较可靠；两个动作键在位图中可能“卡死”，需要结合 input 事件流合并判定（自研前端已实现双源合并、基线学习与卡死自愈）。
- 真机键位校准为 **物理 1 = libretro B、物理 2 = libretro A**（与常见标注相反），即 `retro.cfg` 中 `btn1=B`、`btn2=A`。
- 电池仓附近的**小孔是 FEL/恢复用 RECOVERY 键，不是游戏内切组键**，日常游玩不要戳。

---

## 3. 启动顺序与 FEL 恢复通道

### 3.1 F1C100s 的启动路径

F1C 系列上电后先运行芯片内不可擦除的 BROM，依次尝试 SD 卡、SPI NOR、SPI NAND 等启动介质；找不到合法引导时进入 USB FEL 下载模式。参考：<https://aijishu.com/a/1060000000385456>。

进入 FEL 的唯一物理动作（本项目所有救援操作的前提）：

1. 拔线/断电，完全关机。
2. 用卡针按住电池仓附近的 FEL 小孔不松手。
3. 保持按住插入 USB 上电，约 1–2 秒后松开；屏幕可能不亮，属正常。

Windows 下用开源 [sunxi-tools](https://github.com/linux-sunxi/sunxi-tools) 的 `sunxi-fel.exe -l` 自检，成功时类似：

```text
USB device 003:004   Allwinner F1C100s
```

拆机与 FEL 按键位置的公开记录可参考 honeylab 的拆解：
<https://honeylab.hatenablog.jp/entry/2020/10/06/162200>。

### 3.2 安全 recovery、RNDIS 与 SSH

本项目不直接使用会自动格式化的原厂 recovery，而是通过 FEL 把 SPL/U-Boot/内核/设备树与一个**安全 recovery 根文件系统**加载到内存引导：

- recovery **不自动挂载、不 mkfs** NAND。
- USB 枚举为 RNDIS 网卡，设备固定 `169.254.215.100:22`，root **空密码**；脚本使用 paramiko 的 `auth_none("root")`。
- Windows 侧为 APIPA 动态地址（历史出现过 `169.254.110.153 / 126.142 / 248.227` 等），脚本自动在 RNDIS 网卡上发现，不写死。
- recovery 的 `/tmp` 是 tmpfs；NAND 用户分区需手动挂载：

```sh
mkdir -p /tmp/ggm-e
mount -t ext4 /dev/nande /tmp/ggm-e      # 只读核对可加 -o ro,noload
# ...读写、备份、推送...
sync
umount /tmp/ggm-e
```

- FEL 下 `reboot` 常被阻断或重新进入 FEL；收尾后让用户**拔线、不按小孔正常冷启动**。

> 完整命令、脚本用法、空间处理与回滚见 [`刷机指南-FLASH.md`](刷机指南-FLASH.md) 与 [`FEL连接与刷机SOP.md`](FEL连接与刷机SOP.md)。

---

## 4. 原厂 / 早期社区固件的存储布局

早期社区破解（Team Mupung 安装器、GGMCFW、Gamp 打包器等）采用“多游戏组 + 原厂菜单资源”的方案。本项目接手时记录的分区关系为：

- `/dev/nandd`：启动/系统文件系统（刷过 `systemfs.fs` 类镜像）。
- `/dev/nandh` 挂载到 `/mnt/UDISK`：根目录有 `ROM01…ROM06`、`IMG01…IMG06` 与 `.1…/.7` 组选择标记；必须存在 `system/` 目录作为下一级挂载点。
- `/dev/nande` 挂载到 `/mnt/UDISK/system`：补丁后的 `app`、`assets.bin -> /tmp/assets.bin` 符号链接、`data/DATE01…DATE04`、`save/` 等直接位于该分区根目录。
- 开机时按住面板 `1`、`2` 或 START 等组合选择启动组；每组约 6 个游戏，ROM 使用压缩与固定槽位，封面打包进 `IMGxx`。
- 启动脚本与原厂 init 逻辑可参考设备内 `/etc/init.d/gameapp.sh`。

社区破解生态的公开讨论与工具线索：

- 早期破解与 7 组/最多约 42 款的报道：<https://www.resetera.com/threads/the-game-gear-micro-has-finally-been-hacked.520299/>
- 司徒的 Game Gear Micro 开源研究（SD 启动、多系统、按键测试、模拟器移植等）：<https://whycan.com/t_7909.html>
- 按键测试开源镜像/程序可在对应社区项目与本项目使用的 [`bbbbbr/gameboy_button_test`](https://github.com/bbbbbr/gameboy_button_test) 找到。

> 上述第三方安装器、固件、recovery 与 NAND 镜像**来源和签名无法由本项目验证**；不要把网上下载的整盘镜像直接写入自己的机器。本项目当前的自研方案也**不再使用 `ROMxx/IMGxx` 多组槽**，而是在同一用户分区上使用独立的 `retro/` 目录与自研菜单，两套布局的文件不要混放。

---

## 5. 本项目的软件架构

### 5.1 引导链与目录

正常开机后仍由原厂内核、挂载脚本与 init 启动；补丁后的引导 wrapper（`/app`）读取 `retro/boot.delay`（当前 **10 秒**）：

- 10 秒窗口内未检测到需要旁路的操作：进入自研菜单 `menulauncher_arm`。
- 窗口内保留原厂流程的“按键旁路”需要独立的 C 版 bootshim（直接轮询 evdev/EVIOCGKEY），尚未最终完成（任务 #30）。当前是“10 秒无操作进自制”的定时方案。

用户分区（正常系统为 `/mnt/UDISK/system/retro/`，recovery 挂载后为 `/tmp/ggm-e/retro/`）：

```text
retro/
  gbapp_arm          GB/GBC 主模拟器前端（本项目主要迭代对象）
  menulauncher_arm   自研 framebuffer 游戏菜单
  nesapp_arm         FC 模拟器（冻结，仅保留少量 ROM）
  retro.cfg          键位/声音/画面/调色/即时存档等配置
  names.txt          ROM 相对路径 -> ASCII 菜单显示名
  boot.delay         引导窗口秒数（10）
  roms/gb|gbc|fc/    ROM 或 .gz
  save/*.srm         电池存档
  save/*.state       即时存档（单槽，master 新功能）
  rollback/          设备侧旧版本/配置留档
  log.txt            运行与性能日志
  wheel.txt          音量 ADC 自动标定实时值
```

### 5.2 菜单、核心与构建

- `menulauncher_arm`：直接绘制 `/dev/fb0`，扫描 `roms/<gb|gbc|fc>`；`.gz` 先去压缩后缀再按 `.gb/.gbc/.nes` 判定；`names.txt` 的键是**相对 `retro/` 且保留 `.gz` 的完整路径**，菜单不支持中文字形，显示名使用 ASCII，最多约 128 行。
- `gbapp_arm`：单文件 C 前端 `gbsrc/retro/retroapp.c`，通过 libretro API 接入 [Gambatte](https://github.com/libretro/gambatte-libretro)；静态链接、ARMv5TE、musl。
- `nesapp_arm` 为 FC 独立程序，未移植 GB 侧的声音/音量优化，当前仅保留超级马里奥与魂斗罗，非主线。
- 构建在 WSL2 Ubuntu 中完成：`arm-linux-musleabi-gcc/g++`（GCC 11.2.1）、裁剪 zlib、静态 alsa 兼容库与 Gambatte 对象；脚本 `gbsrc/retro/build_wheel.sh`。详见 [`BUILD-WSL.md`](BUILD-WSL.md)。

### 5.3 已落地的关键能力

- **画面**：`view=fit` 等比缩放居中、`view=100` 原始 1:1、外框边框开关与贴图对齐、GB 灰度/绿/自动/自定义调色（GBC 始终彩色）。
- **声音（真机验收）**：该 BSP codec 下，自制第二客户端打开 ALSA mixer / 写 mixer 音量会使播放通路断电；启用 `STOCK_NOMIX`（只开 PCM、不碰 mixer）后喇叭与耳机均出声。音量改为 PCM 样本侧数字增益 + 轮询 `tp_adc` 音量轮，支持运行期自动量程学习、方向反转与最大增益钳制（`wheel/wheelauto/adcinv/boost` 等）。
- **输入与 SELECT 合成**：硬件无 SELECT，前端提供旧版长按模式与 v0.10.0 的短按 chord 状态机；另有独立的硬编码退出组合 `START + 面板2(A) + 上` 长按约 1.6 秒。键位、chord 参数与各游戏存档手法见 [`CONFIGURATION.md`](CONFIGURATION.md)。
- **存档**：
  - 电池存档 `save/<rom>.srm`：通过 `RETRO_MEMORY_SAVE_RAM` 读取，每 15 秒与退出时写盘。
  - 即时存档 `save/<rom>.state`：调用 Gambatte `retro_serialize/unserialize`，带 `GGMST01` 头、版本与长度校验，临时文件 + `rename` 原子替换；默认 `START+1(B)+下` 存、`START+1(B)+上` 读，屏顶色条反馈。
- **可运维性**：FEL 安全 recovery、整分区备份、`save/` 打包、分块推送与设备端 SHA256 回读、设备 `rollback/` 留档、运行日志与音量标定文件。

### 5.4 版本基准

| 版本 / 提交 | 设备二进制 SHA256 前缀 | 内容 |
| --- | --- | --- |
| v0.9.0 | `aa6c702d4d42…`（1752288B） | 声音与音量滚轮闭环、WSL 本地化 |
| v0.10.0 | `ff19d616bed4…`（1752296B） | SELECT 短按 chord、文档与真机存档手法 |
| master（未发 Release） | `964db779d627…`（1772816B） | 即时存档单槽存取，2026-12-16 真机验证 |

完整变更见 [`../CHANGELOG.md`](../CHANGELOG.md)，每次操作的设备状态、备份与哈希见 [`当前状态-STATUS.md`](当前状态-STATUS.md)。

---

## 6. 存档与游戏内操作差异

不同塞尔达等作品的存档按键并不相同，前端合成 SELECT 后仍需按游戏自身机制操作：

- Oracle《时空之章/大地之章》：主画面 `START+SELECT` 出存档框，或 START 子画面用 SELECT 切到 SAVE 页；`START+SELECT+A+B` 是软复位。
- 《梦见岛 / 梦见岛 DX》：游戏中存档为 `A+B+START+SELECT` 四键同按；SELECT 单键是地图。
- 宝可梦系列可把道具注册到 SELECT。
- 即时存档是前端状态快照，与游戏内电池存档相互独立；`.state` 与核心版本/机型绑定，升级核心后若尺寸不符会被拒绝，但不会破坏 `.srm`。

详见 [`CONFIGURATION.md`](CONFIGURATION.md) 第 2、3 节。

---

## 7. 备份、刷机、回滚与空间

- **写入前必备份**：整用户分区（或 `nandd/nande/nandh` 等相关分区）+ `save/` + `retro.cfg` + `names.txt` + 旧二进制。
- 整分区备份/恢复：`tools/backup_nande.py <label>`、`tools/write_app_patch.py --restore <备份目录>`。
- 单文件：`push_chunk.py` / `pull_file.py`，推送后 `chmod 755`、`sync`、`sha256sum` 核对并 `umount`。
- NAND 用户分区仅约 23 MB，实际可用常在 1–3 MB；不要在分区内同时保留多份约 1.7 MB 的主程序。空间不足时先把旧二进制拉回本地，或临时移到 recovery 的 tmpfs（重启丢失），设备 `rollback/` 与整分区镜像才是持久回滚依据。
- 完整面向新手的流程、FAQ 与脚本包说明：[`刷机指南-FLASH.md`](刷机指南-FLASH.md)。

---

## 8. 当前限制与路线

- **SELECT/即时存档手势仍在迭代**：短按 chord 对按键先后与判定窗口敏感，`START+方向` 可能与菜单导航冲突；后续计划统一“锚定窗口 + 点按补发”，拆分纯 SELECT / START+SELECT / 存档宏 / 即时存档动作，支持多槽、容量策略与机内可视化改键（任务 #36）。
- GB 调色链路已通，但色值尚未与官方 `.pal` 精确对齐。
- 开机“10 秒内有按键则保留原厂”的 C 版旁路（bootshim）未完成（#30）。
- 正常系统内的 RNDIS + dropbear 持久调试通道未完成（#19）；当前文件操作走 FEL recovery。
- FC 核心无声、标题/菜单切换较慢；MD/SMS 已移除。
- 即时存档为单槽，状态实际大小随 ROM（含 SRAM/RTC）变化，多槽与压缩待做。
- 原厂未再现联机对战；本项目同样不提供对战支持。

---

## 9. 法律与分发边界

- 本仓库只包含自研源码、文本配置、文档与可自由分发的脚本；**不包含游戏 ROM、原厂/厂商引导与 recovery 二进制、完整 NAND 镜像、工具链与预编译库**（部分构建依赖通过单独 Release 资产或构建脚本获取）。
- 不提供来源不明的整机固件或他人 NAND 镜像下载；厂商代码、商标、游戏与封面版权归相应权利人所有。
- 刷机、改写分区与运行第三方恢复环境存在变砖、丢档与失去保修的风险；请先备份并自行承担操作后果。
- 引用的开源组件（Linux、U-Boot、sunxi-tools、Gambatte/libretro、zlib、paramiko 等）遵循其各自许可证。

---

## 10. 参考资料

官方与公开资料：

1. SEGA 官方发售概要（尺寸/屏幕/声音/供电）：<https://www.sega.jp/topics/detail/200604_1/>
2. SEGA 官方规格页：<https://www.sega.jp/ggmicro/outline.html>
3. SEGA 红色版收录作品：<https://www.sega.jp/topics/detail/200702_1/>
4. 拆机、芯片与 FEL 按键记录（honeylab）：<https://honeylab.hatenablog.jp/entry/2020/10/06/162200>
5. F1C100s 启动介质与 FEL 模式说明：<https://aijishu.com/a/1060000000385456>
6. 司徒 Game Gear Micro 开源研究：<https://whycan.com/t_7909.html>
7. 早期社区破解讨论（Team Mupung/GGMCFW/Gamp）：<https://www.resetera.com/threads/the-game-gear-micro-has-finally-been-hacked.520299/>

软件与工具：

8. sunxi-tools（`sunxi-fel`）：<https://github.com/linux-sunxi/sunxi-tools>
9. U-Boot 官方 Allwinner/FEL 说明（FEL 枚举 `1f3a:efe8`、`sunxi-fel uboot`）：<https://docs.u-boot.org/en/v2022.07/board/allwinner/sunxi.html>
10. 司徒开源代码与发布（GGM Linux/按键测试/引导研究）：<https://github.com/steward-fu/ggm/releases>
11. GAME Watch 开发访谈（M2 定制模拟器与功耗优化）：<https://game.watch.impress.co.jp/docs/interview/1277947.html>
12. Gambatte libretro 核心：<https://github.com/libretro/gambatte-libretro>
13. 开源按键测试 ROM：<https://github.com/bbbbbr/gameboy_button_test>

本仓库文档：

- [`刷机指南-FLASH.md`](刷机指南-FLASH.md)：备份、FEL、recovery、推送、回滚与 FAQ。
- [`FEL连接与刷机SOP.md`](FEL连接与刷机SOP.md)：本机实测连接细节与历史地址。
- [`CONFIGURATION.md`](CONFIGURATION.md)：键位、SELECT、即时存档、声音、画面与全部配置项。
- [`BUILD-WSL.md`](BUILD-WSL.md)：WSL 交叉编译环境。
- [`当前状态-STATUS.md`](当前状态-STATUS.md)：最新设备哈希、备份、分支与待办。
- [`../CHANGELOG.md`](../CHANGELOG.md)：版本变更记录。
