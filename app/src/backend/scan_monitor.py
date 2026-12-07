import serial
from PySide6.QtCore import QObject, QTimer, Signal

POLL_MS = 50          # how often to check the serial port for new lines (never blocks)
SIM_TICK_MS = 200     # no-board mode: how often fake progress goes up
SIM_STEP = 5          # no-board mode: % per tick (100 / 5 * 200ms = 4s scan)
SIM_HOME_MS = 1500    # no-board mode: fake homing time

# Lines the board sends on its own (not replies to a command). See PROTOCOL.md.
#   HOMED          homing finished, safe to SCAN
#   START <n>      started scanning face n
#   END <n>        face n finished, ready for the next SCAN
#   ERR STOPPED    scan ended by our STOP / PAUSE / CANCEL (expected, not an error)
#   ERR NOT_HOMED  a SCAN was accepted but the board isn't homed
#   ERR LIMIT      limit switch / e-stop during a scan (always followed by ERR CRITICAL)
#   ERR CRITICAL   motors shut down → only HOME recovers
# The board does NOT send scan progress, so the bar moves once per face.


class ScanMonitor(QObject):
    """Listens to the board and turns its messages into Qt signals."""

    progress = Signal(int)        # 0-100 within the current face (no-board mode only)
    face_started = Signal(int)    # START <n>
    face_done = Signal(int)       # END <n>  (-1 in no-board mode)
    homed = Signal()              # HOMED
    error = Signal(str)           # → error page

    def __init__(self, serial_manager, parent=None):
        super().__init__(parent)
        self.serial_manager = serial_manager
        self._limit_hit = False   # ERR LIMIT seen, waiting for its ERR CRITICAL

        # real board: always listen, so errors get through even when not scanning
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._poll)
        self._poll_timer.start(POLL_MS)       # does nothing while no board is connected

        # no board: fake a scan so the UI can be tested
        self._sim_timer = QTimer(self)
        self._sim_timer.timeout.connect(self._sim_tick)
        self._sim_active = False
        self._sim_percent = 0

    # ---------- called by the sequencer / main.py ----------

    def start(self):
        """A SCAN was just accepted. (Real board: nothing to do, it reports on its own.)"""
        if self.serial_manager.simulated:
            self._sim_active = True
            self._sim_percent = 0
            self._sim_timer.start(SIM_TICK_MS)

    def pause(self):
        self._sim_timer.stop()

    def stop(self):
        """Scan is over (done, cancelled or error)."""
        self._sim_active = False
        self._sim_timer.stop()

    def start_homing(self):
        """HOME was just accepted. (Real board: HOMED arrives on its own.)"""
        if self.serial_manager.simulated:
            QTimer.singleShot(SIM_HOME_MS, self.homed.emit)

    # ---------- real board ----------

    def _poll(self):
        if not self.serial_manager.live:
            return
        try:
            lines = self.serial_manager.poll_events()
        except (serial.SerialException, OSError):
            return      # board unplugged / reset: BoardLink reports it (lost) and reconnects

        for line in lines:
            self._handle(line)

    def _handle(self, line):
        word, _, rest = line.partition(" ")
        if line == "HOMED":
            self.homed.emit()
        elif word in ("START", "END"):
            try:
                face = int(rest)
            except ValueError:
                print("bad line from board:", line)
                return
            (self.face_started if word == "START" else self.face_done).emit(face)
        elif line == "ERR STOPPED":
            print("board: scan stopped")      # we asked for it (STOP / PAUSE / CANCEL)
        elif line == "ERR NOT_HOMED":
            self.error.emit("The board is not homed. Rehome, then start the scan again.")
        elif line == "ERR LIMIT":
            self._limit_hit = True            # the ERR CRITICAL right after it shows the error
        elif line == "ERR CRITICAL":
            if self._limit_hit:
                message = "A limit switch or the e-stop was triggered. The motors have been shut down."
            else:
                message = ("The board shut the motors down "
                           "(limit switch, e-stop, driver fault, or homing / power-up failed).")
            self._limit_hit = False
            self.error.emit(message)
        elif line in ("OK", "ERR"):
            print("late reply from board:", line)   # came after send_command gave up waiting
        else:
            print("board:", line)      # unknown line, just show it while developing

    # ---------- no board ----------

    def _sim_tick(self):
        self._sim_percent = min(100, self._sim_percent + SIM_STEP)
        self.progress.emit(self._sim_percent)
        if self._sim_percent >= 100:
            self.stop()
            self.face_done.emit(-1)
