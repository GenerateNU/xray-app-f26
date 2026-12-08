"""Quick check that the app can reach the board over the ST-LINK VCP.

    python board_testing/jog_test.py                       # auto-find the ST-LINK
    python board_testing/jog_test.py /dev/tty.usbmodem1103 # or give the port

Pass looks like:
    JOG Q 1 50 -> b'ERR\\n'   (bad axis: proves the link works and the board is parsing)
    JOG X 1 50 -> b'OK\\n'    (X moves a little, if the board is armed / HOMEd)

No reply: TX/RX not crossed, wrong port, or firmware still on USB-C (APP_OVER_STLINK_VCP).
Garbage: baud mismatch (both sides must be 115200).
"""
import sys

import serial
from serial.tools import list_ports

STLINK_VID = 0x0483   # STMicroelectronics


def find_stlink():
    for p in list_ports.comports():
        if p.vid == STLINK_VID or "stlink" in (p.product or "").lower().replace("-", ""):
            return p.device
    return None


def main():
    port_name = sys.argv[1] if len(sys.argv) > 1 else find_stlink()
    if port_name is None:
        print("ST-LINK not found. Ports right now:")
        for p in list_ports.comports():
            print(f"    {p.device}   manufacturer={p.manufacturer!r} product={p.product!r}")
        sys.exit(1)

    print("using", port_name)
    port = serial.Serial(port_name, 115200, timeout=2)

    def send(text):
        port.reset_input_buffer()
        port.write(b"\x02" + text.encode("ascii") + b"\x03")
        port.flush()
        return port.readline()          # b'OK\n' or b'ERR\n' (b'' = timed out)

    try:
        print("JOG Q 1 50 ->", send("JOG Q 1 50"), "(expect b'ERR\\n')")
        print("JOG X 1 50 ->", send("JOG X 1 50"), "(expect b'OK\\n')")
    finally:
        port.close()


if __name__ == "__main__":
    main()
