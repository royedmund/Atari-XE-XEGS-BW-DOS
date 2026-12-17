"""One verified image transaction per Wi-Fi maintenance session."""
from pc_hd_write import stage_files
from pc_sync import status,install

def apply_image(port,drive,parts,files,overwrite,progress,notify):
    if drive not in (2,3,4):
        raise PermissionError("Only D2, D3 and D4 support installation.")
    if status(port)!=b"SYNC READY":
        raise RuntimeError("Start WIFISYNC and wait for READY before writing.")
    try:
        if not stage_files(port,drive,parts,files,overwrite,progress):
            return False
        notify("Image staged. Waiting for Atari installation and restart acknowledgement...")
        return install(port,notify)
    except Exception as error:
        raise RuntimeError(f"{error}\nImage installation unconfirmed. Check the Atari and HD status before retrying. Do not interrupt an install.") from error
