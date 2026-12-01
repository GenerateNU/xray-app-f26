from PySide6.QtCore import QObject, QTimer
from serial_manager import SerialManager

JOG_STEPS = 50              # small step per move
JOG_FIRST_REPEAT_MS = 300   # wait this long before repeating (a normal click is shorter, so click = 1 move)
JOG_REPEAT_MS = 60          # then repeat this fast while held


class JogController(QObject):
    """Turns jog pad presses into repeated small JOG commands while held."""

    def __init__(self, serial_manager, parent=None):
        super().__init__(parent)
        self.serial_manager = serial_manager
        self.axis = None
        self.direction = None

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_timer)

    def on_jog_pressed(self, axis, direction):
        if axis == "z":
            return                                     # no Z jogging
        self.axis = axis.upper()                       # "x" → "X"
        self.direction = 1 if direction > 0 else 0     # +1 → 1, -1 → 0
        self._send_jog()                               # click = exactly one move
        self.timer.start(JOG_FIRST_REPEAT_MS)          # only repeats if still held after this

    def on_jog_released(self):
        self.timer.stop()                              # let go → stop

    def _on_timer(self):
        self.timer.setInterval(JOG_REPEAT_MS)          # after the first wait, repeat fast
        self._send_jog()

    def _send_jog(self):
        if self.serial_manager is None:
            print("no board:", f"JOG {self.axis} {self.direction} {JOG_STEPS}")
            return                                     # no board connected
        self.serial_manager.jog(self.axis, self.direction, JOG_STEPS)