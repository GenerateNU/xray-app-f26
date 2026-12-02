import serial
from PySide6.QtCore import QObject, QTimer, Signal

JOG_STEPS = 50              # small step per move
JOG_FIRST_REPEAT_MS = 300   # wait this long before repeating (a normal click is shorter, so click = 1 move)
JOG_REPEAT_MS = 60          # then repeat this fast while held
STOP_TIMEOUT_S = 0.5        # how long to wait for the board to confirm STOP on release


class JogController(QObject):
    """Turns jog pad presses into repeated small JOG commands while held,
    and sends STOP when the arrow is released."""

    error = Signal(str)     # board didn't confirm STOP on release → main shows the error page

    def __init__(self, serial_manager, parent=None):
        super().__init__(parent)
        self.serial_manager = serial_manager
        self.axis = None
        self.direction = None
        self.jogging = False                           # True between a real press and its release

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_timer)

    def on_jog_pressed(self, axis, direction):
        if axis == "z":
            return                                     # no Z jogging
        self.axis = axis.upper()                       # "x" → "X"
        self.direction = 1 if direction > 0 else 0     # +1 → 1, -1 → 0
        self.jogging = True
        self._send_jog()                               # click = exactly one move
        self.timer.start(JOG_FIRST_REPEAT_MS)          # only repeats if still held after this

    def on_jog_released(self):
        if not self.jogging:
            return                                     # Z press, or already stopped by an error
        self.stop_repeating()
        self._send_stop()                              # let go → tell the board to stop

    def stop_repeating(self):
        """Stop sending JOGs right now (no STOP sent). Used on release and by main on errors."""
        self.jogging = False
        self.timer.stop()

    def _on_timer(self):
        self.timer.setInterval(JOG_REPEAT_MS)          # after the first wait, repeat fast
        self._send_jog()

    def _send_jog(self):
        if self.serial_manager is None:
            print("no board:", f"JOG {self.axis} {self.direction} {JOG_STEPS}")
            return                                     # no board connected
        try:
            self.serial_manager.jog(self.axis, self.direction, JOG_STEPS)
        except (serial.SerialException, OSError) as e:   # board unplugged: stop repeating
            print("jog failed:", e)
            self.stop_repeating()

    def _send_stop(self):
        if self.serial_manager is None:
            print("no board: STOP")
            return
        try:
            ok = self.serial_manager.send_command("STOP", STOP_TIMEOUT_S)
        except (serial.SerialException, OSError) as e:
            print("stop failed:", e)
            ok = False
        if not ok:
            self.error.emit("The board did not confirm STOP after jogging.")
