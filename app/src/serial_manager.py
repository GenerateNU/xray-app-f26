from typing import Optional

import serial
import time

STX = b"\x02"
ETX =  b"\x03"
END_SCAN = b"something"

class SerialManager():
    def __init__(self, port="/dev/tty.usbmodem1101"):
        self.buf = b''
        self.ser = serial.Serial(port, baudrate=115200)
        self.data = []
        self._line_buf = b''     # bytes for the text-line protocol (separate from self.buf)
        self._events = []        # unsolicited lines waiting for poll_events()

    def _confirm_ack(self):
         start_time = time.monotonic()
         while self.ser.in_waiting:
            byte = self.ser.read(1).decode('ascii')

            print(byte)

            if byte == b'ACK':
                return True

            if time.monotonic() - start_time > 5:
                print("timed out")
                return False

    def _confirm_wake(self):
        self.ser.reset_input_buffer()
        self.ser.reset_output_buffer()

        self.ser.write(b'@')
        self.ser.flush()

        return self._confirm_ack()
         
    def _confirm_scan_info(self, threshold, faces):
        """
        face1 = 0
        face2 = 0
        face3 = 0
        face4 = 0
        face5 = 0
        face6 = 0

        for face in faces:
            if 
        """

        frame = bytes([STX, threshold, faces, "checksum", ETX])

        self.ser.write(frame)

        return self._confirm_ack()

    def start_scan(self, threshold, faces):
        start_time = time.monotonic()
        while True:
            if time.monotonic() - start_time > 5:
                print("timed out")
                return False

            if self._confirm_wake():
                if self._confirm_scan_info(threshold, faces):
                    return True

    def _get_frame(self):
        """rewrite once we know what data we are sending"""

        waiting = self.ser.in_waiting
        if waiting:
            self.buf += self.ser.read(waiting)       # only what's already arrived, never waits
            if len(self.buf) > 4096:
                self.buf = self.buf[-512:]

        start = self.buf.find(STX)
        end = self.buf.find(ETX, start + 1)

        end_scan = self.buf.find(END_SCAN)

        if (end_scan):
            return 67

        if start < 0 or end < start:
            return None                                  # no complete frame yet

        frame = self.buf[start : end + 1]
        self.buf = self.buf[end + 1:]
        return frame

    def _checksum(self, value: str) -> str:
            total = 0x02 + sum(value.encode("ascii"))
            return f"{total & 0xFF:02X}"
    
    def _parse_get_data(self, frame: bytes) -> Optional[float]:
        """rewrite once we know what data we are sending"""
        if (frame is None):
            return None
        
        start = frame.find(STX)
        end = frame.find(ETX, start + 1)

        if start < 0:
            return None
        if end < 0:
            return None

        body = frame[start + 1 : end].decode("ascii", errors="replace")

        data = body[:-2]
        checksumValue = body[-2:]

        if checksumValue.upper() != self._checksum(data):
            return None

        try:
            return float(data.split()[0]) * 0.01
        except (ValueError, IndexError):
            return None
    
    def read_data(self):
        """rewrite once we know what data we are sending and how is this going to work"""
        while True:
            frame = self._get_frame()
            if frame == 67:
                return True
            data = self._parse_get_data(frame)
            self.data.append(data)
            

    # ---------- text commands + line messages ----------
    # Protocol: see PROTOCOL.md. App → board is STX + ASCII + ETX (no newline).
    # Board → app is plain ASCII lines ending in "\n" (no STX/ETX).
    # A reply to a command is EXACTLY "OK" or "ERR". Everything else
    # (HOMED / START n / END n / ERR STOPPED / ERR LIMIT / ERR CRITICAL / ERR NOT_HOMED)
    # is an event: it's saved, never thrown away, and handed out by poll_events().

    # print every command sent and every line received (set False to quiet the terminal)
    PRINT_TRAFFIC = True

    def _log(self, arrow, text):
        if self.PRINT_TRAFFIC:
            print(f"[{time.strftime('%H:%M:%S')}] {arrow} {text}", flush=True)

    def _read_available(self):
        """Grab whatever bytes have already arrived. Never waits."""
        waiting = self.ser.in_waiting
        if waiting:
            self._line_buf += self.ser.read(waiting)

    def _pop_line(self) -> Optional[str]:
        """One complete line from the buffer, or None if there isn't one yet."""
        if b"\n" not in self._line_buf:
            return None
        line, self._line_buf = self._line_buf.split(b"\n", 1)
        text = line.strip().decode("ascii", errors="replace")
        if text:
            self._log("board → app:", text)
        return text

    def send_command(self, text: str, timeout: float = 0.2) -> bool:
        """Send a command, wait up to `timeout` s for OK/ERR. True only on OK.
        The board holds only ONE pending command, so this always waits for the
        reply before returning (never send the next command before OK/ERR)."""
        self._log("app → board:", text)
        self.ser.write(STX + text.encode("ascii") + ETX)
        self.ser.flush()

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self._read_available()
            line = self._pop_line()
            if line is None:
                time.sleep(0.005)
                continue
            if line == "OK":
                return True
            if line == "ERR":
                # the reason (BUSY, BAD_CHECKSUM...) only goes to the board's debug UART
                print("board rejected:", text)
                return False
            if line:
                self._events.append(line)       # "ERR LIMIT", "END 2"... are events, keep them for poll_events
        print("no reply to:", text)
        return False

    def poll_events(self) -> list:
        """Every unsolicited line received so far. Never waits."""
        self._read_available()
        while (line := self._pop_line()) is not None:
            if line:
                self._events.append(line)
        events, self._events = self._events, []
        return events

    def jog(self, axis: str, direction: int, steps: int) -> bool:
        """JOG <axis> <dir> <steps>. dir 0 = toward the home switch, 1 = away.
        OK means the move STARTED; there is no "jog done" message."""
        if axis not in ("X", "Y", "Z"):
            return False
        if direction not in (0, 1) or not 1 <= steps <= 8000:
            return False
        return self.send_command(f"JOG {axis} {direction} {steps}")

                
        