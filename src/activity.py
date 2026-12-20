# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
import re
import time
import themes as T
import tkinter as tk
from math import sin



def current_stage(path):
    try:
        with path.open("rb") as f:
            f.seek(max(0,path.stat().st_size-8192))
            text=f.read().decode("utf8","replace")
    except OSError:
        return "",None
    rows=re.findall(r"(?m)^\s*(\d{1,3})%\s+([^\r\n]+)",text)
    if not rows:
        return "",None
    value,detail=rows[-1]
    return {"Reading PSD":"PSD 읽기","Semantic classification and left-right splitting":"좌우 파츠 분석",
            "Generating parameters and keyforms":"움직임과 변형 생성","Generating texture atlas":"텍스처 배치",
            "Exporting MOC3 file family":"MOC3 출력","Exporting CMO3 project":"CMO3 저장",
            "Validation complete":"모델 검증 완료"}.get(detail.strip(),detail[:32]),int(value)


class Activity:
    def __init__(self,app):
        self.app=app
        self.card=tk.Canvas(app.canvas,height=166,bg="#1c1a31",highlightthickness=1,highlightbackground="#77659e")
        self.timer=None
        self.since=0

    def show(self,title,desc="",percent=None,log=None):
        self.title,self.desc,self.percent,self.log=title,desc,percent,log
        if self.timer is None:
            self.since=time.monotonic()
            self.paint()

    def hide(self):
        if self.timer is not None:
            self.app.after_cancel(self.timer)
            self.timer=None
        self.card.place_forget()
        self.app.canvas.delete("dim")

    def paint(self):
        c=self.app.canvas
        w,h=c.winfo_width(),c.winfo_height()
        t=time.monotonic()-self.since
        c.delete("dim")
        c.create_rectangle(0,0,w,h,fill="#0c0920",outline="",stipple="gray50",tags="dim")
        a=self.card
        width=max(250,min(w-40,460))
        a.place(relx=.5,rely=.5,anchor="center",width=width)
        a.delete("all")
        detail,pct=self.desc,self.percent
        if self.log:
            stage,pct=current_stage(self.log)
            detail=stage or detail
        a.create_oval(22,24,56,58,outline="#483c67",width=4)
        a.create_arc(22,24,56,58,start=-t*160,extent=115,style="arc",outline=T.MINT,width=4)
        def line(x,y,text,color,size,anchor="w"):
            a.create_text(x,y,text=text,anchor=anchor,fill=color,font=("맑은 고딕",-size,"bold"))
        line(72,40,self.title,T.FG,18)
        line(23,82,detail[:32],T.DIM,13)
        if pct is not None:
            line(width-24,82,f"{pct}%",T.MINT,17,"e")
        length=width-48
        a.create_rectangle(24,105,width-24,112,fill="#39344e",outline="")
        left,right=(0,min(1,pct/100)) if pct is not None else ((1+sin(t*3))*.38,(1+sin(t*3))*.38+.24)
        a.create_rectangle(24+left*length,105,24+right*length,112,fill=T.ACC,outline="")
        line(24,137,"단계 진행률" if pct is not None else "처리 중",T.ACC,12)
        line(width-24,137,f"경과  {int(t)//60:02}:{int(t)%60:02}",T.DIM,12,"e")
        self.timer=self.app.after(80,self.paint)
