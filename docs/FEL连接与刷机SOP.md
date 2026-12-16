# FEL 连接与刷机 SOP（Game Gear Micro / F1C100s）

> 2026-12-15 按真机实测整理。**本机所有文件读写、备份、推送都走 FEL 内存引导的恢复系统**；正常开机没有可用 SSH/RNDIS。
> 接手智能体：先自己跑第 1 步判断模式，**不要一上来就让用户切换模式**；只有确实需要写 NAND 而设备不在 FEL 时，才请用户做一次第 0 步物理动作。

---

## 0. 让设备进入 FEL（唯一需要用户做的物理动作）

1. 拔掉 USB / 断电，让机器完全关机。
2. **用卡针按住电池仓附近的 FEL 小孔（不松手）**。
3. 保持按住的同时插入 USB 上电，约 1~2 秒后松开。
4. 此时屏幕可能不亮（正常，FEL 是芯片 ROM 下载模式，不跑系统）。

> 用户能做的只有这个动作，且每次都是它。不要要求用户在"恢复模式 / FEL / 正常系统"之间手动选菜单；模式由助手用第 1 步命令自行判定。
> 若引导过程被打断或停在半启动（RNDIS 不起、FEL 也不列），让用户**拔线断电等几秒，再重做一次**即可。

## 1. 自检是否已在 FEL（Windows，无需管理员）

项目根：`C:\Users\dengt\Documents\ChatGPT\gamegaer micro 刷机`

```powershell
cd "C:\Users\dengt\Documents\ChatGPT\gamegaer micro 刷机"
& "tools\GGMCFW-archive\bin\bootkit\sunxi-fel.exe" -l
```

- 在 FEL：输出类似 `USB device 003:002   Allwinner F1C100s`（总线/设备号每次会变，正常）。
- 无输出/报错：当前不是 FEL（可能是正常开机或没连好）。先看第 4 步 RNDIS/SSH，不要反复软复位。

## 2. 引导安全恢复系统（不会格式化 NAND）

```powershell
cd tools
cmd /c "fel_boot_safe.bat < nul"
cd ..
```

- 脚本依次加载 SPL/u-boot/内核/`recovery-safe.uboot`（约 5120 KB，335 KB/s，15 秒左右），结尾打印
  `Device should come up on 169.254.215.100 with SSH root (empty password).`
- 镜像：`tools/recovery-safe.uboot`（SHA256 前 20 位 `1E3D3D38E528A8CC4C17`，bootkit 目录内有副本；bat 已用文件名直接引用，2026-12-14 修好相对路径）。
- **禁止使用** `recovery_rootfs.squashfs.uboot`（SHA 前 20 `4FE7917B3AC706D28B71`）：其 fs-setup 会对未知标签分区执行 mkfs。

## 3. 等待 SSH 并执行命令

```powershell
python tools/wait_device.py
# 出现 "SSH is up on 169.254.215.100:22 (local 169.254.x.x)" 即可
```

- 设备固定地址 `169.254.215.100:22`，**root 空密码，auth_none**（paramiko `Transport.auth_none("root")`）。
- Windows 侧 RNDIS 网卡是 APIPA 动态地址（2026-12-15 白天实测为 `169.254.110.153`，历史还出现过 `169.254.97.174`、`169.254.3.190`、`169.254.71.58`，当晚另一次为 `169.254.248.227`）。
  **不要写死本机 IP/网卡号**；`tools/devsh.py`、`wait_device.py` 会自动在“RNDIS/Remote NDIS”网卡上发现 `169.254.*` 地址。

远程执行（整条设备端 shell 用**单引号**包住，避免 PowerShell 吞 `$变量`）：

```powershell
python tools/devsh.py 'uname -a; cat /proc/mtd; ls -l /dev/nande'
```

## 4. 挂载 NAND 分区

FEL 恢复系统**默认不挂载 NAND**，`/dev/nande` 是 25 MB ext4（正常系统内挂在 `/mnt/UDISK/system`，同一分区）。

```sh
# 只读核对（推荐先做）
mkdir -p /tmp/ggm-e
mount -t ext4 -o ro,noload /dev/nande /tmp/ggm-e
sha256sum /tmp/ggm-e/retro/gbapp_arm
umount /tmp/ggm-e

# 需要写入时改成读写
mount -t ext4 /dev/nande /tmp/ggm-e
# ...mv/push/chmod...
sync
umount /tmp/ggm-e      # 收尾必须 sync + umount
```

PowerShell 一行版：

```powershell
python tools/devsh.py 'mkdir -p /tmp/ggm-e; mount -t ext4 -o ro,noload /dev/nande /tmp/ggm-e && sha256sum /tmp/ggm-e/retro/gbapp_arm; umount /tmp/ggm-e'
```

## 5. 写前必备份（整分区，约 40 秒）

**先 umount**，再拉取（26214400 字节，脚本自动双向 SHA 校验并生成 manifest）：

```powershell
python tools/devsh.py 'sync; umount /tmp/ggm-e'
python tools/backup_nande.py <英文label，如 wheel-pre>
# 产物：backups/retro-<label>-<时间戳>/nande.img
```

回滚：

```powershell
python tools/write_app_patch.py --restore backups/retro-<label>-<时间戳>
```

## 6. 推送二进制 / 文件

```powershell
# 1) 旧文件先在设备内改名留档（不要 rm）
python tools/devsh.py 'mount -t ext4 /dev/nande /tmp/ggm-e; mkdir -p /tmp/ggm-e/retro/rollback; mv /tmp/ggm-e/retro/gbapp_arm /tmp/ggm-e/retro/rollback/gbapp_<旧sha前8位>'

# 2) 分块推送（自动回读大小+SHA）
python tools/push_chunk.py prepared\gbapp_wheel_arm /tmp/ggm-e/retro/gbapp_arm

# 3) 补可执行权限（推送后常是 600）、sync、最终 SHA 核对、卸载
python tools/devsh.py 'chmod 755 /tmp/ggm-e/retro/gbapp_arm; sync; sha256sum /tmp/ggm-e/retro/gbapp_arm; umount /tmp/ggm-e && echo DONE'
```

- 单文件拉回：`python tools/pull_file.py <设备路径> <本地路径>`。
- 设备空间紧张时，旧二进制可 `mv` 到 `/tmp`（tmpfs，**重启丢失**）临时腾位，但永久留档以整分区镜像 + `retro/rollback/` 为准；**禁止直接删除用户文件**。

## 7. 回到正常系统验证（需要用户物理重启）

- FEL 下 `reboot` 常被阻断，且可能重新进 FEL；**让用户拔电后正常开机（这次不按小孔）**。
- 正常启动：原厂 app 点亮 → wrapper `/app` 驻留约 10 秒（`retro/boot.delay`）→ 自动进自制菜单；10 秒内有按键的处理尚待实现（见 STATUS #30）。
- 正常系统 USB 枚举为手柄 HID（`VID_1F3A PID_EFE8`）或 Android 复合设备（`VID_18D1 PID_0001`），**默认没有 RNDIS/22 端口**；所以“真机听声音/看画面”只能由用户确认，取文件则再回 FEL。
- 自制日志在 NAND `retro/log.txt`（正常系统路径 `/mnt/UDISK/system/retro/log.txt`）；需要时回 FEL 挂载拉取。

---

## 8. 2026-12-15 本次连通与落位记录（实测）

- 用户“按住小孔 + 插线”后，`sunxi-fel -l` 直接列出 `Allwinner F1C100s`（无需重装驱动）。
- `fel_boot_safe.bat` 下载 `recovery-safe.uboot` 5120 KB，约 15 s；`wait_device.py` 得本机 `169.254.110.153 -> 169.254.215.100`。
- 写 v2 前只读核对现役 `gbapp_arm = 25174ef8…`（#29 调色件），空间约 6.5 MB 空闲。
- 备份 `backups/retro-stocknomix-pre-20261215-081148/nande.img`，分区 SHA `11240c8aaaa22829c074d78b7192b784ca0ba596108913069ab83ef143cb60fb`。
- 旧件移到设备 `retro/rollback/gbapp_palettefix-25174ef8`；推送 `gbapp_stocknomix_arm`（SHA `31c71d14…`），`chmod 755`、回读一致、sync、umount。
- 用户正常冷启动后确认：**GB/GBC 喇叭和耳机都出声**（v2 STOCK_NOMIX，完全不碰 ALSA mixer）；遗留音量偏小、滚轮不控音量，由 v3 软件音量+tp_adc 轮询处理。

## 9. 常见误判（勿重复）

- “RNDIS 没拿到 IP”先确认是不是还没跑 `fel_boot_safe.bat`（纯 FEL 阶段本来就没有网卡）。
- FEL 恢复系统里 `/proc/asound/card0/pcmC0D0p/` 可能没有 `status` 文件、DAPM bias 为 Off；这是恢复环境无原厂活树的正常现象，不代表 PCM 打不开（DAC 计数/writei 成功即可证明数字通路）。
- 设备 busybox 能力有限：`od` 不支持 `-A`，无 `python/readelf/file`；二进制分析在 Windows/VM 做，设备端只用基础 shell。
- 不要在未确认 FEL 时反复让用户换模式；先 `sunxi-fel -l`，再查 RNDIS/22，再决定是否需要请用户重新按住小孔插线。
