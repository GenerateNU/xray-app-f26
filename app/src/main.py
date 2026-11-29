import sys
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget

import theme
from pages.home_page import HomePage
from pages.vizx.vizx_page import VizXPage
from pages.vizx.scanning_page import ScanPage
from pages.vizx.jogging_page import JoggingPage
from pages.vizx.scanning_done_page import ScanDonePage
from pages.vizx.scanning_stopped_page import ScanStoppedPage
from pages.vizx.error_page import ErrorPage
from widgets.clickable_label import ClickableLabel
from step_model import StepModel
from serial_manager import SerialManager
from backend.jog_controller import JogController
from backend.motion_controller import MotionController


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("luX-Ray")
        self.resize(870, 540)

        # give the root an id so its background doesn't cascade into every child
        self.setObjectName("root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"#root {{ background-color: {theme.BACKGROUND}; }}")

        # load the STEP once, and every 3D view shares it
        self.step_model = StepModel()

        # ---------- pages ----------
        self.home_page = HomePage(self.step_model)
        self.vizx_page = VizXPage()
        self.scan_page = ScanPage(self.step_model)
        self.jogging_page = JoggingPage()
        self.done_page = ScanDonePage(self.step_model)
        self.stopped_page = ScanStoppedPage()
        self.error_page = ErrorPage()

        # ---------- backend ----------
        # ONE serial connection for the whole app (a port can only be opened once)
        try:
            self.serial_manager = SerialManager()
        except Exception as e:
            print("serial not connected:", e)     # app still opens without the board
            self.serial_manager = None

        self.jog_controller = JogController(self.serial_manager, self)
        self.motion = MotionController(self.serial_manager)

        # ---------- page stack (only one page shows at a time) ----------
        self.pages = QStackedWidget()
        for page in (self.home_page, self.vizx_page, self.scan_page, self.jogging_page,
                     self.done_page, self.stopped_page, self.error_page):
            self.pages.addWidget(page)

        # ---------- connections ----------
        # navigation
        self.home_page.start_requested.connect(self._start_scan)
        self.home_page.jog_requested.connect(self._open_jogging)
        self.vizx_page.start_requested.connect(self._open_home)
        self.vizx_page.jog_requested.connect(self._open_jogging)
        self.jogging_page.stop_requested.connect(self._open_home)
        self.jogging_page.scan_requested.connect(self._open_home)
        self.done_page.new_scan_requested.connect(self._open_home)
        self.done_page.jog_requested.connect(self._open_jogging)

        # scanning
        self.scan_page.stop_requested.connect(self._pause_scan)          # STOP → stopped screen
        self.scan_page.scan_finished.connect(self._finish_scan)
        self.stopped_page.resume_requested.connect(self._resume_scan)    # RESUME → back to scanning
        self.stopped_page.cancel_requested.connect(self._cancel_scan)
        self.error_page.rehome_requested.connect(self._rehome)

        # jogging → backend
        self.jogging_page.jog_pressed.connect(self.jog_controller.on_jog_pressed)
        self.jogging_page.jog_released.connect(self.jog_controller.on_jog_released)

        # ---------- layout ----------
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self._build_nav_row())
        layout.addWidget(self.pages)

        # update the underline every time the page changes, and once at startup
        self.pages.currentChanged.connect(self._update_nav)
        self._update_nav()

    # ================= nav bar =================

    def _build_nav_row(self):
        nav_row = QHBoxLayout()
        nav_row.setContentsMargins(48, 24, 48, 0)
        nav_row.addStretch()  # stretch on both sides = centered

        self.home_label = ClickableLabel("Home")
        self.home_label.clicked.connect(self._open_home)
        nav_row.addWidget(self.home_label)

        nav_row.addSpacing(120)

        self.vizx_label = ClickableLabel("viz-x")
        self.vizx_label.clicked.connect(self._open_vizx)
        nav_row.addWidget(self.vizx_label)

        nav_row.addStretch()
        return nav_row

    def _update_nav(self, index=None):
        """Underline the tab for whichever page is showing."""
        on_home = self.pages.currentWidget() == self.home_page
        self._style_tab(self.home_label, active=on_home)
        self._style_tab(self.vizx_label, active=not on_home)  # viz-x, scanning, jogging all count as viz-x

    def _set_nav_locked(self, locked):
        """Turn the nav tabs off during a scan so STOP is the only way out."""
        self.home_label.setEnabled(not locked)
        self.vizx_label.setEnabled(not locked)
        self._update_nav()   # restyle so they go gray (or back to white)

    def _style_tab(self, label, active):
        """Same style for both tabs: underlined if active, gray if locked."""
        underline = "underline" if active else "none"
        color = theme.TEXT_PRIMARY if label.isEnabled() else theme.NAV_DISABLED
        label.setStyleSheet(f"""
            color: {color};
            font-family: {theme.FONT_FAMILY};
            font-size: {theme.FONT_SIZE_HEADER};
            text-decoration: {underline};
        """)

    # ================= page switching =================

    def _open_home(self):
        self.pages.setCurrentWidget(self.home_page)

    def _open_vizx(self):
        self.pages.setCurrentWidget(self.vizx_page)

    def _open_scan(self):
        self.pages.setCurrentWidget(self.scan_page)

    def _open_jogging(self):
        self.pages.setCurrentWidget(self.jogging_page)

    def _open_done(self):
        self.pages.setCurrentWidget(self.done_page)

    # ================= scanning =================

    def _start_scan(self, faces, level):
        # TODO backend: send the start-scan frame (format TBD with Deven)
        self.scan_page.start_scan(faces, level)  # give the scan page the data
        self._open_scan()
        self._set_nav_locked(True)

        # placeholder, remove when backend is impl.
        QTimer.singleShot(2000, lambda: self.scan_page.set_progress(100))   # TEMP TEST, DELETE AFTER

        # PLACEHOLDER --> ERROR SITUATION
        # QTimer.singleShot(1000, lambda: self._system_error("Radiation level exceeded threshold"))   # TEMP TEST

    def _pause_scan(self):
        self.motion.pause()
        self.pages.setCurrentWidget(self.stopped_page)   # nav stays locked, scan isn't over

    def _resume_scan(self):
        self.motion.resume()
        self._open_scan()                                 # progress is still there

    def _cancel_scan(self):
        self.motion.cancel()
        self._set_nav_locked(False)                       # scan's over, unlock the nav
        self._open_home()

    def _finish_scan(self, faces, level):
        # ignore it if we're not on the scanning page (paused or cancelled)
        if self.pages.currentWidget() != self.scan_page:
            return

        self.done_page.show_results(faces, level)

        # TEMPORARY
        self.done_page.set_reports(["side1: max 0.4 μSv/h", "side2: max 0.9 μSv/h"])   # TEMP TEST

        self._set_nav_locked(False)
        self._open_done()

    # ================= errors =================

    def _system_error(self, message):
        """Something serious happened (e-stop, radiation over threshold...). Works from any page.
        Later the backend calls this when the MCU reports an error."""
        self.motion.stop()                              # make sure the MCU stops everything
        self.error_page.show_error(message)
        self._set_nav_locked(True)                      # lock nav, REHOME is the only way out
        self.pages.setCurrentWidget(self.error_page)

    def _rehome(self):
        self.motion.home()
        self._set_nav_locked(False)
        self._open_home()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())