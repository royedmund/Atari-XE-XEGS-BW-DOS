"""Generate the optional wide client using the shared PICO Wi-Fi front end."""
from pathlib import Path
import sys
from build_wifi import build

if __name__=='__main__':
    Path(sys.argv[1]).write_bytes(build('TELNET80'))
