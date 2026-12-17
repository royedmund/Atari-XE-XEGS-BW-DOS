"""Standalone Wi-Fi entry point. Never enumerate or open a COM port."""
import os
from pathlib import Path
import tempfile
from file_manager_ui import main

if __name__=='__main__':
    if os.name=='nt':
        work=Path(r'D:\downloads')
        work.mkdir(exist_ok=True)
        tempfile.tempdir=str(work)
    main()
