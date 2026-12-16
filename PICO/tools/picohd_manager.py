"""Transactional offline PICOHD1 file operations for the Windows image manager."""
import os
import tempfile
from datetime import datetime
from pathlib import Path
from bwdos_read import le
from bwdos_write import LIMIT, Writer
from pc_download import safe_name
from rebuild_picohd import apply, inventory, pack, sha, split, volume
from picohd_v003 import ImageWriter

SIZE = 67107216


def check(parts):
    for i, part in enumerate(parts):
        Writer(volume(part, i))  # validates the bitmap and chains on construction


def publish(path, data, replace=False, verify=None):
    """Write and verify a sibling temporary file, then publish it."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.picohd-',delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        if temp.read_bytes() != data:
            raise IOError('Temporary file verification failed')
        if verify:
            verify()
        if replace:
            os.replace(temp, path)
        elif os.name == 'nt':
            os.rename(temp, path)  # fails if another program created it
        else:
            os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def rename_entry(w, folder, name, new):
    maps, ds, buf = w.directory(w.path(folder))
    pos = w.find(buf, name)
    if pos is None or buf[pos] & 33 or le(buf,pos+1)==le(w.boot,40):
        raise PermissionError('Select an unprotected file')
    if w.find(buf,new) is not None:
        raise FileExistsError(new)
    buf[pos+6:pos+17] = w.pack(new)
    w.directory_save(maps,ds,buf)
    w.finish()


class BatchWriter(ImageWriter):
    """Continue from the previous allocation, wrapping once for freed sectors."""
    cursor = 4

    def alloc(self):
        for span in (range(self.cursor, self.total+1), range(4, self.cursor)):
            for n in span:
                if self.free(n):
                    self.mark(n, False)
                    self.cursor = n+1
                    return n
        raise ValueError('Disk full. No changes applied.')


class Image:
    def __init__(self, path):
        self.path = Path(path).resolve(strict=True)
        if self.path.stat().st_size != SIZE:
            raise ValueError('Expected a four-drive PICOHD1 image (67,107,216 bytes)')
        raw = self.path.read_bytes()
        self.parts = split(raw)
        check(self.parts)
        self.original = sha(raw)
        self.history = []
        self.dirty = 0

    def drive(self, i):
        if not 0 <= i < 4:
            raise ValueError('Invalid drive')
        return volume(self.parts[i], i)

    def files(self, i, folder):
        return self.drive(i).resolve(folder)

    def read(self, i, folder, name):
        v = self.drive(i)
        e = next((e for e in v.resolve(folder) if e.name==name and not e.directory), None)
        if e is None:
            raise FileNotFoundError(name)
        return b''.join(v.file(e))

    def change(self, i, folder, operation, entries, replace=False):
        """One batch, one drive. Validate the complete inventory before committing."""
        if i not in (1,2,3):
            raise PermissionError('D1 SYSTEM is read-only')
        folder = tuple(folder)
        v = self.drive(i)
        expected = inventory(v)
        w = BatchWriter(v)
        if not entries:
            raise ValueError('Select at least one file')
        for source, value in entries.items():
            name = safe_name(source)
            key = folder+(name,)
            if operation=='put':
                if not isinstance(value,bytes) or len(value)>LIMIT:
                    raise ValueError('File exceeds the BW-DOS limit')
                w.add(folder,name,value,overwrite=replace)
                expected[key]=sha(value)
            elif operation=='delete':
                w.retire(folder,name)
                del expected[key]
            elif operation=='rename':
                new = safe_name(value)
                rename_entry(w,folder,name,new)
                expected[folder+(new,)]=expected.pop(key)
            elif operation=='mkdir':
                if '.' in name or key in expected:
                    raise ValueError('Use a new folder name of 1 to 8 letters or digits')
                w.mkdir(name,folder)
                expected[key]=None
            else:
                raise ValueError(operation)
        updated = apply(self.parts[i],w,i)
        if inventory(volume(updated,i)) != expected:
            raise IOError('Inventory mismatch. No changes applied.')
        self.history.append((i,self.parts[i]))
        self.history = self.history[-5:]
        self.parts[i] = updated
        self.dirty += 1

    def undo(self):
        if not self.history:
            raise ValueError('No more undo steps')
        i,previous = self.history.pop()
        self.parts[i] = previous
        self.dirty -= 1
        return i

    def export(self, i, folder, names, dest, replace=False):
        dest = Path(dest).resolve(strict=True)
        targets = []
        for name in names:
            target = dest/safe_name(name)
            if target.is_symlink() or target.resolve()==self.path:
                raise PermissionError('Cannot export over an image or link')
            authorised = replace is True or bool(replace and name in replace)
            if target.exists() and (not authorised or not target.is_file()):
                raise FileExistsError(target)
            targets.append((name,target,authorised))
        for name,target,authorised in targets:
            publish(target,self.read(i,folder,name),replace=authorised)

    def save(self, path=None):
        target = self.path if path is None else Path(path).resolve()
        inplace = target == self.path
        if not inplace and target.exists():
            raise FileExistsError('Save As requires a new filename')
        check(self.parts)
        raw = pack(self.parts)
        if split(raw) != self.parts:
            raise IOError('Repacked image did not verify')
        backup = None
        def unchanged():
            if sha(self.path.read_bytes()) != self.original:
                raise RuntimeError('Image changed on disk. Save As a separate image.')
        if inplace:
            unchanged()
            old = self.path.read_bytes()
            if sha(old)!=self.original or split(old)[0]!=self.parts[0]:
                raise RuntimeError('Source or protected D1 changed')
            stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
            backup = self.path.with_name(self.path.name+'.'+stamp+'.bak')
            publish(backup,old)
        publish(target,raw,replace=inplace,verify=unchanged if inplace else None)
        if sha(target.read_bytes()) != sha(raw):
            raise IOError('Saved image verification failed. Check backup.')
        self.original = sha(raw)
        self.path = target
        self.dirty = 0
        self.history.clear()
        return backup
