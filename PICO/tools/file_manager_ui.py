"""Two-pane local/remote TRANSFER, MIDI and UPDATE manager; no raw image access."""
import pathlib,queue,threading,tkinter as tk
from tkinter import ttk,filedialog,messagebox
from wifi_port import WifiPort
from pc_upload import exchange,update_selection
from pc_download import safe_name,sd_area,transfer_sd
from pc_hd import volume,save_file
from pc_hd_write import verify_files,writable_drives
from pc_backup import backup
from pc_sync import status as sync_status

import ipaddress
import sys
import tempfile
from wifi_port import PRIVATE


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


def settings_path():
    program = sys.executable if getattr(sys, "frozen", False) else __file__
    return pathlib.Path(program).resolve().with_name("PicoSIO-WiFi.ini")


def valid_address(text):
    try:
        ip = ipaddress.IPv4Address(text.strip())
    except ValueError:
        return ""
    return str(ip) if any(ip in block for block in PRIVATE) else ""


def last_address():
    # Dedicated single-setting INI. Never load credentials or connect on launch.
    try:
        with settings_path().open(encoding="utf-8-sig") as stream:
            section = ""
            for line in stream:
                line = line.strip()
                if line.startswith("["):
                    section = line.casefold()
                key, sep, value = line.partition("=")
                if section == "[pico]" and sep and key.strip().casefold() == "lastip":
                    return valid_address(value)
    except (OSError, UnicodeError):
        pass
    return ""


def remember_address(ip):
    ip = valid_address(ip)
    if not ip or ip == last_address():
        return
    path = settings_path()
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=str(path.parent),
                                         delete=False) as stream:
            tmp = pathlib.Path(stream.name)
            stream.write(f"[Pico]\nLastIP={ip}\n")
        tmp.replace(path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


LOCAL_FILTERS = ("All files", "*.com", "*.xex", "*.mid")


def scan_local_files(directory):
    """Return a fresh, unfiltered snapshot; files may disappear during a scan."""
    rows = []
    for entry in directory.iterdir():
        if entry.name.casefold().startswith(".picosio-"):
            continue
        try:
            if entry.is_file():
                rows.append((entry.name, entry.stat().st_size))
        except OSError:
            # A download or temporary file may be renamed/deleted mid-scan.
            continue
    return sorted(rows, key=lambda row: (row[0].casefold(), row[0]))


def filter_local_files(rows, pattern):
    if pattern == "All files":
        return rows
    return [row for row in rows if pathlib.Path(row[0]).suffix.casefold() == pattern[1:]]


def local_collisions(directory, names):
    """Check the real destination directory, not the filtered GUI list."""
    existing = {entry.name.casefold() for entry in directory.iterdir()}
    return sorted({name.upper() for name in names if name.casefold() in existing})


def require_sync_ready(port):
    if sync_status(port) != b"SYNC READY":
        raise RuntimeError("Run WIFISYNC or press W in PCSYNC and wait for READY.")


def main(local_home=None):
    agent="WIFISYNC"
    root=tk.Tk();root.title("PICO / Wi-Fi File Manager 1.7");root.geometry("1000x610")
    port=tk.StringVar(value=last_address())
    import os
    home=pathlib.Path(r"D:\downloads") if os.name=="nt" else pathlib.Path.cwd()/"TRANSFER"
    if local_home is not None:home=pathlib.Path(local_home)
    try:home.mkdir(parents=True,exist_ok=True)
    except OSError:pass  # Report the unavailable folder in the local pane.
    folder=tk.StringVar(value=str(home))
    pico_header(root,'WI-FI','PICO 2 W   /   BW-DOS 1.5   /   CLIENT 1.7')
    status=tk.StringVar(value="Start PCSYNC or WIFISYNC, check the Pico IP and click Connect.");progress=tk.DoubleVar()
    events=queue.Queue();busy=False;drag=None;session_ready=False
    top=ttk.Frame(root,padding=8);top.pack(fill="x")
    ttk.Label(top,text="Pico IPv4").pack(side="left")
    address=ttk.Entry(top,textvariable=port,width=18)
    address.pack(side="left",padx=8)
    address.focus_set()
    connect=ttk.Button(top,text="Connect",command=lambda:run())
    connect.pack(side="left",padx=4)
    ttk.Label(top,text="TCP 2350     /     Local LAN     ").pack(side="left",padx=8)
    address.bind("<Return>",lambda event:run())
    ttk.Label(root,text="  Trusted LAN only    /    WIFISYNC or PCSYNC + W    /    Close sharing with SELECT",padding=6).pack(anchor="w")
    panes=ttk.Panedwindow(root,orient="horizontal");panes.pack(fill="both",expand=True,padx=8)
    left=ttk.Frame(panes);right=ttk.Frame(panes);panes.add(left,weight=1);panes.add(right,weight=1)
    ttk.Label(left,text="Local PC").pack(anchor="w")
    ttk.Entry(left,textvariable=folder,state="readonly").pack(fill="x")
    local_tools=ttk.Frame(left);local_tools.pack(fill="x")
    ttk.Label(local_tools,text="Filter").pack(side="left")
    local_filter=tk.StringVar(value=LOCAL_FILTERS[0])
    filter_box=ttk.Combobox(local_tools,textvariable=local_filter,values=LOCAL_FILTERS,state="readonly",width=12)
    filter_box.pack(side="left",padx=6)
    local_button=ttk.Button(local_tools,text="Refresh local",command=lambda:local_refresh())
    local_button.pack(side="left")
    local_status=tk.StringVar()
    ttk.Label(local_tools,textvariable=local_status).pack(side="right")
    ttk.Label(right,text="Remote Pico 2 W").pack(anchor="w")
    drive=tk.StringVar(value="D2");path=tk.StringVar(value="D2:>")
    drives=ttk.Combobox(right,textvariable=drive,values=["SD TRANSFER","SD MIDI","SD UPDATE","D1","D2","D3","D4","D8"],state="readonly")
    drives.pack(fill="x");ttk.Label(right,textvariable=path).pack(anchor="w")
    parts=[];remote_entries={};write_cap=frozenset()
    def changed(event=None):
        if busy:return
        nonlocal write_cap,session_ready
        session_ready=False
        write_cap=frozenset();parts.clear();remote_entries.clear();fill(remote,[])
        area=sd_area(drive.get());path.set(f"0:/{area}/" if area else drive.get()+":>");run()
    drives.bind("<<ComboboxSelected>>",changed)
    def table(parent):
        frame=ttk.Frame(parent);frame.pack(fill="both",expand=True)
        tree=ttk.Treeview(frame,columns=("size",),selectmode="extended")
        tree.heading("#0",text="Filename");tree.heading("size",text="Bytes")
        tree.column("#0",width=220);tree.column("size",width=90,anchor="e")
        scroll=ttk.Scrollbar(frame,command=tree.yview);tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y");tree.pack(fill="both",expand=True)
        pico_navigation(tree)
        return tree
    local=table(left);remote=table(right)
    def fill(tree,rows):
        tree.delete(*tree.get_children())
        for n,s in sorted(rows,key=lambda x:x[0].upper()):tree.insert("","end",text=n,values=(s,))
    local_snapshot=None
    def local_refresh():
        nonlocal local_snapshot
        if busy:return
        try:
            rows=filter_local_files(scan_local_files(pathlib.Path(folder.get())),local_filter.get())
        except OSError:
            local_status.set("Folder unavailable")
            rows=[]
        else:
            local_status.set(f"{len(rows)} files")
        snapshot=(folder.get(),tuple(rows))
        if snapshot == local_snapshot:
            return
        same_folder=local_snapshot is not None and local_snapshot[0]==folder.get()
        selected={local.item(i,"text") for i in local.selection()} if same_folder else set()
        focused=local.item(local.focus(),"text") if same_folder and local.focus() else None
        scroll_pos=local.yview()[0] if same_folder else 0
        fill(local,rows)
        for item in local.get_children():
            name=local.item(item,"text")
            if name in selected:local.selection_add(item)
            if name==focused:local.focus(item)
        local.yview_moveto(scroll_pos)
        local_snapshot=snapshot
    def local_tick():
        local_refresh()
        root.after(2000,local_tick)
    filter_box.bind("<<ComboboxSelected>>",lambda event:local_refresh())
    root.bind("<F5>",lambda event:local_refresh())
    def browse():
        if busy:return
        p=filedialog.askdirectory(initialdir=folder.get())
        if p:folder.set(p);local_refresh()
    browse_btn=ttk.Button(top,text="Local folder...",command=browse)
    browse_btn.pack(side="left")
    ttk.Label(top,text="Image changes restart Atari").pack(side="right")
    def invalidate(*args):
        nonlocal write_cap,session_ready
        session_ready=False
        write_cap=frozenset();remote_entries.clear();fill(remote,[]);parts.clear()
        path.set("Connect to load the remote directory")
        status.set("Enter the Pico IP address, then click Connect.")
        controls(True)
    def run(direction=None):
        nonlocal busy
        if busy:return
        if direction is None:local_refresh()
        elif not session_ready:
            status.set("Connect while PCSYNC or WIFISYNC reports READY before transferring files.")
            return
        selected_drive=drive.get();area=sd_area(selected_drive);hd=area is None
        if area=="UPDATE" and direction in ("down","backup","verify"):return
        if direction=="up" and hd and (int(selected_drive[1:]) not in write_cap):
            messagebox.showinfo("Read-only drive","This drive is read-only or requires write-enabled firmware. Use SD TRANSFER otherwise.");return
        names=[]
        if direction=="backup":
            if not hd:return
            backup_path=filedialog.asksaveasfilename(defaultextension=".ATR",initialfile=selected_drive+"-BACKUP.ATR")
            if not backup_path:return
        if direction=="verify" and not hd:return
        if direction in ("up","down","verify"):
            tree=remote if direction=="down" else local
            names=[tree.item(i,"text") for i in tree.selection()]
            if not names:return
            if hd and direction=="down" and any(n not in remote_entries or remote_entries[n].directory for n in names):
                messagebox.showinfo("Select files","Open a directory by double-clicking it; select files to download.");return
            try:
                canonical=[safe_name(n) for n in names]
                if area=="UPDATE":update_selection(names)
                if len(set(canonical))!=len(canonical):raise ValueError("Duplicate destination names")
                if area=="MIDI" and any(not n.endswith(".MID") for n in canonical):raise ValueError("SD MIDI accepts .MID files only")
            except ValueError as e:messagebox.showerror("Filename",str(e));return
        over=False
        if direction=="up" and area=="UPDATE":
            over=messagebox.askyesnocancel("Stage Pico firmware update",
                ("Keep the sync utility running until upload completes.\n\n")+
                "Upload ATARISIO.UPD to the physical SD card?\n\n"
                "Yes: allow replacement of an existing package.\n"
                "No: upload only if no package already exists.\n"
                "Cancel: do nothing.\n\nNo flash or restart will be triggered.",default="no",parent=root)
            if over is None:return
        elif direction in ("up","down"):
            if direction=="down":
                try:
                    collisions=local_collisions(pathlib.Path(folder.get()),names)
                except OSError as exc:
                    messagebox.showerror("Local folder",str(exc),parent=root);return
            else:
                existing={remote.item(i,"text").upper() for i in remote.get_children()}
                collisions=existing.intersection(n.upper() for n in names)
            if collisions:
                over=messagebox.askyesno("Replace existing files?","Replace selected existing destination files?\n"+", ".join(sorted(collisions)),default="no")
                if not over:return
        if direction=="up" and hd:
            if not messagebox.askyesno(f"Experimental {selected_drive} maintenance",f"Confirm you have a backup. Installing changed files on {selected_drive} automatically cold-boots the Atari. Continue?",default="no"):return
        d=pathlib.Path(folder.get());ip=port.get();current_parts=tuple(parts)
        ip=ip.strip()
        busy=True;progress.set(0);status.set("Communicating...");controls(False)
        def worker():
            try:
                with WifiPort(ip) as s:
                    exchange(s,"PING",b"PICO-PC 2");fw=exchange(s,"INFO",None).decode()
                    cap=writable_drives(exchange(s,"HDCAPS",None))
                    if exchange(s,"HDLOCKCAP",None)!=b"HD LOCK HANDOFF":cap=frozenset()
                    hd_status=exchange(s,"HDSTATUS",None).decode("ascii","replace")
                    if hd_status in ("HD PENDING","HD RECOVERY"):
                        raise RuntimeError(hd_status+" — cold restart or recovery required")
                    require_sync_ready(s)
                    try:
                        remember_address(ip)
                    except OSError as exc:
                        events.put(("ini_warning", str(exc)))
                    if direction=="verify":
                        results=verify_files(s,int(selected_drive[1:]),current_parts,[d/n for n in names])
                        events.put(("verified",results));return
                    if direction=="backup":
                        digest=backup(s,int(selected_drive[1:]),backup_path,lambda n,t:events.put(("progress",100*n/t)))
                        events.put(("backup",digest));return
                    if hd and direction=="up":
                        from wifi_install import apply_image
                        changed=apply_image(s,int(selected_drive[1:]),current_parts,[d/n for n in names],over,
                            lambda n,t:events.put(("progress",100*n/t)),lambda text:events.put(("phase",text)))
                        events.put(("sync_done" if changed else "unchanged",len(names)));return
                    entries={}
                    if hd:
                        with volume(s,int(selected_drive[1:])) as vol:
                            entries={e.name:e for e in vol.resolve(current_parts)}
                            for i,n in enumerate(names):
                                if n not in entries or entries[n].directory:raise ValueError("File no longer exists")
                                def report(done,total):events.put(("progress",100*(i+done/max(total,1))/len(names)))
                                save_file(vol,entries[n],d,overwrite=over,progress=report)
                        rows=[(e.name,"DIR" if e.directory else e.size) for e in entries.values()]
                    else:
                        rows=transfer_sd(s,names,direction,d,over,area,lambda n,t:events.put(("progress",100*n/max(t,1))))
                events.put(("done",(fw,rows,len(names),entries,selected_drive,current_parts,cap,hd_status,direction)))
            except Exception as e:events.put(("error",str(e)))
        threading.Thread(target=worker,daemon=True).start()
    buttons=ttk.Frame(root,padding=8);buttons.pack(fill="x")
    refresh=ttk.Button(buttons,text="Connect / Refresh",command=run)
    up=ttk.Button(buttons,text="Upload →",command=lambda:run("up"))
    down=ttk.Button(buttons,text="← Download",command=lambda:run("down"))
    backup_btn=ttk.Button(buttons,text="Backup drive",command=lambda:run("backup"))
    verify_btn=ttk.Button(buttons,text="Verify installed",command=lambda:run("verify"))
    for b in (refresh,up,down,backup_btn,verify_btn):b.pack(side="left",padx=5)
    def controls(enabled):
        for widget in (address,connect,browse_btn,local_button):widget.configure(state="normal" if enabled else "disabled")
        filter_box.configure(state="readonly" if enabled else "disabled")
        drives.configure(state="readonly" if enabled else "disabled")
        refresh.configure(state="normal" if enabled else "disabled")
        ready=enabled and session_ready
        down.configure(state="normal" if ready and sd_area(drive.get())!="UPDATE" else "disabled")
        up.configure(state="normal" if ready and (sd_area(drive.get()) is not None or (int(drive.get()[1:]) in write_cap)) else "disabled")
        backup_btn.configure(state="normal" if ready and sd_area(drive.get()) is None else "disabled")
        verify_btn.configure(state="normal" if ready and sd_area(drive.get()) is None else "disabled")
    def parent():
        if busy or not parts:return
        parts.pop();remote_entries.clear();fill(remote,[]);run()
    ttk.Button(buttons,text="Up folder",command=parent).pack(side="left",padx=5)
    def open_remote(event):
        if busy:return
        item=remote.identify_row(event.y)
        if item:
            name=remote.item(item,"text");e=remote_entries.get(name)
            if e and e.directory:
                parts.append(name);remote_entries.clear();fill(remote,[]);run()
    remote.bind("<Double-1>",open_remote)
    remote.bind("<BackSpace>",lambda e:parent())
    def remote_return(event):
        if busy:return
        selected=remote.selection()
        if len(selected)==1:
            name=remote.item(selected[0],"text")
            entry=remote_entries.get(name)
            if entry and entry.directory:
                parts.append(name);remote_entries.clear();fill(remote,[]);run();return
        run("down")
    def start(event,tree):
        nonlocal drag
        drag=(tree,event.x_root,event.y_root) if tree.identify_row(event.y) else None
    def release(event):
        nonlocal drag
        if not drag:return
        tree,x,y=drag;drag=None
        if abs(event.x_root-x)+abs(event.y_root-y)<12:return
        other=remote if tree is local else local
        if other.winfo_rootx()<=event.x_root<other.winfo_rootx()+other.winfo_width() and other.winfo_rooty()<=event.y_root<other.winfo_rooty()+other.winfo_height():
            run("up" if tree is local else "down")
    for t in (local,remote):
        t.bind("<ButtonPress-1>",lambda e,t=t:start(e,t),add="+")
        t.bind("<ButtonRelease-1>",release,add="+")
    local.bind("<Return>",lambda e:run("up"));remote.bind("<Return>",remote_return)
    meter=ttk.Frame(root,padding=(8,0))
    meter.pack(fill="x")
    percent=tk.StringVar(value="000%")
    progress.trace_add("write",lambda *_:percent.set(f"{min(100,max(0,int(progress.get()))):03d}%"))
    ttk.Label(meter,textvariable=percent,width=6,anchor="e").pack(side="right")
    ttk.Progressbar(meter,variable=progress,maximum=100).pack(fill="x",expand=True)
    ttk.Label(root,textvariable=status,padding=8,wraplength=850).pack(fill="x")
    def poll():
        nonlocal busy,write_cap,session_ready
        while not events.empty():
            k,v=events.get_nowait()
            if k=="ini_warning":
                messagebox.showwarning("PicoSIO", "Connected, but could not save PicoSIO-WiFi.ini beside the app.\n"+v, parent=root)
                continue
            if k=="progress":progress.set(v);continue
            if k=="phase":status.set(v);continue
            busy=False;local_refresh()
            if k=="sync_done":
                session_ready=False
                write_cap=frozenset();controls(True);fill(remote,[]);remote_entries.clear();progress.set(100)
                status.set("Installation completed successfully — Atari cold start requested. Verify after boot.")
                messagebox.showinfo("Installation completed successfully",f"{v} selected file(s) processed. The Pico confirmed the journal install and acknowledged the Atari cold-start request.\n\nAfter boot, run {agent} again, reconnect and use Verify installed.",parent=root)
                progress.set(0);continue
            if k=="unchanged":
                controls(True);progress.set(0);status.set("No filesystem changes — no reboot required.")
                messagebox.showinfo("No changes required","Selected files already match. No filesystem change or reboot.",parent=root);continue
            if k=="verified":
                controls(True);progress.set(100);status.set(f"Verification completed successfully — {len(v)} installed file(s) verified.")
                messagebox.showinfo("Verification completed successfully",f"{len(v)} installed file(s) match their Windows originals byte-for-byte.",parent=root)
                progress.set(0);continue
            if k=="backup":
                controls(True);progress.set(100);status.set("Backup completed successfully — SHA256 "+v)
                messagebox.showinfo("Backup completed successfully","Partition backup saved.\n\nSHA256: "+v,parent=root)
                progress.set(0);continue
            if k=="done":
                session_ready=True
                fw,rows,count,entries,selected,current,write_cap,hd_status,direction=v;controls(True);remote_entries.clear();remote_entries.update(entries)
                area=sd_area(selected)
                path.set(f"0:/{area}/" if area else selected+":>"+">".join(current)+(">" if current else "")+(" (staged write)" if int(selected[1:]) in write_cap else " (read-only)"))
                fill(remote,rows);progress.set(100 if count else 0)
                if area=="UPDATE":
                    path.set("0:/UPDATE/ (upload only; not a directory listing)")
                    if count and direction=="up":
                        status.set(f"Update package uploaded successfully — {fw}. No flash performed.")
                        messagebox.showinfo("Firmware package staged",f"ATARISIO.UPD uploaded to the physical SD card.\n\nNo firmware was flashed and no reboot was requested. Press SELECT to exit {agent}, then run D2:>TOOLS>PICOUPD on the Atari to validate and install it.",parent=root)
                        progress.set(0)
                    else:status.set(f"Ready — {fw}. Select ATARISIO.UPD on the left and Upload.")
                    continue
                suffix=f" · {hd_status}" if hd_status.startswith("HD ") else ""
                if count and direction in ("up","down"):
                    operation="Upload" if direction=="up" else "Download"
                    status.set(f"{operation} completed successfully — {count} file(s) · {fw}"+suffix)
                    messagebox.showinfo("Transfer completed successfully",f"{count} file(s) {'uploaded' if direction=='up' else 'downloaded'} successfully.\n\nReady for the next transfer.",parent=root)
                    progress.set(0)
                else:
                    status.set(f"Ready — {fw} · {len(rows)} remote entries"+suffix)
            else:
                session_ready=False
                write_cap=frozenset();remote_entries.clear();fill(remote,[]);controls(True);status.set("Operation failed — "+v);messagebox.showerror("PicoSIO",v,parent=root);progress.set(0)
        root.after(100,poll)
    def close():
        if not busy:root.destroy()
    import sys
    port.trace_add("write",invalidate)
    if "--smoke-test" in sys.argv:root.after(300,root.destroy)
    root.protocol("WM_DELETE_WINDOW",close);controls(True)
    local_refresh();root.after(2000,local_tick)
    poll();root.mainloop()

