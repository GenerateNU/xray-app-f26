from PySide6.QtCore import QObject, QTimer
from serial_manager import SerialManager

JOG_STEPS = 50         # small step per repeat
JOG_REPEAT_MS = 100    # repeat every 100 ms while held


class JogController(QObject):
    """Turns jog pad presses into repeated small JOG commands while held."""

    def __init__(self, serial_manager, parent=None):
        super().__init__(parent)
        self.serial_manager = serial_manager
        self.axis = None
        self.direction = None

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._send_jog)

    def on_jog_pressed(self, axis, direction):
        if axis == "z":
            return                                     # no Z jogging
        self.axis = axis.upper()                       # "x" → "X"
        self.direction = 1 if direction > 0 else 0     # +1 → 1, -1 → 0
        self._send_jog()                               # move right away
        self.timer.start(JOG_REPEAT_MS)                # keep going while held

    def on_jog_released(self):
        self.timer.stop()                              # let go → stop

    def _send_jog(self):
        if self.serial_manager is None:
            return                                     # no board connected
        self.serial_manager.jog(self.axis, self.direction, JOG_STEPS)