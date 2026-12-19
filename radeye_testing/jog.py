import serial

PORT = "/dev/tty.usbmodemXXXX"     # ls /dev/tty.usb*

port = serial.Serial(PORT, 115200, timeout=2)

def jog(axis, direction, steps):
    frame = b"\x02" + f"JOG {axis} {direction} {steps}".encode() + b"\x03"
    port.write(frame)
    return port.readline()          # waits for b'OK\n' or b'ERR\n'

print(jog("Z", 1, 800))             # expect b'OK\n'
print(jog("Q", 1, 800))             # expect b'ERR\n' (bad axis)