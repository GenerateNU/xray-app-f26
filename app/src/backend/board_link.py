import os

import serial
from serial.tools import list_ports
from PySide6.QtCore import QObject, QTimer, Signal

from serial_manager import SerialManager

CHECK_MS = 1000                          # how often to look for the board's USB port

# Which cable the app talks to the board over:
#   "stlink" = the ST-LINK's Virtual COM Port (firmware built with APP_OVER_STLINK_VCP, board on LPUART1)
#   "usb"    = the PCB's own USB-C (CDC ACM)
LINK = "stlink"

# Override the auto-detect with an exact port, e.g.
#   XRAY_BOARD_PORT=/dev/tty.usbmodem1103 python main.py
PORT_OVERRIDE = os.environ.get("XRAY_BOARD_PORT")

# ST-LINK VCP: STMicroelectronics USB vendor id. The product name differs between
# ST-LINK versions ("STM32 STLink", "STLINK-V3"...), so match on the vendor id.
STLINK_VID = 0x0483

# PCB USB-C: USB names the firmware reports (PROTOCOL.md §1)
BOARD_PRODUCT = "X-Ray Main Board"
BOARD_MANUFACTURER = "X-Ray Team"
FALLBACK_PORT = "/dev/tty.usbmodem1101"  # used if the USB names don't show up


_last_port_list = None


def _is_stlink(p):
    return p.vid == STLINK_VID or "stlink" in (p.product or "").lower().replace("-", "")


def _find_override(ports):
    cu = PORT_OVERRIDE.replace("/dev/tty.", "/dev/cu.")
    for p in ports:
        if p.device in (PORT_OVERRIDE, cu):
            return PORT_OVERRIDE
    return None


def _find_stlink(ports):
    for p in ports:
        if _is_stlink(p):
            return p.device
    return None


def _find_usb(ports):
    for p in ports:
        if p.product == BOARD_PRODUCT or p.manufacturer == BOARD_MANUFACTURER:
            return p.device
    fallback_cu = FALLBACK_PORT.replace("/dev/tty.", "/dev/cu.")
    for p in ports:
        if p.device in (FALLBACK_PORT, fallback_cu):
            return FALLBACK_PORT
    return None


def find_board_port():
    """The board's serial port if it's plugged in, else None."""
    global _last_port_list
    ports = list(list_ports.comports())
    if PORT_OVERRIDE:
        found = _find_override(ports)
    elif LINK == "stlink":
        found = _find_stlink(ports)
    else:
        found = _find_usb(ports)
    if found:
        return found

    # not found: show what IS plugged in, but only when that list changes (this runs every second)
    port_list = [(p.device, p.manufacturer, p.product) for p in ports]
    if port_list != _last_port_list:
        _last_port_list = port_list
        wanted = PORT_OVERRIDE or ("the ST-LINK VCP" if LINK == "stlink" else "the PCB's USB-C")
        print(f"[board] {wanted} not found. ports right now:")
        for device, manufacturer, product in port_list:
            print(f"    {device}   manufacturer={manufacturer!r} product={product!r}")
    return None


def describe_port(device):
    """How a port was picked, for the 'board connected' print."""
    for p in list_ports.comports():
        if p.device == device:
            return f"manufacturer={p.manufacturer!r} product={p.product!r}"
    return "matched the fallback port name (USB names didn't show up)"


class BoardLink(QObject):
    """Keeps the serial connection to the board alive across resets, flashing and unplugging.

    Checks for the board's USB port every second. When it disappears → `lost`;
    when it comes back → reopens it and emits `connected` (main re-homes).

    Used everywhere a SerialManager used to be passed (same send_command /
    poll_events / jog). While the board is gone those raise SerialException,
    which the controllers already handle.

    No-board test mode: `simulated` is True until the board has been seen once,
    so the UI can still be clicked through without hardware. Once a real board
    has connected, it stays False: a lost board means commands FAIL, never fake OK.
    """

    connected = Signal()        # port opened (first time, or after a reset / flash)
    lost = Signal(str)          # port went away

    def __init__(self, parent=None):
        super().__init__(parent)
        self.manager = None             # the SerialManager while the port is open
        self.port = None
        self.ever_connected = False
        self._last_open_error = None

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._check)
        self._timer.start(CHECK_MS)
        self._try_open(emit=False)      # at startup main sends HOME itself

    # ---------- state ----------

    @property
    def live(self):
        return self.manager is not None

    @property
    def simulated(self):
        return not self.ever_connected

    # ---------- same calls as SerialManager ----------

    def send_command(self, text, timeout=0.2):
        return self._call("send_command", text, timeout)

    def poll_events(self):
        return self._call("poll_events")

    def jog(self, axis, direction, steps):
        return self._call("jog", axis, direction, steps)

    def _call(self, name, *args):
        if self.manager is None:
            raise serial.SerialException("board not connected")
        try:
            return getattr(self.manager, name)(*args)
        except (serial.SerialException, OSError) as e:
            self._drop(f"Lost connection to the board: {e}")
            raise

    # ---------- connect / disconnect ----------

    def _check(self):
        if self.manager is None:
            self._try_open(emit=True)
        elif find_board_port() is None:
            self._drop("Lost connection to the board (reset, flashing or unplugged).")

    def reconnect(self):
        """Manual RECONNECT: close the port (if open), find the board and open it again.
        On success emits `connected` (main re-homes). True if the board was opened."""
        print("[board] manual reconnect")
        if self.manager is not None:
            try:
                self.manager.ser.close()
            except Exception:
                pass
            self.manager = None             # closed on purpose: no `lost` signal
        self._last_open_error = None
        return self._try_open(emit=True)

    def _try_open(self, emit):
        port = find_board_port()
        if port is None:
            return False
        try:
            self.manager = SerialManager(port)
        except (serial.SerialException, OSError) as e:
            if str(e) != self._last_open_error:     # don't print the same error every second
                print("[board] found", port, "but couldn't open it:", e)
                self._last_open_error = str(e)
            return False
        self._last_open_error = None
        self.port = port
        self.ever_connected = True
        print(f"[board] connected on {port} ({describe_port(port)})")
        if emit:
            print("[board] (re)connected")
            self.connected.emit()
        return True

    def _drop(self, reason):
        if self.manager is None:
            return                          # already dropped (only report once)
        try:
            self.manager.ser.close()
        except Exception:
            pass
        self.manager = None
        print("[board]", reason, "→ waiting for it to come back")
        # emit after the failing command has finished failing, so "lost connection"
        # is the message that ends up on the error page
        QTimer.singleShot(0, lambda: self.lost.emit(reason))
