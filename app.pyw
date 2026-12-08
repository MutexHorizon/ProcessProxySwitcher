import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os, subprocess as sp, json, threading, queue
from pathlib import Path

cfg=Path(os.environ['LOCALAPPDATA'])/'ProcessProxy.json'
import sys,time,socket,ctypes,shutil
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
import pystray,win32service as svc,win32serviceutil as su
from PIL import Image, ImageDraw
engine=Path(os.environ['ProgramFiles'])/'ProxiFyre/app-config.json'
service='ProxiFyreService'
def state():return su.QueryServiceStatus(service)[1]
def stop():
    if state()!=1:
        if state()!=3:su.StopService(service)
        su.WaitForServiceStatus(service,1,20)
def auto(enable):
    mgr=svc.OpenSCManager(None,None,svc.SC_MANAGER_CONNECT)
    h=svc.OpenService(mgr,service,svc.SERVICE_CHANGE_CONFIG)
    try:svc.ChangeServiceConfig(h,svc.SERVICE_NO_CHANGE,2 if enable else 3,svc.SERVICE_NO_CHANGE,None,None,0,None,None,None,None)
    finally:svc.CloseServiceHandle(h);svc.CloseServiceHandle(mgr)
def write(n,names):
    if not names or not all(x in sum(tools.values(),[]) or (x.lower().endswith('.exe') and len(x)>4 and not set(x)&set('*?')) or (x.endswith(chr(92)+'**') and len(Path(x).parts)>=3) for x in names):raise ValueError('无效的应用规则')
    data=dict(logLevel='Error',bypassLan=True,proxies=[dict(appNames=names,socks5ProxyEndpoint=f'127.0.0.1:{n}',supportedProtocols=['TCP','UDP'],supportedAddressFamilies=['IPv4','IPv6'])],excludes=['tailscaled.exe','tailscale.exe','sunshine.exe','mihomo.exe','com.vortex.helper.exe','RabbitPro.exe','eix_client.exe','ProxiFyre.exe'])
    tmp=engine.with_suffix('.new')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8');tmp.replace(engine)
def start():
    su.StartService(service);su.WaitForServiceStatus(service,4,20);time.sleep(1)
    if state()!=4:raise RuntimeError('服务启动失败')
def switch(n,names):
    if not 1<=n<=65535:raise ValueError('端口超出范围')
    with socket.create_connection(('127.0.0.1',n),timeout=3) as s:
        s.sendall(bytes([5,1,0]))
        if s.makefile('rb').read(2)!=bytes([5,0]):raise ValueError('该端口不支持免认证 SOCKS5')
    old=engine.read_bytes() if engine.exists() else None
    if old and not engine.with_suffix('.original').exists():
        engine.with_suffix('.original').write_bytes(old)
    running=state()==4
    stop()
    try:
        write(n,names);start();auto(True)
    except Exception:
        stop()
        if old is not None:engine.write_bytes(old)
        else:engine.unlink(missing_ok=True)
        if running:start()
        raise


def artwork():
    image=Image.new('RGBA',(1024,1024));d=ImageDraw.Draw(image)
    d.rounded_rectangle((4,4,1019,1019),235,fill='#2455D6')
    for pts in [[(174,288),(630,288),(630,153),(866,363),(630,573),(630,438),(174,438)]]:
        d.polygon(pts,fill='white')
        d.polygon([(1023-x,1023-y) for x,y in pts],fill='white')
    return image.resize((256,256),Image.Resampling.LANCZOS)

from pystray._win32 import serialized_image,win32
class SharpIcon(pystray.Icon):
    def _assert_icon_handle(self):
        if self._icon_handle:return
        size=ctypes.windll.user32.GetSystemMetrics(49) or 16
        with serialized_image(self.icon,'ICO') as path:
            self._icon_handle=win32.LoadImage(None,path,win32.IMAGE_ICON,size,size,win32.LR_LOADFROMFILE)
        if not self._icon_handle:super()._assert_icon_handle()
import psutil
from win32com.client import dynamic
def resolve_app(raw):
    p=Path(raw)
    for _ in range(6):
        if not p.is_absolute() or str(p).startswith(chr(92)*2) or not p.is_file():break
        if p.suffix.lower()=='.lnk':
            link=dynamic.Dispatch('WScript.Shell').CreateShortcut(str(p))
            p=Path(os.path.expandvars(link.TargetPath.strip('"')))
            continue
        if p.suffix.lower()=='.exe' and p.name.lower() not in ('cmd.exe','powershell.exe','pwsh.exe','explorer.exe','rundll32.exe','wscript.exe','cscript.exe','update.exe','launch.exe','mshta.exe'):
            return str(p.resolve())
        break
    raise ValueError('未找到实际应用')
import ipaddress
def snapshot(apps):
    procs={};roots={};result={a:{} for a in apps}
    from ctypes import wintypes as wt
    class Entry(ctypes.Structure):
        _fields_=[('size',wt.DWORD),('uses',wt.DWORD),('pid',wt.DWORD),('heap',ctypes.c_size_t),('module',wt.DWORD),('threads',wt.DWORD),('parent',wt.DWORD),('priority',wt.LONG),('flags',wt.DWORD),('name',wt.WCHAR*260)]
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateToolhelp32Snapshot.restype=wt.HANDLE
    handle=wt.HANDLE(k.CreateToolhelp32Snapshot(2,0))
    if handle.value==ctypes.c_void_p(-1).value:raise ctypes.WinError()
    e=Entry();e.size=ctypes.sizeof(e)
    try:
        more=k.Process32FirstW(handle,ctypes.byref(e))
        while more:
            procs[e.pid]=(e.parent,e.name)
            more=k.Process32NextW(handle,ctypes.byref(e))
    finally:k.CloseHandle(handle)
    names={'chatgpt.exe' if x=='Codex' else Path(x).name.lower() for x in apps}
    names.update(Path(x).name.lower() for rules in tools.values() for x in rules)
    for pid,(_,short) in procs.items():
        if short.lower() not in names:continue
        try:path=Path(psutil.Process(pid).exe())
        except (psutil.Error,OSError):continue
        for app in apps:
            if app in tools:match=covered(str(path),tools[app])
            elif app=='Codex':
                match=path.name.lower()=='chatgpt.exe' and 'openai.codex_' in str(path).lower()
            else:
                match=path==Path(app) or (path.name.lower()=='gemini.exe' and Path(app).name.lower()=='gemini.exe' and path.is_relative_to(Path(app).parent))
            if match:roots[pid]=app;break
    bypid={}
    for pid,(_,f) in procs.items():
        parent=pid;seen=set()
        while parent in procs and parent not in roots and parent not in seen:
            seen.add(parent);parent=procs[parent][0]
        if parent not in roots:continue
        try:f=psutil.Process(pid).exe()
        except (psutil.Error,OSError):continue
        app=roots[parent]
        entry=result[app].setdefault(f,[0]*6)
        entry[0]+=1;bypid[pid]=entry
    conns=psutil.net_connections(kind='tcp')
    servers={pid for pid,(_,name) in procs.items() if name.lower()=='proxifyre.exe'}
    try:port=int(json.loads(engine.read_text('utf-8-sig'))['proxies'][0]['socks5ProxyEndpoint'].split(':')[-1])
    except Exception:port=None
    redirects=routeinfo(conns,servers,port)
    for conn in conns:
        if conn.pid not in bypid or not conn.raddr:continue
        ip=ipaddress.ip_address(conn.raddr.ip.split('%')[0])
        ip=getattr(ip,'ipv4_mapped',None) or ip
        if ip.is_global and not ip.is_multicast:
            if conn.status=='ESTABLISHED':
                bypid[conn.pid][1]+=1
                if (conn.raddr.ip,conn.laddr.port) in redirects:bypid[conn.pid][4]+=1
            elif conn.status=='SYN_SENT':bypid[conn.pid][2]+=1
        elif conn.status=='ESTABLISHED':
            bypid[conn.pid][3]+=1
            if ip.is_loopback and conn.raddr.port==port:bypid[conn.pid][5]+=1
    return result
import fnmatch,re
runtime=[r'?:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.*__3k8sg7r9htsxt',r'?:\WindowsApps\OpenAI.CodexPrimaryRuntime.*__3k8sg7r9htsxt']
def locate(name,default,extra=()):
    for candidate in (shutil.which(name),default,*extra):
        if candidate and Path(candidate).is_file() and Path(candidate).parent!=cfg.parent/'Microsoft/WindowsApps':return Path(candidate)
    for proc in psutil.process_iter(['name','exe']) if name=='uv.exe' else []:
        if (proc.info['name'] or '').lower()==name.lower() and proc.info['exe']:return Path(proc.info['exe'])
    return Path(default)
def application(name,default):
    shell=dynamic.Dispatch('WScript.Shell')
    for root in [Path(shell.SpecialFolders(k)) for k in ('Programs','Desktop','AllUsersPrograms','AllUsersDesktop')]:
        try:
            path=resolve_app(root/(name+'.lnk'))
            if Path(path).stem.lower()==name.lower():return Path(path)
        except Exception:pass
    return locate(name+'.exe',default,[Path(os.environ['ProgramFiles'])/name/(name+'.exe')])
ag=application('Antigravity',cfg.parent/'Programs/Antigravity/Antigravity.exe')
gem=application('Gemini',cfg.parent/'Google/Gemini/Gemini.exe')
uvdir=locate('uv.exe',Path.home()/'.local/bin/uv.exe').parent
tools={
'GitHub CLI':[str(locate('gh.exe',cfg.parent/'Programs/gh/bin/gh.exe',[Path(os.environ['ProgramFiles'])/'GitHub CLI/gh.exe']))],
'Python':[str(locate('python.exe',Path(os.environ['ProgramFiles'])/'Python/python.exe',sorted((cfg.parent/'Programs/Python').glob('Python*/python.exe'),reverse=True)))],
'Windows PowerShell':[str(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe')],
'Node.js · Codex':[x+r'\dependencies\node\bin\node.exe' for x in runtime],
'PowerShell · Codex':[x+r'\dependencies\native\powershell\pwsh.exe' for x in runtime],
'uv':[str(uvdir/'uv.exe')],'uvx':[str(uvdir/'uvx.exe')],
'Codex Runtime（全部）':[x+r'\**' for x in runtime]}
def routeinfo(conns,servers,port):
    redirects={(c.raddr.ip,c.raddr.port) for c in conns if c.pid in servers and c.raddr and c.status=='ESTABLISHED' and not ipaddress.ip_address(c.raddr.ip).is_loopback}
    return redirects
def describe(v):
    n,out,syn,local,relay,proxy=v
    r=[]
    if relay:r.append('分流转发')
    if proxy:r.append('本地代理')
    if out>relay:r.append('外网未核实')
    if syn:r.append('连接中')
    return ' / '.join(r) or ('已退出' if not n else '暂无外网 TCP')

def patterns(app):
    if app in tools:return tools[app]
    if app=='Codex':
        return ['ChatGPT.exe','codex.exe',r'?:\Program Files\WindowsApps\OpenAI.Codex_*__2p2nqsd0c76g0\**',r'?:\WindowsApps\OpenAI.Codex_*__2p2nqsd0c76g0\**']
    path=Path(app)
    if path==ag or path==gem:
        return [path.name,str(path.parent/'**')]
    parent=path.parent
    if re.fullmatch(r'(?:app-|v)?\d+(?:\.\d+){1,4}',parent.name,re.I):
        parent=parent.parent
    stem=re.sub('[^a-z0-9]','',path.stem.lower())
    folder=re.sub('[^a-z0-9]','',parent.name.lower())
    if len(stem)>=3 and folder==stem and parent.parent!=parent and parent!=Path.home() and parent!=Path(os.environ['SystemRoot']):
        return [str(parent/'**')]
    return [str(path)]
def covered(f,rules):
    f=f.lower()
    for x in rules:
        x=x.lower()
        if '*' in x or '?' in x:
            a,b=f.split(chr(92)),x.split(chr(92))
            if b[-1]=="**":b=b[:-1]
            elif len(a)!=len(b):continue
            if len(a)>=len(b) and all(fnmatch.fnmatchcase(i,j) for i,j in zip(a,b)):return True
        elif (x==Path(f).name if not Path(x).is_absolute() else x in f):return True
    return False
def live_exes():
    from ctypes import wintypes as wt
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.OpenProcess.restype=wt.HANDLE
    buf=ctypes.create_unicode_buffer(32768)
    found=set()
    for pid in psutil.pids():
        handle=wt.HANDLE(k.OpenProcess(0x1000,False,pid))
        if not handle:continue
        try:
            size=wt.DWORD(len(buf))
            if k.QueryFullProcessImageNameW(handle,0,buf,ctypes.byref(size)):
                found.add(buf.value)
        finally:k.CloseHandle(handle)
    return sorted(found,key=str.lower)

def run():
    root=tk.Tk()
    dpi=ctypes.windll.user32.GetDpiForWindow(root.winfo_id()) or 96
    root.tk.call('tk','scaling',dpi/72)
    style=ttk.Style(root)
    style.configure('.',font=('Microsoft YaHei UI',10))
    style.configure('TButton',padding=(round(dpi/14),round(dpi/18)))
    style.configure('TEntry',padding=round(dpi/24))
    root.title('代理切换器 · 进程模式')
    root.option_add('*Font','{Microsoft YaHei UI} 10')
    try: data=json.loads(cfg.read_text('utf8'))
    except (OSError,ValueError): data={}
    box=ttk.Frame(root,padding=round(dpi/5));box.pack(fill='both',expand=True)
    port=tk.StringVar(value=data.get('port',''))
    status=tk.StringVar(value='应用后请完全退出程序，再从对应入口启动。')
    ttk.Label(box,text='进程分流 · SOCKS5 / 混合端口',font=('Microsoft YaHei UI',15,'bold')).pack(anchor='w')
    row=ttk.Frame(box);row.pack(fill='x',pady=12)
    ttk.Label(row,text='127.0.0.1 : ').pack(side='left')
    ttk.Entry(row,textvariable=port,width=12).pack(side='left',padx=6)
    ttk.Label(row,text='输入本地代理端口（1–65535）',foreground='#536174').pack(side='left',padx=8)
    paths=['Codex',str(ag),str(gem)]+data.get('extra',[])
    from PIL import ImageTk
    import base64
    cache={}
    def label(p):return p if p in tools else 'ChatGPT' if p=='Codex' else Path(p).stem
    def icon(p):
        if p not in cache:
            try:
                if p in tools:im=artwork()
                else:
                    import io
                    code="""if ($env:ICON_SOURCE -eq 'Codex') { $env:ICON_SOURCE=Join-Path (Get-AppxPackage OpenAI.Codex).InstallLocation 'app/ChatGPT.exe' };Add-Type -AssemblyName System.Drawing;$b=[Drawing.Icon]::ExtractAssociatedIcon($env:ICON_SOURCE).ToBitmap();$m=New-Object IO.MemoryStream;$b.Save($m,[Drawing.Imaging.ImageFormat]::Png);[Convert]::ToBase64String($m.ToArray())"""
                    if p!='Codex' and not Path(p).is_file():raise FileNotFoundError
                    raw=sp.check_output([str(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'),'-NoProfile','-Command',code],env=dict(os.environ,ICON_SOURCE=p),creationflags=sp.CREATE_NO_WINDOW,timeout=6)
                    im=Image.open(io.BytesIO(base64.b64decode(raw)))
                im=im.convert('RGBA')
            except Exception:im=artwork()
            cache[p]=ImageTk.PhotoImage(im.resize((round(dpi*.21),)*2,Image.Resampling.LANCZOS))
        return cache[p]
    checks={p:tk.BooleanVar(value=p in data.get('selected',paths)) for p in paths}
    checks.update({p:tk.BooleanVar(value=p in data.get("selected",[])) for p in tools})
    columns=ttk.Frame(box);columns.pack(fill='both',expand=True,pady=8)
    def panel(title,color):
        frame=ttk.Frame(columns);frame.pack(side='left',fill='both',expand=True,padx=5)
        ttk.Label(frame,text=title,foreground=color,font=('Microsoft YaHei UI',11,'bold')).pack(anchor='w',pady=6)
        cv=tk.Canvas(frame,bg='white',highlightthickness=1,highlightbackground='#dadde2',width=round(dpi*2.23),height=round(dpi*1.72))
        sb=ttk.Scrollbar(frame,command=cv.yview);cv.configure(yscrollcommand=sb.set)
        sb.pack(side='right',fill='y');cv.pack(fill='both',expand=True)
        inner=tk.Frame(cv,bg='white');win=cv.create_window(0,0,window=inner,anchor='nw')
        inner.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')))
        cv.bind('<Configure>',lambda e:cv.itemconfigure(win,width=e.width))
        return inner
    left=panel('选择应用  ·  勾选后点击应用','#263444')
    right=panel('已生效  ·  当前分流规则','#14724c')
    def draw():
        for c in left.winfo_children():c.destroy()
        for p in paths+[k for k in tools if checks[k].get()]:
            row=tk.Frame(left,bg='white');row.pack(fill='x',padx=8,pady=round(dpi*.045))
            tk.Checkbutton(row,variable=checks[p],bg='white',activebackground='white',selectcolor='white',highlightthickness=0,bd=0).pack(side='left')
            l=tk.Label(row,image=icon(p),text='  '+label(p),compound='left',bg='white',anchor='w',cursor='hand2')
            l.pack(side='left',fill='x',expand=True)
            l.bind('<Button-1>',lambda e,p=p:checks[p].set(not checks[p].get()))
    draw()
    helpers=data.get('helpers',{})
    applied=dict(helpers)
    def choose_tools():
        win=tk.Toplevel(root);win.title('外部工具');win.transient(root);win.grab_set()
        ttk.Label(win,text='外部工具',font=('Microsoft YaHei UI',13,'bold')).pack(anchor='w',padx=18,pady=10)
        ttk.Label(win,text='按路径匹配，其他应用调用同一路径也会生效。\n完整 Runtime 已包含 Codex 的 Node.js 和 PowerShell。').pack(anchor='w',padx=18)
        options={}
        for name,patterns_ in tools.items():
            options[name]=tk.BooleanVar(value=checks[name].get())
            ttk.Checkbutton(win,text=name,variable=options[name]).pack(anchor='w',padx=18,pady=3)
            ttk.Label(win,text=patterns_[0].replace(str(Path.home()),'~'),foreground='#526477',font=('Segoe UI',9),wraplength=round(dpi*4.8)).pack(anchor='w',padx=42)
        def save_tools():
            for p,v in options.items():checks[p].set(v.get())
            draw();win.destroy()
        ttk.Button(win,text='确认选择，返回主窗口应用',command=save_tools).pack(pady=12)
    def add():
        for raw in filedialog.askopenfilenames(filetypes=[('应用或快捷方式','*.exe *.lnk'),('快捷方式','*.lnk'),('应用程序','*.exe')]):
            try:p=resolve_app(raw)
            except Exception:
                messagebox.showwarning('未找到实际应用','未找到实际应用\n'+Path(raw).name+'\n请直接选择应用的 EXE 文件。');continue
            existing=next((x for x in paths if Path(x)==Path(p)),None)
            if Path(p).name.lower()=='chatgpt.exe' and 'openai.codex_' in p.lower():existing='Codex'
            if existing:checks[existing].set(True);continue
            paths.append(p);checks[p]=tk.BooleanVar(value=True)
        draw()
    latest={};events=queue.Queue();busy=False;notified=set();dialog=None
    info=tk.StringVar(value='正在扫描联网进程…')
    def rules():
        if state()!=4:return [],[]
        doc=json.loads(engine.read_text('utf-8-sig'))
        rule=doc['proxies'][0]
        return rule['appNames'] if rule.get('enabled',True) else [],doc.get('excludes',[])
    def collect():
        nonlocal busy
        if busy:return
        if getattr(root,"nextscan",None):root.after_cancel(root.nextscan);root.nextscan=None
        busy=True
        apps=paths+list(tools)
        def worker():
            try:events.put((snapshot(apps),None))
            except Exception as e:events.put(({},str(e)))
        threading.Thread(target=worker,daemon=True).start();root.after(250,receive)
    def receive():
        nonlocal busy
        if events.empty():root.after(250,receive);return
        busy=False
        res,err=events.get()
        latest.clear();latest.update(res)
        if dialog and dialog.winfo_exists():
            dialog.title('联网进程 · '+('扫描失败' if err else time.strftime('%H:%M:%S')))
            dialog.redraw()
            root.nextscan=root.after(10000,lambda:collect() if dialog and dialog.winfo_exists() and not busy else None)
    def scan():
        nonlocal dialog
        if dialog and dialog.winfo_exists():dialog.lift();return
        chosen=[p for p in paths if checks[p].get() or p in data.get('selected',[])]+list(tools)
        if not chosen:messagebox.showinfo('联网进程','请先勾选应用');return
        win=dialog=tk.Toplevel(root);win.title('联网进程 · 分流检查');win.transient(root);win.grab_set()
        ttk.Label(win,text='勾选额外进程后保存，再在主窗口应用。相同路径的程序会共用规则。').pack(anchor='w',padx=16,pady=10)
        frame=ttk.Frame(win);frame.pack(fill='both',expand=True,padx=14)
        style.configure('Net.Treeview',rowheight=round(dpi*.25),font=('Microsoft YaHei UI',10))
        table=ttk.Treeview(frame,columns=('count','tcp','syn','local','rule','route'),height=11,style='Net.Treeview',selectmode='browse')
        table.heading('#0',text='应用 / 进程');table.column('#0',width=round(dpi*2.23))
        for key,title in zip(table['columns'],['实例','外网 TCP','连接中','本地/内网','规则状态','实际连接']):
            table.heading(key,text=title);table.column(key,width=round(dpi*(1.48 if key=='route' else .87 if key=='rule' else .65)),anchor='center')
        scroll=ttk.Scrollbar(frame,command=table.yview);scroll.pack(side='right',fill='y');table.configure(yscrollcommand=scroll.set);table.pack(fill='both',expand=True)
        table.tag_configure('warn',foreground='#b34708');table.tag_configure('ok',foreground='#14724c')
        detail=tk.StringVar(value='仅统计 TCP。外网未核实表示未发现分流配对，不能断定直连。')
        ttk.Label(win,textvariable=detail,wraplength=round(dpi*6.3)).pack(anchor='w',padx=16,pady=10)
        pending={p:set(helpers.get(p,[])) for p in chosen};ids={};seen={p:set(pending[p]) for p in chosen}
        def render():
            enabled,excluded=rules();y=table.yview()[0];closed={k for k in table.get_children() if not table.item(k,'open')}
            table.delete(*table.get_children());ids.clear()
            for idx,p in enumerate(chosen):
                rows=latest.get(p,{})
                seen[p].update(rows)
                group='app'+str(idx)
                if p in tools and not rows and not checks[p].get() and not seen[p]:continue
                table.insert('','end',iid=group,text=' '+label(p),image=icon(p),open=group not in closed,values=(sum(v[0] for v in rows.values()) if p in latest else "扫描中",))
                for f in sorted(seen[p],key=lambda f:(-sum(rows.get(f,[0]*4)[1:3]),f.lower())):
                    v=rows.get(f,[0]*6);n,out,syn,local=v[:4];name=Path(f).name.lower()
                    fixed=name in (['chatgpt.exe','codex.exe'] if p=='Codex' else ['antigravity.exe','language_server.exe'] if p==paths[1] else [Path(p).name.lower()])
                    skip=covered(f,excluded);ok=covered(f,enabled) and not skip
                    allow=not covered(f,patterns(p)) and not fixed and not skip and not Path(f).is_relative_to(Path(os.environ['SystemRoot'])) and f.lower().endswith('.exe')
                    prefix=('☑  ' if f in pending[p] else '☐  ') if allow else ''
                    status='已排除' if skip else '已覆盖' if ok else '未覆盖'
                    if allow and ((f in pending[p])!=(f in helpers.get(p,[]))):status='待应用'
                    k=table.insert(group,'end',text=prefix+Path(f).name,values=(n,out,syn,local,status,describe(v)),tags=('ok' if ok else 'warn' if out or syn else 'idle',))
                    ids[k]=(p,f,allow)
            table.yview_moveto(y)
        win.redraw=render
        def click(e):
            key=table.identify_row(e.y)
            if key not in ids:return
            p,f,allow=ids[key];detail.set(f)
            if allow and table.identify_column(e.x)=='#0':
                pending[p].symmetric_difference_update({f});render();return 'break'
        table.bind('<Button-1>',click)
        def confirm():
            for p in chosen:helpers[p]=sorted(pending[p])
            win.destroy();status.set('后台选择已暂存，请点击「应用勾选并开启分流」')
        bar=ttk.Frame(win);bar.pack(fill='x',padx=14,pady=10)
        ttk.Button(bar,text='立即刷新',command=collect).pack(side='left')
        ttk.Button(bar,text='确认选择',command=confirm).pack(side='right')
        render();collect()
    def remove():
        for p in paths[3:]:
            if checks[p].get():paths.remove(p)
        draw()
    def apply(n=None):
        chosen=[p for p in paths+list(tools) if checks[p].get()]
        if not chosen:messagebox.showinfo('提示','请至少勾选一个应用，或点击暂停分流');return
        names=[]
        for p in chosen:names.extend(patterns(p))
        for p in chosen:names.extend(f for f in helpers.get(p,[]) if Path(f).is_file())
        try:
            if n:port.set(str(n))
            value=int(port.get())
            status.set('正在切换…');root.update_idletasks()
            missing=[p for p in chosen if p in tools and not any('*' in x or Path(x).is_file() for x in tools[p])]
            if missing:raise ValueError('未找到工具，请通过添加应用选择实际 EXE：'+', '.join(missing))
            switch(value,list(dict.fromkeys(names)))
            data["selected"]=chosen
            applied.clear();applied.update(helpers)
            cfg.write_text(json.dumps(dict(port=str(value),extra=paths[3:],selected=chosen,helpers=helpers)),'utf8')
            refresh()
        except Exception as e:show();messagebox.showerror('切换失败',str(e))
    def pause():
        try:stop();auto(False);refresh()
        except Exception as e:messagebox.showerror('暂停失败',str(e))
    def show():root.deiconify();root.lift()
    expanded=set()
    last=[None]
    def refresh():
        try:
            running=state()==4
            rule=json.loads(engine.read_text('utf-8-sig'))['proxies'][0] if running else {}
            names=rule.get('appNames',[]) if rule.get('enabled',True) else []
            t='运行中   ·   '+rule['socks5ProxyEndpoint'] if running else '分流已暂停'
        except Exception:t='无法读取分流状态';names=[]
        known={Path(p).name.lower():p for p in checks}
        known.update({'chatgpt.exe':'Codex','antigravity.exe':paths[1]})
        active={Path(x).name.lower() for x in names}
        if 'chatgpt.exe' in active:known['codex.exe']='Codex'
        if 'antigravity.exe' in active:known['language_server.exe']=paths[1]
        groups={}
        for x in names:
            name=Path(x).name
            app=next((p for p in paths+list(tools) if x in patterns(p) or x in applied.get(p,[])),known.get(name.lower(),x))
            groups.setdefault(app,[]).append(x)
        expanded.intersection_update(groups)
        if expanded:
            exclusions=json.loads(engine.read_text('utf-8-sig')).get('excludes',[])
            live=[f for f in live_exes() if not covered(f,exclusions)]
        for app,patterns_ in list(groups.items()):
            if app not in expanded:
                groups[app]=[]
                continue
            matched={}
            for f in live:
                if covered(f,patterns_):
                    short=Path(f).name
                    matched.setdefault(short.lower(),short)
            main='chatgpt.exe' if app=='Codex' else Path(app).name.lower()
            groups[app]=[matched[k] for k in sorted(matched,key=lambda k:(k!=main,k))]
        if names:t+=f'   ·   {len(groups)} 个应用'
        status.set(t);tray.title='代理切换器 | '+t
        key=(t,tuple(names),tuple(paths),frozenset(expanded),tuple(tuple(v) for v in groups.values()))
        if key==last[0]:return
        last[0]=key
        for c in right.winfo_children():c.destroy()
        if not names:tk.Label(right,text=t,bg='white',fg='#666666').pack(pady=15)
        def toggle(p):
            expanded.symmetric_difference_update({p})
            refresh()
        for p,children in groups.items():
            row=tk.Frame(right,bg='white');row.pack(fill='x',padx=8,pady=round(dpi*.045))
            arrow=tk.Label(row,text=('▼' if p in expanded else '▶'),width=2,bg='white',fg='#557263',font=('Segoe UI Symbol',9))
            arrow.pack(side='left')
            title=tk.Label(row,text='  '+label(p),image=icon(p),compound='left',anchor='w',bg='white',fg='#176541')
            title.pack(side='left',fill='x',expand=True)
            if row.winfo_exists():
                for widget in (row,arrow,title):
                    widget.configure(cursor='hand2')
                    widget.bind('<Button-1>',lambda e,p=p:toggle(p))
                if p in expanded:
                    if not children:
                        tk.Label(right,text='暂无运行中的匹配进程',bg='white',fg='#788494',font=('Microsoft YaHei UI',9)).pack(anchor='w',padx=30)
                    for i,child in enumerate(children):
                        line=tk.Label(right,text=('└  ' if i==len(children)-1 else '├  ')+child,bg='white',fg='#506373',font=('Segoe UI',9),anchor='w',justify='left',wraplength=round(dpi*1.95))
                        line.pack(fill='x',padx=(round(dpi*.19),4),pady=1)
    def poll():
        if root.state()=='normal':refresh()
        root.after(5000,poll)
    def quitui():tray.stop();root.destroy()
    def queuefn(fn):
        def call(icon,item):root.after(0,fn)
        return call
    for options in [[('添加应用',add),('外部工具',choose_tools),('联网进程',scan),('移除勾选的自定义项',remove)],[('应用勾选并开启分流',apply),('暂停分流',pause),('收起到托盘',root.withdraw)]]:
        bar=ttk.Frame(box);bar.pack(fill='x',pady=4)
        for title,fn in options:ttk.Button(bar,text=title,command=fn).pack(side='left',fill='x',expand=True,padx=2)
    ttk.Label(box,textvariable=status,foreground='#244c96').pack(anchor='w',pady=10)

    image=artwork()
    from PIL import ImageTk
    root.iconphoto(True,*[ImageTk.PhotoImage(image.resize((z,z),Image.Resampling.LANCZOS)) for z in (16,20,24,28,32,40,48,64)])
    item=pystray.MenuItem
    tray=SharpIcon('ProxyPicker',image,'代理切换器',pystray.Menu(item('打开切换器',queuefn(show),default=True),item('联网进程',queuefn(lambda:(show(),scan()))),item('暂停分流',queuefn(pause)),item('退出托盘（保留服务状态）',queuefn(quitui))))
    root.protocol('WM_DELETE_WINDOW',root.withdraw)
    tray.run_detached();poll()

    root.mainloop()
if __name__=='__main__':
    ctypes.windll.kernel32.CreateMutexW.restype=ctypes.c_void_p
    guard=ctypes.windll.kernel32.CreateMutexW(None,False,'Local\\ProcessProxyPickerUI')
    if ctypes.windll.kernel32.GetLastError()==183:
        messagebox.showinfo('进程代理切换器','程序已在运行，请双击托盘图标打开。')
    else:run()
