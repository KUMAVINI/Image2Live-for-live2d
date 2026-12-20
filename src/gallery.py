# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Motion cards and playback settings for the PSD2Live library."""
import themes as T
import tkinter as tk
from tkinter import messagebox as mb


from workspace import label, button, row
from motion import CLIPS,choose,local_choice


class Gallery:
    def __init__(self,app,side):
        self.app=app
        self.order=[]
        self.cache=None
        self.cards=[]
        self.title=row(side,(4,3))
        app.preview_title=label(self.title,"모션 고르기",T.FG,True)
        app.preview_title.pack(side="left")
        from motion_lab import open_tool,library
        self.library=button(self.title,"모션 보관함",lambda:open_tool(app,library))
        self.library.config(pady=3)
        self.library.pack(side="right")
        self.area=tk.Frame(side,bg=T.PANEL)
        self.area.pack(fill="x")
        for i in range(5):
            c=tk.Canvas(self.area,bg=T.SOFT,bd=0,highlightthickness=0,height=32,cursor="hand2")
            c.pack(fill="x",pady=2)
            c.bind("<Button-1>",lambda e,j=i:self.select(j))
            c.bind("<Enter>",lambda e:e.widget.configure(highlightbackground=T.ACC,cursor="hand2"))
            self.cards.append(c)
        self.empty=label(self.area,"",T.DIM)
        self.empty.config(justify="left",wraplength=280)
        r=row(side,(6,3))
        self.query=tk.StringVar()
        self.entry=tk.Entry(r,textvariable=self.query,bg=T.BG,disabledbackground=T.PANEL,disabledforeground=T.DIM,fg=T.FG,insertbackground=T.ACC,
                            font=("맑은 고딕",-13),relief="flat",width=12)
        self.entry.pack(side="left",expand=True,fill="both",ipadx=5)
        self.entry.bind("<Return>",self.search)
        self.entry.config(insertwidth=2)
        self.search_btn=button(r,"모션 찾기",self.search)
        self.search_btn.pack(side="right",padx=(4,0))
        self.hint=label(side,"예시   눈을 천천히 깜빡여 줘",T.DIM)
        self.hint.pack(fill="x")
        self.pending=False
        self.seconds=tk.StringVar(value="1.2")
        self.repeat=tk.StringVar(value="1")
        r=row(side,(5,3))
        for text,var,lo,hi,inc in [("길이(초)",self.seconds,.2,60,.1),("반복",self.repeat,1,20,1)]:
            label(r,text,T.DIM).pack(side="left",padx=(0,4))
            tk.Spinbox(r,textvariable=var,from_=lo,to=hi,increment=inc,width=5,relief="flat",bg=T.SOFT,
                       fg=T.FG,buttonbackground=T.ACC,insertbackground=T.FG,font=("맑은 고딕",-14)).pack(side="left",padx=(0,9),ipady=3)
        self.apply=button(r,"적용",self.timing)
        self.apply.config(padx=8,pady=4)
        self.apply.pack(side="right")
        self.prompted=None

    def draw(self):
        a=self.app
        colors=dict(idle=T.MINT,blink="#d7b1ff",nod="#ffcf93",shake="#9ecaff",talk="#ffa6c5")
        for i,c in enumerate(self.cards):
            c.delete("all")
            if i>=len(self.order):
                c.pack_forget()
                continue
            if not c.winfo_manager():
                c.pack(fill="x",pady=2)
            key=self.order[i]
            active=key==a.clip
            color=colors[key]
            c.config(bg=T.SELECT if active else T.SOFT)
            if active:
                c.create_rectangle(0,0,4,32,fill=color,outline="")
            name,desc,_=CLIPS[key]
            c.create_text(13,16,text=name,anchor="w",font=("맑은 고딕",-13,"bold"),fill=color)
            c.create_text(90,16,text=desc,anchor="w",font=("맑은 고딕",-12),fill=T.DIM)
            c.create_text(274,16,text=f"{a.available[key]:g}초 "+("✓" if active else "▶"),anchor="e",fill=color,font=("맑은 고딕",-12))
        if not self.order:
            self.empty.config(text="모델을 만들면 PSD2Live가 제공하는\n동작을 여기서 고를 수 있어요.\n\n① 원하는 모션 선택\n② 길이와 반복 조절\n③ GIF 저장")
            self.empty.pack(fill="x",pady=12)
        else:
            self.empty.pack_forget()

    def update(self,valid):
        a=self.app
        key=(a.completed,valid,tuple(a.available.items()))
        if key!=self.cache:
            self.cache=key
            self.order=list(a.available) if valid else []
            self.prompted=None
            self.hint.config(text="예시   2초 동안 고개를 두 번 끄덕여 줘",fg=T.DIM)
        state="normal" if valid and self.order and not a.job else "disabled"
        for widget in (self.entry,self.search_btn):
            widget.config(state=state)
        self.apply.config(state="normal" if a.frames and not a.job else "disabled")
        self.library.config(state="normal" if valid and not a.job and a.version==a.rig_version else "disabled")
        self.draw()

    def select(self,i):
        if i<len(self.order) and not self.app.job:
            self.prompted=None
            self.app.show_clip(self.order[i])

    def search(self,event=None):
        a=self.app
        if a.job or not self.order or self.pending:
            return
        text=self.query.get().strip()
        try:
            self.play_choice(*choose(text,a.available))
        except ValueError as exc:
            if not (text and a.configs.get("selector_port") and "일치하는" in str(exc)):
                self.hint.config(text=str(exc),fg="#ffb78d")
                return
            from concurrent.futures import ThreadPoolExecutor
            pool=ThreadPoolExecutor(1)
            version=a.version
            task=pool.submit(local_choice,text,a.available,a.configs["selector_port"])
            pool.shutdown(wait=False)
            self.pending=True
            self.hint.config(text="로컬 AI가 원본 모션을 찾고 있어요…",fg=T.ACC)
            def check():
                if not task.done():
                    a.after(120,check)
                    return
                self.pending=False
                if version!=a.version or a.job or self.query.get().strip()!=text:
                    return
                try:
                    choice=task.result()
                except ValueError as error:
                    self.hint.config(text=str(error)[:31],fg="#ffb78d")
                except Exception:
                    self.hint.config(text="로컬 AI 서버와 포트를 확인하세요.",fg="#ffb78d")
                else:
                    self.play_choice(*choice)
            a.after(120,check)

    def play_choice(self,key,seconds,repeat):
        self.prompted=(key,seconds,repeat)
        self.hint.config(text=f"{CLIPS[key][0]}   ·   {seconds:g}초 × {repeat}회",fg=T.MINT)
        self.app.show_clip(key)

    def loaded(self,key,length):
        settings=self.prompted
        if settings and settings[0]==key:
            _,length,count=settings
        else:
            count=1
        self.prompted=None
        self.seconds.set(f"{length:.2f}")
        self.repeat.set(str(count))
        self.app.duration=round(length,2)
        self.app.repeat=count

    def timing(self):
        a=self.app
        if not a.frames:
            return False
        try:
            duration=float(self.seconds.get())
            count=int(self.repeat.get())
            if not (.2<=duration<=60 and 1<=count<=20):
                raise ValueError
        except ValueError:
            mb.showwarning("재생 설정","한 번의 길이는 0.2~60초, 반복은 1~20회로 입력하세요.")
            return False
        a.duration=duration
        a.repeat=count
        self.hint.config(text=f"한 번 {duration:g}초  ×  {count}회   ·   총 {duration*count:g}초",fg=T.MINT)
        if a.play:
            a.preview()
        a.phase=0
        a.preview()
        return True
