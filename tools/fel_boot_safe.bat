@echo off
rem FEL-boot the SAFE recovery rootfs (no NAND auto-mount, no auto-format).
rem Vendor fel-boot.bat uses recovery_rootfs.squashfs.uboot whose fs-setup-vivid.sh
rem would mkfs.ext4 any NAND partition with an unknown label - do not use it.
setlocal
rem Resolve bootkit dir from this bat: tools\GGMCFW-archive\bin\bootkit
set BK=%~dp0GGMCFW-archive\bin\bootkit
cd /d "%BK%"
echo [1/2] FEL device list:
sunxi-fel.exe -l
if errorlevel 1 (
  echo ERROR: no FEL device found. Power off, hold the recovery contact with tweezers, then power on.
  exit /b 1
)
echo [2/2] Booting safe recovery image...
sunxi-fel.exe -v -p uboot sunxi-spl.bin ^
  write 0x80800000 u-boot-sun3iw1p1_memboot.bin ^
  write 0x80800030 dram_para.bin ^
  write 0x80808198 env_blob.bin ^
  write 0x80a00000 devicetree.dtb ^
  write 0x80b00000 soc-cfg.bin ^
  write 0x80100000 uImage ^
  write 0x81100000 recovery-safe.uboot ^
  exec 0x80800000
echo Done. Device should come up on 169.254.215.100 with SSH root (empty password).
endlocal