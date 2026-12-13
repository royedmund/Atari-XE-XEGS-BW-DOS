"""Stage BW-DOS ATR copies for the existing 720x128 Pico disk emulator."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = ROOT / "DISKS" / "upstream"

def load(path):
    data = Path(path).read_bytes()
    if len(data) != 92176 or data[:8] != bytes.fromhex("9602801680000000"):
        raise ValueError(f"{path}: expected 720 x 128-byte ATR")
    return data

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path, help="new, non-existing local staging directory")
    p.add_argument("--music", type=Path, help="existing BW-DOS-formatted 720x128 ATR")
    p.add_argument("--work", type=Path, help="existing BW-DOS-formatted 720x128 ATR")
    a = p.parse_args()
    inputs = {"BOOT.ATR": UPSTREAM / "BW-DOS 1.5 Single Density A.atr",
              "DEV.ATR": UPSTREAM / "BW-DOS 1.5 Single Density B.atr"}
    if a.music: inputs["MUSIC.ATR"] = a.music
    if a.work: inputs["WORK.ATR"] = a.work
    images = {name: load(src) for name, src in inputs.items()}
    # Verify all geometry before creating any outputs; never overwrite a live image.
    a.output.mkdir(parents=True, exist_ok=False)
    manifest = {}
    for name, data in images.items():
        if name == "BOOT.ATR":
            data = data[:15] + bytes([data[15] | 1]) + data[16:]
        (a.output / name).write_bytes(data)
        manifest[name] = {"source": inputs[name].name, "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest(),
                          "atr_write_protected": bool(data[15] & 1)}
    for name in ("MIDI", "UPDATE", "TRANSFER"):
        (a.output / name).mkdir()
    (a.output / "MANIFEST.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    print("Geometry checked only; BW-DOS boot, filesystem and physical I/O remain unverified.")

if __name__ == "__main__":
    main()
