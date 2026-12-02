import serial
from PySide6.QtCore import QObject, QTimer, Signal

POLL_MS = 50          # how often to check the serial port for new lines (never blocks)
SIM_TICK_MS = 200     # no-board mode: how often fake progress goes up
SIM_STEP = 5          # no-board mode: % per tick (100 / 5 * 200ms = 4s scan)

# Lines the board sends on its own (not replies to a command).
# TODO confirm these with Deven/firmware. Change them here only.
#   PROGRESS <0-100>   scan progress
#   DONE               scan finished
#   ERROR <message>    something serious (e-stop, radiation over threshold...)


class ScanMonitor(QObject):
    """Listens to the board and turns its messages into Qt signals for main.py."""

    progress = Signal(int)    # 0-100 → progress bar
    finished = Signal()       # scan done → done page
    error = Signal(str)       # → error page

    def __init__(self, serial_manager, parent=None):
        super().__init__(parent)
        self.serial_manager = serial_manager

        # real board: always listen, so errors get through even when not scanning
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._poll)
        if serial_manager is not None:
            self._poll_timer.start(POLL_MS)

        # no board: fake a scan so the UI can be tested
        self._sim_timer = QTimer(self)
        self._sim_timer.timeout.connect(self._sim_tick)
        self._sim_active = False
        self._sim_percent = 0

    # ---------- called by main.py ----------

    def start(self):
        """A scan just started. (Real board: nothing to do, it reports on its own.)"""
        if self.serial_manager is None:
            self._sim_active = True
            self._sim_percent = 0
            self._sim_timer.start(SIM_TICK_MS)

    def pause(self):
        self._sim_timer.stop()

    def resume(self):
        if self._sim_active:
            self._sim_timer.start(SIM_TICK_MS)

    def stop(self):
        """Scan is over (done, cancelled or error)."""
        self._sim_active = False
        self._sim_timer.stop()

    # ---------- real board ----------

    def _poll(self):
        try:
            lines = self.serial_manager.poll_events()
        except (serial.SerialException, OSError) as e:   # board unplugged mid-run
            self._poll_timer.stop()
            self.error.emit(f"Lost connection to the board: {e}")
            return
        for line in lines:
            self._handle(line)

    def _handle(self, line):
        word, _, rest = line.partition(" ")
        if word == "PROGRESS":
            try:
                self.progress.emit(int(float(rest)))
            except ValueError:
                print("bad progress line from board:", line)
        elif word == "DONE":
            self.finished.emit()
        elif word == "ERROR":
            self.error.emit(rest or "The board reported an error.")
        else:
            print("board:", line)      # unknown line, just show it while developing

    # ---------- no board ----------

    def _sim_tick(self):
        self._sim_percent = min(100, self._sim_percent + SIM_STEP)
        self.progress.emit(self._sim_percent)
        if self._sim_percent >= 100:
            self.stop()
            self.finished.emit()
