import subprocess,tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    base=Path(d)
    (base/'hardware').mkdir()
    for name in ['hardware/spi.h','hardware/dma.h','diskio.h']:(base/name).touch()
    out=base/'sample.exe'
    subprocess.run(['gcc','-I'+d,'-Wall','-Wextra','-Werror',str(Path(__file__).with_name('test716.c')),'-o',str(out)],check=True)
    subprocess.run([str(out)],check=True)
