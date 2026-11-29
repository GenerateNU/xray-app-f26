class MotionController:
    """App-side motion commands: stop, home, pause, resume, cancel."""

    def __init__(self, serial_manager):
        self.serial_manager = serial_manager

    def _send(self, text, timeout=2):
        if self.serial_manager is None:
            print("no board:", text)
            return False
        return self.serial_manager.send_command(text, timeout)

    def home(self):    
        return self._send("HOME", timeout=60)

    def stop(self):    return self._send("______")
    def home(self):    return self._send("______")
    def pause(self):   return self._send("______")
    def resume(self):  return self._send("______")
    def cancel(self):  return self._send("______")