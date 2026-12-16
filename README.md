# Game Gear Micro 自制 GB/GBC 模拟器与刷机工具链

在红色版 **SEGA Game Gear Micro**（全志 F1C100s / sun3iw1p1，Linux 3.10.65，ARMv5TE，musl 静态用户态）上运行的自研 framebuffer 菜单 + libretro 模拟器前端，以及配套的 FEL 刷机、备份、ROM 打包和设备运维脚本。

> **当前 master（2026-12-16）：即时存档已真机存读验证（提交 `7c492f6`，试验二进制 `964db779…`，尚未单独发 Release）。**
> 最新 Release 为 **v0.10.0**（SELECT 短按 chord，二进制 `ff19d616…`）；声音验收基线为 v0.9.0 `aa6c702d…`。
> **刷机 / 更新 / 回滚请看 [`docs/刷机指南-FLASH.md`](docs/刷机指南-FLASH.md)。**

---

## 1. 现状与范围

| 平台 | 状态 | 说明 |
| --- | --- | --- |
| **GB / GBC** | ✅ 主线，可玩 | 声音、软件音量滚轮、画面 fit/1:1、外框、调色盘菜单、存档均已落地或部分落地 |
| **FC（NES）** | ⏸ 冻结，仅保留 2 个 ROM | 马里奥 + 魂斗罗；标题/菜单切换慢、nesapp 未移植声音方案，暂不投入 |
| **MD / SMS** | ❌ 已移除 | 缩放/兼容/性能不理想，ROM 与核心不再随包维护 |

设备 NAND 空间紧张（约 23MB 分区，给存档留余量），不常用 ROM 与旧二进制一律留本地备份、不长期占用设备。

### 已完成能力

- 自研图形菜单（按键音、游戏列表、设置页），`names.txt` 驱动显示名。
- GB/GBC 核心使用 [Gambatte](https://github.com/libretro/gambatte-libretro)（libretro 接口，预编译目标文件链接）。
- 画面：`view=fit` 自动适配居中 / `view=100` 原始 1:1；外框 `border=on/off`；菜单可视化写入 `retro.cfg`，不是刷机写死。
- GB 调色：GRAY / GREEN / AUTO / CUSTOM 等档位，菜单实时切换（#29 链路已通，色值仍在对照官方 `.pal` 微调）。
- **声音（关键）**：见下文「音频方案与坑」。
- 开机引导：`/app` 包装脚本 + `boot.delay`（当前 10 秒窗口），窗口内无按键才进入自制菜单；按键旁路检测（C 版 bootshim）为待办。
- FEL recovery 下整分区备份、存档单独备份、增量推送、回读 SHA 校验、旧二进制先拉回本地再清理。

### 界面预览

以下为设备 `/dev/fb0` framebuffer 的原始导出（自研菜单直接绘制，无桌面环境）：

<p align="center">
  <img src="docs/images/menu-list-gb.png" width="300" alt="RETRO STATION 游戏列表，GB 游戏选中">
  <img src="docs/images/menu-list-fc.png" width="300" alt="RETRO STATION 游戏列表，FC 分组">
</p>

> 早期多平台列表截图；当前版本已聚焦 GB/GBC（FC 仅保留少量游戏，MD/SMS 已移除）。更多实机照片待补充。

---

## 2. 目录结构

```
gbsrc/retro/            自研前端 retroapp.c、菜单/输入/音频/视频/配置，及各构建脚本
  build_wheel.sh        当前声音+滚轮版本的构建脚本（STOCK_ALIGN + STOCK_NOMIX）
  build_cores.sh        全功能核心构建（不带 STOCK 宏）
  build_stocknomix.sh   仅“不碰 mixer”出声验证版
tools/                  Windows 侧通过 FEL/RNDIS/SSH 运维设备的 Python/Batch 脚本
  fel_boot_safe.bat     【Windows】安全引导到 FEL recovery（在 tools 目录内执行）
  wait_device.py        等待设备 RNDIS+SSH 上线
  devsh.py              远程执行 shell
  backup_nande.py       整分区备份
  write_app_patch.py    推送/回滚应用二进制
  push_chunk.py / pull_file.py   分块上传 / 拉取文件
  stage_roms.py         ROM 校验、gzip、按 manifest 打包
  build_names.py / make_rom_tar.py
docs/                   全部过程文档、SOP、结项记录、声音排障与移交
deploy/                 设备侧配置/引导/命名模板（retro.cfg、names、app wrapper 等）
scripts/setup-wsl.sh    WSL 一键准备工具链+预编译依赖并构建
```

> 仓库**不包含** ROM 全集、NAND 镜像、备份、工具链、`*.o/*.a`、`prepared/` 历史二进制。
> 这些体积大或含版权/设备专有内容；构建依赖通过 Release 资产或脚本获取，见 `docs/BUILD-WSL.md`。

---

## 2.5 刷机与设备更新

先了解整机硬件、原厂/社区固件、FEL 启动链路与本项目架构，见
[`docs/GAME-GEAR-MICRO-完全介绍.md`](docs/GAME-GEAR-MICRO-完全介绍.md)。

通过 FEL + 安全恢复系统备份、推送 `gbapp_arm`/ROM/配置、校验与回滚的完整步骤，见
[`docs/刷机指南-FLASH.md`](docs/刷机指南-FLASH.md)；键位、即时存档与 `retro.cfg` 见
[`docs/CONFIGURATION.md`](docs/CONFIGURATION.md)。

---

## 3. 快速开始（WSL2 / Ubuntu）

已在 **WSL2 Ubuntu 26.04** 验证（默认 root，`/` 充足空间，可访问 GitHub 与 musl.cc）。

```bash
# 进入克隆后的仓库根目录
bash scripts/setup-wsl.sh
```

脚本会：

1. 安装 `build-essential curl xz-utils ca-certificates`（缺失时）；
2. 从 <https://musl.cc/arm-linux-musleabi-cross.tgz> 下载并解压 GCC 11.2.1 / musl 软浮点工具链；
3. 下载预编译依赖包（`build/libasound.a`、`build/libz.a`、`out/arm-gb/*.o`、Gambatte 公共头与源码）；
4. 执行 `LC_ALL=C bash gbsrc/retro/build_wheel.sh`。

成功产物：

```
out/gbapp_wheel_arm: ELF 32-bit LSB executable, ARM, EABI5, statically linked, stripped
```

手动构建：

```bash
LC_ALL=C bash gbsrc/retro/build_wheel.sh
```

> **关于构建哈希**：已真机验收的 `aa6c702d…` 由云端 VM 在 `en_US.UTF-8` 下链接；
> WSL 默认 `C.UTF-8` 因 glibc 对 `. - _ ..` 的排序不同，`ls *.o` 给出的目标文件链接顺序不同，
> 会得到 `8435cc13…`。两者编译器、sysroot（`libc.a/libm.a`）、自研 `zz_host_wheel.o`、
> 各 section 尺寸完全一致，差异仅为对象链接排列，运行等价。详见 `docs/BUILD-WSL.md`。
> 推送到设备的权威刷机件仍以 `aa6c702d…` 为准（`deploy/` 与 Release 资产）。

---

## 4. 刷机与连接（摘要）

完整步骤见 **[`docs/FEL连接与刷机SOP.md`](docs/FEL连接与刷机SOP.md)**。

- **进入 ROM FEL 的唯一物理动作**：设备关机状态下，**按住小孔（RECOVERY）再插 USB 线**。
  助手/脚本应先用 `sunxi-fel -l`、网卡地址、SSH 自行判断当前模式，不要反复要求用户在多个模式间切换。
- FEL 标识：`Allwinner F1C100s`。在 Windows `tools/` 目录执行 `fel_boot_safe.bat` 引导 recovery。
- recovery 启动后设备固定 `169.254.215.100:22`（root 空密码）；Windows RNDIS 本机地址为动态链路本地地址。
- FEL 下手动挂载 NAND：`mount -t ext4 /dev/nande /tmp/ggm-e`；收尾必须 `sync; umount`。
- 正常冷启动（不按小孔）默认没有 RNDIS/dropbear，SSH 只存在于 FEL recovery。
- 正常系统内分区挂载点为 `/mnt/UDISK/system`，自制目录为 `retro/`（存档在 `retro/save/`）。

**任何写入前的铁律**：

1. 先整分区备份（`backup_nande.py`，记录 SHA256 与时间戳目录）；
2. 存档 `retro/save/*.srm` 单独打包拉回；
3. 设备旧二进制/ROM 先 `pull` 到本地并双端 SHA 校验，再从设备移除（只移动/备份，不直接删除用户文件）；
4. 推送后在设备端回读 SHA、`chmod +x`、`sync`，再物理重启冒烟。

---

## 5. 配置：`retro.cfg`

设备路径 `retro/retro.cfg`，`key=value` 文本。当前验收版关键项：

```ini
audio=1
vol=52
view=fit          # fit=自动适配居中；100=原始 1:1（此时可配外框）
border=on         # on 显示外框，其它值（如 off）关闭
palette=auto      # GB 调色档；代码默认 disabled，可选值以菜单/retroapp.c 为准
btn1=B            # 代码默认 A/B，本机按真机键位覆盖为 1=B、2=A
btn2=A
dpad=normal
select=NONE       # 代码默认 STARTDIR；NONE 为设备实际配置
menurepeat=0      # 启动器侧键，由 menulauncher 解析

# —— 软件音量滚轮（v5 验收）——
wheel=1           # 启用音量轮线程
wheelauto=1       # 自动学习本次行程的 ADC min/max
adcinv=1          # 方向反转（本机物理方向需要）
boost=300         # 最大数字增益百分比（300 = 3x，带削波钳制）
# 可选手动标定：adcmin=.. adcmax=.. adcspan=80 adcpath=/sys/devices/soc/1c24800.tp_adc/value
```

运行期每秒覆盖写 `retro/wheel.txt`（`raw/lo/hi/span/ready/x/gq/inv/boost/auto`），FEL 拉取即可免重编标定方向与行程。

游戏列表 `retro/names.txt` 为 ASCII：

```text
roms/gbc/gbc_zelda_dx.gbc.gz=Zelda: Link's Awakening DX
roms/gb/gb_dkong.gb.gz=Donkey Kong
```

> 菜单不支持中文显示名；ROM 文件按 `roms/<gb|gbc|fc>/<ascii-slug>.<ext>.gz` 存放。

### 按键、SELECT 合成与退出组合

本机**没有物理 SELECT**，固件已实现长按组合合成：`STARTDIR`（代码默认，START+方向约 0.5 秒）、`START`、`BOTH`（BTN1+BTN2）三种手势；**当前设备 `select=NONE` 为关闭状态**，需要 SELECT 时改为 `select=STARTDIR` 后重进游戏。游戏内 `START + BTN2 + 上方向` 长按约 1.6 秒退出回列表（硬编码）。

完整键位、方向翻转、画面/边框/调色、音量滚轮等全部配置项见 **[`docs/CONFIGURATION.md`](docs/CONFIGURATION.md)**。

---

## 6. 音频方案与根因（重要，避免重走弯路）

这颗全志 BSP codec（Linux 3.10.65，`sunxi-codec-machine`）上：

- 自制第二客户端**打开 ALSA mixer 或写 mixer 音量控件，会使输出通路断电/静音**；
- 对齐原厂做法——**只打开 PCM 播放流，不碰任何 mixer 控件**（编译期宏 `STOCK_NOMIX`；因 wrapper 以 `envp=NULL` exec，运行时环境变量传不进，故用编译宏剔除 mixer 代码）——v2 起喇叭与耳机均出声；
- 音量不能走硬件 mixer，改为在 `audio_thread` 的 `writei` 前对 PCM 样本做**数字增益**；
- 音量滚轮是接在 TouchPanel ADC 分压脚上的电阻滚轮，轮询
  `/sys/devices/soc/1c24800.tp_adc/value`（与原厂同一节点，原厂在内核 DMA 中断里写 codec 音量寄存器）；
- v5 使用运行期自动量程学习 + 线性增益 + 方向反转 + 最大 300% 钳制，真机验收无破音、方向正确。

已验证的死路（详见 `docs/声音问题移交-20261215.md` 与 `docs/当前状态-STATUS.md`）：
全量 mixer 路由重写、`hw:0/1/2` 与 `default/plughw`、44.1/48/32k 与重采样、gpio128 功放脚、
`/dev/mem` 直写 codec（STRICT_DEVMEM 下读全 0）、FEL 下 DAPM 探针、直接跑司徒 uClibc/SDL 成品（musl 不兼容且空间不足）。

---

## 7. 文档索引

- [`docs/FEL连接与刷机SOP.md`](docs/FEL连接与刷机SOP.md)：进 FEL、引导、RNDIS、挂载、备份/推送/回滚/重启全流程与实测哈希。
- [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md)：物理键位、SELECT 合成手势、退出组合与全部 `retro.cfg` 配置项。
- [`docs/当前状态-STATUS.md`](docs/当前状态-STATUS.md)：接手第一文档，最新状态、版本哈希、备份位置、待办。
- [`docs/声音问题移交-20261215.md`](docs/声音问题移交-20261215.md)：音频排障全记录（部分结论已被 STATUS 顶部与 v2→v5 时间线取代）。
- [`docs/BUILD-WSL.md`](docs/BUILD-WSL.md)：WSL 环境、依赖包、locale/哈希说明、常见问题。
- [`CHANGELOG.md`](CHANGELOG.md)：里程碑变更记录。
- 其余 `docs/`：显示适配、边框、调色、ROM 分组、开机恢复、早期基线等历史结项报告。

---

## 8. 待办（Roadmap）

- GB 调色板色值与官方 `.pal` 精确对齐（#29 链路已通，颜色待校准）。
- 开机 10 秒窗口内按键留在原厂菜单的 C 版检测（#30 / #18），缩短“原厂 → 自制”等待。
- SELECT 可视化配置（#13）：合成机制已具备（`STARTDIR/START/BOTH`），当前设备 `select=NONE`，待加入机内设置菜单并扩展更多组合；GB/GBC 即时存档（#23）。
- 正常系统内 RNDIS + dropbear 取证通道（#19，注意 USB gadget 要在 kill 原厂 app 之后再配置）。
- 构建脚本固定 `LC_ALL=C` + 显式 `sort`，消除跨 glibc 链接顺序差异（随下一次功能件上机验证）。
- WSL 产物经 `/mnt/c` 交 Windows 工具推送；后续可评估 USB 透传后 WSL 直连设备。

---

## 9. 第三方、版权与免责

- GB/GBC 模拟核心来自 [Gambatte / libretro](https://github.com/libretro/gambatte-libretro)（GPLv2 等其自带许可）；链接产物遵循对应许可。
- 交叉工具链来自 [musl.cc](https://musl.cc)；内核/固件相关代码与二进制版权归原权利人。
- 司徒 `steward-fu/ggm` 方案仅作技术调研参考（其 TF 卡/飞线硬件改造未采用）。
- **仓库不分发任何游戏 ROM、BIOS、原厂固件或 NAND 镜像**；请仅使用你合法持有/备份的内容。
- 刷机、写 NAND、拆机/飞线均有变砖与数据丢失风险；所有操作前自行完整备份，风险自负。本项目仅用于个人学习与互操作研究。
