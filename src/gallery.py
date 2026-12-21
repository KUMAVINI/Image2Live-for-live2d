# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Motion cards and playback settings for the PSD2Live library."""
from PySide6 import QtWidgets as Q
from PySide6.QtCore import Qt

import themes as T
from language import tr
from motion import CLIPS,choose,local_choice
from workspace import Button,box,button,entry,label,mark,row,spin


class Card(Button):
    def __init__(self,action):
        super().__init__("",action)
        self.setMinimumHeight(34)
        line=Q.QHBoxLayout(self)
        line.setContentsMargins(12,0,10,0)
        self.title=label()
        self.title.setFixedWidth(74)
        self.detail=label("","dim",elide=True)
        self.time=label()
        for widget,stretch in ((self.title,0),(self.detail,1),(self.time,0)):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            line.addWidget(widget,stretch)

    def fill(self,name,detail,time,color,active):
        self.title.setText(name)
        self.title.setStyleSheet(f"color:{color};font-weight:bold")
        self.detail.setText(detail)
        self.time.setText(time)
        self.time.setStyleSheet(f"color:{color}")
        mark(self,selected=active)


class Gallery:
    def __init__(self,app,side):
        self.app=app
        self.order=[]
        self.cache=None
        app.preview_title=label("모션 고르기",big=True,elide=True)
        from motion_lab import open_tool,library
        self.library=button("모션 보관함",lambda:app.with_model(lambda:open_tool(app,library)),small=True)
        row(side,(app.preview_title,1),self.library)
        self.area=box(spacing=4)
        side.addWidget(self.area)
        self.cards=[Card(lambda i=i:self.select(i)) for i in range(len(CLIPS))]
        for card in self.cards:
            self.area.column.addWidget(card)
        self.empty=label("모델을 만들면 PSD2Live가 제공하는 동작을 여기서 고를 수 있어요.\n\n① 원하는 모션 선택\n② 길이와 반복 조절\n③ GIF 저장","dim",wrap=True)
        self.area.column.addWidget(self.empty)
        self.entry=entry("","고개를 두 번 끄덕여 줘")
        self.entry.returnPressed.connect(self.search)
        self.search_btn=button("모션 찾기",self.search)
        row(side,(self.entry,1),self.search_btn)
        self.hint=label("","dim",wrap=True)
        side.addWidget(self.hint)
        self.pending=False
        self.seconds=spin(1.2,.2,60,.1,2)
        self.repeat=spin(1,0,20)
        self.repeat.setSpecialValueText(tr("무한"))
        for item in (self.seconds,self.repeat):
            item.lineEdit().returnPressed.connect(self.timing)
        self.apply=button("적용",self.timing,small=True)
        row(side,label("길이(초)","dim"),(self.seconds,1),label("반복","dim"),(self.repeat,1),self.apply)
        self.prompted=None

    def tell(self,text,role="dim"):
        mark(self.hint,role=role)
        self.hint.setText(text)

    def draw(self):
        a=self.app
        colors=dict(idle=T.MINT,blink="#d7b1ff",nod="#ffcf93",shake="#9ecaff",talk="#ffa6c5")
        for i,card in enumerate(self.cards):
            card.setVisible(i<len(self.order))
            if i<len(self.order):
                key=self.order[i]
                name,desc,_=CLIPS[key]
                card.fill(name,desc,f"{a.available[key]:g}초 "+("✓" if key==a.clip else "▶"),T.tint(colors[key]),key==a.clip)
        self.empty.setVisible(not self.order)

    def update(self,valid):
        a=self.app
        key=(a.completed,valid,tuple(a.available.items()))
        if key!=self.cache:
            self.cache=key
            self.order=list(a.available) if valid else []
            self.prompted=None
            self.tell("예시   2초 동안 고개를 두 번 끄덕여 줘")
        enabled=bool(valid and self.order and not a.job)
        for widget in (self.entry,self.search_btn,*self.cards):
            widget.setEnabled(enabled)
        for widget in (self.apply,self.seconds,self.repeat):
            widget.setEnabled(bool(a.frames and not a.job))
        self.library.setEnabled(bool(valid and not a.job))
        self.draw()

    def select(self,i):
        if i<len(self.order) and not self.app.job:
            self.prompted=None
            self.app.show_clip(self.order[i])

    def search(self):
        a=self.app
        if a.job or not self.order or self.pending:
            return
        text=self.entry.text().strip()
        try:
            self.play_choice(*choose(text,a.available))
        except ValueError as exc:
            if not (text and a.configs.get("selector_port") and "일치하는" in str(exc)):
                self.tell(str(exc),"warn")
                return
            from concurrent.futures import ThreadPoolExecutor
            pool=ThreadPoolExecutor(1)
            version=a.version
            task=pool.submit(local_choice,text,a.available,a.configs["selector_port"])
            pool.shutdown(wait=False)
            self.pending=True
            self.tell("로컬 AI가 원본 모션을 찾고 있어요…","accent")
            def check():
                if a.gallery is not self:
                    return  # The window was rebuilt in another language.
                if not task.done():
                    a.after(120,check)
                    return
                self.pending=False
                if version!=a.version or a.job or self.entry.text().strip()!=text:
                    return
                try:
                    choice=task.result()
                except ValueError as error:
                    self.tell(str(error),"warn")
                except Exception:
                    self.tell("로컬 AI 서버와 포트를 확인하세요.","warn")
                else:
                    self.play_choice(*choice)
            a.after(120,check)

    def play_choice(self,key,seconds,repeat):
        self.prompted=(key,seconds,repeat)
        self.tell(f"{CLIPS[key][0]}   ·   {seconds:g}초 × {repeat}회","mint")
        self.app.show_clip(key)

    def loaded(self,key,length):
        settings=self.prompted
        if settings and settings[0]==key:
            _,length,count=settings
        else:
            count=1
        self.prompted=None
        self.seconds.setValue(length)
        self.repeat.setValue(count)
        self.app.duration=max(.05,round(length,2))
        self.app.repeat=count

    def timing(self):
        a=self.app
        if not a.frames:
            return False
        for item in (self.seconds,self.repeat):
            item.interpretText()
        a.duration=self.seconds.value()
        a.repeat=self.repeat.value()
        self.tell(f"한 번 {a.duration:g}초  ×  {a.repeat}회   ·   총 {a.duration*a.repeat:g}초" if a.repeat else
                  f"한 번 {a.duration:g}초   ·   계속 반복","mint")
        if a.play:
            a.preview()
        a.phase=0
        a.preview()
        return True
