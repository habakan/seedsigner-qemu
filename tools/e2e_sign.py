"""Boot a release image, load a SeedQR, scan a PSBT, approve it and check the signed PSBT read off the LCD.

usage: uv run --with embit==0.8.0 --with segno --with urtypes==1.0.1 --with pillow \
         tools/e2e_sign.py BOOT_DIR SEEDSIGNER_SRC [OUT_DIR]
SEEDSIGNER_SRC is a SeedSigner checkout, for its UR decoder. Needs zbarimg.
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
from binascii import b2a_base64

from embit import bip32, bip39
from embit.psbt import PSBT
from PIL import Image, ImageChops
from urtypes.crypto import PSBT as UR_PSBT

import mkpsbt
import qr2ppm
from qmp import call

HERE = os.path.dirname(os.path.abspath(__file__))
SEEDQR = "0000" * 11 + "0003"
# Enter presses from home: Scan, Done, Scan transaction and the review screens
STEPS = [("seed", 1), ("seed-done", 1), ("psbt", 1), ("review", 4)]


class Emu:
    def __init__(self, boot, work):
        sock = os.path.join(work, "qmp.sock")
        self.proc = subprocess.Popen(
            [os.path.join(HERE, "..", "run.sh"), boot, "-display", "none",
             "-qmp", f"unix:{sock},server,nowait"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            if os.path.exists(sock):
                break
            time.sleep(0.1)
        s = socket.socket(socket.AF_UNIX)
        s.connect(sock)
        self.f = s.makefile("rw")
        self.f.readline()
        call(self.f, "qmp_capabilities")
        self.png = os.path.join(work, "lcd.png")

    def shot(self):
        call(self.f, "screendump", filename=self.png, format="png", device="lcd")
        return Image.open(self.png).convert("RGB")

    def key(self, name):
        call(self.f, "send-key", keys=[{"type": "qcode", "data": name}], **{"hold-time": 150})

    def camera(self, path):
        call(self.f, "qom-set", path="/machine/soc/peripherals/vchiq",
             property="camera-image", value=path)

    def press(self, prev, timeout=120):
        """Press Enter and wait for a screen other than prev with an orange button (the scan preview
        has none) and a still button band: titles scroll and the PSBT overview animates forever."""
        band, since, end = None, time.time(), time.time() + timeout
        self.key("ret")
        while time.time() < end:
            time.sleep(0.5)
            img = self.shot()
            cur = img.crop((0, 190, 240, 240)).tobytes()
            if cur != band:
                band, since = cur, time.time()
            elif (img.tobytes() != prev and time.time() - since >= 1
                  and any(r > 200 and 100 < g < 200 and b < 80
                          for _, (r, g, b) in img.getcolors(1 << 16))):
                return img.tobytes()
        sys.exit(f"screen did not settle, last frame in {self.png}")


def read_ur(emu, src, timeout=300):
    sys.path.insert(0, os.path.join(src, "src"))
    from seedsigner.helpers.ur2.ur_decoder import URDecoder
    dec, end = URDecoder(), time.time() + timeout
    while not dec.is_complete() and time.time() < end:
        emu.shot()
        r = subprocess.run(["zbarimg", "-q", "--raw", emu.png], capture_output=True, text=True)
        if r.stdout.strip():
            dec.receive_part(r.stdout.strip().lower())
    if not dec.is_success():
        sys.exit(f"signed PSBT not read off the LCD: {dec.processed_parts_count()} parts, {dec.result}")
    return PSBT.parse(UR_PSBT.from_cbor(dec.result_message().cbor).data)


def main():
    boot, src = sys.argv[1], sys.argv[2]
    out = sys.argv[3] if len(sys.argv) > 3 else None
    work = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
    unsigned = mkpsbt.make()
    seed_ppm, psbt_ppm = os.path.join(work, "seed.ppm"), os.path.join(work, "psbt.ppm")
    qr2ppm.write(SEEDQR, seed_ppm)
    qr2ppm.write(b2a_base64(unsigned.serialize(), newline=False).decode(), psbt_ppm)
    emu = Emu(boot, work)
    try:
        home = Image.open(os.path.join(HERE, "home-title.png")).convert("RGB")
        end = time.time() + 300
        # Releases anti-alias the title differently (~180 px); a black screen differs in ~760
        while sum(ImageChops.difference(emu.shot().crop((0, 0, 240, 48)), home)
                  .convert("L").histogram()[48:]) > 400:
            if time.time() > end:
                sys.exit(f"home screen not reached, last frame in {emu.png}")
            time.sleep(1)
        screen = emu.shot().tobytes()
        emu.camera(seed_ppm)
        for name, presses in STEPS:
            if name == "psbt":
                emu.camera(psbt_ppm)
            for _ in range(presses):
                screen = emu.press(screen)
            if out:
                os.makedirs(out, exist_ok=True)
                Image.open(emu.png).save(os.path.join(out, name + ".png"))
        emu.key("ret")
        signed = read_ur(emu, src)
    finally:
        emu.proc.terminate()
        emu.proc.wait()
    # embit signs with RFC 6979 like SeedSigner, so the signatures must match byte for byte
    root = bip32.HDKey.from_seed(bip39.mnemonic_to_seed("abandon " * 11 + "about"))
    unsigned.sign_with(root)
    want = [dict(i.partial_sigs) for i in unsigned.inputs]
    got = [dict(i.partial_sigs) for i in signed.inputs]
    if not want[0] or got != want:
        sys.exit(f"signature mismatch: {got} != {want}")
    print("signed:", b2a_base64(signed.serialize(), newline=False).decode())


if __name__ == "__main__":
    main()
