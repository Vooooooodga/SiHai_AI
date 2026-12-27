"""Optional file picker for the local, non-installing collection builder."""
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from contextlib import redirect_stdout
from io import StringIO
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE/'tools' if (HERE/'tools/build_collection.py').is_file() else HERE))
from build_collection import EDITION, ROOT, build, missing, workshop_for


def main():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title('四海 AI '+EDITION+' · 本地合集生成器')
    panel = ttk.Frame(root,padding=20)
    panel.pack(fill='both',expand=True)
    panel.columnconfigure(0,weight=1)
    root.minsize(540,300)
    ttk.Label(panel,text='《群星》4.6.2 (9281)  ·  单机',font=('TkDefaultFont',15)).grid(sticky='w')
    ttk.Label(panel,text='只生成文件。不会安装、启动游戏、读取存档或改动播放集。').grid(sticky='w',pady=(4,12))
    game,ws,parent = tk.StringVar(),tk.StringVar(),tk.StringVar(value=str(ROOT.parent))
    status = tk.StringVar(value='请选择包含 launcher-settings.json 的 Stellaris 文件夹。')
    controls=[]
    inbox=Queue()
    busy=False

    def choose(var,title):
        selected=filedialog.askdirectory(parent=root,title=title,mustexist=True)
        if not selected:
            return
        var.set(selected)
        if var is game:
            ws.set('')
            try:
                candidate=workshop_for(Path(selected))
                if candidate.is_dir():
                    ws.set(str(candidate))
            except (ValueError,OSError):
                pass
        if not (game.get() and ws.get()):
            status.set('请选择游戏目录和 Steam 的 workshop/content/281990 目录。')
        else:
            absent=missing(Path(ws.get()))
            status.set('待下载或未找到 '+', '.join(absent) if absent else '九项订阅的描述文件已找到。生成时会检查版本。')

    for label,var in [('游戏目录',game),('订阅目录',ws),('输出位置（将在其中新建 SihaiLocal）',parent)]:
        ttk.Label(panel,text=label).grid(sticky='w')
        entry=ttk.Entry(panel,textvariable=var,state='readonly',width=55)
        entry.grid(sticky='ew',pady=(3,8))
        btn=ttk.Button(panel,text='选择…',command=lambda v=var,t=label:choose(v,t))
        btn.grid(row=entry.grid_info()['row'],column=1,padx=(10,0),pady=(3,8))
        controls.append(btn)
    ttk.Label(panel,textvariable=status,wraplength=485).grid(columnspan=2,sticky='w',pady=(3,10))
    bar=ttk.Progressbar(panel,mode='indeterminate')
    bar.grid(sticky='ew')

    def worker(args):
        try:
            with redirect_stdout(StringIO()):
                build(*args)
        except Exception as exc:
            inbox.put((False,str(exc) or type(exc).__name__))
        else:
            inbox.put((True,str(args[-1]/'mod')))

    def poll():
        nonlocal busy
        try:
            ok,msg=inbox.get_nowait()
        except Empty:
            root.after(150,poll)
            return
        bar.stop()
        busy=False
        for button in controls:
            button.configure(state='normal')
        if ok:
            status.set('已生成。请把下列文件夹中的两项复制到游戏用户目录的 mod 下。\n'+msg)
            messagebox.showinfo('生成成功',status.get()+'\n\n新建播放集，只启用「四海 AI · 本地合集（单机）」。'
                                '进局后在国家修正中核对「'+EDITION+' 合集」。生成文件仅限本机使用。',parent=root)
        else:
            status.set('生成失败。请勿安装本次输出。')
            messagebox.showerror('未完成',msg,parent=root)

    def start():
        nonlocal busy
        if busy:
            return
        if not all(v.get() for v in (game,ws,parent)):
            status.set('请先选好三个目录。')
            return
        out=Path(parent.get())/'SihaiLocal'
        if out.exists() or out.is_symlink():
            status.set('输出位置已有 SihaiLocal，请选择其他输出位置。原文件不会被覆盖。')
            return
        args=Path(game.get()),Path(ws.get()),out
        busy=True
        for button in controls:
            button.configure(state='disabled')
        status.set('正在核对版本、合并并检查文件，请保持窗口开启。')
        bar.start()
        Thread(target=worker,args=(args,)).start()
        root.after(150,poll)

    submit=ttk.Button(panel,text='生成合集',command=start)
    submit.grid(row=bar.grid_info()['row'],column=1,padx=(10,0))
    controls.append(submit)
    root.protocol('WM_DELETE_WINDOW',lambda: status.set('正在生成，请稍候。') if busy else root.destroy())
    root.mainloop()


if __name__=='__main__':
    main()
