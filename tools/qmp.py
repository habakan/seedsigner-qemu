"""Drive a running emulator over QMP.

usage: qmp.py SOCKET shot FILE.png | qmp.py SOCKET key NAME [NAME...]
Key names are QEMU's: up down left right ret 1 2 3.
"""
import json
import socket
import sys
import time

LCD = "lcd"


def call(f, execute, **arguments):
    f.write(json.dumps({"execute": execute, "arguments": arguments}) + "\n")
    f.flush()
    while True:
        msg = json.loads(f.readline())
        if "return" in msg or "error" in msg:
            if "error" in msg:
                sys.exit(msg["error"]["desc"])
            return msg["return"]


def main():
    sock = socket.socket(socket.AF_UNIX)
    sock.connect(sys.argv[1])
    f = sock.makefile("rw")
    f.readline()
    call(f, "qmp_capabilities")
    if sys.argv[2] == "shot":
        call(f, "screendump", filename=sys.argv[3], format="png", device=LCD)
    elif sys.argv[2] == "key":
        for name in sys.argv[3:]:
            # A press shorter than SeedSigner's polling interval can be missed
            call(f, "send-key", keys=[{"type": "qcode", "data": name}], **{"hold-time": 150})
            time.sleep(0.6)


if __name__ == "__main__":
    main()
