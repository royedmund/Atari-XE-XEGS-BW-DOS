"""Legacy COM / Wi-Fi manager. Serial dependencies stay in this entry point."""
import serial
from serial.tools import list_ports
from file_manager_ui import main

def open_serial(port):
    return serial.Serial(port,115200,timeout=5,write_timeout=5,xonxoff=False,rtscts=False,dsrdtr=False)

if __name__=="__main__":
    main(open_serial,[p.device for p in list_ports.comports()])
