import serial
from PySide6.QtCore import QObject, QTimer

JOG_STEPS = 50              # small step per move (board moves 1 step/ms → 50 ms per move)
JOG_FIRST_REPEAT_MS = 300   # wait this long before repeating (a normal click is shorter, so click = 1 move)
JOG_REPEAT_MS = 70          # then repeat while held; must be > JOG_STEPS ms or the board replies ERR (busy)


class JogController(QObject):
    """Turns jog pad presses into repeated small JOG commands while held.
    Letting go just stops sending JOGs (no STOP command is sent)."""

    def __init__(self, serial_manager, parent=None):
        super().__init__(parent)
        self.serial_manager = serial_manager
        self.axis = None
        self.direction = None
        self.jogging = False                           # True between a real press and its release

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_timer)

    def on_jog_pressed(self, axis, direction):
        self.axis = axis.upper()                       # "x" → "X"
        self.direction = 1 if direction > 0 else 0     # +1 → 1, -1 → 0
        self.jogging = True
        self._send_jog()                               # click = exactly one move
        self.timer.start(JOG_FIRST_REPEAT_MS)          # only repeats if still held after this

    def on_jog_released(self):
        self.stop_repeating()                          # let go → stop sending JOGs

    def stop_repeating(self):
        """Stop sending JOGs right now. Used on release and by main on errors."""
        self.jogging = False
        self.timer.stop()

    def _on_timer(self):
        self.timer.setInterval(JOG_REPEAT_MS)          # after the first wait, repeat fast
        self._send_jog()

    def _send_jog(self):
        if self.serial_manager.simulated:
            print("no board:", f"JOG {self.axis} {self.direction} {JOG_STEPS}")
            return                                     # no board connected yet
        try:
            self.serial_manager.jog(self.axis, self.direction, JOG_STEPS)
        except (serial.SerialException, OSError) as e:   # board unplugged: stop repeating
            print("jog failed:", e)
            self.stop_repeating()
