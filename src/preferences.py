# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""One settings window with persistent navigation and a shared draft."""
import os
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
import webbrowser
import engine, external, rigging
import themes as T
from workspace import label, button, row, FONT


def open_settings(app, initial="일반"):
    existing=getattr(app,"preferences",None)
    if existing and existing.winfo_exists():
        existing.lift()
        return
    win=app.preferences=tk.Toplevel(app,bg=T.BG)
    win.withdraw()
    win.title("Image2Live   ·   설정")
    win.transient(app)
    w,h=min(940,app.winfo_screenwidth()-60),min(680,app.winfo_screenheight()-80)
    x=max(0,app.winfo_rootx()+(app.winfo_width()-w)//2)
    y=max(0,app.winfo_rooty()+(app.winfo_height()-h)//2)
    win.geometry(f"{w}x{h}+{x}+{y}")
    win.minsize(760,540)
    nav=tk.Frame(win,bg=T.PANEL,width=190,padx=16,pady=20)
    nav.pack(side="left",fill="y")
    nav.pack_propagate(False)
    label(nav,"설정",T.FG,True).pack(fill="x",pady=(0,18))
    body=tk.Frame(win,bg=T.BG,padx=24,pady=20)
    body.pack(fill="both",expand=True)
    heading=label(body,"",T.FG,True)
    heading.pack(fill="x",pady=(0,14))
    footer=tk.Frame(body,bg=T.BG)
    footer.pack(side="bottom",fill="x",pady=(12,0))
    pages={}
    tabs={}
    def go(name):
        for key,page in pages.items():
            page.pack_forget()
            tabs[key].config(bg=T.SELECT if key==name else T.PANEL,fg=T.ACC if key==name else T.FG)
        heading.config(text=name)
        pages[name].pack(fill="both",expand=True)
    for key in ("일반","AI 설치","외부 도구","모션 검색","라이선스"):
        pages[key]=tk.Frame(body,bg=T.BG)
        tab=tabs[key]=button(nav,key,lambda k=key:go(k))
        tab.config(anchor="w")
        tab.pack(fill="x",pady=2)

    def card(page):
        box=tk.Frame(pages[page],bg=T.SOFT,padx=18,pady=12,highlightthickness=1,highlightbackground=T.DOT)
        box.pack(fill="x",pady=(0,12))
        return box
    def setting(box,name,note):
        line=row(box,6)
        desc=tk.Frame(line,bg=T.SOFT)
        desc.pack(side="left",fill="x",expand=True)
        label(desc,name).pack(fill="x")
        label(desc,note,T.DIM).pack(fill="x")
        return line
    def choice(line,var,options):
        menu=tk.Menubutton(line,textvariable=var,indicatoron=True,anchor="w",width=16,
            bg=T.BG,fg=T.FG,activebackground=T.SELECT,activeforeground=T.ACC,relief="flat",
            font=FONT,padx=12,pady=7,cursor="hand2")
        popup=tk.Menu(menu,tearoff=False,bg=T.PANEL,fg=T.FG,activebackground=T.ACC,activeforeground=T.BG)
        for option in options:
            popup.add_radiobutton(label=option,value=option,variable=var)
        menu.config(menu=popup)
        menu.pack(side="right")

    theme=tk.StringVar(win,T.current)
    backgrounds=["테마에 맞춤","라이트","다크"]
    bg=tk.StringVar(win,backgrounds[app.backdrop])
    box=card("일반")
    choice(setting(box,"화면 테마","패널과 버튼에 사용할 색상을 선택합니다."),theme,T.PALETTES)
    choice(setting(box,"미리보기 배경","GIF와 원본 이미지에는 적용되지 않습니다."),bg,backgrounds)
    box=card("일반")
    def open_folder():
        path=engine.BASE.parent/"results"
        path.mkdir(parents=True,exist_ok=True)
        os.startfile(path)
    button(setting(box,"제작 결과","자동 저장된 모델과 파츠를 확인합니다."),"폴더 열기  ↗",open_folder).pack(side="right")
    button(setting(box,"AI 엔진","설치 상태와 필요한 파일을 확인합니다."),"설치 관리  ›",lambda:go("AI 설치")).pack(side="right")

    import setup_tools
    import shutil
    from concurrent.futures import ThreadPoolExecutor
    install=pages["AI 설치"]
    box=card("AI 설치")
    for ok,text in [(engine.runtime_ready(),"AI 전용 Python 3.12 · PyTorch CUDA"),
                    ((engine.SOURCE/engine.SCRIPT).is_file(),"See-through 파츠 분리"),
                    (engine.weights_ready(),"LayerDiff 3D + Marigold NF4 · 약 5.7 GB"),
                    (engine.scheduler_ready(),"추론 스케줄러"),(rigging.ready(),"PSD2Live 3.15.0 · 리깅")]:
        line=row(box,2)
        label(line,text).pack(side="left")
        label(line,"설치됨" if ok else "설치 필요",T.MINT if ok else T.ACC).pack(side="right")
    line=row(box,2)
    label(line,"FFmpeg · 영상 내보내기").pack(side="left")
    media=label(line,"확인 중",T.DIM)
    media.pack(side="right")
    gpu=label(install,"NVIDIA GPU와 드라이버 확인 중…",T.DIM)
    gpu.pack(fill="x")
    space=shutil.disk_usage(Path(os.environ.get("LOCALAPPDATA",Path.home()))).free/2**30
    label(install,f"남은 공간 {space:.1f} GB   ·   처음 설치 시 25 GB 이상 권장",T.ACC if space<25 else T.DIM).pack(fill="x")
    label(install,"기본 도구는 PSD2Live와 FFmpeg입니다. AI 설치 전 모델별 조건을 확인하세요.",T.DIM).pack(fill="x")
    links=row(install,5)
    for k,(repo,rev) in engine.MODELS.items():
        button(links,k+" 이용 조건 ↗",lambda r=repo,v=rev:webbrowser.open(f"https://huggingface.co/{r}/blob/{v}/LICENSE")).pack(side="left",padx=2)
    button(links,"NVIDIA 드라이버 ↗",lambda:webbrowser.open("https://www.nvidia.com/Download/index.aspx")).pack(side="left",padx=2)
    def begin(mode):
        if app.job:
            return
        if mode=="repair" and not messagebox.askyesno("설치 복구","전용 AI 패키지와 리깅 도구를 다시 설치하고 모델 파일을 검사합니다. 사용자 작업은 유지됩니다. 계속할까요?",parent=win):
            return
        win.destroy()
        app.start_install(mode)
    full=button(install,"AI + 기본 도구 한 번에 설치",lambda:begin("full"),True)
    full.pack(fill="x",pady=3)
    full.config(state="disabled")
    actions=row(install,3)
    basic=button(actions,"기본 도구만 설치",lambda:begin("basic"))
    repair=button(actions,"설치 복구",lambda:begin("repair"))
    editor=button(actions,"PSD2Live 열기" if rigging.ready() else "PSD2Live만 설치",
                  lambda:(win.destroy(),app.launch() if rigging.ready() else app.install_rig()))
    for b in (basic,repair,editor):
        b.pack(side="left",expand=True,fill="x",padx=2)
        if app.job or b is repair:
            b.config(state="disabled")
    def check(task):
        if not task.done():
            win.after(150,check,task)
            return
        try:
            (ok,desc),path=task.result()
        except OSError as exc:
            gpu.config(text="설치 환경 확인 실패   ·   "+str(exc)[:42],fg=T.ACC)
            return
        gpu.config(text=desc,fg=T.MINT if ok else T.ACC)
        media.config(text="설치됨" if path else "설치 필요",fg=T.MINT if path else T.ACC)
        if path and rigging.ready():
            basic.config(state="disabled",text="기본 도구 설치됨")
        if not ok:
            full.config(text="AI 설치에는 호환 NVIDIA GPU가 필요합니다")
        elif not app.job:
            full.config(state="normal",text="설치 확인 및 누락 항목 설치" if app.managed else "AI + 기본 도구 한 번에 설치")
            if engine.PY.exists() or setup_tools.ERROR.exists():
                repair.config(state="normal")
    def probe():
        pool=ThreadPoolExecutor(max_workers=1)
        task=pool.submit(lambda:(setup_tools.gpu_check(),setup_tools.ffmpeg_path()))
        pool.shutdown(wait=False)
        win.after(100,check,task)
    # Only probe when this tab is shown. Other settings work without loading CUDA.
    install.bind("<Map>",lambda e:probe() if e.widget is install else None)

    fields={}
    def entry(parent,key):
        var=fields[key]=tk.StringVar(win,app.configs.get(key,""))
        tk.Entry(parent,textvariable=var,bg=T.BG,fg=T.FG,insertbackground=T.ACC,
                 relief="flat",bd=7,font=FONT).pack(side="left",fill="x",expand=True)
        return var
    box=card("외부 도구")
    label(box,"기본 엔진을 사용하려면 경로를 비워 두세요. 신뢰하는 파일만 선택하세요.",T.DIM).pack(fill="x")
    for key,title in [("editor","PSD2Live 편집기"),("root","See-through 저장소 폴더"),("python","See-through Python")]:
        label(box,title).pack(fill="x",pady=(10,3))
        line=row(box)
        var=entry(line,key)
        def pick(k=key,v=var):
            base=Path(v.get()) if v.get() else app.folder
            opts=dict(parent=win,initialdir=base.parent if base.is_file() else base)
            path=filedialog.askdirectory(**opts) if k=="root" else filedialog.askopenfilename(**opts,filetypes=[("실행 파일","*.exe")])
            if path:
                v.set(path)
        button(line,"선택",pick).pack(side="right")
    precision=tk.StringVar(win,"NF4" if app.configs.get("nf4",True) else "BF16")
    choice(setting(box,"사용자 설치 모델","BF16은 그룹 오프로딩을 사용합니다."),precision,["NF4","BF16"])
    box=card("모션 검색")
    label(box,"로컬 AI 서버 포트  ·  선택 사항").pack(fill="x")
    port=entry(row(box,10),"selector_port")
    label(box,"비워 두면 키워드로만 찾습니다. 입력한 요청은 키워드가 일치하지 않을 때만\n127.0.0.1의 서버에 전달됩니다. 기존 모션 중에서만 선택합니다.",T.DIM).pack(fill="x")
    legal=pages["라이선스"]
    label(legal,"Image2Live   ·   © 2026 KUMAVINI",T.MINT,True).pack(fill="x")
    summary=label(legal,"자체 코드는 GPL-3.0-only에 따라 수정·재배포할 수 있으며 보증 없이 제공됩니다. "
                  "외부 도구와 모델에는 별도의 조건이 적용됩니다.",T.DIM)
    summary.config(wraplength=470,justify="left")
    summary.pack(fill="x",pady=6)
    controls=row(legal,3)
    model_links=row(legal,3)
    reader=tk.Text(legal,bg=T.SOFT,fg=T.FG,wrap="word",font=FONT,relief="flat",
                   padx=10,pady=8,selectbackground=T.SELECT,selectforeground=T.FG)
    scroll=tk.Scrollbar(legal,command=reader.yview)
    reader.config(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    reader.pack(fill="both",expand=True)
    def read_terms(*paths):
        try:
            content="\n\n".join(path.read_text("utf-8-sig") for path in paths)
        except OSError as exc:
            messagebox.showerror("고지문 열기",str(exc),parent=win)
            return
        reader.config(state="normal")
        reader.delete("1.0","end")
        reader.insert("1.0",content)
        reader.config(state="disabled")
        reader.yview_moveto(0)
    root=Path(__file__).resolve().parents[1]
    button(controls,"GPL 전문",lambda:read_terms(root/"LICENSE")).pack(side="left")
    button(controls,"외부 구성 요소 고지",lambda:read_terms(root/"NOTICE.md")).pack(side="left",padx=5)
    button(controls,"소스 저장소 ↗",lambda:webbrowser.open(
        "https://github.com/KUMAVINI/Image2Live-for-live2d")).pack(side="left")
    for key,(repo,rev) in engine.MODELS.items():
        title={"layerdiff":"LayerDiff 3D","depth":"Marigold Depth"}[key]
        files=tuple(engine.BASE/key/n for n in ("LICENSE","NOTICE"))
        if all(p.is_file() for p in files):
            button(model_links,title+" 조건",lambda paths=files:read_terms(*paths)).pack(side="left",padx=2)
        else:
            url=f"https://huggingface.co/{repo}/blob/{rev}/LICENSE"
            button(model_links,title+" 조건 ↗",lambda u=url:webbrowser.open(u)).pack(side="left",padx=2)
    if (root/"LICENSE").is_file():
        read_terms(root/"LICENSE")

    def save():
        raw=port.get().strip()
        if raw and not (raw.isascii() and raw.isdigit() and len(raw)<=5 and 1<=int(raw)<=65535):
            go("모션 검색")
            messagebox.showerror("포트 확인","1~65535 사이의 포트 번호를 입력하세요.",parent=win)
            return
        config=dict(app.configs,**{k:v.get().strip() for k,v in fields.items()})
        config.update(nf4=precision.get()=="NF4",backdrop=backgrounds.index(bg.get()))
        external.configure(config)
        app.configs=config
        app.backdrop=config["backdrop"]
        win.destroy()
        T.apply_theme(app,theme.get())
        app.update_tools()
    button(footer,"저장",save,True).pack(side="right")
    button(footer,"닫기",win.destroy).pack(side="right",padx=8)
    win.bind("<Escape>",lambda e:win.destroy())
    go(initial)
    win.deiconify()
    win.grab_set()
    win.focus_set()
