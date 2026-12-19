"""Dev launcher: runs main.py and restarts it every time you save a .py file.

    python dev.py          (from app/src, with the venv active)
    just dev               (from the repo root)

Ctrl+C stops it. If the app crashes, fix the code and save: it starts again.
Uses whatever Python runs this script, so the venv's packages are used.
"""
import signal
import subprocess
import sys
import time
from pathlib import Path

SRC = Path(__file__).resolve().parent
SKIP = {"build", "dist", "__pycache__"}   # PyInstaller output etc.
POLL_S = 0.5


def snapshot():
    """Last-modified time of every .py file under app/src."""
    times = {}
    for path in SRC.rglob("*.py"):
        if SKIP.isdisjoint(path.relative_to(SRC).parts):
            try:
                times[path] = path.stat().st_mtime
            except FileNotFoundError:
                pass                          # deleted mid-scan (editor temp files)
    return times


def start():
    print("\n[dev] starting app...", flush=True)
    return subprocess.Popen([sys.executable, "main.py"], cwd=SRC)


def stop(proc):
    if proc.poll() is None:
        proc.terminate()                      # closes the window + frees the serial port
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def _on_sigterm(signum, frame):
    raise KeyboardInterrupt                   # killed (not Ctrl+C): still close the app


def main():
    signal.signal(signal.SIGTERM, _on_sigterm)
    before = snapshot()
    proc = start()
    crashed_reported = False
    try:
        while True:
            time.sleep(POLL_S)
            now = snapshot()
            if now != before:
                changed = [p.relative_to(SRC) for p in now if now.get(p) != before.get(p)]
                changed += [p.relative_to(SRC) for p in before if p not in now]
                before = now
                print(f"\n[dev] changed: {', '.join(map(str, changed))} → restarting", flush=True)
                stop(proc)
                proc = start()
                crashed_reported = False
            elif proc.poll() is not None and not crashed_reported:
                code = proc.returncode
                print(f"\n[dev] app exited (code {code}). Save a file to start it again, Ctrl+C to quit.",
                      flush=True)
                crashed_reported = True
    except KeyboardInterrupt:
        print("\n[dev] stopping")
        stop(proc)


if __name__ == "__main__":
    main()
