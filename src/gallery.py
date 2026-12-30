# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Motion cards and playback settings for the PSD2Live library."""
import json
import time
from PySide6 import QtWidgets as Q
from PySide6.QtCore import Qt

import themes as T
import paths
from limbs import PERFORMANCE
from language import Raw,tr
from motion import CLIPS,own
from workspace import Button,box,button,label,mark,row,scrolled,spin


OWN=5  # Motions of one's own that show beside the preview.


class Card(Button):
    def __init__(self,action):
        super().__init__("",action)
        self.setMinimumHeight(34)
        line=Q.QHBoxLayout(self)
        line.setContentsMargins(12,0,10,0)
        self.title=label()
        self.title.setFixedWidth(82)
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


def playback_settings(folder):
    if not folder:
        return None,{}
    try:
        data=json.loads((folder/"playback.json").read_text("utf8"))
        saved={k:(length,n) for k,(length,n) in data["timings"].items()
               if k in CLIPS and type(length) in (int,float) and .2<=length<=60
               and type(n) is int and 0<=n<=20}
        last=data.get("last")
        return (last if isinstance(last,str) and last in CLIPS else None),saved
    except (OSError,ValueError,LookupError,TypeError,AttributeError):
        return None,{}


class Review:
    """Viewport in normalized image coordinates. Exports always use the full frames."""
    def __init__(self,app,parent):
        self.app=app
        self.bar=box()
        parent.addWidget(self.bar)
        self.bar.hide()
        self.count=label("","dim")
        self.ratio=label("","dim")
        self.ratio.setToolTip(tr("휠로 확대하고 드래그로 이동합니다."))
        self.back=button("‹",lambda:self.step(-1),small=True)
        self.next=button("›",lambda:self.step(1),small=True)
        for b,tip in ((self.back,"이전 프레임  ["),(self.next,"다음 프레임  ]")):
            b.setFixedWidth(30)
            b.setToolTip(tip)
            b.setAccessibleName(tr(tip))
            b.setAutoRepeat(True)
        self.focus={k:button(title,lambda k=k:self.focus_on(k),small=True)
                    for k,title in (("fit","전체"),("eyes","눈"),("mouth","입"),("hand","손"))}
        self.compare=button("첫 장 비교",small=True)
        self.compare.setToolTip("누르고 있는 동안 첫 프레임을 봅니다.")
        self.compare.pressed.connect(lambda:self.hold(True))
        self.compare.released.connect(lambda:self.hold(False))
        row(self.bar.column,self.back,self.next,self.count,None,self.ratio,*self.focus.values(),self.compare,spacing=4)
        self.reset()

    def reset(self):
        self.zoom=1.
        self.center=(.5,.5)
        self.mode="fit"
        self.anchor=None
        self.first=False
        self.targets={}
        self.cached=None

    def update(self):
        a=self.app
        self.bar.setVisible(bool(a.frames))
        if not a.frames:
            self.first=False
            self.compare.set(selected=False)
            self.anchor=self.cached=None
            return
        self.targets={}
        for i,p in enumerate(a.parts):
            if not p.visible or not p.opacity:
                continue
            name=p.name.strip().lower()
            for k,tokens in (("eyes",("irides","eyewhite","eyelash","눈동자","눈흰자")),
                             ("mouth",("mouth","입")),("hand",("handwear","forearm","손"))):
                if any(t in name for t in tokens):
                    self.targets.setdefault(k,[]).append(i)
        for k,b in self.focus.items():
            b.setVisible(k=="fit" or k in self.targets)
            b.set(selected=k==self.mode)

    def position(self):
        a=self.app
        return round((a.phase or 0)*(len(a.frames)-1))

    def timeline(self):
        n=len(self.app.frames)
        if n:
            i=0 if self.first else self.position()
            self.count.setText(f"{i+1} / {n}")
            self.ratio.setText(f"{self.zoom:.1f}×")
            self.back.setEnabled(i>0 and not self.first)
            self.next.setEnabled(i<n-1 and not self.first)

    def step(self,delta):
        a=self.app
        if len(a.frames)>1 and not self.first:
            a.seek((self.position()+delta)/(len(a.frames)-1))

    def hold(self,pressed):
        if not self.app.frames:
            return
        if pressed and self.app.play:
            self.app.preview()
        self.first=pressed
        self.compare.set(selected=pressed)
        self.app.draw()

    def focus_on(self,key):
        a=self.app
        if not a.frames:
            return
        if key=="fit":
            self.reset()
        else:
            ids=self.targets.get(key,[])
            if not ids:
                return
            # The small layer in front of the chin is the recovered fingertip.
            if key=="hand":
                ids=[min(ids,key=lambda i:a.parts[i].image.width*a.parts[i].image.height)]
            a.idx=ids[0]
            a.update_selection()
            parts=[a.parts[i] for i in ids]
            w,h=a.size
            x,y=min(p.x for p in parts)/w,min(p.y for p in parts)/h
            r,b=max(p.x+p.image.width for p in parts)/w,max(p.y+p.image.height for p in parts)/h
            self.place(min(5,1/max(.01,r-x+.18,b-y+.18)),(x+r)/2,(y+b)/2)
            self.mode=key
        self.update()
        a.draw()

    def place(self,zoom,x,y):
        self.zoom=max(1,min(8,zoom))
        edge=.5/self.zoom
        self.center=tuple(min(1-edge,max(edge,v)) for v in (x,y))
        self.mode="fit" if self.zoom==1 else None

    def wheel(self,e,delta):
        a=self.app
        x,y,w,h=a.sprite
        if not a.frames or not w or not h:
            return
        z=min(8,max(1,self.zoom*(1.25 if delta>0 else .8)))
        shift=1/self.zoom-1/z
        self.place(z,self.center[0]+((e.x-x)/w-.5)*shift,self.center[1]+((e.y-y)/h-.5)*shift)
        self.update()
        a.draw()

    def pan(self,e):
        x,y,center=self.anchor
        w,h=self.app.sprite[2:]
        if self.zoom>1 and w and h:
            if abs(x-e.x)+abs(y-e.y)<4:
                return
            self.place(self.zoom,center[0]+(x-e.x)/(w*self.zoom),center[1]+(y-e.y)/(h*self.zoom))
            self.update()
            self.app.draw()

    def bounds(self,size):
        x,y=self.center
        w,h=size
        span=.5/self.zoom
        return max(0,(x-span)*w),max(0,(y-span)*h),min(w,(x+span)*w),min(h,(y+span)*h)


class Gallery:
    def __init__(self,app,side):
        self.app=app
        self.order=[]
        self.cache=None
        self.timings={}
        app.preview_title=label("모션 고르기",big=True,elide=True)
        from motion_library import open_library
        self.library=button("모션 보관함",lambda:app.with_model(lambda:open_library(app)),small=True)
        row(side,(app.preview_title,1),self.library)
        self.upgrade=button("표정 모션 추가 · 새 모델로 저장",lambda:app.rig(clip="wink"),small=True)
        self.upgrade.hide()
        side.addWidget(self.upgrade)
        self.area=box(spacing=4)
        self.view=scrolled(self.area)
        side.addWidget(self.view)
        # What people made themselves comes first. The library has all of it.
        self.own=[]
        self.own_title=label("내가 만든 모션","dim")
        self.own_cards=[Card(lambda i=i:self.replay(i)) for i in range(OWN)]
        self.base_title=label("기본 모션","dim")
        self.cards=[Card(lambda i=i:self.select(i)) for i in range(len(CLIPS))]
        for card in (self.own_title,*self.own_cards,self.base_title,*self.cards):
            self.area.column.addWidget(card)
        self.empty=label("모델을 만들면 PSD2Live가 제공하는 동작을 여기서 고를 수 있어요.\n\n① 원하는 모션 선택\n② 길이와 반복 조절\n③ GIF 저장","dim",wrap=True)
        self.area.column.addWidget(self.empty)
        self.change=button("이 모션 편집",self.edit,small=True)
        side.addWidget(self.change)
        self.hint=label("","dim",wrap=True)
        side.addWidget(self.hint)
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
        self.hint.setVisible(bool(text))

    def draw(self):
        a=self.app
        colors=dict(idle=T.MINT,blink="#d7b1ff",nod="#ffcf93",shake="#9ecaff",talk="#ffa6c5",headtilt="#ffcf93",sway="#9ecaff",
                    idlecute=T.MINT,shy="#ffa6c5",wave="#d7b1ff",cheer="#ffcf93",crouch="#9ecaff",weightshift=T.MINT,legkick="#ffa6c5")
        for i,card in enumerate(self.cards):
            card.setVisible(i<len(self.order))
            if i<len(self.order):
                key=self.order[i]
                name,desc=CLIPS[key]
                card.fill(name,desc,f"{a.available[key]:g}초 "+("✓" if key==a.clip else "▶"),T.tint(colors.get(key,T.MINT)),key==a.clip)
        for i,card in enumerate(self.own_cards):
            card.setVisible(i<len(self.own))
            if i<len(self.own):
                m=self.own[i]
                active=a.clip=="custom" and a.custom_folder==m["folder"]
                card.fill(Raw(m["name"]),"음성 립싱크" if m["voice"] else Raw(time.strftime("%m.%d  %H:%M",time.localtime(m["made"]))),f"{m['seconds']:.1f}초 "+("✓" if active else "▶"),T.MINT,active)
        for heading in (self.own_title,self.base_title):
            heading.setVisible(bool(self.own))
        self.change.setVisible(a.clip=="custom" and (a.custom_folder/"keys.json").is_file())
        self.empty.setVisible(not self.order)
        # Eight cards at a time. The rest scrolls.
        total=len(self.order)+len(self.own)
        count=min(8,total)
        self.view.setFixedHeight(count*38+(46 if self.own else 0)+(12 if total>8 else 0) if count else self.empty.heightForWidth(max(200,self.view.width()))+8)

    def forget(self):
        """Look for motions of one's own again."""
        self.cache=None

    def replay(self,i):
        if i<len(self.own) and not self.app.job:
            from motion_library import play
            play(self.app,self.own[i]["folder"])

    def edit(self):
        from motion_studio import open_studio
        if self.app.clip=="custom":
            open_studio(self.app,self.app.custom_folder)

    def update(self,valid):
        a=self.app
        key=(a.completed,valid,tuple(a.available.items()))
        if key!=self.cache:
            self.cache=key
            self.last,self.timings=playback_settings(a.completed)
            self.order=list(a.available) if valid else []
            self.own=own(a.completed)[:OWN] if valid else []
            self.prompted=None
            self.tell("")
        enabled=bool(valid and self.order and not a.job)
        self.upgrade.setVisible(bool(valid and self.order and len(a.parts)>1 and not PERFORMANCE.keys()&a.available.keys()))
        self.upgrade.setEnabled(enabled)
        for widget in (*self.cards,*self.own_cards,self.change):
            widget.setEnabled(enabled)
        for widget in (self.apply,self.seconds,self.repeat):
            widget.setEnabled(bool(a.frames and not a.job))
        self.library.setEnabled(bool(valid and not a.job))
        self.draw()

    def select(self,i):
        if i<len(self.order) and not self.app.job:
            self.prompted=None
            self.app.show_clip(self.order[i])

    def loaded(self,key,length):
        settings=self.prompted
        if settings and settings[0]==key:
            _,length,count=settings
        elif key in self.timings:
            length,count=self.timings[key]
        else:
            count=1
        self.prompted=None
        self.seconds.setValue(length)
        self.repeat.setValue(count)
        self.app.duration=max(.05,round(length,2))
        self.app.repeat=count
        if key in self.order:
            self.view.ensureWidgetVisible(self.cards[self.order.index(key)],0,4)
            if self.last!=key:
                self.remember(key)

    def remember(self,key):
        folder=self.app.completed
        self.last=key
        if not folder:
            return
        try:
            if folder.resolve().parent!=(paths.ROOT/"results").resolve():
                return
            from PySide6.QtCore import QSaveFile,QIODevice
            file=QSaveFile(str(folder/"playback.json"))
            if file.open(QIODevice.OpenModeFlag.WriteOnly):
                file.write(json.dumps(dict(last=key,timings=self.timings)).encode())
                file.commit()
        except (OSError,RuntimeError):
            pass

    def timing(self):
        a=self.app
        if not a.frames:
            return False
        for item in (self.seconds,self.repeat):
            item.interpretText()
        a.duration=self.seconds.value()
        a.repeat=self.repeat.value()
        if a.clip in self.order:
            self.timings[a.clip]=(a.duration,a.repeat)
            self.remember(a.clip)
        self.tell(f"한 번 {a.duration:g}초  ×  {a.repeat}회   ·   총 {a.duration*a.repeat:g}초" if a.repeat else
                  f"한 번 {a.duration:g}초   ·   계속 반복","mint")
        if a.play:
            a.preview()
        a.phase=0
        a.preview()
        return True
