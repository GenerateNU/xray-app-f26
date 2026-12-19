from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import QWidget, QPushButton, QVBoxLayout, QHBoxLayout
import numpy as np
from heatmap import Heatmap
import theme
from widgets.status import StatusLabel
from widgets.progress_bar import ProgressBar
from widgets.model_view import ModelView


class ScanPage(QWidget):
    stop_requested = Signal()               # STOP clicked
    scan_finished = Signal(list, float)     # faces, level (main opens the done page + unlocks the nav)

    def __init__(self, step_model, scan_data, radeye):
        super().__init__()
        self.step_model = step_model        # the loaded STEP, from main.py

        self.faces = []                     # faces being scanned
        self.radiation_level = None         # radiation threshold for this scan

        self.button_style = f"""
            QPushButton {{
                background-color: {theme.BUTTON_PRIMARY};
                color: {theme.TEXT_SECONDARY};
                font-family: {theme.FONT_FAMILY};
                font-size: {theme.FONT_SIZE_BUTTON};
                border: none;
                border-radius: 14px;
            }}
            QPushButton:pressed {{
                background-color: {theme.BUTTON_PRESSED};
            }}
        """

        self.scan_data = scan_data
        self.radeye = radeye
        
        self.reading_timer = QTimer(self)
        self.reading_timer.timeout.connect(self._get_reading)

        self._build_ui()

    # ---------- layout ----------

    def _build_ui(self):
        home_layout = QVBoxLayout(self)
        home_layout.setContentsMargins(48, 55, 48, 44)

        self.status_label = StatusLabel("SYSTEM SCANNING...")
        home_layout.addWidget(self.status_label, 0, Qt.AlignHCenter)
        home_layout.addSpacing(14)

        self.scan_info = StatusLabel("")
        home_layout.addWidget(self.scan_info, 0, Qt.AlignHCenter)

        content_row = QHBoxLayout()
        content_row.setSpacing(40)
        self.progress = ProgressBar()
        content_row.addWidget(self.progress)                              # progress bar on the far left
        self.model_view = Heatmap(self.step_model, 1, self.scan_data)                     # view-only during a scan
        content_row.addWidget(self.model_view, 1)                         # model takes the middle
        content_row.addLayout(self._build_button_col())                   # STOP on the right

        home_layout.addLayout(content_row, 1)   # the 1 = row gets all the extra height

    def _build_button_col(self):
        right_col = QVBoxLayout()
        right_col.setSpacing(18)

        self.stop_btn = QPushButton("STOP")
        self.stop_btn.setFixedSize(196, 45)
        self.stop_btn.setStyleSheet(self.button_style)
        self.stop_btn.clicked.connect(self.stop_requested)
        right_col.addWidget(self.stop_btn)

        right_col.addStretch()   # keeps STOP at the top
        return right_col

    # ---------- called from outside (main.py now, backend later) ----------

    def start_scan(self, faces, level):
        """A new scan is starting: save what we're scanning, reset the bar, highlight the sides."""
        self.faces = faces
        self.radiation_level = level
        self.scan_info.setText(f"Faces: {', '.join(faces)}  |  Threshold: {level} μSv/h")
        self.progress.set_progress(0)          # new scan starts empty
        self.model_view.set_selected(faces)    # show which sides are being scanned

        self.model_view.threshold = level
        self.model_view.clear_readings()
        self.reading_timer.start(100)


    def set_progress(self, percent):
        """The backend calls this with the real scan progress (only moves the bar)."""
        self.progress.set_progress(percent)

    def finish_scan(self):
        """Scan's done. Called when the board says DONE (not just because the bar hit 100%)."""
        self.reading_timer.stop()
        self.scan_finished.emit(self.faces, self.radiation_level)
        

    def _simulate_reading(self):
        rng = np.random.default_rng()

        self.scan_data.add_reading(self.model_view.generate_position(), rng.uniform(0.1, 1.2))
        #window.statusBar().showMessage(f"Latest: {dose:.2f} µSv/h   |   Readings: {len(self.model_view.dose)}")
    
    def _get_reading(self):
        if self.radeye is None:            # RadEye wasn't plugged in at startup
            return
        frame = self.radeye.getFrame()
        radiation = self.radeye.parseToGetData(frame)
        
        if radiation is not None:
            print(f"{radiation:.2f} uSv/h")
            self.scan_data.add_reading(self.model_view.generate_position(), radiation,
                                       raw=self.radeye.last_raw)
        #window.statusBar().showMessage(f"Latest: {dose:.2f} µSv/h   |   Readings: {len(self.model_view.dose)}")
