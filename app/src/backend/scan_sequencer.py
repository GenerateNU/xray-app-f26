from PySide6.QtCore import QObject, Signal

from backend.motion_controller import BOARD_FACE


class ScanSequencer(QObject):
    """Breaks one scan request into one SCAN command per face and sends them in order.

    The board has no queue, so the app holds it. Flow for faces [side1, side3]:
        SCAN ... side1  → board: OK, START 4, END 4
        SCAN ... side3  → board: OK, START 3, END 3
        → finished

    The next face is only sent after END for the current one, and only if the
    board replies OK to it. Otherwise → error (main shows the error page).

    Pause / resume: the firmware has no real RESUME. Pause sends CANCEL (stops the
    motion, motors stay powered, drops a SCAN that hasn't started), and resume sends
    the same face's SCAN again, which restarts that face from the beginning.
    """

    progress = Signal(int)          # 0-100 across ALL faces → progress bar
    face_started = Signal(str, int, int)   # face name, index (1-based), total
    finished = Signal()             # every face is done
    error = Signal(str)

    def __init__(self, motion, scan_monitor, parent=None):
        super().__init__(parent)
        self.motion = motion
        self.scan_monitor = scan_monitor
        self._faces = []
        self._level = None
        self._index = 0
        self._active = False
        self._paused = False
        self._waiting_start = False   # SCAN got OK, START not seen yet

        scan_monitor.progress.connect(self._on_face_progress)
        scan_monitor.face_started.connect(self._on_face_started)
        scan_monitor.face_done.connect(self._on_face_done)
        scan_monitor.homed.connect(self._on_homed)

    # ---------- called by main.py ----------

    def start(self, faces, level):
        """Send the first face. True if the board accepted it."""
        self._faces = list(faces)
        self._level = level
        self._index = 0
        self._paused = False
        self._active = bool(self._faces)
        if not self._active:
            return False
        return self._send_current()

    def pause(self):
        if not self.motion.cancel():
            return False
        self._paused = True
        self._waiting_start = False
        self.scan_monitor.pause()
        return True

    def resume(self):
        """Restart the current face from the beginning (or start the next one
        if the current face finished just before the pause landed)."""
        self._paused = False
        self.progress.emit(int(self._index * 100 / len(self._faces)))
        return self._send_current()

    def stop(self):
        """Forget the rest of the queue (cancel / error). Sends nothing."""
        self._active = False
        self._paused = False
        self._waiting_start = False
        self.scan_monitor.stop()

    # ---------- internals ----------

    def _send_current(self):
        face = self._faces[self._index]
        if not self.motion.scan_face(face, self._level):
            self._active = False
            self._waiting_start = False
            return False
        self._waiting_start = True
        self.face_started.emit(face, self._index + 1, len(self._faces))
        self.scan_monitor.start()
        return True

    def _on_face_started(self, board_face):
        if not self._active:
            return
        self._waiting_start = False

    def _on_homed(self):
        # SCAN sent while the board was powered down (2 min idle after END):
        # it answers OK, re-homes, and FORGETS the scan. Send it again.
        if self._active and self._waiting_start and not self._paused:
            print("board re-homed before starting, sending the SCAN again")
            if not self._send_current():
                self.stop()
                self.error.emit(f"The board did not accept the scan for {self._faces[self._index]}.")

    def _on_face_progress(self, percent):
        if not self._active:
            return
        overall = (self._index * 100 + percent) / len(self._faces)
        self.progress.emit(int(overall))

    def _on_face_done(self, board_face):
        if not self._active:
            return                  # END after cancel/error → ignore
        expected = BOARD_FACE.get(self._faces[self._index])
        if board_face != -1 and board_face != expected:
            print(f"END {board_face} but expected face {expected}, ignoring")
            return
        self._waiting_start = False
        self.scan_monitor.stop()
        self._index += 1
        self.progress.emit(int(self._index * 100 / len(self._faces)))

        if self._index >= len(self._faces):
            self._active = False
            self.finished.emit()
            return

        if self._paused:
            return                  # resume() sends the next face

        if not self._send_current():
            self.error.emit(f"The board did not accept the scan for {self._faces[self._index]}.")
