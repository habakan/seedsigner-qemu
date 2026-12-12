#!/bin/sh
# usage: run.sh <boot dir of a SeedSigner OS pi0 release> [qemu args...]
set -eu
here=$(cd "$(dirname "$0")" && pwd)
boot=$1; shift
dtb=$here/out/zero.dtb
mkdir -p "$here/out"
cp "$boot/bcm2708-rpi-zero.dtb" "$dtb"
# What start_x.elf does for dtparam=spi=on, and the ASB range QEMU does not implement
fdtput -t s "$dtb" /soc/spi@7e204000 status okay
fdtput -t x "$dtb" /soc/watchdog@7e100000 reg 7e100000 114
exec "$here/build/qemu-system-arm" -M raspi0,seedsigner-hat=on \
  -kernel "$boot/zImage" -dtb "$dtb" -append "$(cat "$boot/cmdline.txt")" "$@"
