"""Windows Tk integration check with a synthetic PICOHD1 image."""
import sys
import time
import tempfile
from pathlib import Path
from test_picohd_manager import sample, FAKE, Image
from picohd_windows import Manager, tk, messagebox, simpledialog


def run():
    with tempfile.TemporaryDirectory() as td:
        local=Path(td)
        path=local/'PICOHD.IMG'
        sample(path)
        (local/'HELLO.XEX').write_bytes(FAKE)
        errors=[]
        messagebox.showerror=lambda *args,**kw:errors.append(args)
        messagebox.askyesno=lambda *args,**kw:True
        root=tk.Tk()
        root.report_callback_exception=lambda *args:errors.append(args)
        ui=Manager(root)
        ui.local=local
        ui.refresh()

        def wait():
            deadline=time.monotonic()+45
            root.update()
            while ui.busy and time.monotonic()<deadline:
                time.sleep(.03)
                root.update()
            assert not ui.busy and not errors,(errors,ui.status.get())

        def select(i,name):
            row=next(r for r,v in ui.rows[i].items() if v[0]==name)
            ui.views[i].selection_set(row)
            wait()

        def click(key):
            assert str(ui.buttons[key]['state'])=='normal',key
            ui.buttons[key].invoke()
            wait()

        ui.load(path)
        wait()
        click('d0')
        assert str(ui.buttons['mkdir']['state'])=='disabled'
        click('d1')
        select(1,'MUSIC')
        ui.enter(1)
        select(0,'HELLO.XEX')
        click('put')
        select(1,'HELLO.COM')
        simpledialog.askstring=lambda *args,**kw:'PLAY.COM'
        click('rename')
        select(1,'PLAY.COM')
        click('get')
        assert (local/'PLAY.COM').read_bytes()==FAKE
        select(1,'PLAY.COM')
        simpledialog.askstring=lambda *args,**kw:'D4:>TEMP'
        click('copy')
        select(1,'PLAY.COM')
        click('delete')
        assert not ui.rows[1]
        click('undo')
        click('save')
        saved=Image(path)
        assert saved.read(1,('MUSIC',),'PLAY.COM')==saved.read(3,('TEMP',),'PLAY.COM')==FAKE
        assert len(list(local.glob('*.bak')))==1
        ui.close()


if __name__=='__main__':
    run()
    if len(sys.argv)==2:
        sample(Path(sys.argv[1]))
