import pathlib,sys,unittest,zlib,struct
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from hd_patch import encode,HDR,REC
class Tests(unittest.TestCase):
    def test_wire(self):
        old=bytes(128);new=bytearray(old);new[38]=1
        a=bytes(256);b=b"X"*256
        p=encode(65535,old,{1:(old,new),123:(a,b)})
        self.assertEqual(len(p),HDR+2*REC)
        self.assertEqual(struct.unpack_from("<I",p,144)[0],zlib.crc32(p[:144]))
        self.assertEqual(struct.unpack_from("<HHII",p,HDR+REC),(123,256,zlib.crc32(a),zlib.crc32(b)))
        self.assertEqual(p[HDR+REC+268:],b)
    def test_drive_tags(self):
        old=bytes(128);new=bytearray(old);new[38]=1
        for drive,tag in ((2,b'PHDJ0572'),(3,b'PHDJ0573'),(4,b'PHDJ051\0')):
            p=encode(64,old,{1:(old,new)},drive=drive)
            self.assertEqual(p[:8],tag)
            self.assertEqual(struct.unpack_from('<I',p,144)[0],zlib.crc32(p[:144]))
        for drive in (0,1,5,8):
            with self.assertRaises(ValueError):encode(64,old,{1:(old,new)},drive=drive)
    def test_guards(self):
        old=bytes(128);new=bytearray(old);new[0]=1
        with self.assertRaises(ValueError):encode(65535,old,{1:(old,new)})
        new[0]=0;new[38]=1
        with self.assertRaises(ValueError):encode(65535,old,{1:(old,new),2:(old,old)})
if __name__=="__main__":unittest.main()
