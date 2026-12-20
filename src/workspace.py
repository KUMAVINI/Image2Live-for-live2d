# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Desktop layout for the layer and motion workspace."""
import themes as T
import tkinter as tk
from PIL import ImageTk

FONT = ("맑은 고딕",-14)


def label(parent, text, color=None, big=False):
    color=color or T.FG
    return tk.Label(parent,text=text,bg=parent["bg"],fg=color,anchor="w",
                    font=("맑은 고딕",-17 if big else -13,"bold" if big else "normal"))


def button(parent,text,fn,primary=False):
    b = tk.Button(parent,text=text,command=fn,bg=T.ACC if primary else T.SOFT,
                  fg=T.BG if primary else T.FG,activebackground=T.MINT,activeforeground=T.BG,
                  bd=0,padx=11,pady=7,cursor="hand2",font=("맑은 고딕",-13,"bold"),
                  disabledforeground="#9290aa",highlightthickness=0)
    def highlight(event):
        if str(b["state"]) != "disabled":
            b.normal_color = b["bg"]
            b.config(bg=T.MINT if primary else T.HOVER)
    def leave(event):
        if b["bg"] in (T.MINT,T.HOVER):
            b.config(bg=getattr(b,"normal_color",T.SOFT))
    b.bind("<Enter>",highlight)
    b.bind("<Leave>",leave)
    return b


def row(parent,pady=0):
    f=tk.Frame(parent,bg=parent["bg"])
    f.pack(fill="x",pady=pady)
    return f


def prompt(app,title,description,initial=None,limits=None,accept="적용"):
    dialog=tk.Toplevel(app,bg=T.PANEL,padx=22,pady=18)
    dialog.withdraw()
    dialog.title(title)
    dialog.transient(app)
    dialog.resizable(False,False)
    label(dialog,title,T.ACC,True).pack(fill="x")
    info=label(dialog,description)
    info.config(wraplength=330,justify="left")
    info.pack(fill="x",pady=(7,12))
    result=None
    focus=None
    if initial is not None:
        value=tk.StringVar(dialog,value=str(initial))
        focus=tk.Entry(dialog,textvariable=value,bg=T.BG,fg=T.FG,insertbackground=T.ACC,
                       selectbackground=T.ACC,selectforeground=T.BG,relief="flat",width=32,
                       highlightthickness=1,highlightcolor=T.ACC,highlightbackground=T.SOFT,font=FONT)
        focus.pack(fill="x",ipady=7)
        focus.selection_range(0,"end")
        if limits:
            lo,hi=limits
            def sync(raw):
                try:
                    n=float(raw)
                    if lo<=n<=hi and (type(initial) is float or n.is_integer()):
                        scale.set(n)
                except ValueError:
                    pass
            def slide(raw):
                n=type(initial)(float(raw))
                try:
                    if float(value.get())==n:
                        return
                except ValueError:
                    pass
                value.set(str(n))
            scale=tk.Scale(dialog,from_=lo,to=hi,resolution=1 if type(initial) is int else .1,
                           orient="horizontal",showvalue=False,bg=T.ACC,activebackground=T.MINT,
                           troughcolor=T.SOFT,highlightthickness=0,bd=0,sliderrelief="flat",
                           width=10,sliderlength=16)
            scale.set(initial)
            scale.config(command=slide)
            scale.pack(fill="x",pady=(12,0))
            focus.bind("<KeyRelease>",lambda e:sync(value.get()))
        error=label(dialog,"",T.MINT)
        error.pack(fill="x",pady=3)
    def submit(event=None):
        nonlocal result
        if initial is None:
            result=True
        else:
            try:
                item=type(initial)(value.get().strip())
                if limits and not lo<=item<=hi or not limits and not item:
                    raise ValueError
            except ValueError:
                error.config(text=f"{lo} ~ {hi} 범위의 숫자를 입력하세요." if limits else "이름을 입력하세요.")
                return
            result=item
        dialog.destroy()
    actions=row(dialog)
    cancel=button(actions,"취소",dialog.destroy)
    cancel.pack(side="left",expand=True,fill="x",padx=(0,5))
    button(actions,accept,submit,True).pack(side="left",expand=True,fill="x")
    dialog.bind("<Escape>",lambda e:dialog.destroy())
    if focus:
        focus.bind("<Return>",submit)
    dialog.update_idletasks()
    x=app.winfo_rootx()+(app.winfo_width()-dialog.winfo_reqwidth())//2
    y=app.winfo_rooty()+(app.winfo_height()-dialog.winfo_reqheight())//2
    dialog.geometry(f"+{max(0,x)}+{max(0,y)}")
    dialog.deiconify()
    dialog.grab_set()
    (focus or cancel).focus_set()
    app.wait_window(dialog)
    return result


def rule(parent):
    tk.Frame(parent,bg=T.SOFT,height=1).pack(fill="x",pady=9)


class Stack(tk.Canvas):
    def __init__(self,parent,app):
        super().__init__(parent,bg=T.PANEL,highlightthickness=0,width=210,height=100)
        self.app = app
        self.pack(fill="both",expand=True)
        self.bind("<Button-1>",self.click)
        self.bind("<Double-1>",lambda e:app.rename())
        self.bind("<MouseWheel>",lambda e:self.yview_scroll(-1 if e.delta>0 else 1,"units"))
        self.config(yscrollincrement=46)
        self.cache = {}

    def click(self,e):
        i=len(self.app.parts)-1-int(self.canvasy(e.y)//46)
        if i not in range(len(self.app.parts)):
            return
        self.app.idx=i
        if 184<=e.x<=206 and 12<=self.canvasy(e.y)%46<=32:
            self.app.toggle()
        else:
            self.app.update_selection()
            if not self.app.frames:
                self.app.draw()

    def rebuild(self):
        self.delete("all")
        a=self.app
        cache={}
        for i,p in enumerate(reversed(a.parts)):
            y=i*46
            selected = p is a.part
            if selected:
                self.create_rectangle(0,y,214,y+44,fill=T.SELECT,outline="")
                self.create_rectangle(0,y,3,y+44,fill=T.ACC,outline="")
            key=id(p.image)
            if key not in self.cache:
                small=p.image if max(p.image.size)<=34 else p.image.resize(tuple(max(1,round(34*v/max(p.image.size))) for v in p.image.size))
                self.cache[key]=ImageTk.PhotoImage(small)
            cache[key]=self.cache[key]
            self.create_image(25,y+22,image=cache[key])
            self.create_text(49,y+13,text=p.name[:10],fill=T.FG if p.visible else T.DIM,anchor="w",font=FONT)
            self.create_text(49,y+32,text=f"{p.image.width} × {p.image.height}" if p.visible else "숨김",fill=T.DIM,anchor="w",font=("맑은 고딕",-11))
            self.create_oval(187,y+17,203,y+27,outline=T.DIM,width=1)
            if p.visible:
                self.create_oval(192,y+19,198,y+25,fill=T.ACC,outline="")
            else:
                self.create_line(187,y+29,203,y+15,fill=T.DIM)
        self.cache=cache
        height=len(a.parts)*46
        self.configure(scrollregion=(0,0,210,height))
        top=(len(a.parts)-1-a.idx)*46
        if self.winfo_height()>46 and not self.canvasy(0)<=top<=self.canvasy(self.winfo_height())-44:
            self.yview_moveto(max(0,top-46)/height)


def layout(a):
    a.geometry(f"{min(1280,a.winfo_screenwidth()-30)}x{min(810,a.winfo_screenheight()-80)}")
    a.minsize(985,650)
    a.configure(bg=T.BG)
    bar=tk.Frame(a,bg=T.PANEL,padx=17,pady=11)
    bar.pack(fill="x")
    from PIL import Image
    from pathlib import Path
    with Image.open(Path(__file__).with_name("image2live.ico")) as icon:
        a.brand=ImageTk.PhotoImage(icon.resize((32,32),Image.Resampling.LANCZOS))
    tk.Label(bar,image=a.brand,bg=T.PANEL).pack(side="left",padx=(0,7))
    label(bar,"Image2Live",T.FG,True).pack(side="left")
    label(bar,"for Live2D",T.DIM).pack(side="left",padx=(4,22))
    for text,fn in [("저장",lambda:a.export("lms")),("↶",a.undo),("↷",a.redo)]:
        button(bar,text,fn).pack(side="left",padx=3)
    import seams
    button(bar,"리깅 설정",lambda:seams.options(a)).pack(side="left",padx=(8,3))
    button(bar,"배경 합성",lambda:seams.background(a)).pack(side="left",padx=3)
    a.gif_button=button(bar,"GIF 저장",lambda:a.export("gif"),True)
    a.gif_button.pack(side="right")
    button(bar,"내보내기",a.exports).pack(side="right",padx=(4,6))

    a.status=label(a,"",T.DIM)
    a.status.pack(side="bottom",fill="x",padx=16,pady=7)
    def panel(side,w):
        box=tk.Frame(a,bg=T.PANEL,width=w,padx=14,pady=12)
        box.pack(side=side,fill="y",padx=(12,0) if side=="left" else (0,12),pady=(12,0))
        box.pack_propagate(False)
        return box
    left=panel("left",242)
    right=panel("right",316)
    button(left,"파일 열기",a.load).pack(fill="x",pady=(2,5))
    button(left,"최근 작업",a.history).pack(fill="x")
    rule(left)
    button(left,"환경 설정",a.setup).pack(side="bottom",fill="x",pady=(10,2))
    header=row(left)
    label(header,"파츠",T.FG,True).pack(side="left")
    a.count=label(header,"",T.ACC)
    a.count.pack(side="right")
    from part_editor import open_editor, open_merge
    tools=row(left,7)
    button(tools,"＋ 파츠 추가",lambda:a.load(True)).pack(side="left",fill="x",expand=True)
    button(tools,"파츠 합치기",lambda:open_merge(a)).pack(side="left",fill="x",expand=True,padx=(4,0))
    button(left,"파츠 영역 편집",lambda:open_editor(a)).pack(fill="x",pady=(0,6))
    actions=tk.Frame(left,bg=T.PANEL)
    actions.pack(side="bottom",fill="x",pady=(7,0))
    for t,fn in [("↑",lambda:a.move(1)),("↓",lambda:a.move(-1)),("이름",a.rename),("삭제",a.remove)]:
        button(actions,t,fn).pack(side="left",expand=True,fill="x",padx=2)
    a.name=label(left,"",T.FG,True)
    a.pos=label(left,"",T.DIM)
    a.effects=button(left,"불투명도",a.effect_menu)
    for widget in (a.effects,a.pos,a.name):
        widget.pack(side="bottom",fill="x",pady=2)
    a.list=Stack(left,a)
    import motion_lab as lab
    a.step=label(right,"",T.FG,True)
    a.step.pack(fill="x",pady=(0,3))
    a.state_ai=label(right,"",T.MINT)
    a.quick=button(right,"모델 만들기",a.next_action)
    a.quick.pack(fill="x",pady=4)
    a.split=button(right,"다른 그림 열기",a.ai)
    a.manual=button(right,"배경 직접 보정",lambda:a.review_input(refine=True))
    a.help=label(right,"",T.DIM)
    a.help.config(justify="left",wraplength=285)
    a.help.pack(fill="x",pady=(0,4))
    a.guide=tk.Frame(right,bg=T.PANEL)
    for title,detail in [("01   그림 준비","이미지 한 장 또는 레이어 PSD를 열어요."),
                         ("02   모델 만들기","파츠 위치를 확인하고 리깅하세요."),
                         ("03   모션 만들기","기본 모션, 키프레임, 음성을 사용할 수 있어요."),
                         ("04   내보내기","GIF, 영상, Live2D 모델로 저장하세요.")]:
        label(a.guide,title,T.ACC,True).pack(fill="x",pady=(10,2))
        label(a.guide,detail,T.DIM).pack(fill="x")
    a.motion_panel=tk.Frame(right,bg=T.PANEL)
    tools=row(a.motion_panel,(3,4))
    a.compose=button(tools,"모션 만들기",lambda:lab.open_tool(a,lab.compose),True)
    a.compose.pack(side="left",fill="x",expand=True,padx=(0,4))
    a.director=button(tools,"WAV 립싱크",a.direct)
    a.director.pack(side="left",fill="x",expand=True)
    from gallery import Gallery
    a.gallery=Gallery(a,a.motion_panel)
    links=tk.Frame(right,bg=T.PANEL)
    links.pack(side="bottom",fill="x",pady=(5,0))
    a.editor=button(links,"PSD2Live 열기 ↗",a.launch)
    a.editor.pack(side="left",fill="x",expand=True,padx=(0,3))
    a.folder_btn=button(links,"결과 폴더",a.open_result)
    a.folder_btn.pack(side="right",fill="x",expand=True)
    center=tk.Frame(a,bg=T.BG)
    center.pack(fill="both",expand=True,padx=12,pady=(12,0))
    r=row(center,(2,10))
    a.info=label(r,"",T.DIM)
    a.info.configure(width=1)
    a.info.pack(side="left",fill="x",expand=True)
    a.bgbtn=button(r,"캔버스 색",a.cycle)
    a.bgbtn.pack(side="right")
    button(r,"배경 제거 / 모자",a.review_input).pack(side="right",padx=5)

    a.canvas=tk.Canvas(center,bg=T.STAGE,highlightthickness=0,cursor="fleur")
    a.canvas.pack(fill="both",expand=True)
    a.canvas.bind("<Configure>",lambda e:a.draw())
    a.canvas.bind("<Button-1>",a.start_drag)
    a.canvas.bind("<B1-Motion>",a.drag)
    r=row(center,(10,0))
    a.player=button(r,"▶   미리보기",a.preview)
    a.player.pack(side="left")
    a.progress=tk.Canvas(r,bg=T.BG,height=30,width=100,highlightthickness=0,cursor="hand2")
    a.progress.pack(side="left",fill="x",expand=True,padx=14)
    a.progress.bind("<Button-1>",a.seek)
    a.progress.bind("<B1-Motion>",a.seek)
    a.progress.bind("<Configure>",lambda e:a.timeline())
    a.clock=label(r,"",T.DIM)
    a.clock.pack(side="right")
