"""Write a QR code as the binary PPM the emulated camera shows.

usage: uv run --with segno tools/qr2ppm.py TEXT OUT.ppm
"""
import sys

import segno

W, H = 640, 480


def write(text, path):
    qr = segno.make(text, error="m")
    rows = [list(r) for r in qr.matrix_iter(border=4)]
    scale = min(W, H) * 3 // 4 // len(rows)
    size = len(rows) * scale
    x0, y0 = (W - size) // 2, (H - size) // 2
    px = bytearray(b"\xff" * (W * H * 3))
    for y in range(size):
        row = rows[y // scale]
        for x in range(size):
            if row[x // scale]:
                i = ((y0 + y) * W + x0 + x) * 3
                px[i:i + 3] = b"\x00\x00\x00"
    with open(path, "wb") as f:
        f.write(b"P6 %d %d 255\n" % (W, H) + px)


if __name__ == "__main__":
    write(sys.argv[1], sys.argv[2])
