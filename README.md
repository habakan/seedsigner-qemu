# seedsigner-qemu

Runs unmodified SeedSigner OS release images (pi0, 0.8.0 to 0.8.8) in QEMU, with their LCD, buttons and camera.

```sh
git clone --depth 1 --branch v11.1.4 https://gitlab.com/qemu-project/qemu.git qemu
git -C qemu apply ../patches/0001-raspi0-seedsigner-hat.patch
mkdir build && cd build && ../qemu/configure --target-list=arm-softmmu --disable-docs \
  --without-default-features --enable-cocoa --enable-tcg --enable-pixman --enable-png && ninja qemu-system-arm
cd .. && ./run.sh <boot partition of seedsigner_os.0.8.8.pi0.img>
```

Arrow keys and Enter are the joystick, 1 2 3 the side keys. Headless, with `-display none -qmp unix:qmp.sock,server,nowait`:
`tools/qmp.py qmp.sock shot out.png` and `tools/qmp.py qmp.sock key down ret`.

The camera shows a binary PPM, grey until one is set. Set it at start with
`-global bcm2835-vchiq.camera-image=qr.ppm`, or while running:

```sh
uv run --with segno tools/qr2ppm.py 000000000000000000000000000000000000000000000003 qr.ppm
# QMP: {"execute": "qom-set", "arguments": {"path": "/machine/soc/peripherals/vchiq",
#       "property": "camera-image", "value": "qr.ppm"}}
```

Scan on the home screen then reads it: that SeedQR is "abandon" x11 "about", fingerprint 73c5da0a.

![scan](docs/img/scan.png) ![seedqr](docs/img/scan-seedqr.png)

## Signing end to end

`ci/e2e.sh [VERSION]` builds the patched QEMU, fetches the pi0 image of a release (hash pinned) and runs
`tools/e2e_sign.py`: it scans that SeedQR, scans a base64 PSBT spending from m/84'/0'/0'/0/0 with change
to m/84'/0'/0'/1/0, steps through the review and approves, then reads the animated UR off the LCD with
zbarimg and SeedSigner's own UR decoder. The signature must equal embit's (both RFC 6979) byte for byte.
It takes about 30 s after the build; the screens it passed are left in `out/ci/VERSION/screens`.
CI runs it for 0.8.0, 0.8.5, 0.8.6, 0.8.7 and 0.8.8.

## The QEMU patch

| | |
|---|---|
| `hw/display/st7789.c` | ST7789 on SSI: CASET/RASET/RAMWR, MADCTL, INVON, RGB565, DC and reset lines |
| `hw/gpio/bcm2835_gpio.c` | input lines, so something outside can drive GPLEV; edge and level detect (GPEDS, GPREN, ...) with the four GPIO interrupts. 0.8.0 waits for a rising-edge callback before it takes the next press |
| `hw/arm/raspi_seedsigner.c` | `-M raspi0,seedsigner-hat=on`: the LCD on SPI0 (CE0 GPIO8, DC 25, RST 27), eight buttons pulled up |
| `hw/misc/bcm2835_vchiq.c` | the GPU side of VCHIQ: slot zero from the `VCHIQ_INIT` firmware tag, doorbells, OPEN/CLOSE, bulk transfers through pagelists and fragments |
| `hw/misc/bcm2835_mmal.c` | the MMAL service: components, ports, parameters and buffers, enough for picamera. Raw output ports get frames cut from the image; the `SMEM` service is answered so userland MMAL starts |
| `hw/arm/bcm2836.c` | BCM2835 CTR is 0x1d152152 (16KB 4-way, non-aliasing). QEMU's arm1176 reports an aliasing cache, and Linux then fails RPi.GPIO's `MAP_SHARED\|MAP_FIXED` mmap of `/dev/mem` with EINVAL |

`run.sh` changes only the device tree, doing what the firmware does from `config.txt` (`dtparam=spi=on`) and
dropping the ASB range of the power controller, which QEMU does not implement (the kernel oopses on it).

## Not emulated

- Camera internals: no sensor, ISP or encoders. Only raw (I420, RGB, BGR) frames to the ARM; opaque
  tunnels, JPEG and H.264 output, and zero copy are not produced.
- DMA channels: SPI and SD fall back to PIO, the framebuffer driver fails (it is not used).

## License

The QEMU patch is GPL-2.0-or-later, like QEMU.
