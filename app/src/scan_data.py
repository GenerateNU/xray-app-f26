from datetime import datetime

import numpy as np
from PySide6.QtCore import QObject, Signal

class ScanData(QObject):
    readings_changed = Signal()

    def __init__ (self, parent=None):
        super().__init__(parent)
        self._xyz_mm = np.empty((0, 3))
        self._dose = np.empty(0)
        self._threshold = 1.0
        self._times = []        # when each reading was taken (one per dose)
        self._faces = []        # which face was being scanned for each reading
        self._raw = []          # the RadEye's full reading, every number in it
        self._face = ""         # face being scanned right now

    def get_xyz_mm(self):
        return self._xyz_mm.copy()

    def get_dose(self):
        return self._dose.copy()

    def get_threshold(self):
        return self._threshold

    def start(self, threshold):
        self._xyz_mm = np.empty((0, 3))
        self._dose = np.empty(0)
        self._threshold = float(threshold)
        self._times = []
        self._faces = []
        self._raw = []
        self._face = ""

        self.readings_changed.emit()

    def set_face(self, face):
        """The sequencer moved on to a new face: readings from now on belong to it."""
        self._face = face

    def add_reading(self, xyz, doses, raw=""):
        xyz = np.atleast_2d(np.array(xyz, dtype=float))
        doses = np.atleast_1d(np.array(doses, dtype=float))
        
        if len(xyz) != len(doses):
            raise ValueError(f"{len(xyz)} positions but {len(doses)} doses")

        self._xyz_mm = np.vstack([self._xyz_mm, xyz])
        self._dose = np.append(self._dose, doses)
        now = datetime.now()
        self._times += [now] * len(doses)
        self._faces += [self._face] * len(doses)
        self._raw += [raw] * len(doses)

        self.readings_changed.emit()

    COLUMNS = ["reading", "time", "face", "dose_uSv_h", "threshold_uSv_h",
               "over_threshold", "radeye_raw"]

    def rows(self):
        """One row per reading for the CSV (see COLUMNS). radeye_raw = every number the
        RadEye sent; dose_uSv_h is its first number x 0.01."""
        return [
            (i, t.strftime("%H:%M:%S.%f")[:-3], face, f"{dose:.2f}", f"{self._threshold:g}",
             "YES" if dose > self._threshold else "no", raw)
            for i, (t, face, dose, raw)
            in enumerate(zip(self._times, self._faces, self._dose, self._raw), start=1)
        ]

    def clear_readings(self):
            """Wipe the heatmap and go back to the plain model."""
            self._xyz_mm = np.empty((0, 3))
            self._dose = np.empty(0)
            self._times = []
            self._faces = []
            self._raw = []

            self.readings_changed.emit()
