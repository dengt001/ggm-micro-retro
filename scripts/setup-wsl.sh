#!/usr/bin/env bash
# WSL2/Ubuntu one-shot setup for the Game Gear Micro GB/GBC build.
# It installs host packages, fetches the musl cross toolchain and the
# prebuilt core dependencies, then runs the wheel-volume build.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

TOOLCHAIN_URL="${TOOLCHAIN_URL:-https://musl.cc/arm-linux-musleabi-cross.tgz}"
DEPS_URL="${DEPS_URL:-https://github.com/dengt001/ggm-micro-retro/releases/download/v0.9.0/ggm-prebuilt-deps.tar.gz}"

TC_DIR="$ROOT/arm-linux-musleabi-cross"
GCC="$TC_DIR/bin/arm-linux-musleabi-gcc"

log() { printf '\n[setup] %s\n' "$*"; }

# 1) Host packages (Debian/Ubuntu only; skip silently elsewhere).
if command -v apt-get >/dev/null 2>&1; then
  if ! command -v make >/dev/null 2>&1 || ! command -v curl >/dev/null 2>&1; then
    log "installing build-essential/curl/xz-utils/ca-certificates"
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y \
      build-essential curl xz-utils ca-certificates
  fi
fi

# 2) Cross toolchain.
if [ ! -x "$GCC" ]; then
  log "downloading toolchain: $TOOLCHAIN_URL"
  tmp_tc="$(mktemp -t ggm-tc.XXXXXX.tgz)"
  curl -fL --retry 3 -o "$tmp_tc" "$TOOLCHAIN_URL"
  tar xzf "$tmp_tc" -C "$ROOT"
  rm -f "$tmp_tc"
else
  log "toolchain already present"
fi
"$GCC" --version | head -1

# 3) Prebuilt dependencies (static libs, core objects, gambatte headers).
need_deps=0
[ -f "$ROOT/build/libasound.a" ] || need_deps=1
[ -f "$ROOT/build/libz.a" ] || need_deps=1
[ -d "$ROOT/out/arm-gb" ] || need_deps=1
[ -d "$ROOT/cores/gambatte-libretro" ] || need_deps=1

if [ "$need_deps" -eq 1 ]; then
  log "downloading prebuilt dependencies: $DEPS_URL"
  tmp_deps="$(mktemp -t ggm-deps.XXXXXX.tar.gz)"
  if curl -fL --retry 3 -o "$tmp_deps" "$DEPS_URL"; then
    tar xzf "$tmp_deps" -C "$ROOT"
    rm -f "$tmp_deps"
  else
    rm -f "$tmp_deps"
    echo "[setup] ERROR: failed to download prebuilt deps." >&2
    echo "        Provide a local package via DEPS_URL=file:///path/ggm-prebuilt-deps.tar.gz" >&2
    echo "        or copy build/, out/arm-gb/, cores/gambatte-libretro/ from the build VM." >&2
    exit 1
  fi
else
  log "prebuilt dependencies already present"
fi

# 4) Build. C locale keeps the link order deterministic across glibc versions.
log "building gbapp_wheel_arm"
export LC_ALL=C
bash "$ROOT/gbsrc/retro/build_wheel.sh"

log "done"
file "$ROOT/out/gbapp_wheel_arm"
sha256sum "$ROOT/out/gbapp_wheel_arm"
