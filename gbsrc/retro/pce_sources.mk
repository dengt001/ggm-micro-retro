# Source-list resolver for beetle-pce-fast.
# Included by build_pce_wheel.sh via:
#   make -C <core-dir> -f pce_sources.mk ggm-dump-sources
# It mirrors the upstream x86 configuration and prints SOURCES_C with a
# stable marker. No recipe/TAB is required because $(info) runs at parse time.

CORE_DIR := .
HAVE_CDROM := 1
HAVE_CHD := 1
NEED_TREMOR := 1
NEED_BLIP := 1
FRONTEND_SUPPORTS_RGB565 := 1
USE_CHEATS := 1
STATIC_LINKING := 0

include Makefile.common

ggm-dump-sources:

$(info GGMSRCS_START $(SOURCES_C) GGMSRCS_END)
