import serial


class MotionController:
    """App-side motion commands: start scan, stop, home, pause, resume, cancel.

    Every command returns True only if the board replied OK, so main.py can
    refuse to change screens when the machine didn't confirm.

    No board connected = test mode: commands are printed and treated as OK,
    so the whole UI flow can still be clicked through without hardware.
    """

    def __init__(self, serial_manager):
        self.serial_manager = serial_manager

    @property
    def connected(self):
        return self.serial_manager is not None

    def _send(self, text, timeout=2):
        if not self.connected:
            print("no board (simulated OK):", text)
            return True
        try:
            return self.serial_manager.send_command(text, timeout)
        except (serial.SerialException, OSError) as e:   # board unplugged / port died
            print("serial error sending", text, "->", e)
            return False

    # TODO confirm the SCAN command format with Deven
    def start_scan(self, faces, level):
        return self._send(f"SCAN {level} {','.join(faces)}")

    def stop(self):    return self._send("STOP")
    def home(self):    return self._send("HOME", timeout=60)   # homing takes a while
    def pause(self):   return self._send("PAUSE")
    def resume(self):  return self._send("RESUME")
    def cancel(self):  return self._send("CANCEL")
