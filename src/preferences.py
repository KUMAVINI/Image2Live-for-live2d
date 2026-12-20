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

    box=card("AI 설치")
    for ok,text in [(engine.runtime_ready(),"Python 3.12 · PyTorch CUDA · bitsandbytes"),
                    ((engine.SOURCE/engine.SCRIPT).is_file(),"See-through 추론 코드"),
                    (engine.weights_ready(),"LayerDiff3D + Marigold NF4 모델  ·  약 5.7 GB"),
                    (engine.scheduler_ready(),"추론 스케줄러"),(rigging.ready(),"PSD2Live 3.15.0  ·  자동 리깅 및 Cubism 출력")]:
        line=row(box,4)
        label(line,text).pack(side="left")
        label(line,"✓  설치됨" if ok else "설치 필요",T.MINT if ok else T.ACC).pack(side="right")
    label(pages["AI 설치"],"Windows x64 · NVIDIA GPU · 최신 드라이버 · 여유 공간 25 GB 권장\n설치 후 로컬에서 실행됩니다. 설치 전 모델별 이용 조건을 확인하세요.",T.DIM).pack(fill="x")
    links=row(pages["AI 설치"],8)
    for k,(repo,rev) in engine.MODELS.items():
        button(links,k+" 이용 조건 ↗",lambda r=repo:webbrowser.open("https://huggingface.co/"+r)).pack(side="left",padx=2)
    for title,fn in [("PSD2Live 편집기 열기" if rigging.ready() else "PSD2Live만 설치",app.launch if rigging.ready() else app.install_rig),
                     ("AI 설치 복구" if app.managed else "AI 모델과 PSD2Live 설치",app.start_install)]:
        b=button(pages["AI 설치"],title,lambda f=fn:(win.destroy(),f()),fn==app.start_install)
        b.pack(fill="x",pady=3)
        if app.job:
            b.config(state="disabled")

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
