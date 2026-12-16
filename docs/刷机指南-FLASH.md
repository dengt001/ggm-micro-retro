# 刷机 / 更新指南（Game Gear Micro 自制 GB/GBC 环境）

本指南面向“拿到源码或二进制包、想把自制模拟器放进红色版 SEGA Game Gear Micro（全志 F1C100s）”的人，覆盖**通过 FEL 引导安全恢复系统、备份、增量替换 `retro/` 程序与资源、回滚**的完整流程。

> 适用机型：红色版 Game Gear Micro，主控 Allwinner F1C100s（sun3iw1p1），NAND 上有一个约 25MB 的 ext4 用户分区（正常系统挂载为 `/mnt/UDISK/system`，恢复系统中为 `/dev/nande`）。
>
> **风险自负**：FEL/恢复镜像使用不当、或运行会自动格式化的原厂恢复流程，可能清空 NAND。务必先做第 3 步备份。本项目不提供任何游戏 ROM，ROM 与原厂固件版权归原权利人所有，请仅在合法拥有的设备与游戏范围内操作。

---

## 0. 最快路径：机器已经跑过本自制系统，只更新主程序

如果你的机器开机后会进入自制菜单（或有约 10 秒引导窗口），只是想更新 `gbapp_arm`，流程很短：

1. 关机，按住 FEL 小孔插 USB，进入 FEL（第 4 节）。
2. 引导安全恢复系统并等待 SSH（第 5 节）。
3. 挂载、备份旧程序、推送新程序、校验、卸载（第 6、7 节）。
4. 拔线后**不按小孔**正常开机验证（第 8 节）。

下面是完整说明与首次准备。

---

## 1. 需要准备的东西

### 1.1 硬件与系统

- 一台 Windows 10/11 电脑（本项目脚本按 Windows + Python 3 编写；Linux/macOS 可用等价的 `sunxi-fel` 与 SSH 命令手动完成）。
- 一根**能传数据**的 USB 线（不是纯充电线），尽量直连主机 USB 口，少用 Hub。
- 卡针 / 细物，用于按住机内 FEL 小孔。
- 约 100MB 临时磁盘空间（备份分区镜像与工具）。

### 1.2 软件与文件

| 文件 / 目录 | 是否在本 Git 仓库 | 说明 |
| --- | --- | --- |
| `tools/*.py`、`tools/fel_boot_safe.bat` | ✅ 已包含 | FEL 引导、等待设备、远程执行、分块推送/拉取、分区备份等脚本 |
| `deploy/` | ✅ 已包含 | `retro.cfg`、`names.txt`、引导 wrapper 等文本模板 |
| `gbsrc/`、`docs/` | ✅ 已包含 | 源码、构建与排障文档 |
| 应用二进制 `gbapp_arm` | ⚠️ 部分在 Release | 稳定版见 [Releases](https://github.com/dengt001/ggm-micro-retro/releases)；**master 上的即时存档等新提交可能尚未发 Release**，需按 [`BUILD-WSL.md`](BUILD-WSL.md) 自行构建 |
| FEL 底层文件：`sunxi-fel(.exe)`、`sunxi-spl.bin`、`u-boot-sun3iw1p1_memboot.bin`、`dram_para.bin`、`env_blob.bin`、`devicetree.dtb`、`soc-cfg.bin`、`uImage` | ❌ 未入库 | 体积/厂商来源原因被 `.gitignore` 排除；来自对应机型的厂商升级/救援包（如 `GGMCFW` 包），见第 2 节 |
| `recovery-safe.uboot`（约 5MB） | ❌ 未入库 | **安全恢复根文件系统**：不自动挂载/格式化 NAND，仅提供 SSH 与基础工具。需自行构建或从维护者发布的刷机工具包获取，见第 2 节 |
| 游戏 ROM、整分区镜像、`save/` 存档、工具链与 `*.a/*.o` | ❌ 不入库 | 版权、体积或隐私原因；自行备份与准备 |

Python 依赖（仅 `paramiko`）：

```powershell
python -m pip install paramiko
# 若系统有多个 Python，且 python 指向的环境没有 paramiko，可用：
py -3 -m pip install paramiko
```

> 本仓库脚本默认用 `python`。下文示例若你的环境需要 `py -3`，把 `python` 替换为 `py -3` 即可。

### 1.3 关于“刷机工具包”的说明

`fel_boot_safe.bat` 会切换到 `tools\GGMCFW-archive\bin\bootkit\` 目录，并从该目录依次加载上述底层文件与 `recovery-safe.uboot`。因此一种可用的目录布局是：

```text
<项目根>/
  tools/
    fel_boot_safe.bat
    wait_device.py
    devsh.py
    push_chunk.py
    pull_file.py
    backup_nande.py
    GGMCFW-archive/bin/bootkit/
      sunxi-fel.exe
      sunxi-spl.bin
      u-boot-sun3iw1p1_memboot.bin
      dram_para.bin
      env_blob.bin
      devicetree.dtb
      soc-cfg.bin
      uImage
      recovery-safe.uboot      # 安全 recovery（本项目使用的版本）
```

已验证的安全恢复镜像指纹（便于核对你拿到的文件是否一致）：

- `recovery-safe.uboot`：5,120,064 字节，SHA256 前 20 位 `1e3d3d38e528a8cc4c17`（完整值请在本地用 `Get-FileHash` / `sha256sum` 计算并与发布说明比对）。
- **不要使用** `recovery_rootfs.squashfs.uboot`：其启动脚本会对“未知标签”的 NAND 分区执行 `mkfs.ext4`，可能清空数据。`fel_boot_safe.bat` 固定加载的是 safe 版本。

底层 FEL 工具是开源的 [sunxi-tools](https://github.com/linux-sunxi/sunxi-tools)（`sunxi-fel`）的 Windows 构建；SPL/U-Boot/内核/dtb 等需与本机型（F1C100s / GGM Micro）匹配，**不要拿其他全志机型的文件混用**。

---

## 2. 首次准备：脚本、引导文件与下载来源

### 2.1 本项目可直接下载的部分

- 源码与全部文本脚本：本仓库 `gbsrc/`、`deploy/`、`tools/*.py`、`tools/fel_boot_safe.bat`。
- 不想克隆仓库时，可在 **v0.10.0 Release** 下载纯脚本包（仅 Python/Bat 与说明，约 10 KB，**不含**任何引导二进制、固件或 ROM）：
  - <https://github.com/dengt001/ggm-micro-retro/releases/download/v0.10.0/ggm-flash-scripts_20261216.zip>
  - SHA256：`6669d367123f6d754d91f68e39e70f501e92ac8497b1a81ad665b169e68fd2bf`
  - 解压得到 `wait_device.py`、`devsh.py`、`push_chunk.py`、`pull_file.py`、`backup_nande.py`、`write_app_patch.py`、`fel_boot_safe.bat` 与说明；再按第 1.3 节自行建立 `GGMCFW-archive/bin/bootkit/` 目录，并 `pip install paramiko`。
- 稳定模拟器二进制 `gbapp_wheel_*_arm` 也在同一 Release 页面；master 上的新功能（如即时存档）可能尚未发 Release，需按 [`BUILD-WSL.md`](BUILD-WSL.md) 自行构建。

### 2.2 需要自行获取、本项目不分发的部分

| 组件 | 建议来源 | 说明 |
| --- | --- | --- |
| `sunxi-fel` | 开源 [sunxi-tools](https://github.com/linux-sunxi/sunxi-tools)；FEL 协议与 `sunxi-fel uboot` 用法见 [U-Boot 官方 FEL 文档](https://docs.u-boot.org/en/v2022.07/board/allwinner/sunxi.html) | GPL 开源；可用发行版包或自行编译的 Windows 构建，记录版本与校验值 |
| SPL/U-Boot、`uImage`、`devicetree.dtb`、`soc-cfg.bin`、`dram_para.bin`、`env_blob.bin` 等 | 与本机匹配的厂商升级/救援包；或已公开的同机型开源移植，如司徒 [`steward-fu/ggm`](https://github.com/steward-fu/ggm/releases) 与其[研究帖](https://whycan.com/t_7909.html) | 必须匹配 F1C100s/sun3iw1p1、内存与屏参，不要混用其他全志机型；开源仓库发布的整卡镜像也不等同于上述零散 bootkit 文件 |
| 原厂 `app`/`assets.bin`/`DATE*`、GGMCFW 安装器、`recovery_rootfs` 等 | 你合法持有设备对应的原厂升级程序/固件包，或刷机前对本机分区的完整备份 | 版权与来源不明，本项目不提供下载，也无法核验第三方包签名；早期社区工具可参考 [Team Mupung/GGMCFW/Gamp 讨论](https://www.resetera.com/threads/the-game-gear-micro-has-finally-been-hacked.520299/)，其中链接与文件需自行甄别 |
| `recovery-safe.uboot` | 用匹配的内核/设备树加“不自动 mkfs、启动 dropbear”的 initramfs 自行制作，或从自己的历史备份/可信救援环境提取 | 含厂商内核与根文件系统且与批次绑定，本仓库不直接分发成品；本机历史文件指纹见第 1.3 节，仅供你核对自有文件 |
| 游戏 ROM、封面、`save/` 存档 | 自行合法准备与备份 | 本项目不提供任何游戏 |

> **关于“下载地址”的诚实说明**：本项目历史工作目录中出现过 `20211118_TMP_GGMCFWv1.0.7z` 等第三方归档文件名，但那只是**本地文件名，不是可公开访问的下载地址**；目前没有可核验的 GGMCFW 官方下载 URL，因此不在文档中编造链接。对自己最可靠的来源，永远是刷机前对本机 `nandd/nande/nandh` 等分区做的完整备份（见第 3 节）。

### 2.3 应用与资源

- 菜单程序 `menulauncher_arm`、FC 核心 `nesapp_arm`、边框素材、`retro.cfg`、`names.txt` 等：参考 `deploy/` 模板与历史部署包结构。
- ROM 自行准备为 `.gb/.gbc/.nes` 并可用 gzip 压缩（`.gz`），放到 `retro/roms/<gb|gbc|fc>/`；显示名由 `retro/names.txt` 映射。

> 若你拿到的是别人打包好的整机 `retro/` 目录 zip，通常只需按第 6、7 节把对应文件推送到 `/tmp/ggm-e/retro/`，不必动其他分区。

---

## 3. 写入前必备份（强烈建议）

恢复系统启动并挂载 NAND 后（挂载命令见第 6 节），至少备份三类数据。

### 3.1 整个用户分区镜像（约 25MB，最稳妥）

先确保分区已卸载，再用脚本通过 SSH 拉取整分区并做双向校验：

```powershell
# 在 tools 目录、recovery SSH 已就绪时执行
python devsh.py 'sync; umount /tmp/ggm-e'
python backup_nande.py my-pre-change-label
# 产物：backups/retro-my-pre-change-label-<时间戳>/nande.img
```

### 3.2 存档与配置（体积小，单独再备一份）

```powershell
# 挂载后，把 save 目录、配置、菜单名表拉回本地
python pull_file.py /tmp/ggm-e/retro/retro.cfg  .\backup\retro.cfg
python pull_file.py /tmp/ggm-e/retro/names.txt  .\backup\names.txt
# save/ 目录文件较多时，可先在设备上打包再拉取：
python devsh.py 'cd /tmp/ggm-e/retro && tar czf /tmp/save.tgz save'
python pull_file.py /tmp/save.tgz .\backup\save.tgz
```

### 3.3 旧二进制

替换 `gbapp_arm` 前，先拉回本地或在设备上改名留档（见第 7 节）。**不要直接删除旧文件**；NAND 空间不足时可把旧二进制移动到 recovery 的 `/tmp`（内存盘，重启丢失）临时腾位，但永久副本应在本地或整分区镜像中。

---

## 4. 进入 FEL 模式（唯一需要的物理动作）

1. 拔掉 USB / 断电，让机器完全关机。
2. 用卡针**按住电池仓附近的 FEL 小孔不松手**。
3. 保持按住的同时插入 USB 上电，约 1–2 秒后松开。
4. 此时屏幕可能不亮，属正常：FEL 是芯片 ROM 下载模式，不运行系统。

在电脑上自检（无需管理员）：

```powershell
cd <项目根>\tools\GGMCFW-archive\bin\bootkit
.\sunxi-fel.exe -l
```

- 成功：输出类似 `USB device 003:004   Allwinner F1C100s`（总线/设备号每次会变）。
- 无设备：换数据线/USB 口，确认不是纯充电线；必要时在设备管理器确认 FEL 驱动（全志 USB 下载设备）。若引导中途停住（RNDIS 不起、FEL 也不列），拔线断电几秒后重做一次小孔动作。

> 助手/脚本应先自行运行 `sunxi-fel -l` 与网络探测判断当前模式，而不是反复要求用户切换模式。

---

## 5. 引导安全恢复系统并连接 SSH

```powershell
cd <项目根>\tools
cmd /c "fel_boot_safe.bat < nul"
```

脚本依次加载 SPL、U-Boot、内核、dtb 与 `recovery-safe.uboot`（约 5MB，数百 KB/s，十几秒）。结尾提示设备将出现在 `169.254.215.100`。

等待 RNDIS 网卡拿到链路本地地址并开放 SSH：

```powershell
python wait_device.py
# 输出示例：
# RNDIS adapter address: 169.254.126.142
# SSH is up on 169.254.215.100:22 (local 169.254.x.x)
```

- 设备固定地址 `169.254.215.100:22`，**root 空密码**。
- 本机 RNDIS 地址是 APIPA 动态分配的 `169.254.*`，**不要写死**；`wait_device.py`、`devsh.py` 会自动在 RNDIS/Remote NDIS 网卡上发现。
- 脚本使用 paramiko 的 `auth_none("root")`；若用其他 SSH 客户端，用户名 `root`、密码留空。

远程执行命令：

```powershell
python devsh.py 'uname -a; ls -l /dev/nande'
```

---

## 6. 挂载 NAND、检查空间

恢复系统默认**不挂载** NAND。先只读核对，再按需读写挂载：

```powershell
# 只读核对
python devsh.py 'mkdir -p /tmp/ggm-e; mount -t ext4 -o ro,noload /dev/nande /tmp/ggm-e && sha256sum /tmp/ggm-e/retro/gbapp_arm; umount /tmp/ggm-e'

# 需要写入时改为读写
python devsh.py 'mkdir -p /tmp/ggm-e; mount -t ext4 /dev/nande /tmp/ggm-e && echo MOUNTED; df -k /tmp/ggm-e | tail -1; ls -l /tmp/ggm-e/retro'
```

设备自制目录结构（用户分区内）：

```text
retro/
  gbapp_arm          GB/GBC 主模拟器（本指南更新对象）
  menulauncher_arm   图形菜单
  nesapp_arm         FC 核心（如保留）
  retro.cfg          配置（键位/声音/画面/即时存档等）
  names.txt          ROM 显示名映射
  boot.delay         开机引导窗口秒数（当前 10）
  roms/gb|gbc|fc/    .gb/.gbc/.nes 或 .gz
  save/*.srm         电池存档
  save/*.state       即时存档（master 新功能，单槽）
  rollback/          设备侧旧版本留档
  log.txt、wheel.txt 运行日志/音量标定
```

**空间注意**：该分区仅约 23MB，常用余量可能只有 1–3MB。推送更大的新二进制前，先用 `df` 确认；不要在同一分区同时保留两份约 1.7MB 的程序。可先把旧程序拉回本地（第 3.3 节），或移动到 `/tmp` 临时腾位。

---

## 7. 推送文件、校验、卸载

以更新 `gbapp_arm` 为例（本地文件按实际 Release/构建产物路径替换）：

```powershell
cd <项目根>\tools

# 1) 旧程序：拉回本地留档（推荐），或在设备内改名到 rollback/
python pull_file.py /tmp/ggm-e/retro/gbapp_arm `
  ..\backup\gbapp_old.sha前8位

# 空间紧张时可移动到内存盘腾位（重启后消失，确保本地已有副本）：
python devsh.py 'mv /tmp/ggm-e/retro/gbapp_arm /tmp/gbapp_old_pre_update'

# 2) 分块推送，脚本会回读大小与 SHA256 并自动 chmod +x
python push_chunk.py `
  ..\..\prepared\gbapp_arm `
  /tmp/ggm-e/retro/gbapp_arm

# 3) 显式权限、sync、最终哈希核对、卸载
python devsh.py 'chmod 755 /tmp/ggm-e/retro/gbapp_arm; sync; sha256sum /tmp/ggm-e/retro/gbapp_arm; cd /; umount /tmp/ggm-e && echo UMOUNTED_OK'
```

`push_chunk.py` 成功时会打印 `[ok] hash match`。若哈希/大小不符，**不要重启进入正常系统**，重新推送；旧版本仍在本地或 `/tmp`。

推送配置、ROM、`names.txt` 等小文件流程相同：先备份原文件，再 `push_chunk.py` 到对应路径，最后 `sync; umount`。

---

## 8. 回到正常系统验证

1. FEL 下的 `reboot` 常被阻断或重新进入 FEL。**直接拔线/断电，然后不按小孔正常开机**。
2. 原厂 app 点亮后，引导 wrapper 驻留约 `boot.delay`（当前 10 秒），无按键干预后进入自制菜单。
3. 冒烟顺序：
   - 菜单能列出游戏、方向/确认键正常；
   - 进一个 GB/GBC 游戏不闪退、画面比例与声音/音量滚轮正常；
   - 验证目标功能（例如即时存档：`START + 1键(B) + 下` 存、`START + 1键(B) + 上` 读，见 [`CONFIGURATION.md`](CONFIGURATION.md) 第 3 节）。
4. 若异常，回 FEL 挂载分区拉取 `retro/log.txt`：

```powershell
python devsh.py 'mkdir -p /tmp/ggm-e; mount -t ext4 -o ro,noload /dev/nande /tmp/ggm-e; tail -100 /tmp/ggm-e/retro/log.txt; umount /tmp/ggm-e'
```

---

## 9. 回滚

- **单程序回滚**：把第 3 节备份的旧 `gbapp` 用 `push_chunk.py` 推回、`chmod 755`、`sync`、卸载、正常重启。
- **整分区回滚**：

```powershell
python write_app_patch.py --restore backups\retro-<label>-<时间戳>
```

- 配置回滚：把备份的 `retro.cfg` / `names.txt` 推回原路径后重启游戏。
- `save/` 存档通常不受程序替换影响；但跨大版本核心后建议保留 `.srm` 与 `.state` 备份。即时存档 `.state` 与核心版本绑定，尺寸不符时会被拒绝（红条/日志 `size mismatch`），不会影响 `.srm` 电池档。

---

## 10. 常见问题

| 现象 | 排查 |
| --- | --- |
| `sunxi-fel -l` 无设备 | 换数据线/USB 口；确认 FEL 小孔动作与上电时序；设备管理器检查 FEL 驱动；拔电重试 |
| 引导后没有 RNDIS 网卡 / `wait_device.py` 超时 | 确认用的是 `recovery-safe.uboot` 且加载完成；Windows 可能把 RNDIS 识别为串口/未知设备，检查驱动；重试引导 |
| SSH 认证失败 | 必须是 root 空密码的 `auth_none`；不要用密码认证；确认连的是 `169.254.215.100` |
| 挂载失败 / 分区只读 | 确认 `/dev/nande` 是 ext4；异常卸载后先 `fsck.ext4`（恢复系统提供时）或用 `ro,noload` 抢救数据；不要运行会 mkfs 的原厂 recovery |
| 推送时报空间不足 | 先 `df`；拉回并移走旧二进制/多余 ROM；不要在小分区同时留多份大文件；清理的是自己的历史包，ROM 与存档先备份 |
| 推送后开机黑屏/闪退 | 回 FEL 核对 SHA 与权限（必须可执行）；拉 `log.txt`；按第 9 节回滚上一可用版本 |
| 正常开机没有 SSH/RNDIS | 正常系统默认是手柄 HID/Android 复合设备，未开 dropbear；需要文件操作时走 FEL 恢复系统（本指南） |
| 改了 `retro.cfg` 不生效 | 保存后退出并重新进入游戏，或重启自制 app；机内菜单修改会即时写回 |

---

## 11. 从源码构建应用二进制

见 [`BUILD-WSL.md`](BUILD-WSL.md)。简要：在 WSL2 Ubuntu 中准备 musl 交叉工具链与 `build/` 静态库后：

```bash
bash gbsrc/retro/build_wheel.sh
# 产物：out/gbapp_wheel_arm（ARMv5TE 静态链接 strip 二进制）
```

构建后按第 7 节推送。提交与版本哈希记录见 [`../CHANGELOG.md`](../CHANGELOG.md) 与 [`当前状态-STATUS.md`](当前状态-STATUS.md)。

---

## 12. 相关文档

- [`FEL连接与刷机SOP.md`](FEL连接与刷机SOP.md)：本机实测的 FEL/网络/挂载细节与历史地址。
- [`CONFIGURATION.md`](CONFIGURATION.md)：键位、SELECT 合成、即时存档、声音、画面与 `retro.cfg` 全部配置项。
- [`开机恢复与当前状态手册-20261212.md`](开机恢复与当前状态手册-20261212.md)、[`刷机成功记录与后续游戏.md`](刷机成功记录与后续游戏.md)：早期整机安装与引导 wrapper 记录。
- [`BUILD-WSL.md`](BUILD-WSL.md)：WSL 编译环境。

> 本指南是增量维护与救援流程的固化；首次整机分区/引导器安装涉及更多厂商分区与历史脚本，操作前请通读上述早期手册并完成整分区备份。
