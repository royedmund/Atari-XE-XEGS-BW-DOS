"""Generate real Python patches, execute the firmware C validator on the host."""
import pathlib,subprocess,tempfile,sys
root=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"tools"))
from hd_patch import encode
def main():
    boot=bytearray(128);boot[7]=0x80;boot[32]=0x20;boot[39]=0x42
    new=bytearray(boot);new[38]=1
    patch=encode(64,bytes(boot),{1:(bytes(boot),bytes(new)),4:(bytes(256),b"X"*256)})
    with tempfile.TemporaryDirectory() as tmp:
        p=pathlib.Path(tmp)
        for name in ("valid.pnd","rollback.pnd","testarm.pnd"):(p/name).write_bytes(patch)
        for drive in (2,3):
            bound=encode(64,bytes(boot),{1:(bytes(boot),bytes(new)),4:(bytes(256),b"X"*256)},drive=drive)
            for action in ("apply","rollback"):(p/f"d{drive}-{action}.pnd").write_bytes(bound)
        bad=bytearray(patch);bad[144]^=1;(p/"bad.pnd").write_bytes(bad)
        bad=bytearray(patch);bad[148+524+268]^=1;(p/"badrec.pnd").write_bytes(bad)
        exe=p/"validator"
        subprocess.run(["cc","-std=c11","-Wall","-Wextra","-Werror","-I",str(root/"firmware"),str(root/"tests/test_hd_validator.c"),str(root/"firmware/atr.c"),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],cwd=p,check=True)
if __name__=="__main__":main()
