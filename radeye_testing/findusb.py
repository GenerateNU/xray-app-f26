import serial.tools.list_ports

for port in serial.tools.list_ports.comports():
    print(f"Device path: {port.device}")
    print(f"Short name:  {port.name}")
    print(f"Description: {port.description}")
    print(f"Product:     {port.product}")
    print(f"Manufacturer:{port.manufacturer}")
    print(f"VID:PID:     {port.vid}:{port.pid}")
    print(f"Serial #:    {port.serial_number}")
    print("-" * 30)
