# 变更记录

本项目变更按里程碑组织；设备二进制哈希、写前备份与真机结论以 `docs/当前状态-STATUS.md` 为准。

## 文档更新 — 2026-12-15（master `7a7834c`，仓库转公开）

- 仓库 `dengt001/ggm-micro-retro` 由私有转为 **PUBLIC**；`v0.9.0` Release 与资产保持不变。
- README 增加自研菜单 framebuffer 界面预览（`docs/images/`）。
- 新增 `docs/CONFIGURATION.md`：物理键位、SELECT 合成手势、退出组合与全部 `retro.cfg` 配置项。
- 修复 `.gitignore` 的 `*.md` 规则（原意是忽略 Mega Drive ROM，却同时忽略 Markdown），根 README/CHANGELOG 此前未进入版本库，本次补入。
- 明确 SELECT 现状：合成机制已实现（`STARTDIR/START/BOTH`），但设备配置为 `select=NONE` 而关闭；机内可视化配置仍为待办 #13。

## v0.9.0 — 2026-12-15：GB/GBC 声音闭环 + WSL 本地化（里程碑）

### 声音与音量滚轮（真机验收通过）

- 根因确认：该全志 BSP codec 下，自制第二客户端打开 ALSA mixer / 写 mixer 音量会使输出通路断电；
  编译期启用 `STOCK_NOMIX`，只开 PCM、不碰 mixer 后喇叭与耳机均出声。
- 音量改为 PCM 样本侧数字增益 + 轮询 `tp_adc` 音量轮节点。
- 迭代：
  - v2 `31c71d14`：首次出声（STOCK_NOMIX）。
  - v3 `6050c4ab`：软件音量轮初版（平方曲线，后证实中段增益塌陷）。
  - v4 `96bc60bd`：改线性映射、默认增益 300%（未单独上机）。
  - **v5 `aa6c702d`（验收版）**：运行期 ADC 自动量程学习（`wheelauto`、`adcspan=80`）、
    方向反转 `adcinv=1`、线性增益、最大 300% 削波钳制，每秒覆盖写 `retro/wheel.txt` 便于免重编标定。
- 用户真机结论：滚轮大小方向正确、反复调节无破音、音量可接受，耳机同样受控。

### 内容与空间治理

- 新增 6 个精选 GBC（塞尔达梦见岛 DX / 大地之章 / 时空之章、DQ 怪兽篇、口袋金、牧场物语 GB2）与 FC 魂斗罗。
- FC 仅保留超级马里奥 + 魂斗罗；MD/SMS 已移除。
- 写前整分区备份、11 个存档单独打包；设备旧二进制先拉回本地并双 SHA 校验后再清理。

### 工程化

- 编译环境落地本机 WSL2 Ubuntu 26.04（`/root/ggm`）：musl GCC 11.2.1、`build/` 静态库、
  Gambatte 头/对象、完整 git 历史（HEAD `10a7dd4`）。
- `build_wheel.sh` 在 WSL 成功产出 1752288B ARM 静态 strip 二进制。
- 定位 WSL(`8435cc13`) 与 VM(`aa6c702d`) 哈希差异为 glibc locale 导致的对象链接排序不同，非代码差异。
- 建立 GitHub 仓库与 `v0.9.0` 里程碑；补齐 README、WSL 构建指南、部署模板与文档归档。

## v0.8.x — 2026-12-14：画面、外框、调色与菜单

- `view=fit` 自动适配居中与 `view=100` 原始 1:1；外框 `border` 开关；设置全部菜单可视化写入 `retro.cfg`。
- 外框贴图窗位对齐 + 调色板分桶，修复紫框偏蓝与底部彩字被遮。
- GB 调色盘菜单（GRAY/GREEN/AUTO/CUSTOM）与 gambatte 变量回传；#29 修复切档仍灰度的时序问题。
- 开机驻留由 15s 缩短为 10s（`boot.delay` + `/app` wrapper）；按键旁路检测待办。
- 对应提交：`2a2b0ac`（边框）、`109a2df`（调色菜单）、`174b829`（调色时序）。

## v0.7 — 2026-12-10 ~ 12-12：早期移植与基线

- FEL 引导、RNDIS/SSH 恢复通道、NAND 分组写入与整盘备份流程。
- GB/GBC/FC 核心移植、按键极性与 A/B 修复、显示初始化对齐原厂活体参数。
- ROM 分组、中文名到 ASCII 菜单名映射、存档目录与回滚机制。
- 结项记录见 `docs/当前可用基线-结项记录-20261212.md`。
