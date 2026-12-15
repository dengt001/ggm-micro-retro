# 设备部署模板

本目录是推送到设备 `retro/` 目录的**文本模板与命名示例**，不含 ROM 与二进制。
完整刷机/挂载/备份/回滚流程见 `../docs/FEL连接与刷机SOP.md`。

## 文件

| 文件 | 设备位置（相对 system 分区） | 说明 |
| --- | --- | --- |
| `retro.cfg` | `retro/retro.cfg` | 早期真机配置样本（画面/按键等）；音量键见 `cfg_add_wheel.txt`，最终以设备回读为准 |
| `boot.delay` | `retro/boot.delay` | 开机进入自制前的等待秒数（当前 10） |
| `app_boot.sh` | 根分区 `/app`（包装脚本） | 现役固定延迟引导 wrapper 参考 |
| `app_boot_sshprobe.sh` | `/app` 的 SSH 探针变体 | 取证用包装脚本，非正常启动版本 |
| `names.txt` / `names_device.txt` | `retro/names.txt` | 游戏列表示例与较早的设备回读副本（ASCII 显示名） |
| `names_add_gbc.txt` | 追加片段 | 2026-12-15 新增 GBC 命名行 |
| `cfg_add_wheel.txt` | 追加片段 | 音量轮相关配置键 |
| `rom_manifest.tsv` / `manifest-gbc-new.txt` | 仅 PC 侧 | `tools/stage_roms.py` 的打包清单（TAB 分隔） |

> 设备上的真实 `names.txt`（41 行）与 `retro.cfg`（20 行）以最后一次 FEL 回读为准；
> 本目录的 `names_device.txt` 是较早的 34 行副本，仅作格式参考。

## `names.txt` 格式

```text
roms/<group>/<ascii-slug>.<ext>.gz=ASCII Display Name
```

- `group` 为 `gb` / `gbc` / `fc`；ROM 以 gzip 存放（mtime 归一化）。
- 菜单字体不含中文字形，显示名必须为 ASCII；中文仅保留在 PC 侧 manifest。
- 空行会被部分解析逻辑误判，追加后需清理末尾空行。

## 按键

前端固定映射（可在 `retro.cfg` 调整的部分以源码解析为准）：

- `btn1=B`、`btn2=A`（硬件键位与常见标注相反，已按真机极性校正）。
- `start=START`、方向键 `dpad=normal`、`select=NONE`。

## 存档

- 电池存档/即时存档位于 `retro/save/*.srm`（Gambatte）等。
- 任何分区写入前，先把 `retro/save/` 整体打包拉回 PC；不要在未备份时清理该目录。

## 推送后

1. `chmod 755` 新二进制与脚本；
2. `sync`；
3. `umount` 后物理重启（正常冷启动，不按小孔）；
4. 真机冒烟：进菜单、进 GB/GBC 游戏、方向/A/B/START、音量滚轮全程、退出回菜单。
