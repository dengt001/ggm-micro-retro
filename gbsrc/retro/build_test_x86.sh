#!/bin/sh
# Local x86 headless render test build (NOT for device).
# Compiles retroapp.c + test_core_stub.c + stub_alsa.c with the host gcc so the
# --pattern geometry/bitmap self-test and --fakefb panel dump can run on the VM.
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
INC=cores/gambatte-libretro/libgambatte/libretro-common/include
gcc -O0 -g -DCORE_NAME='"Gambatte"' -DCORE_MAX_W=256 -DCORE_MAX_H=224 \
	-I$INC -Igbsrc/retro \
	gbsrc/retro/retroapp.c gbsrc/retro/test_core_stub.c gbsrc/retro/stub_alsa.c \
	-o out/testrender_x86 -lz -lm -lpthread
echo "built out/testrender_x86"
