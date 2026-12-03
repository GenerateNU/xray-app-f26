import numpy as np
from PySide6.QtCore import QObject, Signal

class ScanData(QObject):
    readings_changed = Signal()

    def __init__ (self, parent=None):
        super().__init__(parent)
        self._xyz_mm = np.empty((0, 3))
        self._dose = np.empty(0)
        self._threshold = 1.0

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

        self.readings_changed.emit()

    def add_reading(self, xyz, doses):
        xyz = np.atleast_2d(np.array(xyz, dtype=float))
        doses = np.atleast_1d(np.array(doses, dtype=float))
        
        if len(xyz) != len(doses):
            raise ValueError(f"{len(xyz)} positions but {len(doses)} doses")

        self._xyz_mm = np.vstack([self._xyz_mm, xyz])
        self._dose = np.append(self._dose, doses)

        self.readings_changed.emit()

    def clear_readings(self):
            """Wipe the heatmap and go back to the plain model."""
            self._xyz_mm = np.empty((0, 3))
            self._dose = np.empty(0)

            self.readings_changed.emit()

    