# 按键、组合键与 `retro.cfg` 配置

本文以 v0.9.0 的 `gbsrc/retro/retroapp.c` 为准（`keymap_load()`、输入扫描与退出组合逻辑）。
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

## 2. SELECT 是“组合合成键”，不是没有做

因为没有物理 SELECT，固件用“**按住组合约 30 帧（约 0.5 秒）**”软件合成 SELECT；短按不会触发，避免和游戏内正常的 A+B 等同按冲突。

由 `select=` 选择触发手势：

| 取值 | 触发方式 | 备注 |
| --- | --- | --- |
| `STARTDIR`（也写作 `START+DIR`，**代码默认**） | 按住 **START + 任一方向键**约 0.5 秒 | 普通点按 START 仍是 START；不占用常用的 A+B，**推荐** |
| `START` | 按住 START 约 0.5 秒 | 合成 SELECT（START 通路同时存在，部分游戏可能有副作用） |
| `BOTH`（也写作 `AB`） | 同时按住 **BTN1 + BTN2** 约 0.5 秒 | 短按 A+B 不触发，避免误触 |
| `NONE` / `OFF` | 关闭 SELECT 合成 | **当前设备 `retro.cfg` 显式设为 `NONE`** |

> **现状结论**：SELECT 组合功能在代码里已实现（`STARTDIR/START/BOTH` 三种手势），
> 但当前设备配置是 `select=NONE`，所以真机上无法产生 SELECT。需要 SELECT 的游戏
> （例如部分宝可梦作品的菜单/登记操作）可在 FEL 挂载后把 `retro/retro.cfg` 改为
> `select=STARTDIR`（或 `BOTH`），重新进入游戏生效。
>
> 该选项目前**没有做进机内可视化设置菜单**（待办 #13），只能改配置文件；菜单化与更多组合（如 SELECT+START 退出/快进）是后续工作。

## 3. 退出游戏组合（硬编码，独立于 SELECT）

游戏内按住：

```text
物理 START + BTN2 + 上方向   约 96 帧（约 1.6 秒）
```

（若上下轴被 `dpadmin` 翻转，则对应为“下”。）

触发后退出当前游戏回到游戏列表。选用“START + 一个功能键 + 方向”的三键组合，是因为没有游戏会长期使用这种组合；早期的 `START+2`、`1+2` 方案都曾在正常游戏中被误触发，已弃用。该组合当前不可通过配置更改（属于 #13 可扩展范围）。

## 4. 画面、边框与调色

| 键 | 取值 | 说明 |
| --- | --- | --- |
| `view` | `fit` / `100` 等 | `fit` 自动等比适配并居中；`100` 为原始 1:1（此时可配合外框） |
| `border` | `on` / 其它（`off`） | 是否显示外框贴图 |
| `palette` | `disabled` / `gray` / `green` / `auto` / `custom` 等 | GB 调色档；GBC 游戏不受影响、始终彩色。具体可选值以设置菜单与 `retroapp.c` 解析为准 |

这些项可在机内设置菜单切换并写回 `retro.cfg`，不需要重新刷机。

## 5. 声音与音量滚轮

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `audio` | `1` | 是否启用音频 |
| `vol` | `50` | 基础音量（PCM 软件增益体系） |
| `wheel` | `1` | 启用音量轮线程 |
| `wheelauto` | `1` | 用本次运行期观测到的 ADC min/max 自动学习滚轮量程 |
| `adcinv` | `0` | 方向反转；本机物理方向需要 `1` |
| `adcmin` / `adcmax` | `200` / `4000` | 手动 ADC 量程（关闭自动学习时使用） |
| `adcspan` | `80` | 判定有效行程的最小跨度，未建立量程前给保守增益 |
| `boost` | `300` | 最大数字增益百分比（300 = 3×，带削波钳制） |
| `adcpath` | `/sys/devices/soc/1c24800.tp_adc/value` | 音量轮 ADC 节点 |

运行期会周期性覆盖写 `retro/wheel.txt`（`raw/lo/hi/span/ready/x/gq/inv/boost/auto`），FEL 拉取即可免重编标定。声音方案根因（不能打开 ALSA mixer，只能 PCM 侧增益）见 `../README.md` 与 `声音问题移交-20261215.md`。

## 6. 性能与游戏列表

- `frameskip`：跳帧（默认 0）。
- `stretch`：拉伸相关开关（默认 0）。
- `retro/names.txt`：`roms/<gb|gbc|fc>/<slug>.<ext>.gz=ASCII 显示名`，菜单不支持中文字形。

## 7. 生效方式

- 机内菜单修改：即时生效并写回配置。
- 手动改 `retro.cfg`：保存后退出并重新进入游戏（或重启自制 app）。
- FEL recovery 下分区挂载、回读与重启步骤见 `FEL连接与刷机SOP.md`；写入前先备份分区与 `save/` 存档。
