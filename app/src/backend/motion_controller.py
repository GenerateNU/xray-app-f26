import serial


# App side name (face_table.py) → firmware face number.
# Firmware numbering (placeholders in the firmware, see PROTOCOL.md):
#   1 top, 2 front, 3 right, 4 back, 5 left
# Assumes "front" = -Y side, so looking at the front, +X is on the right.
# TODO confirm front / right / back / left on the gantry with Deven.
BOARD_FACE = {
    "side5": 1,   # top
    "side2": 2,   # front  (-Y)
    "side3": 3,   # right  (+X)
    "side1": 4,   # back   (+Y)
    "side4": 5,   # left   (-X)
}


def scan_command(face, level):
    """'SCAN <threshold> <face> <checksum>' for one app side, or None if the side is unknown.

    threshold: the firmware wants an integer (and doesn't use it yet), so the
    μSv/h value from the UI is rounded. checksum = (2 + threshold + face) & 0xFF.
    """
    board_face = BOARD_FACE.get(face)
    if board_face is None:
        return None
    threshold = max(0, int(round(level)))
    checksum = (2 + threshold + board_face) & 0xFF
    return f"SCAN {threshold} {board_face} {checksum}"


class MotionController:
    """App-side motion commands: scan one face, stop, home, pause, cancel.

    Every command returns True only if the board replied OK, so main.py can
    refuse to change screens when the machine didn't confirm.
    OK only means "accepted": HOMED / START / END come later as events (ScanMonitor).

    No board connected = test mode: commands are printed and treated as OK,
    so the whole UI flow can still be clicked through without hardware.
    """

    def __init__(self, serial_manager):
        self.serial_manager = serial_manager

    @property
    def connected(self):
        return self.serial_manager is not None

    def _send(self, text, timeout=2):
        if not self.connected:
            print("no board (simulated OK):", text)
            return True
        try:
            return self.serial_manager.send_command(text, timeout)
        except (serial.SerialException, OSError) as e:   # board unplugged / port died
            print("serial error sending", text, "->", e)
            return False

    def scan_face(self, face, level):
        """Scan ONE side. Board: OK, then START <n>, then END <n> when that side is done."""
        command = scan_command(face, level)
        if command is None:
            print("unknown face, not sent:", face)
            return False
        return self._send(command)

    # OK comes right away; HOMED (can take minutes) arrives later as an event.
    def home(self):    return self._send("HOME")
    # STOP cuts motor power → must HOME again after.
    def stop(self):    return self._send("STOP")
    # PAUSE / CANCEL keep the motors powered. CANCEL also drops a SCAN that was
    # accepted but hasn't started yet, so it's the safe one to use for "pause"
    # (the firmware has no real RESUME: the face is restarted by sending SCAN again).
    def pause(self):   return self._send("PAUSE")
    def cancel(self):  return self._send("CANCEL")
