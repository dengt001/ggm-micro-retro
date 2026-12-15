# WSL 本地构建指南

目标：在本机 WSL2 Ubuntu 中编译出可在 Game Gear Micro（F1C100s，ARMv5TE，musl 静态环境）运行的
`gbapp_wheel_arm`，逐步替代「云端 VM → CDN → Windows → 设备」的中转。

> 设备刷机仍由 Windows 侧 `tools/` 脚本经 FEL 完成；WSL 负责编译，产物可放在 `/mnt/c/...`
> 或由 Windows 直接访问。WSL 的 USB 透传不是当前必需项。

## 1. 已验证环境

- Windows + WSL2，Ubuntu 26.04.1 LTS，默认 root，根分区充足。
- `build-essential`（gcc 15.x / make 4.4）、`curl`、`xz-utils`、`ca-certificates`。
- 交叉工具链：<https://musl.cc/arm-linux-musleabi-cross.tgz>
  - `arm-linux-musleabi-gcc (GCC) 11.2.1 20211120`
  - Binutils `ld 2.37`，musl 静态 sysroot，软浮点，目标 `arm-linux-musleabi`。

## 2. 一键准备

```bash
git clone <repo-url> ggm-micro-retro
cd ggm-micro-retro
bash scripts/setup-wsl.sh
```

环境变量可覆盖依赖来源：

```bash
TOOLCHAIN_URL=<工具链 tgz URL> \
DEPS_URL=<预编译依赖 tar.gz URL> \
bash scripts/setup-wsl.sh
```

预编译依赖包 `ggm-prebuilt-deps.tar.gz` 包含（均为被 `.gitignore` 排除的构建产物/第三方源码）：

```text
build/libasound.a
build/libz.a
build/zlibinc/
out/arm-gb/*.o                 # Gambatte 核心对象 + 前端对象
cores/gambatte-libretro/       # libretro 公共头与核心源码（不含其 .git）
```

## 3. 手动构建

```bash
export LC_ALL=C
bash gbsrc/retro/build_wheel.sh
file out/gbapp_wheel_arm
sha256sum out/gbapp_wheel_arm
```

编译参数（脚本内固定）：

```text
-Os -march=armv5te -mtune=arm926ej-s -marm -mno-unaligned-access -w
-DSTOCK_ALIGN -DSTOCK_NOMIX
-static -no-pie -s -Wl,--gc-sections
```

`build_wheel.sh` 只重新编译前端单元 `retroapp.c` → `zz_host_wheel.o`，其余链接
`out/arm-gb/*.o`、`build/libz.a`、`build/libasound.a`、`-lm -lpthread`。
若改动了 Gambatte 核心，需要用 `build_cores.sh` 重新生成核心对象（完整构建，不带 STOCK 宏）。

## 4. 构建哈希与 locale 链接顺序

同一源码提交 `10a7dd4`、同一工具链下存在两个已知产物哈希：

| 构建环境 | locale | SHA256 | 说明 |
| --- | --- | --- | --- |
| 云端 VM | `en_US.UTF-8` | `aa6c702d4d42171b9b0033051910b38b15017c94667ccd002f352bb3ece8550f` | **真机验收/刷机权威件**（1752288B） |
| WSL2 Ubuntu 26.04 | `C.UTF-8` / `C` | `8435cc130adecaa4d4a0ee07251e116e96c2b4685a6b8231832051a4a7afa15d` | 链接顺序不同，运行等价 |

已核对：

- `zz_host_wheel.o` 两端逐字节相同（`2acf08036a4f931296664cf3ab5ac06b2ffa97702d5dee5874e2b3e00940e7c9`）；
- 工具链 `libc.a`（`43c47960…`）、`libm.a`（`f0a17a43…`）相同；
- `.text/.data/.bss` 尺寸完全一致；
- 差异来自 `build_wheel.sh` 链接行 `ls out/arm-gb/*.o` 的排序：glibc 不同 locale 对
  `.`、`-`、`_`、`..` 的 collation 不同，47 个对象的排列不同，进而产生相对跳转/布局字节差异。
  这些都是普通可重定位对象（非静态库归档），链接顺序不影响符号解析与运行语义。

后续改进：在构建脚本中固定 `LC_ALL=C` 并显式 `sort`，让所有环境得到同一布局；
该改动会产生新的链接哈希，应随下一次功能版本一起上机冒烟后再替换权威哈希，不在文档里程碑单独改变产物。

## 5. 从 WSL 访问 Windows 刷机目录

```bash
ls "/mnt/c/Users/<user>/Documents/ChatGPT/gamegaer micro 刷机"
```

建议：代码与编译放在 WSL ext4（`~/`，I/O 快）；需要交给 Windows 工具推送的产物再复制到 `/mnt/c`。
不要直接在 `/mnt/c` 上跑大量小文件编译（DrvFs 较慢且权限/换行处理更麻烦）。

## 6. 常见问题

- **`arm-linux-musleabi-gcc: not found`**：工具链未解压或目录名不是
  `arm-linux-musleabi-cross/`；用 `setup-wsl.sh` 重新拉取。
- **找不到 `zlib.h` / `libasound.a` / 核心 `.o`**：预编译依赖包未解压到仓库根；
  检查 `build/`、`out/arm-gb/`、`cores/gambatte-libretro/`。
- **git 提示 dubious ownership**：`git config --global --add safe.directory <repo>`。
- **Windows 路径含中文/空格，经 `wsl.exe bash -lc` 传参被截断**：把逻辑写成纯 ASCII 路径下的
  `.sh` 文件，再 `wsl bash -c "tr -d '\r' < /mnt/c/.../x.sh | bash"`；或先复制到纯英文临时路径。
- **32 位工具链**：musl.cc 该工具链的 `cc1` 为 32 位 Linux ELF，只能在 Linux/WSL 运行，不能原生 Windows 运行。
