#!/usr/bin/python3
import json
import os
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path
from evdev import InputDevice, ecodes as e
from mapper import AXES, ACTIONS, Mapping, Output, devices, preset

FILE = Path(os.getenv('XDG_CONFIG_HOME') or Path.home()/'.config')/'spacepad/profiles.json'


class App:
    def __init__(self, root):
        self.root = root
        root.title('SpacePad  •  SpaceMouse controller')
        root.configure(bg='#15202c')
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('.', background='#15202c', foreground='#eff5fa', font=('Sans',10))
        style.configure('TButton', background='#30485d', padding=7)
        style.map('TButton', background=[('active','#386581')])
        style.configure('TCombobox', foreground='#101b24', fieldbackground='#edf4fa')
        style.map('TCombobox',fieldbackground=[('readonly','#edf4fa')],
                  foreground=[('readonly','#101b24')])
        style.configure('TCheckbutton', indicatorbackground='#617993')
        style.map('TCheckbutton',background=[('active','#30485d')])
        body = ttk.Frame(root,padding=20)
        body.pack()
        top = ttk.Frame(body)
        top.pack(fill='x',pady=(0,18))
        ttk.Label(top,text='SpacePad',font=('Sans',20,'bold')).pack(side='left')
        self.status = tk.StringVar(value='Searching…')
        ttk.Label(top,textvariable=self.status,foreground='#6ee4c3').pack(side='right')
        bar = ttk.Frame(body)
        bar.pack(fill='x')
        self.profiles = {'Analog':preset(), 'WASD':preset(True)}
        if FILE.exists():
            self.profiles.update(json.loads(FILE.read_text()))
        self.profile = ttk.Combobox(bar,values=list(self.profiles),state='readonly')
        self.profile.pack(side='left')
        self.profile.current(0)
        self.profile.bind('<<ComboboxSelected>>',lambda _: self.load(self.profiles[self.profile.get()]))
        for label,fn in [('Save profile',self.save),('Analog defaults',lambda:self.load(preset())),
                         ('WASD defaults',lambda:self.load(preset(True)))]:
            ttk.Button(bar,text=label,command=fn).pack(side='left',padx=5)
        self.start = ttk.Button(bar,text='Start output',command=self.toggle)
        self.start.pack(side='right')
        table = ttk.Frame(body)
        table.pack(pady=18)
        self.table = table
        for j,title in enumerate(['Input','Live','Analog','Flip','Dead %','Gain','Curve','Press %','Negative','Positive']):
            ttk.Label(table,text=title,foreground='#95b3cc').grid(row=0,column=j,pady=6)
        self.rows, self.meters, self.buttons = [],[],[]
        for i,label in enumerate(['X   Slide','Y   Push','Z   Lift','RX   Pitch','RY   Roll','RZ   Twist'],1):
            ttk.Label(table,text=label).grid(row=i,column=0,sticky='w')
            c = tk.Canvas(table,width=100,height=20,bg='#243649',highlightthickness=0)
            c.grid(row=i,column=1,padx=6,pady=8)
            c.create_line(50,0,50,20,fill='#91a5b9')
            c.create_rectangle(50,4,50,16,fill='#6ee4c3',outline='',tags='bar')
            self.meters.append(c)
            row = []
            for j,choices in enumerate([AXES,True,None,None,None,None,ACTIONS,ACTIONS],2):
                var = tk.BooleanVar() if choices is True else tk.StringVar()
                if choices is True:
                    w = ttk.Checkbutton(table,variable=var)
                elif choices:
                    w = ttk.Combobox(table,textvariable=var,values=list(choices),
                                     width=9 if j==2 else 15,state='readonly')
                else:
                    w = tk.Entry(table,textvariable=var,width=5,justify='center')
                w.grid(row=i,column=j,padx=4)
                row.append(var)
            self.rows.append(row)
        for i in range(2):
            ttk.Label(table,text='Button '+str(i+1)).grid(row=7+i,column=0,sticky='w')
            v = tk.StringVar()
            ttk.Combobox(table,textvariable=v,values=list(ACTIONS),width=16,
                         state='readonly').grid(row=7+i,column=1,columnspan=2,pady=4)
            self.buttons.append(v)
        self.info = tk.StringVar()
        ttk.Label(table,textvariable=self.info).grid(row=7,column=3,columnspan=7)
        ttk.Label(body,text='Dead zone 0–95%    •    Gain 0.1–10    •    Curve 0.1–5 (1 = linear)    •    Press 1–100% after shaping',
                  foreground='#95b3cc').pack(anchor='w')
        ttk.Label(body,text='Preview is passive. Start before opening your game. Stop to edit. Esc stops while this window has focus.').pack(anchor='w',pady=5)
        self.dev = self.out = None
        self.load(preset())
        root.bind('<Escape>',lambda _: self.stop())
        root.protocol('WM_DELETE_WINDOW',root.destroy)
        self.connect()

    def load(self, config):
        self.stop()
        rows, buttons = config
        for controls,values in zip(self.rows+[self.buttons],rows+[buttons]):
            for var,value in zip(controls,values):
                var.set(value)

    def config(self):
        rows = [[v.get() for v in row] for row in self.rows]
        for row in rows:
            row[2:6] = map(float,row[2:6])
        return [rows,[v.get() for v in self.buttons]]

    def save(self):
        try:
            config = self.config()
            Mapping(config)
            name = simpledialog.askstring('Save profile','Profile name',initialvalue=self.profile.get())
            if not name or not name.strip():
                return
            updated = {**self.profiles,name:config}
            FILE.parent.mkdir(parents=True,exist_ok=True)
            temp = FILE.with_suffix('.tmp')
            temp.write_text(json.dumps(updated,indent=2))
            temp.replace(FILE)
            self.profiles = updated
            self.profile.configure(values=list(updated))
            self.profile.set(name)
        except (ValueError,OSError) as err:
            messagebox.showerror('Cannot save',str(err))

    def connect(self):
        self.status.set('Waiting for SpaceMouse • connect via USB')
        for path,name in devices():
            try:
                self.dev = InputDevice(path)
                self.resync()
                self.root.tk.createfilehandler(self.dev.fd,tk.READABLE,self.read)
                self.status.set(name+'  /  Preview')
                return
            except OSError as err:
                self.status.set(str(err))
                if self.dev:
                    self.dev.close()
                    self.dev = None
        self.root.after(1500,self.connect)

    def resync(self):
        axes = [self.dev.absinfo(i) for i in range(6)]
        self.scale = [max(1,a.max,-a.min) for a in axes]
        self.raw = [a.value/s for a,s in zip(axes,self.scale)]
        keys = self.dev.active_keys()
        self.down = [k in keys for k in (e.BTN_0,e.BTN_1)]
        self.dropped = False
        self.frame()

    def read(self,*args):
        try:
            for event in self.dev.read():
                t,k,v = event.type,event.code,event.value
                if t == e.EV_SYN and k == e.SYN_DROPPED:
                    self.dropped = True
                elif t == e.EV_SYN and k == e.SYN_REPORT:
                    if self.dropped:
                        self.resync()
                    else:
                        self.frame()
                elif t == e.EV_ABS and k<6:
                    self.raw[k] = v/self.scale[k]
                elif t == e.EV_KEY and k in (e.BTN_0,e.BTN_1):
                    self.down[k-e.BTN_0] = bool(v)
        except BlockingIOError:
            pass
        except OSError as err:
            self.stop()
            self.root.tk.deletefilehandler(self.dev.fd)
            self.dev.close()
            self.dev = None
            self.status.set(str(err))
            self.root.after(1500,self.connect)

    def frame(self):
        if self.out:
            self.out.send(*self.mapping.frame(self.raw,self.down))
        for c,v in zip(self.meters,self.raw):
            c.coords('bar',50,4,50+50*v,16)
        self.info.set('Buttons held   '+('  '.join(str(i+1) for i,b in enumerate(self.down) if b) or '—'))

    def toggle(self):
        if self.out:
            return self.stop()
        if not self.dev:
            return messagebox.showinfo('SpacePad',self.status.get())
        try:
            self.mapping = Mapping(self.config())
            self.out = Output(self.mapping)
            self.dev.grab()
            self.resync()
            self.start.configure(text='Stop output')
            self.status.set('Output active  /  '+self.dev.name)
            for w in self.table.winfo_children():
                if isinstance(w,(tk.Entry,ttk.Checkbutton,ttk.Combobox)):
                    w.configure(state='disabled')
        except Exception as err:
            self.stop()
            messagebox.showerror('Cannot start',str(err))

    def stop(self):
        if self.out:
            try:
                self.out.close()
            except OSError:
                pass
            self.out = None
            try:
                self.dev.ungrab()
            except OSError:
                pass
            self.start.configure(text='Start output')
            self.status.set(self.dev.name+'  /  Preview')
            for w in self.table.winfo_children():
                if isinstance(w,(tk.Entry,ttk.Checkbutton,ttk.Combobox)):
                    w.configure(state='readonly' if isinstance(w,ttk.Combobox) else 'normal')


if __name__ == '__main__':
    root = tk.Tk()
    app = App(root)
    try:
        root.mainloop()
    finally:
        if app.out:
            app.out.close()
        if app.dev:
            app.dev.close()
