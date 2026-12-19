"""PICOHD File Manager for offline BW-DOS images."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from picohd_manager import Image, LIMIT, safe_name
from build_atari_suite import xex

NAVY='#102643'
BLUE='#1556ad'
INK='#172d47'
MUTED='#52677e'
BG='#edf2f8'
WHITE='#ffffff'
APP='PICOHD File Manager'


def pico_header(root, label, version):
    style = ttk.Style()
    style.theme_use('clam')
    style.configure('Treeview', rowheight=27, background='#ffffff', foreground='#172d47',
                    fieldbackground='#ffffff', borderwidth=0, font=('Segoe UI',10))
    style.configure('Treeview.Heading', font=('Segoe UI',9,'bold'), background='#e2ebf7',
                    foreground='#172d47', padding=6, relief='flat')
    style.map('Treeview', background=[('selected','#1556ad')], foreground=[('selected','white')])
    style.configure('Horizontal.TProgressbar', background='#19b9aa', troughcolor='#edf2f8')
    top=tk.Frame(root,bg='#102643',padx=18,pady=12)
    top.pack(fill='x')
    tk.Label(top,text='PICO  /  '+label,bg='#102643',fg='#6ce3d9',font=('Segoe UI',15,'bold')).pack(side='left')
    tk.Label(top,text='File Manager',bg='#102643',fg='white',font=('Segoe UI',15)).pack(side='left',padx=12)
    tk.Label(top,text=version,bg='#102643',fg='#c4d8ee',font=('Segoe UI',9,'bold')).pack(side='right')


def pico_navigation(tree):
    # Dispatch standard Tk navigation only in the file lists. Editing stays literal.
    def move(key):
        tree.event_generate(key)
        return 'break'
    tree.bind('<KeyPress-minus>', lambda event: move('<KeyPress-Up>'))
    tree.bind('<KeyPress-equal>', lambda event: move('<KeyPress-Down>'))


def imported(files, convert):
    items={}
    total=0
    for p in files:
        name=p.name.upper()
        if convert and name.endswith('.XEX'):
            name=name[:-4]+'.COM'
        name=safe_name(name)
        if name in items:
            raise ValueError('Duplicate destination '+name)
        size=p.stat().st_size
        total+=size
        if size>LIMIT:
            raise ValueError(p.name+' exceeds 8 MiB')
        if total>16776592:
            raise ValueError('Batch exceeds drive capacity')
        items[name]=p
    return items


def read_batch(items,convert):
    data={}
    total=0
    for name,p in items.items():
        with p.open('rb') as stream:
            value=stream.read(LIMIT+1)
        total+=len(value)
        if total>16776592:
            raise ValueError('Batch exceeds drive capacity')
        if len(value)>LIMIT:
            raise ValueError(p.name+' exceeds 8 MiB')
        if convert and p.suffix.upper()=='.XEX':
            xex(value)
        data[name]=value
    return data


class Manager:
    def __init__(self,root):
        self.root=root
        root.geometry('1100x710')
        root.minsize(930,570)
        root.configure(bg=BG)
        root.option_add('*Font','{Segoe UI} 10')
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.busy=False
        self.image=None
        self.local=Path.home()
        self.drive=1
        self.folder=()
        self.convert=tk.BooleanVar(value=True)
        self.buttons={}
        self.drives=[]
        self.paths=[]
        self.views=[]
        self.rows=[{},{}]
        self.notes=[]
        self.status=tk.StringVar(value='Open an offline PICOHD.IMG file to start.')
        self.caption=tk.StringVar()
        pico_header(root,'HD','BW-DOS   /   OFFLINE    1.1')
        bar=self.bar(root)
        for key,label in [('open','Open image…'),('save','Save'),('saveas','Save As…'),('undo','Undo'),('reload','Revert')]:
            self.button(bar,key,label,key=='open')
        tk.Label(bar,textvariable=self.caption,bg=BG,fg=BLUE,anchor='e').pack(side='right')
        dock=tk.Frame(root,bg=BG)
        dock.pack(side='bottom',fill='x')
        self.progress=ttk.Progressbar(dock,mode='indeterminate',length=135)
        self.progress.pack(side='right',padx=16)
        tk.Label(dock,textvariable=self.status,anchor='w',fg=INK,bg=BG,padx=16,pady=9).pack(fill='x')
        actions=self.bar(root,side='bottom')
        for key,label in [('put','Copy to image  →'),('get','←  Copy to PC'),('copy','Copy within image…'),
                          ('rename','Rename'),('mkdir','New folder'),('delete','Delete')]:
            self.button(actions,key,label,key in ('put','get'))
        tk.Checkbutton(actions,text='XEX → COM',variable=self.convert,fg=INK,bg=BG,
                       activebackground=BG).pack(side='right')
        body=tk.Frame(root,bg=BG)
        body.pack(fill='both',expand=True,padx=13)
        body.columnconfigure(0,weight=4,uniform='panes')
        body.columnconfigure(1,weight=5,uniform='panes')
        body.rowconfigure(0,weight=1)
        for i,title in enumerate(('THIS PC','BW-DOS IMAGE')):
            frame=tk.Frame(body,bg=WHITE,padx=10,pady=9)
            frame.grid(row=0,column=i,sticky='nsew',padx=4)
            head=tk.Frame(frame,bg=WHITE)
            head.pack(fill='x',pady=(0,6))
            tk.Label(head,text=title,font=('Segoe UI',10,'bold'),bg=WHITE,fg=BLUE).pack(side='left')
            if i:
                for d in range(4):
                    b=self.button(head,'d'+str(d),'D'+str(d+1),False,lambda d=d:self.choose(d))
                    self.drives.append(b)
            else:
                self.button(head,'browse','Change folder…')
                self.button(head,'refresh','Refresh')
            line=tk.Frame(frame,bg=WHITE)
            line.pack(fill='x',pady=(0,7))
            self.button(line,'up'+str(i),'↑ Up',False,lambda i=i:self.up(i))
            path=tk.StringVar()
            self.paths.append(path)
            ent=ttk.Entry(line,textvariable=path,state='readonly' if i else 'normal')
            ent.pack(fill='x',expand=True,ipady=3,padx=(6,0))
            if not i:ent.bind('<Return>',lambda e:self.act(self.goto))
            note=tk.StringVar()
            self.notes.append(note)
            tk.Label(frame,textvariable=note,fg=MUTED,bg=WHITE,anchor='w',pady=5).pack(side='bottom',fill='x')
            view=ttk.Treeview(frame,columns=('name','type','size'),show='headings',selectmode='extended')
            for col,label,width in [('name','Name',180),('type','Type',85),('size','Bytes',96)]:
                view.heading(col,text=label)
                view.column(col,width=width,minwidth=54,stretch=col=='name',anchor='e' if col=='size' else 'w')
            scroll=ttk.Scrollbar(frame,command=view.yview)
            view.configure(yscrollcommand=scroll.set)
            scroll.pack(side='right',fill='y')
            view.pack(fill='both',expand=True)
            view.tag_configure('folder',foreground=BLUE,font=('Segoe UI',10,'bold'))
            view.tag_configure('stripe',background='#f4f8fd')
            for event in ('<Double-1>','<Return>'):
                view.bind(event,lambda e,i=i:self.act(lambda:self.enter(i)))
            pico_navigation(view)
            view.bind('<BackSpace>',lambda e,i=i:self.act(lambda:self.up(i)))
            view.bind('<<TreeviewSelect>>',lambda e:self.controls())
            self.views.append(view)
        for key,action in [('Control-o','open'),('Control-s','save'),('Control-z','undo'),
                           ('F5','refresh'),('Control-Right','put'),('Control-Left','get')]:
            root.bind('<'+key+'>',lambda e,a=action:self.buttons[a].invoke())
        for key,action in [('F2','rename'),('Delete','delete')]:
            self.views[1].bind('<'+key+'>',lambda e,a=action:self.buttons[a].invoke())
        root.protocol('WM_DELETE_WINDOW',self.close)
        self.refresh()

    def bar(self,parent,side='top'):
        bar=tk.Frame(parent,bg=BG,padx=14,pady=9)
        bar.pack(side=side,fill='x')
        return bar

    def button(self,parent,key,label,primary=False,cmd=None):
        b=tk.Button(parent,text=label,bg=BLUE if primary else WHITE,fg=WHITE if primary else INK,
                    disabledforeground='#8c9aad',activebackground='#cce3ff',relief='flat',bd=0,
                    padx=9,pady=6,cursor='hand2',command=lambda:self.act(cmd or getattr(self,key)))
        b.pack(side='left',padx=3)
        self.buttons[key]=b
        return b

    def act(self,func):
        if self.busy:return
        try:func()
        except Exception as err:
            self.status.set('Operation failed. Check the details.')
            messagebox.showerror(APP,str(err),parent=self.root)
            self.controls()

    def task(self,title,work,complete):
        self.busy=True
        self.status.set(title)
        self.controls()
        self.progress.start(12)
        future=self.pool.submit(work)
        def finish():
            if not future.done():
                self.root.after(60,finish)
                return
            self.progress.stop()
            self.busy=False
            self.act(lambda:complete(future.result()))
            self.controls()
        self.root.after(60,finish)

    def picks(self,i):
        return [self.rows[i][x] for x in self.views[i].selection() if x in self.rows[i]]

    def controls(self):
        img=self.image
        dirty=bool(img and img.dirty)
        can=bool(img and self.drive)
        pc=self.picks(0)
        at=self.picks(1)
        files=bool(at) and not any(x[1] for x in at)
        enabled=dict(save=dirty,saveas=bool(img),undo=bool(img and img.history),reload=dirty,
                     put=can and pc and not any(x[1] for x in pc),get=files,copy=files,
                     rename=can and files and len(at)==1,delete=can and files,mkdir=can,
                     up1=bool(self.folder))
        for i,b in enumerate(self.drives):
            enabled['d'+str(i)]=bool(img)
            b.configure(bg=BLUE if img and i==self.drive else BG,fg=WHITE if img and i==self.drive else INK)
        for key,b in self.buttons.items():
            b.configure(state='normal' if not self.busy and enabled.get(key,True) else 'disabled')
        self.caption.set(('Unsaved changes  •  ' if dirty else '')+(img.path.name if img else 'No image open'))
        self.root.title(('* ' if dirty else '')+APP+('  —  '+str(img.path) if img else ''))

    def render(self,i,rows):
        tree=self.views[i]
        tree.delete(*tree.get_children())
        self.rows[i]={}
        for k,(name,folder,size,kind) in enumerate(sorted(rows,key=lambda r:(not r[1],r[0].casefold()))):
            row=tree.insert('','end',values=(name,kind,'' if folder else f'{size:,}'),
                            tags=('folder' if folder else 'stripe' if k%2 else 'file',))
            self.rows[i][row]=(name,folder)

    def refresh(self):
        rows=[]
        for p in self.local.iterdir():
            try:
                isdir=p.is_dir()
                if isdir or p.is_file():rows.append((p.name,isdir,p.stat().st_size,'Folder' if isdir else p.suffix[1:].upper()))
            except OSError:continue
        self.render(0,rows)
        self.paths[0].set(str(self.local))
        self.notes[0].set(f'{len(rows)} items    •    Double-click a folder to open')
        self.show()

    def show(self):
        if self.image:
            v=self.image.drive(self.drive)
            entries=v.resolve(self.folder)
            self.paths[1].set('D'+str(self.drive+1)+':>' + '>'.join(self.folder))
            self.render(1,[(e.name,e.directory,e.size,'Folder' if e.directory else 'Locked' if e.protected else e.name.partition('.')[2]) for e in entries])
            mode='Read only' if not self.drive else 'Editable'
            self.notes[1].set(f'{v.volume}    •    {mode}    •    {len(entries)} items    •    {v.free/4096:.2f} MiB free')
        self.controls()

    def goto(self):
        p=Path(self.paths[0].get()).expanduser().resolve(strict=True)
        if not p.is_dir():raise NotADirectoryError(p)
        self.local=p
        self.refresh()

    def browse(self):
        p=filedialog.askdirectory(initialdir=self.local)
        if p:self.paths[0].set(p);self.goto()

    def choose(self,i):
        self.drive=i
        self.folder=()
        self.show()

    def enter(self,i):
        rows=self.picks(i)
        if len(rows)==1 and rows[0][1]:
            if i:self.folder+= (rows[0][0],);self.show()
            else:self.local/=rows[0][0];self.refresh()

    def up(self,i):
        if i:self.folder=self.folder[:-1];self.show()
        else:self.local=self.local.parent;self.refresh()

    def ok_to_leave(self):
        return not self.image or not self.image.dirty or messagebox.askyesno(APP,'Discard unsaved image edits?',default='no')

    def open(self):
        path=filedialog.askopenfilename(title='Open offline PICOHD image',filetypes=[('PICOHD image','*.img'),('All files','*.*')])
        if path and self.ok_to_leave():self.load(path)

    def load(self,path):
        def done(img):
            self.image=img
            self.choose(1)
            self.status.set('All four drives validated. Changes stay in memory until Save.')
        self.task('Validating image and allocation maps…',lambda:Image(path),done)

    def reload(self):
        if self.ok_to_leave():self.load(self.image.path)

    def saveas(self):
        path=filedialog.asksaveasfilename(title='Save to a new image name',defaultextension='.IMG',
                initialdir=self.image.path.parent,initialfile='PICOHD-NEW.IMG',confirmoverwrite=False)
        if path:
            if Path(path).exists():raise FileExistsError('Choose a new name for Save As.')
            self.save(path)

    def save(self,path=None):
        def done(backup):
            self.refresh()
            self.status.set('Verified and saved.  '+('Backup: '+backup.name if backup else str(self.image.path)))
        self.task('Writing and verifying the image…',lambda:self.image.save(path),done)

    def undo(self):
        self.choose(self.image.undo())
        self.status.set('Last image operation undone.')

    def edit(self,op,items,drive=None,folder=None,work=None):
        d=self.drive if drive is None else drive
        f=self.folder if folder is None else folder
        replace=False
        if op=='put':
            existing={e.name for e in self.image.files(d,f)}
            conflicts=existing.intersection(items)
            if conflicts:
                replace=messagebox.askyesno(APP,'Replace in the image?\n'+'\n'.join(sorted(conflicts)),default='no')
                if not replace:return
        def done(_):
            self.show()
            self.status.set(f'{len(items)} item(s) staged on D{d+1}. Save to write the image.')
        self.task('Checking file data and allocation maps…',
                  lambda:self.image.change(d,f,op,work() if work else items,replace),done)

    def put(self):
        if self.paths[0].get()!=str(self.local):
            raise ValueError('Press Enter to open the PC folder first.')
        paths=[self.local/n for n,_ in self.picks(0)]
        convert=self.convert.get()
        try:items=imported(paths,convert)
        except ValueError as e:
            if len(paths)!=1 or '8.3' not in str(e):raise
            name=simpledialog.askstring(APP,'Enter an Atari 8.3 name for '+paths[0].name)
            if not name:return
            items={safe_name(name):paths[0]}
        self.edit('put',items,work=lambda:read_batch(items,convert))

    def get(self):
        names=[n for n,_ in self.picks(1)]
        if self.paths[0].get()!=str(self.local):
            raise ValueError('Press Enter to open the PC folder first.')
        dest=self.local
        exists=[n for n in names if (dest/n).exists()]
        if exists and not messagebox.askyesno(APP,'Replace PC files now?\n'+'\n'.join(exists),default='no'):return
        def done(_):
            self.refresh()
            self.status.set(f'Copied {len(names)} file(s) to the PC.')
        self.task('Copying to PC…',lambda:self.image.export(self.drive,self.folder,names,dest,set(exists)),done)

    def copy(self):
        dest=simpledialog.askstring(APP,'Destination directory, for example D2:>MUSIC or D4:>TEMP')
        if not dest:return
        drive,_,rest=dest.strip().upper().partition(':>')
        if drive not in ('D2','D3','D4') or ':>' not in dest:
            raise ValueError('Use D2:>, D3:> or D4:> followed by the folder path.')
        folder=tuple(filter(None,rest.split('>')))
        items={n:self.image.read(self.drive,self.folder,n) for n,_ in self.picks(1)}
        self.edit('put',items,int(drive[1])-1,folder)

    def rename(self):
        name=self.picks(1)[0][0]
        new=simpledialog.askstring(APP,'New Atari 8.3 name',initialvalue=name)
        if new and name!=new.upper():self.edit('rename',{name:new})

    def mkdir(self):
        name=simpledialog.askstring(APP,'New folder name (up to 8 letters or digits)')
        if name:self.edit('mkdir',{name:None})

    def delete(self):
        names=[n for n,_ in self.picks(1)]
        if messagebox.askyesno(APP,'Delete from '+self.paths[1].get()+'?\n'+'\n'.join(names),default='no'):
            self.edit('delete',dict.fromkeys(names))

    def close(self):
        if not self.busy and self.ok_to_leave():
            self.pool.shutdown(wait=False)
            self.root.destroy()


def main():
    root=tk.Tk()
    ui=Manager(root)
    if sys.argv[1:2]==['--smoke-test']:
        ui.image=Image(sys.argv[2])
        ui.choose(1)
        root.update()
        if not ui.rows[1]:
            raise RuntimeError('Empty test image')
        ui.close()
        return
    if len(sys.argv)==2:
        ui.load(sys.argv[1])
    root.mainloop()


if __name__=='__main__':
    try:
        main()
    except Exception:
        if '--smoke-test' in sys.argv:
            sys.exit(1)
        raise

