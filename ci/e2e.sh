#!/bin/sh
# usage: ci/e2e.sh [VERSION]
# Build the patched QEMU, fetch the pi0 release image and run tools/e2e_sign.py on it.
# Needs: a C toolchain, ninja, glib, pixman, libpng, fdtput, mtools, zbarimg, curl, git, uv.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
version=${1:-0.8.8}
# From each release's seedsigner.$version.sha256.txt, signed by SeedSigner's key C7EF709007260119
case $version in
  0.8.0) sha256=1d0f1c412f64b40e6aba21b5bacdb41d9323653c170ce06d0a3f1dd71fddb28e ;;
  0.8.5) sha256=bcb901e27d309d85f086dc80b49b153d6b1caab2247eba2811731384d58f2f3e ;;
  0.8.6) sha256=da32ce21f185404ccefd58e76e55ae7f1ac9fe2df2100bc7bbab3e03c5d71b6d ;;
  0.8.7) sha256=67f005c7ace26500a78be3f4d97eaf02d76d018550ec54df011741dde1933ce9 ;;
  0.8.8) sha256=f5fb575c991fa5a2540615fb732846369e46171ff33dcb439d0ef00a47f8baea ;;
  *) echo "unknown version $version" >&2; exit 1 ;;
esac
out=$here/out/ci/$version
mkdir -p "$out"
cd "$here"
if [ ! -x build/qemu-system-arm ]; then
  [ -d qemu ] || git clone -q --depth 1 --branch v11.1.4 https://gitlab.com/qemu-project/qemu.git qemu
  git -C qemu apply "$here/patches/0001-raspi0-seedsigner-hat.patch"
  mkdir -p build
  (cd build && ../qemu/configure --target-list=arm-softmmu --disable-docs --without-default-features \
    --enable-tcg --enable-pixman --enable-png && ninja qemu-system-arm)
fi
img=$out/seedsigner_os.$version.pi0.img
[ -f "$img" ] || curl -sSfL -o "$img" \
  "https://github.com/SeedSigner/seedsigner/releases/download/$version/seedsigner_os.$version.pi0.img"
echo "$sha256  $img" | sha256sum -c -
rm -rf "$out/boot" && mkdir "$out/boot"
# The boot partition is a FAT at sector 2048
mcopy -s -i "$img@@$((2048 * 512))" ::/ "$out/boot/"
[ -d "$out/seedsigner" ] || git clone -q --depth 1 --branch "$version" \
  https://github.com/SeedSigner/seedsigner.git "$out/seedsigner"
cd tools
uv run -q --with embit==0.8.0 --with segno --with urtypes==1.0.1 --with pillow \
  e2e_sign.py "$out/boot" "$out/seedsigner" "$out/screens"
