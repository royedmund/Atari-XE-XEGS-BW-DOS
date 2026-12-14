"""PicoSIO Manager Windows GUI. Upload to TRANSFER, MIDI or UPDATE."""
import pathlib
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import serial
from serial.tools import list_ports
from pc_upload import upload,exchange

def main():
    root=tk.Tk();root.title("PicoSIO Manager — V0.4.8");root.geometry("650x360")
    port=tk.StringVar();file=tk.StringVar();area=tk.StringVar(value="TRANSFER")
    name=tk.StringVar();replace=tk.BooleanVar(value=False);status=tk.StringVar(value="Connect RS-232; keep Atari at DOS prompt.")
    progress=tk.DoubleVar();events=queue.Queue();busy=False
    frame=ttk.Frame(root,padding=16);frame.pack(fill="both",expand=True)
    frame.columnconfigure(1,weight=1)
    def row(label,widget,n):
        ttk.Label(frame,text=label).grid(row=n,column=0,sticky="w",pady=6)
        widget.grid(row=n,column=1,sticky="ew",padx=8)
    ports=ttk.Combobox(frame,textvariable=port)
    def refresh():
        ports["values"]=[p.device for p in list_ports.comports()]
        if not port.get() and ports["values"]:port.set(ports["values"][0])
    row("Serial port",ports,0);ttk.Button(frame,text="Refresh",command=refresh).grid(row=0,column=2)
    row("Local file",ttk.Entry(frame,textvariable=file),1)
    def browse():
        p=filedialog.askopenfilename()
        if p:file.set(p);name.set(pathlib.Path(p).name.upper())
    ttk.Button(frame,text="Browse",command=browse).grid(row=1,column=2)
    row("Destination",ttk.Combobox(frame,textvariable=area,values=["TRANSFER","MIDI","UPDATE"],state="readonly"),2)
    row("Atari filename",ttk.Entry(frame,textvariable=name),3)
    ttk.Checkbutton(frame,text="Replace existing file (explicit)",variable=replace).grid(row=4,column=1,sticky="w")
    def run(probe=False):
        nonlocal busy
        if busy:return
        com,p,dest,n,over=port.get(),file.get(),area.get(),name.get(),replace.get()
        if not com or (not probe and not p):messagebox.showerror("Missing input","Select serial port and file.");return
        if not probe and dest=="UPDATE":
            n="ATARISIO.UPD"
            if not messagebox.askyesno("Firmware package","Upload package only? Flashing remains controlled by Atari PICOUPD."):return
        if not probe and over and not messagebox.askyesno("Replace file","Replace existing destination if present?"):return
        busy=True;progress.set(0);status.set("Communicating...");probe_btn.state(["disabled"]);send_btn.state(["disabled"])
        def worker():
            try:
                with serial.Serial(com,115200,timeout=5,write_timeout=5,xonxoff=False,rtscts=False,dsrdtr=False) as s:
                    if probe:
                        exchange(s,"PING",b"PICO-PC 2");result=exchange(s,"INFO",None).decode("ascii")
                    else:
                        upload(s,p,n or pathlib.Path(p).name,dest,over,lambda done,total:events.put(("progress",100*done/total)))
                        result=f"Uploaded /{dest}/{n or pathlib.Path(p).name}"
                events.put(("done",result))
            except Exception as e:events.put(("error",str(e)))
        threading.Thread(target=worker,daemon=True).start()
    probe_btn=ttk.Button(frame,text="Test connection",command=lambda:run(True));probe_btn.grid(row=5,column=0,pady=12)
    send_btn=ttk.Button(frame,text="Upload",command=run);send_btn.grid(row=5,column=1,sticky="w",padx=8)
    ttk.Progressbar(frame,variable=progress,maximum=100).grid(row=6,column=0,columnspan=3,sticky="ew",pady=8)
    ttk.Label(frame,textvariable=status,wraplength=580).grid(row=7,column=0,columnspan=3,sticky="w")
    def poll():
        nonlocal busy
        while not events.empty():
            kind,value=events.get_nowait()
            if kind=="progress":progress.set(value)
            else:
                busy=False;probe_btn.state(["!disabled"]);send_btn.state(["!disabled"]);status.set(value)
                if kind=="error":messagebox.showerror("Transfer failed",value+"\nVerify destination after an ambiguous timeout.")
        root.after(100,poll)
    def close():
        if busy:messagebox.showinfo("Transfer in progress","Finish transfer before closing.")
        else:root.destroy()
    root.protocol("WM_DELETE_WINDOW",close);refresh();poll();root.mainloop()
if __name__=="__main__":main()
