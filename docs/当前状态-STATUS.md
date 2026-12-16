# 当前状态 STATUS（每次收手前必须更新本文件）

> 这是接手第一份要读的文件。上下文会被压缩，**一切以本文件记录的实测状态、哈希和备份为准**。
>
> **2026-12-16 即时存档真机存读成功 + 公开刷机指南（最新，master `7c492f6`，未发 Release）**：
> - 功能：gambatte `retro_serialize*` 单槽状态，`save/<rom>.state`（`GGMST01` 头+版本/长度校验，tmp+rename 原子写，存时刷 `.srm`）；默认热键 `START+1+下` 存 / `START+1+上` 读（`1`=物理 BTN1=游戏 B），`stateenable/statecombo/loadcombo` 可配；屏顶绿/蓝/黄/红色条，日志 `state:`。WSL `feature/save-state` 提交 `7c492f6`（+220），已 fast-forward 到 Windows 克隆 master。
> - 设备：2026-12-16 经 FEL 推送 `retro/gbapp_arm`=`964db779d627c421ad49400a30adafc9a5df6a56854c984a5eb70597552ce85e`（1772816B，755，回读一致）；用户正常冷启动后**真机确认存档、读档成功**。`retro.cfg` 未改，仍为 v0.10.0 CHORD 配置（SHA `a8676e36…`）。
> - 备份：写前旧件 `ff19d616…`（v0.10.0）与 cfg 拉回 `backups/state-pre-20261216-092356/`（`gbapp_ff19d616`、`retro.cfg.bak`，哈希双校验）；推送时因 NAND 余量约 1.5MB，旧件先 `mv /tmp/gbapp_ff19d616_pre_state`（tmpfs，重启失，永久副本在本地与 GitHub Release）。归档：`prepared/save-state/gbapp_state_arm`、`save-state-7c492f6.bundle`、`COMMIT_MSG-7c492f6.txt`。
> - 容量：部署后 `df` 23761K 总 / 20451K 用 / **1518K 可用（93%）**。`.state` 实际字节由 `gb.stateSize()` 按 ROM（含 SRAM/RTC）决定，本次未在 recovery 关闭前取到；下次 FEL 用 `ls -l save/*.state` 与 `grep 'state:' log.txt` 量实测。结论：常玩游戏单槽可接受，不做全量多槽；多槽/压缩/配额待办。
> - 文档：新增 `docs/刷机指南-FLASH.md`（公开向：FEL、安全 recovery、备份、空间、推送、回滚、FAQ；明确 FEL 底层二进制与 `recovery-safe.uboot` 不随 git 分发及获取方式）；`CONFIGURATION.md` 新增第 3 节并顺延编号；`CHANGELOG.md` 加“未发布”段；README 顶部与 2.5 节更新。
> - 待办：① 存档 chord 判定窗口/点按补发，解决非同时按时先按键透传；② 多槽/压缩/容量与机内可视化改键（与 SELECT 动作拆分一起做）；③ 下次 FEL 量 state 实测大小并回写本文；④ #30 开机窗口按键旁路、#19 正常系统 RNDIS+dropbear、GB 调色精确对齐。
>
> **2026-12-16 SELECT chord 真机闭环并发布 v0.10.0，即时存档启动**：
> - 代码：chord 实验功能在提交 `fb2c8ee`（`feature/select-chord`，WSL worktree `/root/ggm-chord`），已 fast-forward 合入 Windows 克隆 `master` 并随 v0.10.0 推送；即时存档在 WSL `/root/ggm` 的 `feature/save-state`（发布后快进到最新 master）。
> - 设备现役 `retro/gbapp_arm`=`ff19d616bed44157a8672984fcdbd342633dad0890fbe2191119948b07cb22f7`（1752296B，chord 件；声音验收/回滚基线 `aa6c702d4d42171b9b0033051910b38b15017c94667ccd002f352bb3ece8550f`，本地 `prepared/gbapp_wheel_auto_arm`、`backups/chord-pre-20261215-122201/`）。
> - 设备 `retro.cfg`：`select=CHORD`、`selectcombo=START+LEFT`、`selectwindow=5`、`selectswallow=1`、`selectsend=startselect`（cfg SHA `a8676e36eefcc285bbfb3107713249a16cebe03e5cc39262cf94605a9cefc950`；旧 `select=NONE` 基线 SHA `5e819580…`，设备备份 `retro/rollback/retro.cfg.bak-none-pre-chord-20261215`）。
> - 真机结论：SELECT 注入与 START 子画面切页正常；`START+方向` 受 5 帧窗口和按下顺序影响（先方向后 START 更易触发），且与 START 菜单方向导航冲突，**非最终方案**。《塞尔达 梦见岛 DX》存档是 `A+B+START+SELECT` 四键（非 Oracle 的 START+SELECT）；当前 chord 下“先按住左键+A/B，最后按 START 保持约半秒”可凑出四键，**用户 2026-12-15 真机确认成功存档**。
> - 按键测试 ROM：开源 `bbbbbr/gameboy_button_test`，部署 `retro/roms/gb/gb_btntest.gb.gz`（3876B，SHA `77217c6f24d257703f30c1571d844cd6179fcb41e9ee924c09a6020d6dc5de47`），菜单 `BUTTON TEST`；`names.txt` 41→42 行（after SHA `a3cceeef…`，before `22f93343…`；本地 `backups/names-btntest-20261215-145714/`，设备 `retro/rollback/names.txt.bak-btntest-20261215`）。
> - FEL 通道（用户唯一物理动作=关机后按住小孔插 USB）：`sunxi-fel.exe -l` 见 `Allwinner F1C100s` → `tools/fel_boot_safe.bat` 引导 `recovery-safe.uboot`（禁用会 mkfs 的 rootfs 件）→ `tools/wait_device.py`；设备 `169.254.215.100:22` root 空密码 **auth_none**，本机 RNDIS 为 APIPA 动态地址（最近 `169.254.248.227`，勿写死）。挂载：recovery `/tmp` 是 tmpfs，先 `mkdir -p /tmp/ggm-e` 再 `mount -t ext4 /dev/nande /tmp/ggm-e`（实际软链 `/var/volatile/tmp/ggm-e`），收尾必须 `sync; umount`；FEL `reboot` 常无效，需用户拔线后不按小孔正常冷启动。详见 `FEL连接与刷机SOP.md`。
> - 下一步：① #23 即时存档（gambatte `retro_serialize_size/serialize/unserialize` 可用，状态文件与 `.srm` 分离、原子写、热键/OSD，独立分支与产物）；② SELECT/存档动作拆分绑定、存档宏、按平台区分与可视化 SETTINGS；③ GB 调色板精确校色、#30 开机 10s 按键留原厂、正常系统 RNDIS+dropbear。
> **2026-12-15 声音主线闭环 + WSL 本地化（最新，里程碑 v0.9.0）**：v5 自动量程音量件 `aa6c702d4d42171b9b0033051910b38b15017c94667ccd002f352bb3ece8550f`（1752288B，VM `10a7dd4`）经用户真机反复滚动验收通过：方向正确（物理音量大=大声、小=静音）、无破音、最大音量可接受，喇叭与耳机均受控。设备 `retro/retro.cfg` 音量四键为 `wheel=1`、`wheelauto=1`、`adcinv=1`、`boost=300`；运行期量程学习值每秒覆盖写 `retro/wheel.txt`。**声音根因最终结论**：该全志 BSP codec 下自制第二客户端打开 ALSA mixer / 写 mixer 音量会令输出通路断电；必须只开 PCM、不碰 mixer（编译宏 `STOCK_NOMIX`），音量在 PCM 样本侧数字增益 + 轮询 `tp_adc` 实现。
>
> 编译环境已落地本机 **WSL2 Ubuntu 26.04**（默认 root，`/root/ggm`）：含完整源码与 git 历史（HEAD `10a7dd4`）、musl 交叉工具链 GCC 11.2.1（musl.cc `arm-linux-musleabi-cross.tgz`，与 VM 同源，`libc.a/libm.a` SHA 一致）、`build/libasound.a`+`libz.a`、gambatte 公共头与 `out/arm-gb` 50 个对象。`bash gbsrc/retro/build_wheel.sh` 成功产出 1752288B `ELF 32-bit ARM EABI5 statically linked stripped`。**WSL 产物 SHA `8435cc130adecaa4d4a0ee07251e116e96c2b4685a6b8231832051a4a7afa15d` 与 VM 验收件 `aa6c702d…` 不同的根因已定位**：`build_wheel.sh` 链接行用未固定 locale 的 `ls out/arm-gb/*.o`，VM 为 `en_US.UTF-8`、WSL 为 `C.UTF-8/C`，glibc 对 `. - _ ..` 排序不同导致 47 个对象链接排列不同；自研 `zz_host_wheel.o`（`2acf0803…`）与 `libc.a/libm.a` 均逐字节相同、各 section 尺寸一致，属链接布局差异、运行等价。**刷机/发布权威二进制仍以真机验收的 `aa6c702d` 为准**；后续若要跨环境逐位复现，可在构建脚本固定 `LC_ALL=C`+显式 `sort`（会改变链接布局哈希，需随下次功能件上机验证，不在里程碑偷改）。VM 仅作中转，WSL 为最终开发落地；WSL 产物经 `/mnt/c` 交 Windows `tools/` 推送设备。
>
> **2026-12-15 里程碑交付（v0.9.0，已完成）**：GitHub **私有**仓 <https://github.com/dengt001/ggm-micro-retro>，`master`=`63e2f31`，tag/Release `v0.9.0`；Release 资产含真机验收件 `gbapp_wheel_v0.9.0_aa6c702d_arm`（SHA `aa6c702d…`）与 WSL 预编译依赖包 `ggm-prebuilt-deps-v0.9.0.tar.gz`（SHA `d356ef12…`）。本地布局：**WSL 权威构建树 `/root/ggm`**（编译与源码提交，HEAD `63e2f31`）；**Windows 推送克隆 `gamegaer micro 刷机/ggm-micro-retro/`**（`gh` 已登录 `dengt001`，由它 `git push`）；两端经 `git bundle` 或 `/mnt/c` 同步（WSL 无 GitHub 凭据时不在 WSL 内 push）。仓库 `docs/` 含 README、`BUILD-WSL.md`、`FEL连接与刷机SOP.md`、`CHANGELOG.md` 与全部历史 md；ROM/镜像/工具链/`*.o/*.a` 不入 git。下一阶段待办：GB 调色校色（#29 色值）、#30 按键留原厂、#13 SELECT 组合键、#23 即时存档、WSL 产物真机回归与 `LC_ALL=C sort` 构建固化。
>
> **2026-12-15 文档增强并开源（最新，master `7a7834c`）**：应用户要求仓库由私有转为 **PUBLIC**：<https://github.com/dengt001/ggm-micro-retro>（Release `v0.9.0` 同步公开，资产不变）。README 增加自研菜单 framebuffer 预览图（`docs/images/menu-list-gb.png`、`menu-list-fc.png`）；新增 [`docs/CONFIGURATION.md`](CONFIGURATION.md) 集中说明键位、SELECT 合成、退出组合与全部 `retro.cfg` 项；**修复 `.gitignore` 用 `*.md` 忽略 Mega Drive ROM 时误伤所有 Markdown 的问题**（根 README/CHANGELOG 在 `63e2f31` 实际未入库，本次才进入）；CHANGELOG 补记。**SELECT 核查结论（回应“是不是没配组合键”）**：硬件仅 7 键、无 SELECT；`retroapp.c` 已实现软件合成——`select=STARTDIR`（代码默认，START+方向按住约 30 帧/0.5s）、`START`、`BOTH`（BTN1+BTN2，短按不触发），`NONE/OFF` 关闭；但**设备 `retro.cfg` 显式 `select=NONE`，故真机当前无法产生 SELECT**。机内可视化配置仍属待办 #13。另有独立硬编码退出组合 `START+BTN2+上`（轴反转时为下）约 96 帧/1.6s，不可 cfg 改。下一步需用户选定手势（推荐 `STARTDIR` 或 `BOTH`），FEL 改 cfg 上机验证，或把该项做进设置菜单。
>
> **2026-12-15 重大突破（声音首次打通）**：用户正常冷启动确认 **v2 STOCK_NOMIX 件 GB/GBC 喇叭+耳机均出声**！根因实锤：**自制进程打开 ALSA mixer / 写音量会使该 BSP codec 输出通路断电**；对齐原厂"只开 PCM、不碰 mixer"即有声。现役 `retro/gbapp_arm`=`31c71d147b0838c10033cd1113ed3293b788d033d2d65f56fc343669272fb8a0`（v2，VM `b648bc8`，写前备份 `backups/retro-stocknomix-pre-20261215-081148`，旧 #29 件在 `retro/rollback/gbapp_palettefix-25174ef8`）。
>
> **遗留（正在做）**：① 最大音量仍偏小；② **音量滚轮无效**（喇叭/耳机都不随轮变化）。方案 v3 **已上机待正常冷启动试听**（2026-12-15 09:0x，`retro/gbapp_arm`=`6050c4ab52999d7a812706c4d6670805008d3f1ae02dfdaec26c7312bb475ee1`，755；写前备份 `backups/retro-wheel-pre-20261215-090107`，分区 SHA `e1089aab238960e6b30d619b29021325df9049b7b0613e93316b85de15f87b88`；出声 v2 存设备 `retro/rollback/gbapp_stocknomix-31c71d14`）：**继续不碰 mixer，在 `audio_thread` writei 前做 PCM 软件增益，并起线程轮询 `/sys/devices/soc/1c24800.tp_adc/value`**（原厂同款节点+软件音量，反汇编 0x270a4 佐证）；ADC 窗口/反转/增益均可 cfg 免重编校准（`wheel/adcinv/adcmin/adcmax/boost/adcpath`，当前 retro.cfg 无这些键=用默认 200..4000/不反相/250%），原始值周期写 `retro/log.txt`。产物 `prepared/gbapp_wheel_arm`（1752280B，SHA `6050c4ab52999d7a812706c4d6670805008d3f1ae02dfdaec26c7312bb475ee1`，VM `69ef73f`，CDN `https://aka.doubaocdn.com/s/cbczBfkRju`）。**ADC 真实量程/方向未在正常系统标定（FEL 读数 6~22 不可信），首版默认窗口 200..4000、不反相、最大 2.5x；若滚轮无变化或反向，回 FEL 拉 log 看 raw 范围，改 retro.cfg 的 adcmin/adcmax/adcinv 即可，不必重编。**
>
> **12-15 09:1x v3 真机反馈 → v4 已备好，等待 FEL**：滚轮**方向反了**（物理最低=最大声、最高=静音），最大音量仍偏小。代码根因：v3 音量曲线用 `x*x`，中段增益塌陷（中间行程近似衰减），原厂为线性映射。VM 已出 **v4**：`wheel_thread` 改线性增益、默认 boost 250→**300%**、周期日志加 `obs=min..max`；VM 提交 `639820b`，`out/gbapp_wheel_arm` SHA **`96bc60bdbc5b9821f2a814e3c20a4bec7faf86904d0592a805c3a21b7644c6b7`**（1752280B，CDN `https://aka.doubaocdn.com/s/Ili9mbFWMx`，Windows `prepared/gbapp_wheel_linear_arm` MATCH）。本次 FEL 一次做：① 拉 `retro/log.txt` 用 v3 周期 raw 标定 min/max；② `retro.cfg` 写 `adcinv=1`+实测 `adcmin/adcmax`（必要时 `boost`）；③ 备份后推 v4，旧 v3 移 `retro/rollback/`；④ 换 ROM。**换游戏 #31**：6 个 GBC 已 stage 在 `prepared/rom_stage/gbc/`（zelda_dx 523708B gz、zelda_seasons 762169、zelda_ages 794999、dqm 845249、pokemon_gold 790528、harvest2 463826，共 **4180479B≈4.0MiB**；塞尔达三作汉化 header checksum BAD 但 logo/标题正常），上机按 `df`/占用/存档定推送数量并追加 `names.txt`；FC 只留马里奥+魂斗罗；`.sav/.rtc` 先 pull 备份绝不删；空间不足优先清 FC 多余 ROM（本地有全集），rollback 旧 app 在 `prepared/` 与整分区镜像均有副本。**12-15 09:3x 已完成 FEL 推送，待正常冷启动试听**：
- 写前整分区备份 `backups/retro-wheel-v5-pre-20261215-092607/nande.img`（分区 SHA `f5d7ae1786f65f328c9cf164f62159c4710b86fd4c9761a23e8ceb120358e4af`）；11 个存档单独打包 `backups/save-wheel-20261215-0926/save.tgz`（SHA `69b272ee…`，已解压，含 128K 水晶档）。
- **v5 音量轮自动量程件**已落 `retro/gbapp_arm`=`aa6c702d4d42171b9b0033051910b38b15017c94667ccd002f352bb3ece8550f`（1752288B，755；VM `10a7dd4`，CDN `https://aka.doubaocdn.com/s/UAQDsKfqe1`，Windows `prepared/gbapp_wheel_auto_arm`）。VM 改动：`wheelauto=1` 默认按本次行程学习 min/max（`adcspan=80` 阈值，未建立量程前给 0.5×boost 保守增益），线性曲线，`adcinv` 仍可反转；每秒覆盖写 `retro/wheel.txt`（raw/lo/hi/span/ready/x/gq）供 FEL 回读。`retro.cfg` 已追加 `wheel=1/wheelauto=1/adcinv=1/boost=300`（原 cfg 备份 `rollback/retro.cfg.bak-wheel-20261215`，`palette=auto` 保留）。
- 空间处理：`rollback/` 两个旧 GB 程序（v2 `31c71d14`、#29 `25174ef8`）先 pull 到 `backups/device-rollback-20261215-0932/`（SHA 双匹配）再从设备移除（整分区镜像亦含），释放 3.4MB；未动其他 baseline/removed-roms。
- **换游戏 #31**：新增 6 个 GBC 到 `retro/roms/gbc/`（zelda_dx 523708、zelda_seasons 762169、zelda_ages 794999、dqm 845249、pokemon_gold 790528、harvest2 463826，均 `.gbc.gz` 且 push 哈希匹配）+ FC `fc_super_c.nes.gz`（161338B，SUPER CONTRA）；`names.txt` 34→**41** 行（备份 `rollback/names.txt.bak-gbc-20261215`，已清追加空行）。设备现有 GBC 12 个、FC 2 个（smb+super_c）、GB 20 个；`save/` 未动；最终 `df` 余 **2263K（90%）**。
- **试听要点**：正常开机（不按小孔）进 GB/GBC，进游戏后把滚轮从一端到另一端转一遍以建立自动量程；预期方向为物理大=大声、小=静音，最大约 3× 数字增益且有削波钳制。若方向/行程仍不对，回 FEL 拉 `retro/wheel.txt` 与 `retro/log.txt`，用 `adcinv/adcmin/adcmax/wheelauto/boost` 免重编修正。FC 魂斗罗仅入库，nesapp 仍无声/慢（FC 暂停优化）。
>
> **FC（用户 12-15 反馈，暂不投入）**：仅马里奥，进游戏黑屏久、标题/菜单切换慢，实际游玩流畅；FC 仍无声（nesapp 未做 STOCK_NOMIX/软件音量，是独立二进制，待 GB 音量收尾后按需同样处理）。用户口径：重点 GB/GBC，FC 能玩即可。
>
> **下一步顺序（用户指定）**：先把 GB 音量/滚轮调好 → 再做**本地 WSL 编译环境落地**（#12，VM 仅中转）。FEL 进入与刷机全流程已固化到 **`FEL连接与刷机SOP.md`**（按住小孔插线、`fel_boot_safe.bat`、wait_device、动态 RNDIS、挂载/备份/推送/chmod/回读/物理重启）。完整声音时间线与移交见 `声音问题移交-20261215.md`（注意该文档写于出声前，结论以本条与 0f.1/0g 为准）。
>
> 调色遗留：#29 已生效但“颜色没对上”，后续对照司徒 `reference-steward/gambatte/rel/app_e/.gambatte/palettes/*.pal` 与 gambatte 内部板校色值；游戏不更换。
>
> 最后更新：2026-12-14 20:25（**#29 调色修复件已上机，待真机启动验收调色**；#30 延迟已压到 10s、按键检测搁置；#31 FC 已精简到仅马里奥，魂斗罗/补 GBC 待选片）。Git 里程碑 `174b829`（#29）、`109a2df`（#28 调色可视化）。分区镜像备份 `backups/retro-palettefix-pre-20261214-201704/nande.img` SHA `61e030e4…d8a5f73`，回滚 `python tools/write_app_patch.py --restore backups/retro-palettefix-pre-20261214-201704`。落位后分区 SHA `3efe69b0…de0f4`。
>
> **现役 NAND（本轮已写入，待真机冷启动验收）**：
> - gbapp_arm SHA `25174ef8a22398c1b648b65b260d185e1ad214360dcfb63d8600a47973adf453`（1748032B，**#29 调色时序修复件**）。
> - menulauncher_arm SHA `64f30ece6146e6c7962c51a866e826b20e7f086fd11e716fdbdd2a4b4863c99b`（未动）。
> - nesapp_arm SHA `de6ac74fb81387406fcd244fd945be9d8ab9c57949fd17578bc60b4a18d360d7`（未动）。
> - wrapper `/app` SHA `d1c4aa95a0e5f399da6ddfa3358a9fdeee103a20e4a8016cfd4ff5452d75dfc3`（2683B，#30：D 默认 10、MAXS 10，去掉忙等延长）。
> - `retro/boot.delay` 内容 `10`；`retro.cfg` 含 `view=fit`、`palette=internal`（菜单可改）。
> - 设备空间：23761K 总量，用 15390K，余 **6579K（70%）**。
>
> **#29 验收要点（下一轮真机）**：进 GB 游戏，菜单切 PALETTE 四档（GRAY 灰度 / GREEN 绿 / AUTO 自动 / CUSTOM 内置彩板）核对颜色随档变化；真 GBC ROM 仍应彩色（不受 palette 影响）。旧 gbapp `e43ccbfc…` 与旧归档在整分区镜像备份里；设备内冗余旧件本轮移到 `/tmp/archive-move`（重启即失，回滚靠整分区镜像）。
>
> **#30 引导窗口（延迟已改，按键检测搁置）**：现役 `/app` 仍是 shell 脚本 `prepared/app_boot_sshprobe.sh`。本轮把基础驻留 `boot.delay` 15→**10 秒**，脚本兜底默认 D=10、MAXS=10（取消按 CPU 占用的忙等延长段）。**按键检测未做**：shell 无法旁路读 evdev；需另写 C 引导件（复用 `gbsrc/retro/bootshim.c` + gbcommon.h 的 O_RDONLY|O_NONBLOCK event0 + EVIOCGKEY 位图轮询）。用户口径暂为"10 秒没碰按键才进自制、碰了留原厂"，但按键切换机制用户存疑，**搁置待确认**。设备按键为 `gpio-keys.7` event0，MODALIAS `k136,137,13B`（BTN_TL=310、BTN_TR=311、BTN_START=315），方向键 KEY_UP103/DOWN108/LEFT105/RIGHT106；位图方向+START 可靠，A/B 位图可能冻结（事件流补）。
>
> **#31 FC 精简（已部分完成，魂斗罗/补 GBC 待选片）**：设备 FC 现仅留 `fc_smb.nes.gz`（SUPER MARIO BROS.）；其余 5 个（adv_island1/bubble/galaga/kungfu/tetris）已移到 `retro/rollback/removed-roms/fc/`（未删），names.txt 已删对应条目。**缺 FC 魂斗罗**：本地干净 FC 库无 Contra 原版，列表全是 hack/加难/水上/空中/快打变体，`gb_contra.gb.gz` 是 GB 版，待用户确认选哪个版本。GBC 仍 6 个；本地 GBC 库多为汉化/hack、体积偏大，选片交用户定，不擅自批量加。
>
> **GBC 彩色排查结论（2026-12-14）**：逐 ROM 读头字节 `0x143`（CGB 标志位 bit7）——`gbc_kirby2` 为 `0x00`（512KB，标题 "Kirby 2"），**Kirby's Dream Land 2 原生就是 DMG 灰度游戏**（仅 SGB 上色，CGB 上兼容显示灰度），非 ROM 损坏、非核心 bug；其余 5 个 GBC ROM（metal_gear/crystal/smb_deluxe/wario3/wario_land2）头字节 `0x80/0xc0` 正常走彩色；`gb_pokemon_yellow` 黄版 `0x80` 是 CGB 增强版（放 gb 目录）。设备 busybox `od` 在 dd 管道输出空，头字节判定改在 Windows Python `gzip.decompress` 后读偏移 0x143/标题 0x134-0x142。
>
> 上一轮（#27 边框修复，里程碑 `2a2b0ac`）：旧方案把整幅 320×240 LANCZOS 压到 240×180 致窗位/文字带错位、窗底压过彩字；调色板把深灰机身与紫外框混成近蓝紫。`tools/make_border_asset.py` 改源窗检测→整幅等比适配居中、窗外文字落底部；色相分桶保留深灰/紫/绿/黄/红/白。FEL 状态由 `sunxi-fel list`（ROM FEL 见 `Allwinner F1C100s`）/ RNDIS+SSH（恢复环境）/ `Nintendo Classic` HID（正常系统）自行判定，不再要求用户切模式。下次动手前先读本文件，动手后回来改时间和状态。结项固化记录见 `当前可用基线-结项记录-20261212.md`。

## 0f. 参照司徒 steward-fu GGM 开源方案（2026-12-14 调研，软件参照；其 TF 卡/按键/串口飞线硬件改造不照搬）

**参照来源**：司徒在同一台 F1C100s GGM 上跑通 GB/GBC 声音。源码包已拉到 Windows `reference-steward/`：`gambatte/`（SDL 模拟器，app 层无任何 mixer/GPIO/功放操作）、`src_kernel.tar.gz`（主线 suniv 内核，已解 `kernel/sound/soc/suniv/dac.c`、`arch/arm/boot/dts/ggm.dts`、`suniv.dtsi`）。
- 音量轮真相：**PA0 接 TouchPanel(TPY1) ADC 分压读电压调音量**（司徒帖子原文）；不是独立 GPIO 直切功放。原厂活体 fd 里的 `tp_adc/value` 即此。
- `ggm.dts`：codec 仅 `status="okay"`，**无功放 GPIO、无音量/喇叭开关覆盖**；内核自带 `suniv_variant==3` 分支在 DMA 中断里读 touch ADC 自动写 `DAC_MIXER_CTRL_REG` 低 6 位音量。
- **关键：司徒的 suniv codec 驱动 `dac.c` 是裸寄存器直写，probe 时 `suniv_codec_init()` 一次性把输出通路拉好**（`reference-steward/kernel/sound/soc/suniv/dac.c` 117–129 行）：
  - `AC_DAC_DPC_REG = (1<<31)`（DAC 上电/数字使能）
  - `AC_DAC_FIFOC_REG = (1<<26)|(1<<24)|(0x03<<21)|(0x3f<<8)|(1<<4)|(1<<0)`
  - `AC_DAC_FIFOS_REG = 0xffffffff`
  - **`DAC_MIXER_CTRL_REG = (1<<31)|(1<<30)|(1<<27)|(1<<26)|(1<<17)|(1<<15)|(1<<9)|(10<<0)|0x3f`**（DAC→输出混音器开关/腿使能 + 音量 0x3f）
  - 音量只改该寄存器低 6 位；Speaker 仅一个 DAPM widget，event 回调空操作。
- **对比现役 BSP 内核（3.10.65，全志 sunxi-codec-machine）**：两边 codec 驱动不同。要验证的核心问题——现役内核 codec 输出混音器/腿使能寄存器在 PCM 打开时是否被配到司徒这套掩码；若 BSP DAPM 在我们进程上下文没把腿拉通，就无声。
- **下一步对照手段（不依赖正常开机 SSH）**：FEL 内读现役 codec 寄存器基线，与司徒这套初始化值逐位比；重点 `DAC_MIXER_CTRL_REG`/`AC_DAC_DPC_REG`/`AC_DAC_FIFOC_REG`。FEL 无听音条件，但可读回寄存器值比对，定位哪个输出腿位没置上。

**FEL 寄存器直读实测（2026-12-14 晚，regdump_arm 上机）**：
- 探针 `regdump.c`（VM `gbsrc/probe/regdump.c`，产物 `out/regdump_arm` 静态 ARM 29908B，SHA `482737867150a1115f56c01aa945327df90551f3d93e4926b672ced8220bb8e6`，CDN 短链 `https://aka.doubaocdn.com/s/nBGUtsolpk`）mmap `/dev/mem` 物理基址 `0x1c23c000`，读 0x00–0x4c **全部读回 0**。
- 但 regmap 调试节点 `audio_reg_debug/audio_reg` 同偏移有真值（`DPC=0x80000000`、`FIFOC=0x600f00`、`FIFOS=0x80800c`）。结论：**现役 3.10 内核 `/dev/mem` IO 段被限制（STRICT_DEVMEM 或 ioremap 窗口不导出），用户态 mmap 物理段拿不到 codec 寄存器**；寄存器真值只能走 regmap 节点。
- regmap `audio_reg` 只列 0x00–0x4c 的数字/DMA 段，**不导出 0x20 `DAC_MIXER_CTRL`、0x24 `ADC_MIXER_CTRL`（模拟混音器腿使能 + 音量低 6 位）**；debugfs `codec_reg` 节点为空。司徒那套 `DAC_MIXER_CTRL=0xE0C4823F` 的腿使能掩码，在现役内核里**既读不到、也不能从用户态直写**，只能经 alsa mixer 控件/DAPM 间接控制。
- FEL 内 DAPM `bias_level=Standby`、Playback/Capture 均 inactive；41 个控件默认值已由 `mixprobe_dyn` 全量枚举（见 0a 节速查），SPK/analog mixer en/chan en/mute 全 0，仅 `head phone power=1`、`head phone volume=59`、`dac digital volume=0`。
- **推论修正**：司徒是 probe 时裸寄存器一次性拉通输出腿；现役 BSP 走标准 alsa-soc DAPM，腿使能要由 DAPM widget 在流启动时按 codec 树连线拉起。FEL 恢复环境无进程跑原厂活树，bias 不上电、腿全关属正常；静态开 mixer 控件不触发 DAPM 上电（0a 节组 A–D 已证）。**活体对照仍只能在正常系统原厂 app 出声窗口抓快照（任务 #20）**，FEL 侧寄存器/控件静态值不足以复现活体通路。
- **2026-12-14 第三轮 FEL 受控复测（biasprobe / routeprobe 上机，结论收口 FEL 侧）**：
  - `biasprobe`（VM `gbsrc/probe/biasprobe.c`，`out/biasprobe_dyn` 23364B，SHA `45e70e377ae914c294e86d994f4e6651f648f751a3771cb20cd08b569c52ee50`，CDN `https://aka.doubaocdn.com/s/3NHJmfthKl`）：open→hw_params→sw_params→prepare→**start**→持续灌方波，分阶段抓 state/bias/寄存器/腿。结果：`snd_pcm_start` 返回 **-32(EPIPE)**；`/proc/asound/card0/pcmC0D0p/` 目录在本内核压根没生成（只有 `id`，status "open fail" 是路径不存在，不代表 PCM 未打开——FIFOS 走计数、`DAC_CNT` 累加、writei 300/300 成功 tot=60000 证明 PCM 数据通路正常）；**bias_level 全程 Off**；流起来后只有 DAC 数字通道被驱动自动拉起，External Speaker/SPK_L/R Mux/analog output mixer en 全程 0。
  - `routeprobe`（VM `gbsrc/probe/routeprobe.c`，`out/routeprobe_dyn` 28532B，SHA `0a4247bab227cb80a33665a0cafe79d871ea12e5584c9276744983411e39c75f`，CDN `https://aka.doubaocdn.com/s/CQz1wNt5iH`）：按历史 `mix_route_good()` 全量置腿（chan en/analog mixer en/dac→mux 源连接 1、DAC mute 0、External Speaker 1、SPK Mux 1、HP 1、音量 63），handle_events 后再灌音。开关全部正确命中并回读为 1，但 **bias 仍 Off、`0x20 DAC_MIXER_CTRL` 仍不导出/无变化、模拟腿寄存器不动**。
  - **教训/探针 bug 已修**：厂商 alsa-lib 1.1.8 有两个名字函数——`snd_mixer_selem_get_name(elem)`（直读 elem）与 `snd_mixer_selem_id_get_name(id)`（读共享 id）。循环里用 id 版本、每次 `get_id` 改写共享对象，会让上一名字指针失效、匹配塌陷到首个 "Headphone"；现役源码 `mx_name` 用的是 elem 直取版本。探针已改为 elem 直取 + `set_playback_switch_all`。`dbgelem_dyn`（`out/dbgelem_dyn` 11384B，SHA `b0085fe5b368f6992faa9c4ac0588cd997926c04486063b6f147af638f1c1456`，CDN `https://aka.doubaocdn.com/s/kuvIa6jpUg`）枚举确认 41 elem 指针/名字/index 正常。
  - **收口结论**：FEL 恢复环境 DAPM 偏置不上电，用户态无论怎么拨 mixer 开关都无法把模拟输出腿拉通；**FEL 内已不具备进一步判定模拟通路的条件**。区分根因 (a) DAPM 连线缺腿 vs (b) 原厂另有系统级功放/偏置使能，必须进正常系统、在原厂 app 出声窗口抓活体快照（任务 #19→#20）。
- 其他参照案例（WhyCan/CSDN F1C100s/A13/全志 D1）一致指向：无声多为 mixer/DAPM 输出开关未开；但原厂活体无 controlC0 fd，说明本机型出声不靠 alsa mixer 开关，走寄存器硬默认。
- ethanpierce/gamegearmicrohack 仅 NAND 型号 XT26G01AWSEGA + 串口 TPY1=RX/TPY2=TX 115200，无音频内容；串口是 SSH 走不通后的兜底取证旁路（飞 UART）。

**反汇编/参照复核收口（2026-12-14 晚，第二轮静态核查）**：
- 原厂 `app.stock_now` PLT 全表 130+ 符号逐一对过：音频侧仅标准 PCM 14 函数（open/close/hw_params 系列/avail/writei/recover），**无任何 `snd_mixer_*`/`snd_ctl_*`/`snd_card_*`**，无 `sw_params`/`prepare`/`start`；二进制无 `/dev/mem`、无寄存器路径、无 regmap。音频函数 `0x36d54` 走完 open→hw_params(access RW=3,format S16_LE=2,ch=2,rate,period200,buf1600)→起音频线程即结束。**app 层无隐藏开关，静态反汇编已到底**；差异在 DAPM/内核驱动层，app 二进制里不存在这部分逻辑。
- **两套 codec 驱动不是同一套（已用现役 DTB 字符串核实）**：司徒自定义内核 codec 兼容串 `allwinner,suniv-f1c100s-codec`、基址 `0x1c22000`，跑自研裸寄存器 PCM 驱动 `dac.c`（probe 时 `suniv_codec_init()` 一次性裸写 DPC/FIFOC/FIFOS/DAC_MIXER_CTRL 拉通腿）；现役 BSP 3.10.65 codec 节点 `codec@0x01c23c00`、兼容串 `allwinner,sunxi-internal-codec`，走标准 `sunxi-codec-machine`+DAPM；`daudio@0x01c22000` 是未用的 Nau8540 外接 DAUDIO。司徒那套 `DAC_MIXER_CTRL=0xE0C4823F` 腿使能掩码，在现役 DAPM 框架里对应哪些 widget/连线，是待核差异点；**现役内核树不在本机/VM**，这一层静态对照目前做不了。
- 源码现状：`retroapp.c:629` 已有 `NOMIX` 环境变量分支（跳过 `audio_mixer_init()`），但该对照件**从未单独编译上机**；现役线上 `gbapp c0c20324…` 仍是含被证伪 `amp_enable()` 的版本。
- **三条纯静态/不碰硬件线状态**：① SSH 活体——正常开机 USB 被内核默认枚举成手柄 HID，rndis 起不来，已试多回，挂起；② 反汇编——PLT/符号/字符串到底，无新线索；③ FEL 探针——bias 全程不上电，用户态拨 mixer 拉不通模拟腿，收口。剩余可定位根因的路径：核对现役内核 DAPM 连线（需内核源码/模块）、或 UART 串口活体抓寄存器；低成本未落地对照为编 NOMIX 件上机排除"打开 mixer 反而把 codec 改哑"这一变量。

**第三轮静态补查（2026-12-14 晚，仍不碰硬件）**：
- **rootfs alsa 配置核查**：已解包 rootfs（`%TEMP%\sysfs-extract`）无自定义 `asound.conf`/`.asoundrc`；`/usr/share/alsa/alsa.conf` 里 `pcm.default=cards.pcm.default`，无全局 softvol/dmix 静音层；cards 目录无 sunxi-codec 专属 pcm 配置。排除"设备名被 softvol 静音"。
- **软件增益核查**：`audio_batch_raw()` 把采样原样写入环形缓冲，`cfg_vol`/`vol=52` **未作用到采样**；音量只经 mixer 的 `dac digital volume`/`head phone volume` 两条音量条。排除"软件增益压成静音"。
- **alsa-lib 版本差异（待评估疑点）**：core 静态链 `build/libasound.a` = **1.2.11**；设备厂商动态 `libasound.so.2.0.0`(1.1.8)，原厂 app 动态链这个 1.1.8。探针可动态链厂商 .so（小裸二进制不碰 libstdc++/time64）；**core 动态链被挡住的硬约束**：设备旧 musl 无 time64 符号，且 core 链 C++ 标准库（源码 retroapp.c:199-203 注释），动态 musleabi 二进制跑不起来。
- **uImage 静态反驱动不可行**：现役内核载荷裸 ARM、主体压缩，strings 抠不出 codec/mixer/控件名；无内核树，内核 DAPM 连线层无法静态核对。
- **历史件链路（均无声）**：audio6(`41C186A3…`)→audiofix(`A45260D6…`)→audio_sw(`AC921944…`，加 sw_params/prepare)→mixdef(`10FBCE95…`)→amp128(`C0C20324…` 现役)。sw_params、mixer 路由、amp128 各轮已分别加过、都未出声。
- **现役相对原厂多加的动作（待剥离对照清单）**：① `audio_mixer_init()`（开 mixer，仅抬两条音量，默认路由不动开关）；② sw_params(start/stop 阈值、avail_min)+显式 `snd_pcm_prepare`；③ 被证伪 `amp_enable()` gpio128；④ 设备列表 hw:0,0/hw:1,0/default/plughw + 多速率回退。原厂路径仅 open→hw_params→writei 线程。
- **受限结论（用户已确认 A 内核源码、B 飞线均不可行）**：在无内核源码、不改硬件、SSH 不通的前提下，app 层静态面已核尽；剩余唯一可试手段是**剥离回原厂路径的上机对照件**（C：去 mixer+去 sw/prepare+去 amp_enable；D：仅 NOMIX），需编译→CDN→Win→设备，写前整分区备份、写后回读 SHA。若 C/D 仍无声，根因落在内核 DAPM/偏置层，当前条件无法在 app 侧解决。

### 0f.1 2026-12-14 晚 对照件 v1「STOCK_ALIGN」已上机，待真机听音
- **对照范围（一次只剥这三件，mixer 保留作单独变量）**：`#ifndef STOCK_ALIGN` 条件编译包裹——① 去掉 `amp_enable()`（gpio128 被证伪段）；② 设备列表只走 `default`（对齐原厂，不再先试 hw:0,0/hw:1,0/plughw）；③ 去掉 sw_params(start/stop/avail_min) 与显式 `snd_pcm_prepare`。**`audio_mixer_init()` 仍保留**（未在本件剥离）；采样率仍 48000/双声道/S16_LE/period200/buf1600 与原厂一致。
- **编译**：VM 独立脚本 `gbsrc/retro/build_stockalign.sh`（不碰 `build_cores.sh`；复用 out/arm-gb 现有 Gambatte 对象，只重编 retroapp.c `-DSTOCK_ALIGN`）。源码备份 `gbsrc/retro/retroapp.c.bak-stockalign`。
- **对照件哈希/产物**：`gbapp_stockalign_arm` 1702928B，SHA256 `71d98ae45e8096b99ea6233d2771c2d1943c80fd7319f7013fbdfbf985407647`；CDN `https://aka.doubaocdn.com/s/A8IVV1IJMV`；Windows 本地副本 `prepared/gbapp_stockalign_arm`。静态校验：ARM EABI5 静态 ELF、无 NEEDED、gpio128/export 字符串已剥离。
- **写前备份**：整分区镜像 `backups/retro-stockalign-pre-20261214-20261214-153326/nande.img`（26214400B），备份时分区 SHA `99eebf79b6d7a50944be164e02ab3ed66c6a920821fd8582a683d1f2b2ef4325`，本地/设备一致；回滚 `python tools/write_app_patch.py --restore backups/retro-stockalign-pre-20261214-20261214-153326`。
- **设备内单文件回滚点**：现役 amp128 件另存 `/var/volatile/tmp/ggm-e/retro/rollback/gbapp_amp128-c0c20324`（SHA `c0c20324…`）。
- **已落位**：`/retro/gbapp_arm` 回读 SHA `71d98ae4…` 一致；nande 已 sync 并回挂 ro。写后分区 SHA `b6af87f3922655ed6a13c92142e2409c95ce302be6de483e37784529d4b50aa7`（分区 SHA 含可变数据，仅看件单文件 SHA）。
- **待真机动作**：正常开机进 GB/GBC，听是否出声。**本件仍无声** → 下一件 v2 再剥 `audio_mixer_init()`（固化关 mixer，因启动链 envp=NULL 传不进 NOMIX）；**本件出声** → 说明前三件里至少一件把通路改哑，再逐项加回定位。其余 nesapp/menu/retro.cfg/app 未动。

## 0e. 2026-12-14 翻案：GPIO128 不是功放使能脚；正常 rootfs 无 SSH 服务（本轮 fd 证据，覆盖 0d 旧结论）

**结论（先读）**：上一版把 gpio128 当"喇叭功放使能脚"是**误判，已作废**。源码 `amp_enable()` 与其调用点属于被证伪方案，待活体快照定位到真实通路后再决定去留；现役线上 gbapp 仍含这段无效拉高（不影响其余行为，未改回）。

**决定性证据：原厂运行态 `/proc/354/fd` 实测清单（FEL 内后台跑 app.orig，pid 354）**
原厂打开的节点只有：fd3 `1c24800.tp_adc/value`(读)、fd4 `input/event0`、fd5 `1c23400.battery/voltage`(读)、fd6 `screen_update/update`(写)、fd7 `gpio1/value`(读)、fd8 `gpio132/value`(读)、fd9 `/dev/disp`、fd10 `gpio105/value`(读)、fd11 `pwm0/duty_cycle`(写,背光)、fd12 `/dev/fb0`、fd13 `assets.bin`、fd15 `/dev/snd/pcmC0D0p`。
- **没有 gpio128 的 fd**（原厂从未 export/打开 128）；**没有 `controlC0` 的 fd**（原厂全程不开 mixer）。
- 128 那条 `out hi` 是**上轮 FEL 手动 export 残留**：kill -9 原厂进程后 1/105/132/128 全部仍在 sysfs 里保留残留方向/电平；原厂进程本身只持 1/105/132 三个**读值**脚。
- 原厂二进制 strings 复核：sysfs 路径仅 `/sys/class/gpio/export`、`/sys/class/gpio/gpio%d/%s`、pwm0、battery、tp_adc、screen_update、`/dev/disp`、`/dev/fb0`、`/dev/input/event0`；**无任何 /dev/i2c、8574、pcf8574、扩展器路径**。
- 原厂活体 mixer（mixprobe_dyn 在 app 运行态抓 41 控件）几乎全关：`External Speaker=0`、`SPK_L/R Mux en=0`、`dac left/right mute=1`、`dac chan en=1`、HP 源 select=0(dac)、`head phone power=1`、`Headphone=0`、`head phone volume=59`、**`dac digital volume=0`**。即原厂出声走 codec 硬默认 HP 通路，不靠 mixer 开关、不靠数字音量。

**自制 app 当前与原厂的可对照差异（未上机验证前不要擅改）**
1. 自制 `audio_mixer_init()` 多开了 `controlC0`（mixer attach hw:0）并把 `dac digital volume`/`head phone volume` 抬到 63；原厂完全不开 mixer。
2. 自制 `open_stock_pcm` 在 hw_params 后多做 sw_params(start_threshold/stop_threshold/avail_min) + 显式 `snd_pcm_prepare`；原厂 hw_params 后直接起写线程，无 sw_params/prepare/start。
3. PCM 参数本体已逐项对齐（access=RW、S16_LE、双声道、48000、period200、buffer1600、mode 0x90000），PLT 仅 PCM 14 函数、无 snd_mixer_*。

**正常 rootfs 服务实情（解包 `systemfs.fs` → tar 核实，覆盖旧"正常开机自启 rndis/dropbear"说法）**
- 正常 NAND rootfs 的 init.d **只有** gameapp.sh / mass-product-test.sh / sysfs.sh / networking / udev 等；**没有 `rndis.sh`、没有 `dropbear.sh`**，`/etc/default/usbd` 为空。
- 正常 rootfs **不含 `/sbin/dropbear` 二进制**；但具备 `/bin/ash`、busybox、`/sbin/ifconfig`、`/sbin/start-stop-daemon`、`/sbin/insmod`、`lib/libz.so.1.2.11`、`lib/ld-musl-arm.so.1`、`usr/lib/libc.so`。
- FEL 恢复镜像才有 `rndis.sh`(S40) / `dropbear.sh`(S50) 与 `/sbin/dropbear`；RNDIS/dropbear 都是恢复 rootfs 拉起的，**正常开机不拉起**。历史所有 169.254.215.100 SSH 连接都来自 FEL memboot，不是正常开机。
- 已从 FEL 拉回 dropbear 备到 Windows `prepared/dropbear_arm`（SHA `87a8268a206284ff336f3a093dfdf0359de89affe6592929b142ec936236fe32`，272956B；依赖 ld-musl-arm.so.1 + libz.so.1，正常 rootfs 均具备，可随 nande 带上）。

**下一步取证（任务 #19/#20）**：在 nande wrapper `/app` 起原厂 app 之前，先写 android_usb gadget 切 rndis + ifconfig rndis0 + 后台起 dropbear（二进制随 nande 带），整分区备份后可回滚；在原厂出声窗口内 SSH 抓活体 GPIO/PWM/mixer/寄存器/bias 快照，对比 FEL 默认态，锁定真实被拉起的输出腿/使能。FEL 内 dapm 全程 Off、无听音条件，静态探针不足以复现正常活体通路。

### 0e.1 取证通道已上机（2026-12-14 晚，待真机冷启动验证）

**部署内容（nande，写前整分区备份 `backups/retro-sshprobe-pre-20261214-122814/nande.img`，SHA `7a88537fceddde4d9a722bf2a7d7c835a07a4567bef347e5872396f89fd4327d`，回滚 `python tools/write_app_patch.py --restore backups/retro-sshprobe-pre-20261214-122814`）**：
- `retro/tools/dropbear`：从 FEL 拉回，SHA `87a8268a206284ff336f3a093dfdf0359de89affe6592929b142ec936236fe32`，272956B，755。32-bit ARM ELF；依赖 `ld-musl-arm.so.1`(→usr/lib/libc.so) + `libz.so.1`(→libz.so.1.2.11)，正常 rootfs 逐字节同库（libz SHA `0b1ba13b…`、musl `f1f3acb3…`），无需额外带库。
- `retro/tools/dropbear_ed25519_host_key`：SHA `74a37c897d1d11e930668b6a75af426214ab997829dd5e1d8c88e63a908349be`，83B，600。预置 ed25519 host key，配合 `-r` 使用（正常 rootfs 的 `/etc` 只读，不用 `-R` 现场生成）。
- `retro/tools/mixprobe_dyn`：SHA `2a2017d3…`，8124B，755（持久化副本，替代 /tmp 易失探针）。
- `retro/tools/snapshot.sh`：SHA `73a47a09295b41c5129071f3939524faaa24f0a655115153f6eb43baf22c6387`，1711B，755。抓 procs、原厂 `/proc/<pid>/fd` 清单、GPIO 方向/值/edge、PWM、codec 寄存器、DAPM bias、mixer 控件、/proc/asound、USB/net 状态。
- `/app`（wrapper v3）：SHA `f0203aa4ec0a0fcf71583f64dd1c234995191beaf2dbcd0f758a66b2f14e313c`，2683B，755。新增 `ssh_probe()`：仅当 `retro/sshprobenable` 存在且 dropbear 可执行时，写 `android_usb/android0/functions=rndis`、`f_rndis/wceis=1`、`enable=1`、`ifconfig rndis0 169.254.215.100/16`，后台 `dropbear -B -r $DBKEY -P /var/run/dropbear.pid`；再照旧起原厂 app。**删掉 `retro/sshprobenable` 即回到原流程**（不起 SSH）。
- 设备内原 wrapper 备份：`app.presock`，SHA `1a30a90f…`（1826B）；本地副本 `prepared/app_boot.sh.presock`。
- 写后整分区 SHA `a3b9a174c3a5990b839373f029f2390b43285fba4782ed38bf9c12306b0e6f23`；nande 剩余约 1713K（92%）。

**真机验证结果（2026-12-14 晚，正常冷启动一次，未通）**：
- Windows 枚举到 USB 复合设备 `VID_18D1 PID_0001`（MI_00），同时仍挂 `VID_1F3A PID_EFE8` Nintendo Classic HID；但 RNDIS 网卡（以太网 4）**OperationalStatus 空、无任何 IPv4（连 APIPA 169.254.* 都没分到）**，ARP 无 169.254 表项，`Test-NetConnection 169.254.215.100:22` = False；devsh.py 因本机拿不到 169.254 地址直接报 `no RNDIS address found`。结论：**设备侧 gadget 函数没真正拉起链路**，不是 Windows 网卡驱动问题，也不是 dropbear 没握手——链路层就没通。
- 静态解包正常 rootfs（`systemfs.fs` → `$env:TEMP\sysfs-extract`）：`/etc/init.d` 无任何 rndis/android_usb/usb 配置脚本；`/etc/network/interfaces` 里 gadget 网卡写的是 **`usb0`（g_ether）静态 192.168.7.2/24**，而 wrapper v3 写的是 `android_usb/android0/functions=rndis` + `rndis0`。**两套 gadget 框架/网卡名可能不一致**：正常内核若没注册 android_usb configfs 框架、手柄是另一套 HID 驱动起的，则 wrapper 写 `android0` 节点全是空操作，RNDIS 永远起不来——这是当前首要怀疑点，进 FEL 核实节点是否存在。
- **待进 FEL SSH 核实（正常开机无 SSH，只能回恢复环境查 sysfs/驱动与节点，不能在正常系统内跑）**：
  1. FEL 恢复环境里能成功起 RNDIS 的脚本是哪个（`/etc/init.d/*rndis*/*net*/*usb*`），真实写的节点路径、网卡名、enable 顺序；
  2. 该 sysfs 节点（`/sys/class/android_usb/android0` 或 configfs `/sys/kernel/config/usb_gadget/`）在**同一内核**下是否存在；FEL 与正常 rootfs 用的是同一个 uImage/dtb，节点能力一致，可据此判断正常系统能否复用；
  3. 正常 rootfs 里 `usb0`/g_ether 相关模块或内置驱动名；再决定 wrapper 改走哪套框架（rndis0 vs usb0/g_ether）、网卡名与地址。
- 连上后先确认 dropbear 活着：`ps | grep dropbear`；再在原厂 app 停留窗口内跑 `sh /mnt/UDISK/system/retro/tools/snapshot.sh`，拉回快照落 `backups/live-<ts>/snapshot.txt`。
- 若 RNDIS 仍未枚举：先看 wrapper 日志 `retro/log/boot.txt` 里 `ssh:` 行（注意正常系统 nande 才挂 `/mnt/UDISK/system`，FEL 内路径 `/var/volatile/tmp/ggm-e/retro/log/boot.txt`），确认是 gadget 节点不存在、enable 失败还是 dropbear 起不来；**一次只改一处**。
- 快照对照基线：FEL 默认态 GPIO/bias/寄存器 + 本轮 0e 节原厂 fd 清单（仅 gpio1/105/132 读值 + pwm0 写 + PCM，无 128/controlC0）。

**FEL 内 USB gadget 框架核实（2026-12-14 晚，同一份 uImage/dtb，节点能力与正常系统一致）**：
- FEL 走 **android_usb 框架**（不是 configfs）：`/sys/class/android_usb/android0/`，子函数 `f_accessory/f_acm/f_adb/f_ffs/f_mass_storage/f_mtp/f_ptp/f_rndis`；平台驱动 `otg manager`、`sunxi_usb_udc`。configfs `/sys/kernel/config/usb_gadget/` 为空。
- FEL 成功起 RNDIS 的脚本 `/etc/init.d/rndis.sh`：`echo rndis > android0/functions` → `echo 1 > android0/f_rndis/wceis` → `echo 1 > android0/enable` → `ifconfig rndis0 169.254.215.100 netmask 255.255.0.0`。这与 wrapper v3 写法一致；wceis 在 `f_rndis/` 子目录（不在 android0 根）。
- FEL 实测活体：`idVendor=18d1 idProduct=0001 state=CONFIGURED functions=rndis enable=1`，`rndis0` 已起、SSH 22 通。**证实同一内核下 android0 节点存在且可配 rndis**，0e.1 里"节点可能不存在"的怀疑排除。
- **新定位（首要怀疑）**：wrapper v3 是"先起 rndis → 再 `&` 起原厂 app"。正常系统下原厂 app 运行时把 USB 重配成手柄 HID（`VID_1F3A PID_EFE8`），**很可能把 rndis function 顶掉/重载 gadget**，导致链路层起不来（Windows 见 1F3A EFE8 HID，但 rndis0 无地址）。修正方向：把 rndis+dropbear 移到 **kill 掉原厂 app 之后、exec 菜单之前**再拉起（此时无 app 抢占 USB）；或先 `echo 0 > android0/enable` 停掉旧 gadget 再写 functions。注意：这样抓不到"原厂出声窗口"的活体快照，但能先验证正常系统里 rndis 能否被我们自己的进程拉起；活体快照可改在 kill app 后的菜单态抓，或保留两段式（app 窗口内尝试一次、kill 后再保一次）。
- 正常 rootfs `/etc/network/interfaces` 只有 `usb0`(g_ether) 静态 192.168.7.2/4，init.d 无 usb 脚本；手柄 HID function 由 app 运行时写 android0 节点配置（rootfs 脚本层不碰）。

**同芯片案例调研（2026-12-14 晚，WhyCan 10526 / CSDN F1C200S 音频驱动）**：
- WhyCan 10526：F1C100s speaker-test 只有上电吧嗒声、DMA/驱动都正常；根因是 **mixer switch 没开**，`tinymix -D 1 set 2 1` 把 switch 置 1 后即出噪音。音量设大无效，关键是开关。
- CSDN F1C200S：声卡默认关闭，要配通道开关+音量；最小三项 `set 1 63`(HP vol)、`set 2 1`(HP playback switch)、`set 13 1`(MIC 采集)；其 25 控件表与我们 41 控件同构（DAC Playback Volume / Headphone Playback Switch / Left/Right Mixer Left/Right DAC Playback Switch / Headphone Source Route）。
- **对照现役 41 控件**：FEL 默认 `External Speaker=0`、`SPK_L/R Mux en=0`、`dac L/R chan en=0`、`dac L/R analog output mixer en=0`、`dac L/R mixer mute: L/R dac=0`、`dac L/R mute=0`，仅 `head phone power=1`、`head phone volume=59`、`dac digital volume=0`。同芯片证据倾向：无声是输出腿 switch 该开没开；但我们此前 FEL 置开关后 bias 仍 Off、腿不上电，且原厂活体这些 SPK/Mux/analog en 也是 0（0e 节），所以不能排除"原厂另有系统级功放/偏置使能"。**两种根因必须靠正常系统活体快照区分**（任务 #20）。

**司徒成品不可直接移植（2026-12-14 核实）**：`gambatte_sdl`/`gui4ggm` NEEDED 为 uClibc（`/lib/ld-uClibc.so.0`、`libc.so.0`）+ SDL1.2 全家桶（`libSDL-1.2`、`libSDL_image-1.2`、`libSDL_mixer-1.2`、`libSDL_ttf-2.0`）；现役 rootfs 是 **musl**（`ld-musl-arm.so.1`/`libc.so`），libc ABI 不兼容，且 rootfs 精简无 SDL 库。照搬成品做音频对照需连 uClibc + SDL 全家桶一起搬进 nande（空间余约 1713K，不现实），此路暂缓；音频结论仍以司徒**内核 dac.c 裸寄存器初始化**为参照（0f 节），app 层不借成品。

## 0d. 2026-12-14 【已作废】GPIO 128 = 喇叭功放使能脚（旧结论，被 0e 翻案，仅留档勿再引用）

**取证方式**：设备在 FEL 恢复环境（SSH 169.254.215.100，rndis+dropbear `-B -R` 已自启），手动按 `gameapp.sh` 默认分支拼好 `/tmp/assets.bin`（DATE01+IMG07+DATE02+DATE03+DATE04+ROM07，5.2M），`cd /tmp/ggm-e && LD_LIBRARY_PATH=/tmp/ggm-e ./app.orig` 后台跑原厂 app（pid 存活，12MB），在其运行态抓 `/sys/kernel/debug/gpio`、PWM、DAPM bias、codec 寄存器。

**活体 GPIO 清单（原厂 app 运行时）**：
| GPIO | 方向 | 值 | 定性 |
|---|---|---|---|
| **128** | **out** | **hi(1)** | **喇叭功放使能脚——整机唯一输出脚** |
| 1 | in | hi | 输入（检测/其他），勿动 |
| 105 | in | lo，edge=rising | 中断/轮询输入脚，勿动 |
| 132 | in | hi | 输入脚，勿动 |
| 36 | in | lo | 内核预留 |
| 133/134/135/136/137/138/139 | in | hi | 方向/TL/TR/Start 按键 |

- 原厂运行时 PWM0：period 80000 / duty 80000 / enable 1（**背光**，非音频）。
- 原厂运行时 codec 寄存器：`DAC_CNT=0x2d7cec`（DMA 在消费）、`DAC_DPC=0x80000000`、`DAC_FIFOC=0x1600f10`、`DAC_FIFOS=0x3804`、`DAC_DG=0x0`——与自制探针跑完几乎一致，**证明 DAC/PCM/DMA 通路本身正常，差异只在 128 这个功放使能脚**。
- 停掉原厂 app 后 gpio-128 仍保持 `out hi`（sysfs 释放后脚位电平保留）；128 电平可写 0↔1，行为符合功放使能控制。
- 反汇编旁证：GPIO 写 helper（0x27acc / 0x27f00 段）snprintf `gpio%d/%s` → open → pwrite；引脚号 128(0x80) 作为参数传入。早先静态只扫到 132/105，漏了运行时填入表槽的 128。

**源码修复（VM `gbsrc/retro/retroapp.c`，已编译）**：
- 新增 `amp_enable()`（紧跟 `sysfs_wr` 之后，约 1461 行）：`access gpio128/direction` 不存在则 `echo 128 > /sys/class/gpio/export` → usleep 80ms → `direction=out` → `value=1`，日志 `amp: gpio128 enabled (out high)`。前向声明加在 242 行。
- 调用点：`audio_open()` 开头（PCM 打开前拉高功放）。菜单无声不需要这只脚，未动 `menulauncher.c`。
- **新编产物（VM `out/`，尚未上机，NAND 仍是旧基线）**：
  - `gbapp_arm` SHA `c0c20324b88b9a9006fdd7e0fe882ad5432e7ecf198c2d4f33fb58dcc7f6c211`（1702928B）
  - `nesapp_arm` SHA `18272430964a5a63a356d56f304b505f96ec5fd07ba4cd19fa4934b68087aba2`（1604600B）
  - `menulauncher_arm` SHA `bb0892c493839b3eae5314f42c1b67e4245a7844c88fb0c8061cc2e15e25a654`（63116B，未改逻辑，仅重编）
- 二进制已确认编入：`/sys/class/gpio/export`、`/sys/class/gpio/gpio128/direction`、`/sys/class/gpio/gpio128/value`、日志串、立即数 `#128`。

**已执行（2026-12-14 本轮）**：
1. VM 源码已提交 `8e7da08`「音频：补喇叭功放使能脚 GPIO128（out 高），复刻原厂活体基线」。
2. 三件经 CDN 下传 Windows `prepared/`：`gbapp_amp128_arm`（`c0c20324…`）、`nesapp_amp128_arm`（`18272430…`）、`menulauncher_amp128_arm`（`bb0892c4…`），本地 SHA 与 VM 一致。
3. 写前整分区备份：`backups/retro-amp128-pre-20261214-114244/nande.img`（26214400B，SHA `9051ce4f27580112247073932d359059bf935ac86daff561eddbfcdacc991bee`，本地/设备一致），回滚 `python tools/write_app_patch.py --restore backups/retro-amp128-pre-20261214-114244`。
4. **本轮只换 gbapp（一次一改）**：设备内旧件留档 `retro/rollback/gbapp_amp128-pre-10fbce95`；新 gbapp 落位 `/var/volatile/tmp/ggm-e/retro/gbapp_arm`，回读 SHA `c0c20324…` 一致。nesapp/menu/retro.cfg/app 四件哈希未变（仍为现役基线）。nande 已 sync、卸载。
5. FEL 内复现 `amp_enable()` 序列：gpio128 dir=out val=1 active_low=0，sysfs 写入无报错。

**当前 NAND 现役件（2026-12-14 写入后实测回读）**：
| 件 | SHA256 | 说明 |
|---|---|---|
| `app` | `1a30a90f6cf2875201cd7ba7f65c51160d42203f151ce29a95e9da7f4d2f84ff` | wrapper 未动 |
| `retro/menulauncher_arm` | `522964f314fa6aadcdd9d6d543c78515670ae015b98cd28aedff7b786582790e` | 菜单未动 |
| `retro/gbapp_arm` | `c0c20324b88b9a9006fdd7e0fe882ad5432e7ecf198c2d4f33fb58dcc7f6c211` | **本轮新版：含 gpio128 功放使能** |
| `retro/nesapp_arm` | `8cae729ac9f0664341ee0999e8b3c9ccf5b06cff9349c7b1d74cbd7ca4123c71` | FC 旧件（非重点，未换） |
| `retro/retro.cfg` | `2a49b529947cbd8d2b178385cdf34594c690f4125597b3a7b5858007526333f3` | 配置未动 |

**真机复测结果（2026-12-14 用户反馈）**：换上 amp128 gbapp 正常开机进 GB/GBC，**喇叭仍无声**。设备当前正常开机枚举成手柄（`VID_1F3A PID_EFE8 Nintendo Classic`，OK），无 RNDIS、无 SSH，`retro/log.txt` 尚未回读。

**128 判定的不确定性（必须在 FEL 用受控对照复核，不要再凭单次活体快照下结论）**：
- GPIO 端口映射（F1C100s，每口 32）：1=PA1、36=PB4、105=PD9、128=**PE0**、132=PE4、133~139=PE5~PE11（方向/TL/TR/Start 按键）。
- 上轮活体：128 out hi 是原厂唯一输出脚；1/105/132 为输入。但"停掉原厂 app 后 128 仍保持 out hi"——若它是易失功放使能，关进程通常会掉；保持高电平说明它也可能是屏/外设上电锁存脚，**不能仅凭"唯一输出脚"就断定是功放使能**。
- 静态反汇编取不到运行时引脚号（RELATIVE 构造填槽），已确认不再硬解；引脚定性只能靠活体对照。
- DTB 旁证：codec 节点 `gpio_shdn=0`（无 codec 外部 shutdown 脚）；另有 I2C 扩展器 `twi@0x01c27000/io_expand@0x20`（`xp,pcf8574`，gpio_base 2040/0x7f8），但**原厂二进制 strings 里无任何 /dev/i2c、8574、扩展器路径**，原厂只走 SoC sysfs GPIO，未操作该扩展器。
- PE0 在 DTB VIP/LCD pinctrl 字符串列表里出现但无独立功能节点，属软件 GPIO；仍需活体确认其真实用途。

**回 FEL 后第一步取证（只读，先不刷机）**：
1. 挂回 nande 回读 `retro/log.txt`：确认是否打出 `amp: gpio128 enabled (out high)`、`audio: hw:0,0 ok rate=48000`、`aud: rms/drops/fails`——判断新 gbapp 是否真的走到了 amp_enable 与 PCM 打开。
2. 受控对照活体：FEL 内先后启动原厂 app.orig，在 ①刚启动未交互 ②运行出声窗口 ③kill 之后 三个时刻分别抓 `/sys/kernel/debug/gpio`（每个导出脚的 direction/value/edge/active_low）、PWM、codec 寄存器、DAPM bias；逐脚比对，锁定"随音频/功放变化"的脚，排除屏/背光/锁存类脚。
3. 若日志显示 amp_enable 已执行、128 确为 out hi 但仍无声：问题不在使能脚，回到 codec 输出腿/DAPM 路由（routeprobe 分组复现原厂活体 mixer 状态）。
4. 若日志显示 gpio128 导出/写值失败（路径或权限问题）：先修 sysfs 写入，再上机。

**回滚件（本轮写入前备份，可整体还原）**：`backups/retro-amp128-pre-20261214-114244/nande.img`，SHA `9051ce4f27580112247073932d359059bf935ac86daff561eddbfcdacc991bee`；设备内 `retro/rollback/gbapp_amp128-pre-10fbce95`（旧 GB 件 `10fbce95…`）。

**纠正旧结论（避免再走弯路）**：
- ~~之前"正常开机无 RNDIS/dropbear、无 SSH"判断不准~~（**2026-12-14 0e 节解包复核：原判正确**——正常 rootfs 无 rndis.sh/dropbear.sh/dropbear 二进制；RNDIS/dropbear 仅 FEL 恢复环境自启）。
- `gameapp.sh`（nandd `/etc/init.d/`）只按 debug GPIO 选 ROM 拼 `/tmp/assets.bin`，然后 `cd GAME_HOME && ./app`，**无任何 GPIO/PWM/功放/mixer 配置**；音频使能全在 app 运行时。
- DTB codec 节点 `gpio_shdn=0`（无外部 PA shutdown 脚）；~~板上功放另走 GPIO128~~（**0e 已证伪**，128 非原厂持有脚）。

## 0. 现役基线核对结果（2026-12-14 FEL 在线实测，先于一切改动读这一节）

**现役 NAND 件哈希（设备 `sha256sum` 回读，与记录一致，未被改动）：**
| 件 | 路径 | SHA256 | 大小 |
|---|---|---|---|
| 启动 wrapper | `app` | `f0203aa4ec0a0fcf71583f64dd1c234995191beaf2dbcd0f758a66b2f14e313c` | 2683B（wrapper v3 含 ssh_probe） |
| 菜单 | `retro/menulauncher_arm` | `cc508cc4ddfbcdca27b7f0a01c1749f8cc3578bd2624310bf053943b9c0384c3` | 67268B（**#26 设置页件**：SETTINGS 入口，SCREEN fit/1:1、BORDER on/off 写回 cfg） |
| GB/GBC | `retro/gbapp_arm` | `860d3365384c9c76490d1c9654917bffa84638b4179e5eb3a49fa63d32ae3629` | 1748024B（**本轮边框修复件 `2a2b0ac`**：双模式 view fit/1:1、border on/off；1:1 叠 DMG/GBC 边框，窗位对齐+调色板分桶，修紫框偏蓝/彩字被遮。声音仍是旧行为，未修） |
| FC | `retro/nesapp_arm` | `de6ac74fb81387406fcd244fd945be9d8ab9c57949fd17578bc60b4a18d360d7` | 1649688B（同源重编，FC 仍排后不重点验） |
| 配置 | `retro/retro.cfg` | `2a49b529947cbd8d2b178385cdf34594c690f4125597b3a7b5858007526333f3` | 127B（未动） |

### #24 缩放/居中件（已上机，2026-12-14 16:20，待真机冷启动看观感）
- `gbapp_offscale_arm` 1707040B，SHA256 `33137367576f32c036a3c472d3d25ab0bf6dce40a104ad2b7ae783b3ad68e6fb`，CDN `https://aka.doubaocdn.com/s/2oTxgRURcF`，Windows 副本 `prepared/gbapp_offscale_arm`。
- 改动：retro.cfg 新增 `scale`(百分比,0=自动) / `xoff` / `yoff`(像素,-1=自动居中)；layout 偏移越界钳制；命令行 `--scale` 优先于 cfg。Git 里程碑 `7d69b36`。
- **写前整分区备份**：`backups/retro-offscale-pre-20261214-20261214-161820/nande.img`（26214400B），备份时分区 SHA `c039a1b79651d7691cc6f1f53f33fa9a68aa4df93d42a2242e5b1ee0b2e74ce8`，本地/设备一致；回滚 `python tools/write_app_patch.py --restore backups/retro-offscale-pre-20261214-20261214-161820`。写后分区 SHA `7b40713b687c693bb37788c102ad8a6a74c2b4cb848f4940a72e970cc20a093d`（分区 SHA 含可变数据，判基线只认单文件 SHA）。
- 被替换的声音对照件 `71d98ae4…`（1702928B）本地 `prepared/gbapp_stockalign_arm` + 上述整分区镜像兜底；设备内未留副本（移到 /tmp/retired，重启即失）。
- **待真机动作**：正常开机进 GB/GBC，看画面是否按自动缩放居中；若偏移/比例不合适，先改 retro.cfg 的 `scale/xoff/yoff`（不动二进制），按观感微调（参照司徒 GB 上移、GBC 下移）。
- 注意：本地另编出的 nesapp `5fd71f26…`、menu `bb0892c4…` 是编译环境差异产物，**不上机**；现役 FC `8cae729a…`、菜单 `522964f3…` 保持不动。

- 分区 `/dev/nande`：23.2M，写 #24 件并清旧回滚件后已用 16.39M，可用 **6602K（71%）**；ROM 数量 GB 27 / GBC 6 / FC 6，MD/SMS 已移除。本轮把设备内 5 件过时回滚/探针（`c0c20324…`/`10fbce95…`/`ac921944…`/旧 nes `f606b7df…`/`mixprobe_dyn`）移到 /tmp/retired，本地 prepared + 分区镜像兜底。
- 整分区镜像哈希会随日志/save/playtime 等可变数据变化，**不能用整分区 SHA 判二进制是否被改**；判基线只认上面 5 个件的单文件 SHA。整分区回滚件 `backups/retro-audio-mixdef-pre-20261212-191747/nande.img`（26214400B，SHA `465040ab…`，manifest 记录完好），回滚命令 `python tools/write_app_patch.py --restore backups/retro-audio-mixdef-pre-20261212-191747`。
- 注意：设备内 `retro/manifest.json` 是 12-12 旧包记录（含已删 MD/旧件哈希），**不要拿它当现役基线**。
- 挂载点：FEL 内 nande 挂 `/var/volatile/tmp/ggm-e`（`/tmp/ggm-e` 软链到这里），ro；nandd 挂 `/var/volatile/tmp/ggm-d`（squashfs 只读）。

**下一步（唯一主项：GB/GBC 声音）**：FEL 静态已榨干，断点在"正常开机原厂 app 活体到底把哪些 GPIO/PWM/mixer/codec 腿拉起来"。需正常开机跑原厂出声窗口内抓活体快照：
- 脚本 `tools/snapshot_live.py`（正常开机 dropbear 空密码走 **password auth**（`auth_password("root","")`，失败回退 `auth_none`），只读快照落 `backups/live-<ts>/snapshot.txt`；`--push` 先传 mixprobe）；旧 FEL 版 `tools/_tmp_snapshot.sh` 仅 FEL 用。注意 FEL 的 `devsh.py` 是 `auth_none`，正常开机不能直接套。
- 快照后对比 FEL 默认态，锁定原厂 GPIO 导出清单/方向/值、PWM 周期占空比、mixer 开关、codec 寄存器与 bias；再在自制 `panel_init()`/新增 `pa_init()` 复刻。

## 0a. 2026-12-14 本轮实测新结论（设备在线 FEL 恢复环境，SSH 169.254.215.100）

**已排除的早期假设（真机/反汇编证据，不要再绕回去）：**
- alsa-lib 版本差异排除：静态 1.2.11 探针与动态链厂商 1.1.8 探针在 `hw:0,0` 行为完全一致（avail 恒定、每拍 epipe）。
- 设备名/插件链排除：`default` / `plughw:0,0` / `hw:0,0` 三路径行为完全一致。
- PCM 参数差异排除：反汇编现役 `app.orig_stock`（SHA `7630dd13…`，466080B，已拉回 Windows `prepared/app.orig_stock`）确认原厂参数与我们逐项一致：access=3(RW)、format=2(S16_LE)、channels=2、rate=48000、period=200、buffer=1600、mode=0x90000；原厂 PLT **只有 PCM 14 个函数**（open/any/acc/fmt/ch/rate/per/buf/params/writei/avail/recover/close/sizeof），**无任何 snd_mixer_* 符号**；字面池含 48000、32000，无 44100；设备名字符串只有 `default`。
- **PCM/DMA 通路本身正常**：新编灌饱探针 `fillprobe_dyn`（VM `gbsrc/probe/fillprobe.c`，不 usleep 连续写）在 `default 48000` 下 **400/400 次写入成功、0 欠载、0 短写**，avail 1400→14→50 稳定，DMA 在消费。旧探针每拍 epipe 只是 usleep 喂得太慢的软件欠载，不是链路阻断。
- 恢复环境 `/proc/asound/card0/pcmC0D0p/status` 全程为空（该内核驱动不回读 running state），不能用 status 判断；`/proc/asound/card0/id=audiocodec`。

**当前断点：codec 模拟输出腿未上电（DAPM/混音器开关默认全关）。**
- 探针播放期间寄存器：`DAC_DPC=0x80000000`（仅 DAC 使能位，其余 0）、`DAC_DG=0x0`、DAPM `PM State: Standby`；空闲基线 `DAC_CNT=0xcedd4`，播放时 `0xd5e88`。
- mixer 列举探针 `mixprobe_dyn`（VM `gbsrc/probe/mixprobe.c`，动态链厂商库）列出 **41 个控件**及恢复环境默认值（见下）。关键默认：`Headphone`=0、`External Speaker`=0、`SPK_L/R Mux ... en`=0、`dac: left/right chanle en`=0、`dac: left/right analog output mixer en`=0、`dac: left/right mixer mute: left/right dac`=0、`dac: left/right mute`=0、`head phone power`=1、`head phone volume`=59(0..63)、`dac digital volume`=**0**(0..63)。
- 现役 `audio_mixer_init()` 只 `mix_open` + 抬 `dac digital volume`/`head phone volume` 到 63，**不动任何开关**；DAC 通道使能/接入混音器/HP/SPK 开关仍是默认 0。
- 待验证假设：需要按正确极性打开输出腿（DAC chan en、analog output mixer en、dac 接入混音器 mute 位、HP/SPK 开关），数字音量先抬到非 0；极性以源码 `mix_route_good()` 注释为参照，但此前整路重写曾掐断声音，**一次只开一组腿，分别用耳朵确认**。
- 设备内探针：`/tmp/sndprobe_dyn`（旧正弦，SHA `15eeec44…`）、`/tmp/sndprobe_static`（静态 1.2.11）、`/tmp/fillprobe_dyn`（灌饱，SHA `60db8ffa…`）、`/tmp/mixprobe_dyn`（列控件，SHA `2a2017d3…`）、`/tmp/stockprobe_dyn`（严格对齐原厂：无 sw_params/prepare/start/无 mixer，前后 dump 寄存器，SHA `9a106d018777135dcf1ceffa45d3be7b7de436dde9d0ccdf5bbbbe4e5e8ca5a4`，9592B；源码 VM `gbsrc/probe/stockprobe.c`，Windows `prepared/stockprobe_dyn`）。
- 注意：`/tmp` 内探针重启即失；NAND 现役件哈希未变（见第 2 节）。

**stockprobe 严格对齐原厂实测（2026-12-14 FEL）**：hw_params 后**不做** sw_params/prepare/start，也不开 mixer，直接 writei 方波 → **400/400 全成功、0 欠载、0 短写、0 epipe**，avail 1400→14→50 稳定；`DAC_CNT` 0xd64d0→0xfca18（DMA 在消费）。播放后 `DAC_DPC=0x80000000`（仍只 DAC 使能位）、`DAC_FIFOC=0x1600f10`、`DAC_FIFOS=0x4e04`、`DAC_DG=0x0`。结论：去掉自研多做的 sw_params/prepare/start **不影响 PCM/DMA 通路**；断点仍在输出腿（codec 模拟开关 / 功放使能 GPIO）未被拉起。FEL 环境拿不到原厂活体 GPIO/mixer 快照。

**routeprobe 分组路由实测（2026-12-14 FEL，源码 VM `gbsrc/probe/routeprobe.c`，产物 SHA `f43d183f6ef18fe6058c119f7fd2fbc14f32bf6f471a85d9e8dc223197c2c4d7`，9588B；设备 `/tmp/routeprobe_dyn`，Windows `prepared/routeprobe_dyn`）**：对齐原厂开 PCM 后，把 mixer 开关分 5 组逐组置位，每组 dump 寄存器 + `/sys/kernel/debug/asoc/audiocodec/dapm/bias_level`：
- 组 A（DAC chan en + analog output mixer en）、组 B（DAC mute 0 + dac→mixer connect）、组 C（HP leg：head phone power/Headphone/source select/HP vol 63）、组 D（External Speaker + SPK_L/R Mux en）：**开关全部 set 成功（无 miss，仅 `dac: left chanel en` 拼写 miss，走 `chanle` 别名），但 DAPM bias 全程 `Off`，`DAC_DPC` 始终 `0x80000000`，模拟输出腿未上电**。
- 组 E：只把 `dac digital volume` 抬到 63 → `DAC_DPC` 才出现 `0x0003f000`（DAC 输出/数字音量位），但 bias 仍 `Off`、`DAC_DG=0x0`。
- 结论：**这些 mixer 开关是静态控件，单独置位不触发 DAPM 偏置上电**；FEL 里 PCM open/writei 本身也没把 codec 拉到 Running。要在正常开机真机上由原厂 app 完成 GPIO 使能 + DAPM 上电，FEL 静态开 mixer 不足以复现活体通路。`codec_reg` debug 节点为空；bias 节点 `/sys/kernel/debug/asoc/audiocodec/dapm/bias_level` 可读（Off/…）。

**新线索：滚轮/功放 GPIO 与 PWM（2026-12-14 用户提示 + 设备实测）**：
- 音量滚轮经 `1c24800.tp_adc`（驱动 `sunxi-misc-tpadc`，设备树节点 `tp_adc@0x01c24800`）读 ADC，`/sys/devices/soc/1c24800.tp_adc/value`；恢复环境读数 6~22 浮动，用户已把滚轮滚到最大。ADC 读取函数（反汇编 0x270a4）把滚轮数值在 200~上限间线性映射成浮点音量，**不是 GPIO/PWM 配置**。
- 原厂 app 反汇编还操作了：`/sys/class/gpio/export`+`/sys/class/gpio/gpio%d/%s`（导出 GPIO，路径名 `direction`/`edge`/`both`/`rising`）、`1c21000.pwm/pwm/pwmchip0/pwm0/duty_cycle`+`pwmchip0/export`、`1c23400.battery/{capacity,voltage,adc}`、`/sys/kernel/screen_update/update`。GPIO/PWM 配置函数簇在 0x27518（snprintf 拼路径→open→write），调用现场 0x280e8（GPIO）、0x280f0（PWM）；对象字段 0x38/0x3c 存两个 GPIO 句柄，0x30 存 PWM 句柄。
- **GPIO 静态解析边界**：0x27a88 起的 4 路表第二字落在 `.data.rel.ro` vtable 区（type=23 RELATIVE，addend 指向 .text 函数槽），GPIO 号由 C++ 构造函数运行时填入，**静态 ELF 内读不出最终引脚号与方向值**；DTB 未定义这两个号（GPIO 键在 0x24/4/5~0xb 段）。pwm0 在 FEL 恢复环境未导出（`/sys/class/pwm/pwmchip0` npwm=2，无 pwm0.0 节点）；`gpiochip0` base=0 ngpio=192，132/105 在范围内。
- **GPIO 常量定性（2026-12-14 反汇编精读）**：全二进制 `mov #imm` 里真正像 GPIO 号的只有 **132(0x84)** 与 **105(0x69)**；`136(0x88)` 全部是 `_ZdlPvj`(delete[]) 的元素尺寸参数，**不是 GPIO**。105 段在 export 后向 gpio 节点写 `edge`=`both`（4 字节 "edge"、6 字节 "both"），是**中断/轮询输入脚**；132 段只 open 存句柄到对象字段 0x3c，未见方向/值写出。两者都不像功放输出使能脚——**功放使能是否真走 GPIO、还是 codec DAPM 内部上电，静态无法定论，以活体快照为准**。
- **活体 SSH 前提（2026-12-14 真机实测纠正，旧判断作废）**：`/etc/shadow` root 空密码（`root::`），dropbear 参数 `/etc/default/dropbear` = `-B`（允许空密码）。但**正常开机时设备 USB 枚举成手柄类 `VID_1F3A PID_EFE8`（PnP 状态 Unknown），RNDIS 网卡没有枚举、dropbear 也没起来**——Windows 网络适配器里找不到 169.254 RNDIS，`snapshot_live.py` 报 "no RNDIS address found"；当前设备也**没有可用 COM 串口**（`303A/0FCA` 串口均为历史残留 Unknown 状态，非本机当前接口）。历史上所有 SSH/169.254.215.100 连接都是 **FEL memboot 恢复环境**下的，不是正常开机。
- **三条取活体基准的可行路径（按成本排序）**：
  1. **改 wrapper 先起网络服务再跑原厂 app**：在 `/app` wrapper 里、`$STOCK` 之前，先 `ifconfig usb0 169.254.215.100 netmask 255.255.0.0`（或加载 rndis gadget）+ 后台起 `dropbear -B`，再跑原厂 app 出声窗口内 SSH 抓快照。改动落在 nande wrapper，基线备份已有，可回滚。
  2. **FEL 恢复环境内静态/探针继续推**：已确认 PCM/DMA 正常、断点在输出腿；在 FEL 里按正确极性逐组开 codec 腿并用寄存器位变化判断哪条腿被拉起（不依赖耳朵），再把复刻写进自制 app。
  3. **硬件串口 console**：F1C100s UART0 = `ttyS0,115200`（内核 cmdline 已带），但板上是否引出 TX/RX 触点需开盖实测；当前 USB 没有枚举串口。
- 注意：`VID_1F3A PID_EFE8` 是 GG Micro 手柄 HID 功能，由原厂 app/内核 gadget 配置切到该模式；RNDIS/dropbear 是 FEL 恢复 rootfs 里 init 脚本拉起的，正常 NAND rootfs 不拉起。
- **解包原厂 `systemfs.fs` 核实（2026-12-14，sqfs2tar 转 tar）**：正常 NAND rootfs 的 init.d 里**只有** `gameapp.sh`（挂 nande → 按 debug GPIO 选 ROM/assets.bin → `cd GAME_HOME && ./app`）、`mass-product-test.sh`、`sysfs.sh`、`networking`(ifup -a) 等，**没有 `rndis.sh`、没有 `dropbear.sh`**；`/etc/default/usbd` 为空。RNDIS 配置原文（来自 FEL 恢复镜像 `rndis.sh`）：
  ```
  echo "rndis" > /sys/class/android_usb/android0/functions
  echo "1" > /sys/class/android_usb/android0/f_rndis/wceis
  echo "1" > /sys/class/android_usb/android0/enable
  ifconfig rndis0 169.254.215.100 netmask 255.255.0.0
  ```
  dropbear：`/sbin/dropbear -B -R`（`-B` 允许空密码，`-R` 首跑生成 host key），bin 在 `/sbin/dropbear`。
- **要在正常开机开 SSH，唯一软件路径**：改 nande wrapper `/app`，在 `$STOCK`（或我们菜单）之前加这段——先写 android_usb gadget 节点切 rndis、`ifconfig rndis0`、后台起 `dropbear -B`；再跑原厂 app。这样原厂出声窗口内就能 SSH 抓活体 GPIO/PWM/mixer/寄存器快照。改动只动 wrapper（nande），整分区备份 `465040ab…` 可回滚；`/sbin/dropbear`、`/sys/class/android_usb/android0` 在正常 rootfs 是否存在需上机先 `ls` 核实（恢复镜像有，原厂 rootfs 待验）。
- **自制源码对照**：`retroapp.c` 只有 `panel_init()` 配背光 PWM（export 0 → period 80000 → duty 80000 → enable 1，lcdporch 24），**完全没有导出/配置任何 GPIO**（grep 无 gpio sysfs 写）。原厂在同一初始化现场先跑 GPIO 配置 0x27518 再跑 PWM 0x27b90，这是与自制 app 的关键缺失项之一。

**启动脚本已逐份核查（2026-12-14，设备 nandd 只读挂载 `/tmp/ggm-d`）：**
- `/etc/inittab` 走 runlevel 5；`/etc/init.d/rcS` 调 `/etc/rcS.d/S??*`。
- rcS.d 全量：S02banner.sh、S02sysfs.sh、S03mountall.sh、S04fs-setup-vivid.sh、S04udev、S05mass-product-test.sh、S05modutils.sh、S06alignment.sh、S06checkroot.sh、S06devpts.sh、S07bootlogd、S29read-only-rootfs-hook.sh、S36bootmisc.sh、S37populate-volatile.sh、S38dmesg.sh、S38urandom、S39hostname.sh、S40rndis.sh、S50dropbear.sh。
- **没有任何脚本配置 GPIO 功放/PWM/mixer/音频开关**：`S02sysfs.sh` 只挂 proc/sysfs/debugfs/configfs/devtmpfs；`S05mass-product-test.sh` 只起产测 app；`gameapp.sh`（init.d）只按按键读 debug gpio 拼 assets.bin，然后 `cd GAME_HOME && ./app`，`export LD_LIBRARY_PATH=…:${GAME_HOME}`，`ulimit -s 1024`；`udev local.rules` 只给触屏建软链。
- 结论：**音频使能/路由既不由内核脚本拉起，也不由 init 脚本做，全部在原厂 `./app` 运行时完成**（PCM + 其内部 GPIO/PWM 操作）。

**DTB 已成功解析（标准 FDT，magic d00dfeed，struct 0x48 / strings 0x94e4）。codec 节点 `/soc/codec@0x01c23c00` 基准值：**
- `gpio_shdn = 0x0`（**无外部 PA shutdown 引脚**，功放使能不靠 shutdown GPIO）
- `headphonevol = 0x3b`(59)、`spkervol = 0x1b`(27)、`maingain = 0x4`、`hp_dirused = 0x0`、`pa_sleep_time = 0x15e`(350)；`status=okay`
- `sound@0` = `allwinner,sunxi-codec-machine`（cpudai 0x4c ↔ codec 0x4d），`hp_detect_case=0`；`sound@1` = nau8540 DAUDIO（本板未用）；`sound@2` = spdif（未用）。
- pwm 节点 `/soc/pwm@01c21000`：`pwm-number=2`；`pwm0_para/pwm_used=1`，`pwm1_para/pwm_used` 空。LCD 用 `lcd_pwm`（freq 0x30d4），不是音频。
- 解析脚本：`tools/_tmp_dtb_parse2.py`（读 codec/sound 节点原始 4 字节字）。

**原厂 PCM 初始化反汇编（现役 app.stock_now，0x36da8 起）确认：**
- 调用序列：`snd_pcm_open`(mode 0x90000) → hw_params_any → set_access(3) → set_format(2) → set_channels(2) → set_rate_near(48000) → set_period_size_near(200) → set_buffer_size_near(1600) → `snd_pcm_hw_params`，**之后直接起写线程**；**没有 sw_params、没有显式 prepare、没有 start**；PLT 无任何 `snd_mixer_*`。
- 对比现役源码 `open_stock_pcm`：hw_params 后额外做了 sw_params(start_threshold=period / stop_threshold=buffer / avail_min=period) + 显式 `snd_pcm_prepare`；`audio_mixer_init` 打开 mixer 只抬两个音量、不动开关。这两处是与原厂行为的偏差点，待真机对照（见下节排查顺序）。
- 恢复环境空闲 codec 寄存器：`DAC_DPC=0x80000000`、`DAC_FIFOC=0x1600f00`、`DAC_FIFOS=0x80800c`、`DAC_CNT=0xd64d0`、`DAC_DG=0x0`、`ADC_*=0`。无 `/etc/asound.conf`；`/usr/share/alsa/alsa.conf` 默认 card0/device0。
- 恢复环境没有 fb/输入/显示，且功放 GPIO/PWM 未初始化；**最终出声/音量必须在正常开机真机上由用户耳朵确认**，FEL 环境只能查 PCM 通路与寄存器。

**下一步取证：正常开机活体快照（2026-12-14 规划，尚未执行）**：
- 关键事实（**已被 0e 节解包核实推翻**）：旧记"正常开机 `rndis.sh` 配 rndis0、`S50dropbear.sh` 自启 dropbear"不成立——正常 rootfs 根本没有这两个脚本、也没有 dropbear 二进制；rndis/dropbear 只在 FEL 恢复 rootfs 拉起。要在正常开机开 SSH，必须改 wrapper 带上 dropbear 并手动切 rndis（见 0e 下一步）。
- 快照脚本：`tools/_tmp_snapshot.sh`（只读，不写设备）；内容：ps、`/sys/class/gpio/gpio*/{direction,value,edge}`、`/sys/class/pwm/pwmchip0/pwm*`/{period,duty_cycle,enable,polarity}、codec `audio_reg_debug/audio_reg`、DAPM bias_level、`/tmp/mixprobe_dyn hw:0`（设备无 tinymix/amixer/aplay）、/proc/asound。
- 执行方式：设备正常开机（不进 FEL）→ 等原厂菜单/游戏出声 → Windows 侧 `python tools/devsh.py "$(cat tools/_tmp_snapshot.sh)"`（或先 `push_chunk` 脚本到 `/tmp` 再 sh）→ 拉回 `/sys/class/gpio` 导出清单与 direction/value，这就是原厂 GPIO 使能脚基线；再据此在自制 `panel_init()`/新增 `pa_init()` 里复刻同款 export+direction+value。
- 注意：原厂 app 被 wrapper 在 D 秒后 kill，快照要在停留窗口内完成；dropbear 若是 `auth_none` 之外的密码模式需先确认（FEL 用的是 `auth_none`，正常开机 dropbear 参数 `-R` 自动生成 key，auth 方式以真机实测为准）。
- 静态反汇编已确认读不出 GPIO 号（C++ 构造运行时填槽），**不要再在 ELF 里硬解引脚号**，以活体 sysfs 快照为准。

**41 控件默认值速查（mixprobe 输出，type=0）**：Headphone sw0; ADC FM vol0[0..7]; ADC INPUT GAIN vol3; ADC MIC Boost AMP en sw0; ADC MIC Boost AMP gain vol4; ADC PA speed sw0; ADC mixer mute FML/FMR/left ouput/linein/right ouput/mic 全 sw0; COS slop time vol1[0..3]; External Speaker sw0; LINEIN GAIN vol0; MICIN GAIN vol3; SPK_L Mux Left Mixer en sw0; SPK_R Mux Right Mixer en sw0; dac digital volume vol0[0..63]; dac: left analog output mixer en sw0; dac: left chanle en sw0; dac: left hpout to right hpout sw0; dac: left mixer mute: FM/left dac/linein/mic/right dac 全 sw0; dac: left mute sw0; dac: right analog output mixer en sw0; dac: right chanel en sw0; dac: right hpout to left hpout sw0; dac: right mixer mute: FM/left dac/linein/mic/right dac 全 sw0; dac: right mute sw0; head phone power sw1; head phone volume vol59[0..63]; hp left source select sw0; hp right source select sw0。

## 0. 本轮最新进展（2026-12-12 晚，音频 mixer 改向 + ROM 重整，已上机待真机验证）

### 0.1 音频：定位为"自制 mixer 把输出腿改哑"，已改为沿用 codec 开机默认路由

- **第三轮真机复测（2026-12-12 晚，用户反馈）：仍是没有声音。** mixdef 件（沿用 codec 默认路由，只抬音量）上机冷启动后，GB/GBC 能进游戏、运行正常，但喇叭无声。设备当前未在 FEL（RNDIS 未枚举），本轮尚未回读 `retro/log.txt` 音频行与 PCM state；下次进 FEL 先补这两项证据再改代码。
- 上一轮 sw_params 件（`ac921944…`）上机后真机复测：**GB/GBC 游戏运行正常，但仍无声**。设备 `retro/log.txt` 实测：`audio: hw:0,0 ok rate=48000`、`fails=0`（writei 全程不报错）、rms 非零（样本有数据），mixer 路由/音量都被我们设置过。
- 关键对照：原厂 `app.orig` 反汇编 **PLT 里没有任何 `snd_mixer_*` 符号**——原厂只开 PCM，完全不碰 mixer，codec 启动默认 DAPM 通路即可出声。结论：之前 `mix_route_good()` 重写全部播放开关/复用源，PCM 流和 writei 都正常，但被改动的某条路由/mux 把输出腿掐断，导致喇叭无声。
- 源码改动（VM `gbsrc/retro/retroapp.c` `audio_mixer_init`）：打开 mixer 后**不动任何开关**，只把 `dac digital volume`、`head phone volume` 抬到 63，其余保持 codec 默认（与原厂活体通路一致）。Git 提交 `63107ef`「音频：默认保持 codec 开机路由，仅抬音量，不再重写 mixer 开关」。
- 已上机产物（设备实测 SHA256）：
  - GB/GBC `gbapp_arm` `10fbce95b65625f9978ff7e2797d5079b094da1e7fd1a03882b4a98844910f80`（1702928B），本地 `prepared/gbapp_audio_mixdef_arm`。
  - FC `nesapp_arm` `8cae729ac9f0664341ee0999e8b3c9ccf5b06cff9349c7b1d74cbd7ca4123c71`（1604600B），本地 `prepared/nesapp_audio_mixdef_arm`（同源，FC 本来就暂不重点验证）。
  - 菜单 `522964f3…`、启动脚本 `1a30a90f…`、`retro.cfg` `2a49b529…` 未动。
- 设备内回滚件：`rollback/pre-mixdef/gbapp_arm`（`ac921944…`，上一轮 sw_params 件）、`rollback/pre-mixdef/nesapp_arm`（`f606b7df…`，旧基线 FC）。再上一版 GB 旧基线件 `41c186a3…` 只在本地 `prepared/gbapp_audio6_arm`（设备内重复副本已清理）。
- **第三轮已复测仍无声**；下一根因与补证据步骤见第 5 节：先进 FEL 回读 `retro/log.txt` 音频行与 `/proc/asound/pcmC0D0p/status`，再按 ① `NOMIX=1` 不打开 mixer 对照 → ② PCM state 是否卡 PREPARED → ③ alsa-lib 版本差异 → ④ `default` 设备解析 顺序排查。
- 整分区写入前兜底：`backups/retro-audio-mixdef-pre-20261212-191747/nande.img`，镜像 SHA `465040ab1a42b4094134a63a2907937b2f4f03b38b31ad08804eb09482aac4e9`；回滚 `python tools/write_app_patch.py --restore backups/retro-audio-mixdef-pre-20261212-191747`。本轮写入后分区 SHA `36beacbacc59cac55cc7219201edb8c17a63744ef44b8045c43247630cbd43a1`。

### 0.2 ROM 重整（按用户口径：MD/SMS 不用备份可全删；FC 只留几个；多放 GB/GBC）

- 设备现状（恢复环境实测）：**GB 27、GBC 6、FC 6**；`names.txt` 39 条映射与现存 ROM 一一对应（已清掉已删 FC 的死条目，备份 `names.txt.bak-stage-gbgbc`）。分区 24.2M，已用 18.2M，**可用约 3724KB（83%）**。
- MD/SMS：设备内 8 件（2 MD + 6 SMS）已从 NAND 移除；原始件本地留存于 `prepared/pack-20261212/`（`.bin`/`.sms` 及 `.gz`）。
- FC 只留 6：`fc_smb`、`fc_tetris`、`fc_kungfu`、`fc_galaga`、`fc_bubble`、`fc_adv_island1`；其余 15 个 FC 的 `.nes.gz` 本地留存于 `prepared/pack-20261212/gz/`，设备内已移除。
- 新增 GB 19 个 + GBC 2 个（均已解压核对 GB/GBC 魔数 `CEED6666`、gzip 有效、读标题写 names）：
  - GB：bkat(BATTLETOADS)、bom1(BOMBERMAN GB)、bubble(BUBBLE BOBBLE)、contra(CONTRA)、dd1(DOUBLE DRAGON)、dkong(DONKEY KONG)、metro2(METROID II)、mm1(MEGA MAN)、mm3(MEGA MAN 3)、ng3(NINJA GAIDEN)、pac(PAC-MAN)、prince(PRINCE OF PERSIA)、snow(SNOW BROS JR)、tmnt1(TMNT FOOT CLAN)、wario1(WARIO LAND)、castlevania2(CASTLEVANIA II)、dk_land(DONKEY KONG LAND)、harvest_moon(HARVEST MOON GB)、nettou(BIKKURI NEKKETSU)。
  - GBC：wario3(WARIO LAND 3)、metal_gear(METAL GEAR)。
- 注：`gb_sml1.gb.gz` 与设备现有 `gb_sml2.gb.gz` 标题都是 MARIOLAND2（重复），未上；`gb_cv1.gb.gz`（日文吸血）未上。
- 临时脚本：`tools/_tmp_stage_gbgbc.py`（选片推送+SHA 核对+names）、`tools/_tmp_prune_names.py`（清死映射）、`tools/_tmp_archive_fc.py`（FC 归档）；属一次性工具，验收稳定后可删。

## 0.3 开发路径与优先级（2026-12-12 晚，用户口径）

- **优化范围收敛到 GB/GBC**：FC 效果不好（缩放不清晰、卡顿、兼容性差）先停，不再投入；后续打磨/调试/验证都以 GB/GBC 为主。
- **当前交付链路：VM（编译）→ CDN 中转 → Windows → 设备**。VM 与 Windows 网络不互通（VM 走 169.254.112.0/20 eth0，Windows RNDIS 是另一网段 169.254.251.x），直连 HTTP/SSH 不通。跨环境二进制用 `FileBatchUpload` 上传 doubaocdn 拿短链 → Windows `Invoke-WebRequest` 下载到 `prepared/` → `tools/push_chunk.py` 分块推设备并回读 SHA 核对一致。此链路已跑通，后续沿用。
- **落地目标：本地 Windows WSL**。WSL 是最终开发环境形态（本地编静态 ARM 包、逐位复现哈希、无头冒烟过了再上机）。**当前先用 VM→Win→设备方案把声音解决；声音完整跑通后再把工具链/构建迁到本地 WSL**，不在声音没解决前折腾环境迁移。
- **入口通道（后续优化重点之一）**：当前方案保留原厂菜单，由 wrapper `/app` 从原厂菜单侧进入我们的 app；真机上"从官方菜单进入要等很久"。这条进入我们 app 的通道与操作（等待时长、触发方式）是声音之后的后续优化点，先记下来，不在本轮动。
- 顺序：先修声音（GB/GBC）→ 稳定后回归手感/SELECT 键、优化原厂菜单进入通道与等待 → 再迁 WSL 本地编译 → 里程碑固化。

## 0c. 一句话现状

- **菜单/游戏可进，按键手感与画面比例此前已验收舒适**；唯一未决是声音。第三轮 mixdef 件真机复测**仍无声**（GB/GBC 运行正常）。设备当前未在 FEL，下次先回读日志/PCM state 再改代码。
- 基线外壳未动：v2 wrapper（`1a30a90f`）、菜单 `522964f3…`、`retro.cfg`（`select=NONE`）。
- 旧验收件（GB `f5c3bc92…`/FC `d71a973a…`/MD `90a94503…`）已被覆盖、全盘核查无留存，不投入找回，只在第 2b 节留档备查。
- 故障现场镜像未丢，见第 3 节备份表。

## 1. 设备物理状态（2026-12-12 晚）

- **当前设备在 FEL 恢复环境**：RNDIS 已枚举，SSH `169.254.215.100:22`（auth_none root 空密码，本机 RNDIS IPv4 每次动态变，脚本自动发现）。nande 本轮写入后已 `sync; umount`，当前未挂载。
- 要真机验证：用户物理断电重插，从 NAND 正常开机（恢复环境无 `/dev/disp`、`/dev/fb0`、`/dev/input/event0`，菜单/游戏行为只能冷启动观察）。
- 干净 FEL 接入步骤：`sunxi-fel -l` 列出 `Allwinner F1C100s` → `tools/fel_boot_safe.bat` memboot 安全恢复镜像 → `wait_device.py` 等到 RNDIS + SSH 22。
- **模式自行判定（2026-12-14 用户要求：不要再停下来要求用户切模式）**：用户每次"插小孔 + 开机"进的是 **ROM FEL（BROM）**。判定三态：① `sunxi-fel list` 抓到 `Allwinner F1C100s` → ROM FEL，可直接 `fel-boot.bat` 载入内存跑恢复镜像，不写 NAND；② 出现 RNDIS（Remote NDIS ...）+ `169.254.215.100:22` 可连 → 恢复环境；③ USB 枚举成 `Nintendo Classic`（`VID_1F3A PID_EFE8` 手柄 HID）→ 正常系统，无 RNDIS/SSH。状态不明时先跑 `sunxi-fel list` 和 `Get-NetAdapter` 自查，不要反问用户。
- 恢复环境内核 3.10.65 armv5tejl。
- 本轮所有写入都在恢复环境下对 nande 做；写后 `sync; umount`，整分区回读 SHA 与本地备份一致。
- SSH `reboot` 仍被安全规则阻断，不能远程重启；验证必须用户物理断电重插。

### 恢复到干净 FEL 的物理操作（只能用户做，远程复位不了）

1. 拔 USB、断电（电池也断开），等 5 秒放电。
2. 按住电池仓内 FEL 触点，再插 USB/上电，进 BROM FEL。
3. 先让我跑 `sunxi-fel -l` 确认列出 `Allwinner F1C100s`，**确认干净后再引导**，不要对着卡住端点反复发命令。

## 2. NAND 逻辑状态（2026-12-12 晚恢复环境实测）

当前 NAND = v2 wrapper 基线 + 本轮音频 mixdef 件 + GB/GBC 扩库、FC 精简。下列哈希为设备实测：

| 件 | 当前 NAND SHA256 前16 | 大小 | 本地副本 |
|---|---|---|---|
| 启动脚本 /app | `1a30a90f6cf28752`（v2 好脚本，未动） | 1826 | `prepared/app_boot.sh` |
| 菜单 menulauncher_arm | `522964f314fa6aadc`（未动） | 63116 | `prepared/menulauncher_arm` |
| GB/GBC gbapp_arm | `10fbce95b65625f9`（本轮 mixdef 件） | 1702928 | `prepared/gbapp_audio_mixdef_arm` |
| FC nesapp_arm | `8cae729ac9f0664`（本轮同源 mixdef 件） | 1604600 | `prepared/nesapp_audio_mixdef_arm` |
| 配置 retro.cfg | `2a49b529947cbd8`（`select=NONE`，未动） | 127 | `prepared/retro.cfg` |

- boot.delay = 15；`nodisp` 标志已删除（历史止血，未回退）。
- 在线 ROM：GB 27、GBC 6、FC 6，共 39 项；`names.txt` 39 条映射一一对应。
- 设备内 `rollback/`：`pre-mixdef/`（上一轮 GB `ac921944…` + 旧 FC `f606b7df…`）、`app.v2-good`、`app.v3-wrapped`、`retro.cfg.baseline`、`names.baseline.txt`、`boot.delay.baseline`；旧 `pre-audio-sw/` 重复 GB 件已清（本地 `prepared/gbapp_audio6_arm` `41c186a3…` 留存）。MD/SMS 与多余 FC 已从 NAND 移除，本地 `prepared/pack-20261212/` 留存原始件。
- 分区 24.2M，已用 18.2M，可用约 3724KB（83%）。

故障新版（已不在 NAND，仅存档）：

| 件 | 新版 SHA256 前16 | 本地副本 |
|---|---|---|
| 菜单 | `bb0892c493839b3e` | `prepared/nightly/pack/retro/menulauncher_arm` |
| GB/GBC | `cad70f44107a4e10` | `prepared/nightly/pack/retro/gbapp_arm` |
| FC | `deadd87934eaf85a` | `prepared/nightly/pack/retro/nesapp_arm` |
| 配置 | `d37c098f77fbb2ec`（`select=STARTDIR`） | `prepared/nightly/pack/retro/retro.cfg` |

### 2b. 截图验收件（上次真机跑通的版本；已被覆盖丢失，留档备查）

来源：用户手机截图消息"全部落地完成，5 个新文件已推到设备并核对哈希一致"，哈希已放大逐字复核：

| 件 | 验收哈希前16 | 本地/VM 是否留存 |
|---|---|---|
| menulauncher_arm | `522964f314fa6aad` | **留存**，等于当前基线菜单 |
| gbapp_arm | `f5c3bc9257b2ef27` | **未找到**（Windows 镜像/zip、VM out/pkg/payload 全扫过，无匹配） |
| nesapp_arm | `d71a973a23d8e81a` | **未找到** |
| mdapp_arm | `90a94503ddba2189` | **未找到**（MD 已放弃，不影响） |
| app 启动脚本 | `1a30a90f6cf28752` | **留存**：`prepared/app_boot.sh`、VM `out/app_boot.sh` |

- 基线 C 里的 GB/FC（`41c186a3`/`f606b7df`）是后来音频轮重编的，**不等于**上面验收件；验收件原件已被覆盖、经全盘核查无留存，无法找回，只能在当前基线上把开机/操作修稳。
- 基线 C 内还留着排查废料：`nodisp` 标志、一批音频/显示探针（lcdprobe/pcmprobe/sniff/tone/sndprobe/hello_dyn）、旧包装变体 `app.wrap-v1`/`app.wrap-v2-bad`/`app.bak-menu-old`/`app.menu`；上机修复并备份后再清理，未备份前不动。

## 3. 备份清单（整分区 nande，25MB / 26214400 B）

| 目录 | 内容 | 整分区 SHA256 |
|---|---|---|
| `backups/retro-audio-mixdef-pre-20261212-191747/nande.img` | **本轮 mixdef 写入前**：上一轮 sw_params GB 件 + 旧 FC + 旧 ROM 清单 | `465040ab1a42b4094134a63a2907937b2f4f03b38b31ad08804eb09482aac4e9` |
| `backups/retro-audio-swparams-pre-20261212-185749/nande.img` | sw_params 件写入前（更早基线） | `b516f72a4ce0b95903a802a11f2cc89e28cf09c9fa5a069d2433dc0e4427e418` |
| `backups/retro-post-fixwrapper-20261212-085643/nande.img` | v2 wrapper 止血后状态 | `e333efb06483d9216edc3cc3b67d13576008f059260c486df24dac9efd0d291b` |
| `backups/retro-nightly-20261212-010343/nande.img` | 旧基线镜像 | `edc319814d41e011be8e2b3ec9a683a0558eddbc84db4fdb19e5b3aa5eed7619` |
| `backups/retro-broken-pre-restore-20261212-073954/nande.img` | 故障现场（勿当启动基线） | `c0f9d12e8436a8dfabef02215cf59555650d476178acbfbc2d11d0c3abc2aa89` |

还原命令（设备须在 FEL 恢复 SSH、目标分区未挂载）：

```
python tools/write_app_patch.py --restore backups/retro-audio-mixdef-pre-20261212-191747
```

回到故障现场用 `retro-broken-pre-restore-20261212-073954`（勿当启动基线）。

## 4. 故障定位：已证实 vs 未证实（早期菜单挂死排查，历史存档）

> 本节是 2026-12-12 上午回退 v2 基线之前的排查记录；**菜单挂死已通过回退 v2 wrapper + 清 nodisp 止血，当天真机确认菜单恢复、游戏可进**。下列"未证实"是当时未定位到根因时的判断，留档即可，勿当成当前状态。

### 已证实
- 不是存储写满：故障态 nande 24.2MB 总量，已用 18.0MB，剩约 4.5MB（80%）。
- 包装脚本 `/app` 路径正确；`app.menu` 是未被引用的旧残留。
- 新版菜单无头跑 `--list`：RC=0，列出 53 项，**ROM 扫描/names.txt/目录遍历正常**。
- `log/boot.txt` 走到 `starting menu` 后无下文；`log/diag.txt` 为空（连背光 diag 都没写出）。
- 菜单源码相对 `.bak-seldir` 只改了注释、前缀剥离、`is_rom()` 撤 MD/SMS 分支，**未改 fb/输入/初始化**。

### 未证实（不要当结论）
- 挂起具体是背光 sysfs、disp 层、fb mmap 还是输入打开，**没定位到行**。
- 不能断言一定是新菜单二进制的锅；也可能是残留标志 `nodisp`、库存 fb 状态或内核交互。
- 旧基线能不能在真机进菜单，**尚未验证**。

### 启动脚本（wrapper）对比（已从基线镜像抽出核对）

| 版本 | 哈希前16 | 大小 | 行为 | 备注 |
|---|---|---|---|---|
| 当前在用 v3（`/app`） | `e34f2f9ec9435521` | 1169 | 固定等 45s；后台 `sniff_arm` 抓寄存器；exec 菜单 | 故障日志 `wrapper v3 D=45s` 即此件；等待过长来自这 45s |
| 保住的好脚本 v2（`prepared/app_boot.sh`） | `1a30a90f6cf28752` | 1826 | 基础 20s、忙时延长到上限 40s；无 sniffer；400ms 后进菜单 | 截图验收件同款，本地/VM 均有副本 |
| v1（`app.wrap-v1`） | `7949141b1f93a66c` | 1328 | 详细调试日志，跑旧 `app.menu` | 旧调试件 |
| v2-bad（`app.wrap-v2-bad`） | `8dbc9032f653c560` | 1543 | 插了 `tone_arm` 测试音，跑旧 `app.menu` | 旧调试件 |

- 菜单挂死在 `starting menu` **之后**，wrapper 已成功 exec 菜单；脚本本身不是菜单内挂起点，但 v3 的 45s 等待和 sniffer 是可回退到 v2 的差异点。
- 基线 C 菜单二进制 `522964f3` 与截图验收件菜单一致；不一致的是 GB/FC 重编件和 v3 脚本。

## 5. 下一步序列（当前停在：第三轮 mixdef 件真机复测仍无声，设备未在 FEL；待进 FEL 补证据）

1. **进 FEL 先补证据（再改代码，一次一改）**：设备进干净 FEL、SSH 通后，只读挂回 nande，回读 `retro/log.txt` 音频行（`audio: ... ok`、`aud: rms/drops/fails`、退出 `audio: close writes=...`）与 `/proc/asound/pcmC0D0p/status` 的 state（OPEN/PREPARED/RUNNING）。第三轮 mixdef 件尚未取到这两项。
2. **声音下一根因（只看 GB/GBC，按序）**：**先决条件是拿到正常系统活体快照（任务 #19/#20）**——在原厂 app 出声窗口抓 GPIO/PWM/mixer 41 控件/bias/寄存器，区分根因 (a) DAPM 输出腿 switch 该开没开（同芯片 WhyCan/CSDN 案例开 switch 即出声）vs (b) 原厂另有系统级功放/偏置使能未复刻。快照到手前不再盲改 mixer。备选静态对照：① `NOMIX=1` 完全不打开 mixer 上机对照；② PCM state 是否卡 PREPARED 不进 RUNNING；③ 静态链 alsa-lib 1.2.11 vs 厂商 codec 边界差异；④ `default` 设备解析。已排除：司徒成品 uClibc+SDL1.2 与现役 musl 不兼容，不能直接搬。
3. 顺手复核 GB/GBC 手感（之前已验收舒适，仅回归确认）：A/B 触发、方向极性、画面比例、退出组合；有问题先改 `retro.cfg` 不动二进制。**FC 手感/清晰度/卡顿不投入。**
4. **入口通道优化（声音之后）**：排查从原厂菜单进入我们 app 的长等待（wrapper `/app` 的延迟/轮询逻辑），缩短等待、理顺触发方式。
5. 若要重新进 FEL 排查：按第 1 节物理操作进干净 FEL → `fel_boot_safe.bat` → `wait_device.py`；只读挂回 nande 看日志。
6. 一次只改一处；改前整分区备份、写后回读 SHA。
7. 跨环境取产物走 0.3 节 CDN 链路，不要尝试 VM↔Win 直连。

## 5b. 本轮已回退/停用的东西（避免下次又当现状）

- v3 wrapper（固定 45s 等待 + 后台 sniff_arm）已被 v2 替换；v3 原件在 `rollback/app.v3-wrapped`。
- `nodisp` 标志已删；它原本让 disp_init 跳过 /dev/disp。
- MD/SMS 已按用户口径从 NAND 移除（原始件本地 `prepared/pack-20261212/` 留存）；菜单 is_rom 不识别 md/sms。多余 FC 也已移除，本地 `prepared/pack-20261212/gz/` 留存。
- 探针类二进制、mdapp、ppm 废料此前已从 NAND 清掉；设备内 `rollback/pre-mixdef/` 只留上一轮 GB/FC 回滚件。
- 设备根目录残留未被引用：`app.menu`、`app.bak-menu-old`、`app.wrap-v1`、`app.wrap-v2-bad`、`assets.bin -> /tmp/assets.bin`；这些不影响启动，清理前先备份。

## 6. 待办优先级

> 2026-12-14 更新：声音对照件 v1 真机仍无声，**用户决定声音先搁置**（#10 pending），本轮转入 GB/GBC 四项打磨（#22–#25）。

### 6.0 声音（搁置，#10）
- 对照件 v1「STOCK_ALIGN」`71d98ae4…` 已上机仍无声；待续 v2 固化关 `audio_mixer_init()`。详见 0f.1。基线 `c0c20324…` 存设备内 rollback 与整分区镜像。

### 6.1 GB/GBC 打磨（2026-12-14 用户口径更新：两种画面模式都要，且必须菜单可视化配置，不写死）
- **用户明确需求**：画面两种模式都保留——① **1:1 原始像素居中 + 四周外框**；② **自动适配**。所有画面/边框/调色盘选项必须在**菜单里可视化切换**，写回 `retro.cfg`，不能每次刷机改二进制或写死默认值。
- **#26 菜单可视化设置页（源码+无头已完成，待上机）**：`menulauncher.c` 已落地。列表新增 `core=-3` 的 "SETTINGS" 入口（黄色 SET）；独立设置页 `draw_settings()`：上下选行、左右循环枚举值、A/START/B 返回列表；`setting_index()` 读 cfg 现值定索引，`setting_cycle()` 经 `cfg_write_str()` 写回，其余配置行保留不动。首期项：SCREEN（`fit` 自动 / `1:1` 原始）、BORDER（`on/off`）；后续 #22 调色盘、#23 存档槽位接这一页。x86 无头出图已核对：设置页正确显示现值、选中行高亮；`--set <idx> <dir>` 自测桩验证写回 retro.cfg 字段/枚举与 core 读取一致（原有 12 行配置不丢）。Git `64925f3`。**菜单 ARM 件尚未上机。**
- **#24 双画面模式（源码+无头已完成，待上机）**：`retroapp.c` 配置读取段新增 `view`(fit/1:1)、`border`(on/off)；`cfg_view_1to1 = view=="1:1"||"11"`；`g_scale = cfg_view_1to1?100:cfg_scale`（CLI `--scale` 仍优先）；旧 `scale/xoff/yoff` 保留。无头实测：fit→200×180@20,0；1:1→160×144@40,18。**现役线上 NAND 仍是 #24 旧件 `33137367…`（只支持 scale/xoff/yoff，无 view/border 项）；含双模式+边框+设置页的新 ARM 件尚未落位。** GB/GBC 核心 160×144，可视窗 `VIS_W×VIS_H`=240×180。

**已上机清单（2026-12-14 18:10 落位，回读 SHA 一致）**：
- VM `out/` 产物（2026-12-14 16:55 交叉编译，VM `sha256sum` 实测）：
  - `gbapp_arm` 1748024B，SHA256 `344ec607fba72157d88ede6f250a15318484fa1896dafda21cec7cf5ddf614a2`，CDN `https://aka.doubaocdn.com/s/pVI2oVwXH0`，Win `prepared/gbapp_dualview_arm`
  - `nesapp_arm` 1649688B，SHA256 `de6ac74fb81387406fcd244fd945be9d8ab9c57949fd17578bc60b4a18d360d7`，CDN `https://aka.doubaocdn.com/s/stUa9E3EQh`，Win `prepared/nesapp_dualview_arm`
  - `menulauncher_arm` 67268B，SHA256 `cc508cc4ddfbcdca27b7f0a01c1749f8cc3578bd2624310bf053943b9c0384c3`，CDN `https://aka.doubaocdn.com/s/P07RYFuvfg`，Win `prepared/menulauncher_dualview_arm`
  - 三件 ELF magic `7f454c46`、32 位小端 ARM（machine 0x28），格式与基线一致；设备内大小回读一致。
- **写前备份**：`backups/retro-dualview-pre-20261214-180425/nande.img`（26214400B），分区 SHA `01b1a9e7371290e42830a3dbae06a0951f9db5c29b089206a54ab76bbdd32248`，本地/设备一致；回滚 `python tools/write_app_patch.py --restore backups/retro-dualview-pre-20261214-180425`。设备内旧三件留档 `retro/rollback/dualview-pre/`（gbapp `33137367…`、nesapp `8cae729a…`、menu `522964f3…`）。
- **待真机冷启动验收**：① 菜单进得去、出现 SETTINGS 行；② 设置页上下选行、左右切换 SCREEN（fit/1:1）与 BORDER（on/off），退出后进游戏生效；③ 1:1 下 GB 灰框/GBC 紫框叠在游戏四周、游戏窗居中不花；④ fit 模式自动适配无外框；⑤ GB/GBC 运行正常不闪退。空间余 3214K（85%）。
- retro.cfg 无需预置：core 读不到 `view`/`border` 时默认 fit/on；菜单设置页会按需追加这两行。现役 cfg `2a49b529…` 127B 不动。
- 无头自测临时开关 `--border/--noborder/--cgb`、菜单 `--settings/--set` 仅本地测试用，不影响设备运行。
- **#23 即时存档（save state，libretro API 现成）**：核心已导出 `retro_serialize_size()`/`retro_serialize()`/`retro_unserialize()`（libretro.cpp:1892/1899/1908），前端 app 目前只接了 SRAM（`sram_load/sram_save` 1722/1734，15s 自动存 + 退出存）。落地：`/save/<rom>.state` 存整份 serialize buffer；需一个触发组合键（退出键已是 START+2+UP 长按，避免冲突），可选多槽位。state 体积待 `serialize_size()` 实测（gambatte 状态通常几十 KB，设备余约 1712K，需核算 ROM×槽位）。
- **#22 调色盘（DMG mono GB；GBC 用 BIOS 自带色板）**：核心 `load_custom_palette()` 从 `system_dir/palettes/<rom名>.pal` 或 `default.pal` 读文本 `.pal`（键 `Background0..3=`/`Sprite 10..13=`/`Sprite 20..23=`，值 `0xRRGGBB`）；但只有 colorization 选 `custom` 才加载，而前端 `env_cb` 的 `GET_VARIABLE` 返回 NULL（1396 行），默认走 DISABLED 灰度。司徒 `.pal` 是 3 行×4 个无键名十六进制（旧 NO$GMB 格式），与核心期望的 `键=值` 不通用，需转换。落地两条：① 前端在 `env_cb` 回 colorization=custom；② 放一批转换好的 `.pal` 到 system 目录。司徒参照 `rel/app_e/.gambatte/palettes/`（约 50 个 .pal+.bmp）。
- **#25 外框贴图 border（源码+无头已完成，待上机）**：core 侧 `paint_border()` 已落地：按 `.gbc` 扩展名选 border_gbc/border_dmg 位图 + 各自 16 色 RGB565 调色板；索引 0=透明（游戏窗），每字节两个 4bit 索引；RGB565→32bpp 展开，支持 16/32bpp fb。`blit()` 开头仅在 `cfg_view_1to1 && cfg_border_on` 时用静态标记铺一次边框（blit 不碰游戏矩形外像素）。`border_data.h`（233257B，两张各 21600B 打包索引 + 调色板，宏 BORDER_W240/H180/GX40/GY18/GW160/GH144）已在 VM。无头 PPM 核对：DMG 灰壳包围 160×144 游戏窗、GBC 紫壳+底部彩字，叠图位置正确，窗内游戏不受影响；fit 模式不叠边框。**2026-12-14 19:25 修复（#27，已上机待真机验收）**：旧方案整幅缩放致窗位/文字带错位（窗底压过彩字上半）+ 频次调色板把深灰/紫外框混成近蓝紫。`make_border_asset.py` 已改：源窗检测→整幅等比适配居中、窗外文字落底部；调色板色相分桶保留深灰 `(27,29,36)`/紫 `(56,52,146)`/绿/黄/红/白。新头 CDN `B7gT2jhOCO`；新 gbapp CDN `Wz57udc9og`，Win `prepared/gbapp_borderfix_arm`，x86 无头 `out/e3_gbc1.png`/`e3_dmg.png` 核对通过，Git `2a2b0ac`。**只换 gbapp**，nesapp/menu 未动。清理重复回滚副本后 nande 余 1495K（93%）。司徒参照（`gambatte_sdl_legacy/libmenu.cpp` `load_border()` 1367 行 / `paint_border()` 1447 行；`gambatte_sdl_legacy/src/sdlblitter.cpp` 84–95 行按 DMG/CGB 选边框）：
  - 默认边框内嵌在 `defaultborders.h`：`border_default_dmg[3385]`、`border_default_gbc[8101]`，PNG 压缩字节，运行时 SDL_image 解码；`rel/borders/*.png` 370 张逐游戏图（共 3.33MB，设备放不下，不照搬）。
  - 已用 `tools/extract_default_borders.py` 抽出解码到 `prepared/border-extract/`：`dmg.png`/`gbc.png`/`dmg.rgba`/`gbc.rgba`，**原图 320×240**，RGBA 直存 307200B/张；色数 DMG 177、GBC 882（可压调色板）。
  - 叠图定位（司徒 `paint_border` scaler=0 无缩放档）：边框贴到屏幕，DMG `dst.y=17`（整体下移）、CGB `dst.y=0` 且 `rect.y=8`；游戏 160×144 贴边框中央。我方可视窗 240×180、fb 32bpp，需把 320×240 边框裁/缩到可视窗，中央留 160×144 游戏窗。
  - **无 PNG 解码库**：设备 build 只有 zlib，无 libpng/stb_image。落地方向：本地把默认边框转成可直读的紧凑位图（调色板索引或 16/32bpp 原始像素）随固件带；不在设备上解码 PNG。边框开关/样式接 #26 设置页。逐游戏匹配边框成本高，先用 DMG/GBC 两张默认边框。

### 6.2 其他遗留（排后）
1. ROM 已按口径重整（GB 27 / GBC 6 / FC 6）；若还要再加 GB/GBC，本地选片在 `prepared/rom_stage/gb|gbc`、`prepared/pack-20261212/gz`，上机前先解压核对魔数与标题。FC 不再加。
2. **原厂菜单进入通道与长等待**：声音稳定后优化 wrapper `/app` 的进入触发与等待时长（保留原厂菜单方案前提下）。
3. **声音跑通之后**再迁本地 WSL 交叉编译：本地编出静态 ARM 包并逐位复现哈希，冒烟过了再上机（见 `本地编译环境-交接说明.md`）；当前继续用 VM→CDN→Win→设备链路。
4. **#26 设置页优先于画面/边框落地**：先在菜单把"画面模式 / 边框开关"做成可视化可写回 retro.cfg，再让 core 读这些配置出两种模式；避免新画面行为又写死在二进制里。
5. SELECT 合成键（START+方向长按）：当前基线 `select=NONE`，等声音/手感稳定后再从源码带回。
5. FC 清晰度/卡顿/兼容性为已知遗留，**已按用户口径停手，不处理**（主玩 GBC/GB）。
6. 补 Git 里程碑标签：真机验证通过的版本才打 tag；Windows 侧仓库补 .gitignore 并提交文档/脚本。

## 7. 收手纪律（每次停手前执行）

- 更新本文件第 0、1、2 节：当前物理状态、NAND 版本哈希、待办到哪一步。
- 任何写入前先整分区备份，写后回读 SHA 一致才算数。
- 不删用户文件，只移动/备份；一次只改一个变量；先本地/无头冒烟再上机。
- 分开记录三档验证：本地生成校验 / 设备回读校验 / 真机游玩确认，不混报。
- 本机是 Windows，脚本纯 ASCII；GitHub 与提交说明用中文。

## 8. 相关文件

- `开机恢复与当前状态手册-20261212.md`：完整 FEL 流程、分区/启动链、历史踩坑。
- `夜间部署-20261212.md`：昨晚上线清单、键位、待验收项。
- `本地编译环境-交接说明.md`：WSL 工具链种子包与待办。
- `音频无声-诊断记录-20261211.md`：音频卡点备查（暂停）。
- VM 源码：`gbsrc/retro/retroapp.c`、`menulauncher.c`、`build_cores.sh`；历史快照 `*.bak-*`。
- Windows 工具：`tools/devsh.py`(SSH 自动发现 RNDIS)、`push_chunk.py`(分块推送+设备 SHA 核对+chmod)、`pull_file.py`、`backup_nande.py`、`write_app_patch.py`(`--restore <dir>`)、`wait_device.py`、`wsl_img.sh`。
- CDN 中转链路（VM↔Win 不互通时）：VM 侧 `FileBatchUpload` 把二进制传 doubaocdn 拿短链 → Win 侧 `Invoke-WebRequest` 下载到 `prepared/` → `push_chunk.py` 上设备。详见 0.3 节。
