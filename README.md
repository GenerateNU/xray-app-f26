# LuX-Ray App

The operator app for LuX-Ray, the X-ray survey machine. A gantry moves a radiation sensor (a RadEye) around the outside of the Neptune CT scanner to measure leakage. Through this app, the operator can: 

- pick which sides of the scanner to scan and set a radiation threshold that they want to be notified of
- start, pause, resume and cancel a scan, with live progress and a heatmap on the 3D model. When a list of faces are selected for a scan, the progress is updated after each face is completed.
- jog the gantry by hand
- save/download the results

It's built with **PySide6** (Qt) for the UI, **PyVista + CadQuery** for the 3D model, and **pyserial** to talk to the board and the RadEye.

---

## Requirements

- Python 3.14 (see `.python-version`)
- (optional) [`just`](https://github.com/casey/just) for shortcut commands
  - Mac: `brew install just`

All Python packages are in `requirements.txt`.

---

## Setup and run

### Download it as an exe: 

GitHub → Actions → Build app (Windows + Mac) → Run workflow

### Option 1: with `just` (recommended)

```bash
just setup   # make the venv and install all requirements
just run     # launch the app
just dev     # launch the app and restart it every time you save a .py file
```

Run `just` by itself to see every command.

### Option 2: without `just`

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
python app/src/main.py
```

> The first launch after installing CadQuery can be slow (macOS scans the new CAD libraries the first time). Loading the STEP model also adds a few seconds to startup. Both are normal.

---

## Hardware

The app finds both devices by their USB names, so you don't need to type in port names.

| Device | How it's found | Serial settings |
|---|---|---|
| Main board (motors) | USB product `X-Ray Main Board` / manufacturer `X-Ray Team`, or `/dev/tty.usbmodem1101` as a fallback | 115200 baud |
| RadEye (radiation sensor) | FTDI USB adapter | 9600 baud, 7E2 |

- **No board plugged in?** The app starts in **test mode**: commands are printed and faked, so you can click through every screen without hardware. Plugging the board in switches to the real board.
- **Board unplugged or reset?** The app shows the error page and reconnects on its own when the board comes back. You can also click **⟳ reconnect** in the nav bar.
- **Homing:** the board doesn't home itself on boot. The app sends `HOME` when it connects, unless `AUTO_HOME = False` in `main.py` (testing only, so you can jog right away). If it's off, press **REHOME** on the error page before jogging or scanning.
- If the board isn't found, the terminal prints every serial port that's plugged in, with its USB names.

The full command list (what the app sends, what the board replies) is in [app/src/PROTOCOL.md](app/src/PROTOCOL.md).

---

## Project structure

```
requirements.txt
justfile                     # just setup / run / dev
app/src/
    main.py                  # the window: nav bar, page stack, wiring between pages and the backend
    theme.py                 # every color and font
    face_table.py            # groups the STEP's CAD faces into scan sides
    step_model.py            # loads the STEP model once, shared by every 3D view
    heatmap.py               # 3D model with the radiation heatmap
    scan_data.py             # readings collected during a scan
    serial_manager.py        # serial framing to the board (STX/ETX commands, OK/ERR replies)
    radeyeDriver.py          # reads the RadEye
    dev.py                   # auto-restart launcher (just dev)
    luXRay.spec              # PyInstaller build config
    PROTOCOL.md              # app ↔ board commands and replies
    ARCHITECTURE.md          # how the app is organized, page flow, gotchas
    assets/                  # neptune.step (scanner model), heat_model.vtp
    backend/
        board_link.py        # finds the board's port, reconnects after unplug / reset
        motion_controller.py # HOME / SCAN / STOP / PAUSE / CANCEL
        jog_controller.py    # jog pad → repeated JOG commands while held
        scan_monitor.py      # board messages (HOMED, START, END, errors) → Qt signals
        scan_sequencer.py    # scans the selected faces one at a time
    pages/
        home_page.py         # face select, radiation level, START / JOG
        vizx/                # viz-x, scanning, stopped, done, jogging and error pages
    widgets/                 # reusable pieces (3D model view, jog pad, progress bar, status label)
radeye_testing/              # standalone scripts for testing the RadEye and serial ports
```

---

## Building the app

From `app/src`, with the venv active:

```bash
pyinstaller luXRay.spec
```

The build goes to `app/src/dist/`. CadQuery makes the build large (a few hundred MB).

---

## Docs

- [app/src/ARCHITECTURE.md](app/src/ARCHITECTURE.md): how the app is organized, page flow, the 3D model and face table, known gotchas
- [app/src/PROTOCOL.md](app/src/PROTOCOL.md): the serial protocol between the app and the board

---
