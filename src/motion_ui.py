# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Choose which parts stay fixed and which parts move, with the result playing live."""
from concurrent.futures import ThreadPoolExecutor
from copy import copy, deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PIL import Image
from PySide6 import QtCore, QtGui, QtWidgets as Q
from PySide6.QtCore import Qt

from activity import Activity, stop_job
import engine
import panels as mb
import part_motion as pm
import themes as T
from language import tr
from workspace import Dial, Rows, Slider, View, box, button, label, line_pen, pixmap, row, scrolled, spin

COLORS=("#8b88a3","#58d8ee","#f5ac67","#c3a4ff","#93eabe")
BASE=engine.BASE.parent/"part-motions"


def open_page(app):
    if app.job or app.saving:
        app.note("진행 중인 작업이 끝나면 파츠 모션을 만들 수 있어요.")
        return
    if len(app.parts)<2:
        choice=mb.ask("파츠가 필요해요","고정할 곳과 움직일 곳을 고르려면 그림을 먼저 파츠로 나눠야 해요.",
                      [("AI로 자동 분리","ai"),("직접 영역 나누기","hand"),("취소",None)],app)
        if choice=="ai":
            app.review_input(parts_only=True)
        elif choice=="hand":
            from part_editor import open_editor
            edit_then_return(app,lambda:open_editor(app))
        return
    Page(app)


def edit_then_return(app,action):
    """Run an editor tool, then come back with the choices of every part that is left."""
    before=list(app.parts)
    source=app.part
    def back():
        if app.job or app.saving or app.quitting or app.tool_pages or len(app.parts)<2:
            return
        saved=app.motion_setup
        if saved:
            old=saved["cfg"]["assign"]
            images={id(p.image):g for p,g in zip(before,old)}
            names={p.name:g for p,g in zip(before,old)}
            # A piece cut out of a part starts with the motion of that part.
            parent=images[id(source.image)]
            saved["names"]=[p.name for p in app.parts]
            saved["cfg"]["assign"]=[images.get(id(p.image),names.get(p.name,parent)) for p in app.parts]
        Page(app)
    action()
    tool=mb.active(app)
    if tool is None:
        back()
    else:
        tool.done=back


class PartRows(Rows):
    """Click a part to add it to the current motion, click again to fix it."""
    def choose(self,x,y):
        i=self.at(y)
        if i is None:
            return
        if x>=self.width()-34:
            self.owner.edit_menu(i,self.mapToGlobal(QtCore.QPoint(int(x),int(y))))
        else:
            self.owner.assign(i)

    def contextMenuEvent(self,event):
        i=self.at(event.pos().y())
        if i is not None:
            self.owner.edit_menu(i,event.globalPos())

    def double(self,x,y):
        self.choose(x,y)

    def paintEvent(self,event):
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        w=self.width()
        name=QtGui.QFont(self.font())
        name.setPixelSize(13)
        small=QtGui.QFont(self.font())
        small.setPixelSize(11)
        small.setBold(True)
        page=self.owner
        for n,part in enumerate(reversed(self.app.parts)):
            y=n*self.HEIGHT
            if not event.rect().intersects(QtCore.QRect(0,y,w,self.HEIGHT)):
                continue
            group=page.cfg["assign"][len(self.app.parts)-1-n]
            color=QtGui.QColor(T.tint(COLORS[group]))
            if group==page.current:
                p.fillRect(0,y,w,44,QtGui.QColor(T.SELECT))
            p.fillRect(0,y,3,44,color if group else QtGui.QColor(T.SOFT))
            image=self.thumbnail(part)
            size=image.deviceIndependentSize()
            p.drawPixmap(QtCore.QPointF(25-size.width()/2,y+22-size.height()/2),image)
            room=w-49-36
            p.setFont(small)
            p.setPen(color)
            p.drawText(QtCore.QRect(49,y+23,room,18),Qt.AlignmentFlag.AlignVCenter,tr(f"움직임 {group}" if group else "고정"))
            p.setPen(QtGui.QColor(T.DIM))
            p.drawText(QtCore.QRect(w-36,y,32,44),Qt.AlignmentFlag.AlignCenter,tr("편집"))
            p.setFont(name)
            p.setPen(QtGui.QColor(T.FG if part.visible else T.DIM))
            text=QtGui.QFontMetrics(name).elidedText(part.name+("" if part.visible else tr(" (숨김)")),Qt.TextElideMode.ElideRight,room)
            p.drawText(QtCore.QRect(49,y+3,room,21),Qt.AlignmentFlag.AlignVCenter,text)
        p.end()


class Page:
    def __init__(self,app):
        self.app=app
        self.names=[p.name for p in app.parts]
        self.parts=[copy(p) for p in app.parts]
        self.cfg=pm.settings(len(self.parts))
        self.current=1
        self.past=[]
        self.cache={}
        self.scene=self.photo=self.error=None
        self.busy=self.picking=self.dragging=False
        self.phase=0.
        self.playing=True
        self.since=time.monotonic()
        self.origin=(0.,0.)
        self.zoom=1.
        app.edit_view()
        w=self.win=mb.docked(app,"파츠 모션",self.close,listing=True)
        w.motion_page=self
        w.shortcuts.update({"Escape":self.escape,"Ctrl+z":self.undo,"Space":self.toggle})

        c=w.listing.column
        self.total=label("","accent")
        row(c,label("파츠",big=True),None,self.total)
        c.addWidget(label("파츠를 누르면 오른쪽에서 고른 움직임에 들어가고, 다시 누르면 고정됩니다.","dim",wrap=True))
        self.rows=PartRows(app,self)
        self.rows.setMinimumHeight(len(self.parts)*Rows.HEIGHT)
        self.list=scrolled(self.rows)
        c.addWidget(self.list,1)
        self.advice=button("추천 배치",self.recommend)
        self.freeze=button("모두 고정",self.fix_all)
        row(c,(self.advice,1),(self.freeze,1))

        self.summary=label("","dim",elide=True)
        row(w.top.column,(self.summary,1))
        self.view=View(self.paint,self.fit)
        left=Qt.MouseButton.LeftButton
        self.view.press[left]=self.pressed
        self.view.drag[left]=self.dragged
        self.view.release=self.released
        w.mount(self.view)
        self.activity=Activity(app,self.view)
        self.play=button("Ⅱ 정지",self.toggle)
        self.slider=Slider()
        self.slider.setRange(0,1000)
        self.slider.valueChanged.connect(self.seek)
        self.clock=label("","dim")
        row(w.bottom.column,self.play,(self.slider,1),self.clock,spacing=10)

        side=w.side.column
        self.finish=button("모션 완성하기",self.render,True)
        side.addWidget(self.finish)
        panel=self.panel=box("panel",(0,4,6,0),8)
        side.addWidget(scrolled(panel),1)
        c=panel.column
        c.addWidget(label("움직임 선택",big=True))
        self.chips=[]
        for i in range(1,pm.GROUPS+1):
            chip=button(str(i),lambda i=i:self.choose(i))
            chip.setStyleSheet(f"color:{T.tint(COLORS[i])}")
            chip.setToolTip(f"움직임 {i} 설정 · 이 상태에서 파츠를 누르면 움직임 {i}에 들어갑니다.")
            self.chips.append(chip)
        row(c,*[(chip,1) for chip in self.chips])
        self.members=label("","dim",wrap=True)
        c.addWidget(self.members)
        self.kind=self.combo(list(pm.KINDS.items()),lambda v:self.change(kind=v))
        self.follow=self.combo([],lambda v:self.change(follow=v))
        grid=Q.QGridLayout()
        grid.setSpacing(8)
        for i,(title,item) in enumerate((("동작",self.kind),("함께 따라가기",self.follow))):
            grid.addWidget(label(title,"dim"),i,0)
            grid.addWidget(item,i,1)
        grid.setColumnStretch(1,1)
        c.addLayout(grid)
        self.dials={}
        for key,title,suffix,step in (("strength","세기","%",1),("cycles","한 번 재생하는 동안 횟수","회",1),
                                      ("delay","시작 시점 늦추기","%",5),("soft","이어진 곳 부드럽게","%",5)):
            dial=self.dials[key]=Dial(title,*pm.LIMITS[key],pm.LIMITS[key][0],step,suffix)
            dial.changed.connect(lambda v,k=key:self.change(**{k:int(v)}))
            c.addWidget(dial)
        self.pin=button("중심 찍기",self.pick)
        self.pin.setToolTip("움직이지 않고 붙어 있을 자리입니다. 미리보기의 동그라미를 끌어도 됩니다.")
        self.unpin=button("중심 자동",lambda:self.change(pivot=None))
        row(c,(self.pin,1),(self.unpin,1))
        c.addSpacing(6)
        c.addWidget(label("전체",big=True))
        self.seconds=spin(3.,.5,20,.5,1)
        self.seconds.wheelEvent=lambda event:event.ignore()
        self.seconds.valueChanged.connect(self.set_seconds)
        row(c,label("길이 (초)","dim"),(self.seconds,1),spacing=12)
        self.open_btn,self.save_btn=button("설정 열기",self.load),button("설정 저장",self.save)
        row(c,(self.open_btn,1),(self.save_btn,1))
        c.addStretch(1)

        self.pool=ThreadPoolExecutor(1)
        self.sealing=self.pool.submit(pm.prepare,app.size,[copy(p) for p in app.parts])
        self.pool.shutdown(wait=False)
        saved=app.motion_setup
        if saved:
            try:
                self.cfg=pm.match(saved,self.names)
            except ValueError:
                saved=None
        self.refresh()
        self.say("이전 설정을 이어서 편집합니다." if saved and any(self.cfg["assign"]) else
                 "움직일 파츠를 고르세요. 모르겠으면 추천 배치를 누른 뒤 바꿔도 됩니다.")
        self.tick()

    def combo(self,items,action):
        item=Q.QComboBox()
        for key,title in items:
            item.addItem(tr(title),key)
        item.setMinimumHeight(28)
        item.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        item.wheelEvent=lambda event:event.ignore()
        item.activated.connect(lambda index:action(item.itemData(index)))
        return item

    def say(self,text):
        self.win.status.setText(text)

    # ------------------------------------------------------------ settings

    @property
    def group(self):
        return self.cfg["groups"][self.current-1]

    def remember(self,key=None):
        """One undo step per control, even while a slider moves."""
        if key is None or key!=getattr(self,"last",None):
            self.past.append(deepcopy(self.cfg))
            self.past=self.past[-60:]
        self.last=key

    def undo(self):
        if self.busy:
            return
        if not self.past:
            self.say("되돌릴 변경이 없습니다.")
            return
        self.cfg=self.past.pop()
        self.last=None
        self.refresh()
        self.say("직전 변경을 되돌렸습니다.")

    def change(self,**values):
        if self.busy:
            return
        if all(self.group[k]==v for k,v in values.items()):
            return
        self.remember((self.current,*values))
        self.group.update(values)
        self.refresh()

    def set_seconds(self,value):
        if not self.busy and value!=self.cfg["seconds"]:
            self.remember("seconds")
            self.cfg["seconds"]=value
            self.since=time.monotonic()-self.phase*value
            self.refresh()

    def assign(self,index):
        if self.busy:
            return
        self.remember()
        before=self.cfg["assign"][index]
        self.cfg["assign"][index]=0 if before==self.current else self.current
        self.refresh()
        self.say(f"{self.names[index]} · "+("고정" if before==self.current else f"움직임 {self.current}"))

    def choose(self,index):
        self.current=index
        self.picking=False
        self.last=None
        self.refresh()

    def recommend(self):
        if self.busy:
            return
        self.remember()
        self.cfg=dict(pm.recommend(self.names),seconds=self.cfg["seconds"])
        if not any(self.cfg["assign"]):
            self.cfg=self.past.pop()
            self.say("파츠 이름으로는 추천할 수 없어요. 움직일 파츠를 직접 눌러 주세요.")
            return
        self.current=next(g for g in (1,2,3) if g in self.cfg["assign"])
        self.refresh()
        self.say("파츠 이름을 보고 머리, 머리카락, 몸을 나눴어요. 파츠를 눌러 바꿀 수 있습니다.")

    def fix_all(self):
        if not self.busy and any(self.cfg["assign"]):
            self.remember()
            self.cfg["assign"]=[0]*len(self.names)
            self.refresh()
            self.say("모든 파츠를 고정했습니다.")

    def refresh(self):
        moving=sum(v>0 for v in self.cfg["assign"])
        count=self.cfg["assign"].count(self.current)
        self.total.setText(f"{moving} / {len(self.names)} 움직임")
        self.summary.setText(f"고정 {len(self.names)-moving}개   ·   움직임 {moving}개")
        self.rows.update()
        for i,chip in enumerate(self.chips,1):
            chip.set(text=f"{i}  ({self.cfg['assign'].count(i)})",selected=i==self.current,enabled=not self.busy)
        self.members.setText(f"파츠 {count}개가 함께 움직입니다." if count else "아직 파츠가 없어요. 왼쪽 목록이나 그림에서 파츠를 누르세요.")
        g=self.group
        self.kind.setCurrentIndex(self.kind.findData(g["kind"]))
        self.follow.clear()
        self.follow.addItem(tr("없음"),0)
        for i in range(1,pm.GROUPS+1):
            # Two groups must not ride on each other.
            if self.current not in pm.chain(self.cfg,i):
                self.follow.addItem(tr(f"움직임 {i}"),i)
        self.follow.setCurrentIndex(max(0,self.follow.findData(g["follow"])))
        for key,dial in self.dials.items():
            dial.set(g[key])
        self.dials["soft"].setEnabled(g["kind"]!="sway")
        self.seconds.blockSignals(True)
        self.seconds.setValue(self.cfg["seconds"])
        self.seconds.blockSignals(False)
        self.pin.set(text="위치를 누르세요" if self.picking else "중심 찍기",selected=self.picking,enabled=count>0)
        self.unpin.setEnabled(bool(g["pivot"]))
        self.panel.setEnabled(not self.busy)
        self.rows.setEnabled(not self.busy)
        for widget in (self.advice,self.freeze,self.play,self.slider):
            widget.setEnabled(not self.busy)
        if not self.busy:
            self.finish.set(text="모션 완성하기",enabled=moving>0,action=self.render)
        self.scene=None
        self.draw()

    def edit_menu(self,index,at):
        if self.busy:
            return
        from part_editor import open_editor, open_merge
        app=self.app
        shown=app.parts[index].visible
        menu=self.menu=Q.QMenu(self.win)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        for title,action in (("영역 나누기 · 다듬기 (SAM, 올가미, 브러시)",lambda:open_editor(app)),
                             ("다른 파츠와 합치기",lambda:open_merge(app)),("이름 변경",app.rename),
                             ("숨기기" if shown else "다시 표시",app.toggle),("삭제",app.remove)):
            menu.addAction(tr(title),lambda *_,f=action:self.edit(index,f))
        menu.popup(at)

    def edit(self,index,action):
        """Leave for an editor tool. The page returns with the same motions."""
        if self.busy:
            return
        self.close()
        self.app.idx=index
        self.app.update_selection()
        edit_then_return(self.app,action)

    # ------------------------------------------------------------ preview

    def fit(self):
        self.scene=None
        self.draw()

    def build(self):
        ratio=self.view.devicePixelRatioF()
        w,h=self.app.size
        self.zoom=min((self.view.width()-38)/w,(self.view.height()-38)/h)
        if self.zoom<=0:
            return
        # The live picture stays small enough to keep playing. The saved one is larger.
        scale=min(1.,self.zoom*ratio,720/max(w,h))
        self.scene=pm.Scene(self.app.size,self.parts,self.cfg,scale,self.cache)
        self.origin=(self.view.width()-w*self.zoom)/2,(self.view.height()-h*self.zoom)/2
        self.back=None
        if self.app.plate is not None:
            self.back=self.app.plate.resize(self.scene.size,Image.Resampling.BILINEAR)

    def draw(self):
        if self.scene is None:
            self.build()
        if self.scene is None:
            return
        image=self.scene.frame(self.phase)
        if self.back is not None:
            image=Image.alpha_composite(self.back,image)
        self.photo=pixmap(image)
        self.slider.blockSignals(True)
        self.slider.setValue(round(self.phase*1000))
        self.slider.blockSignals(False)
        self.clock.setText(f"{self.phase*self.cfg['seconds']:.1f} / {self.cfg['seconds']:g}초")
        self.view.update()

    def tick(self):
        started=time.monotonic()
        if self.sealing and self.sealing.done():
            task,self.sealing=self.sealing,None
            if not task.exception():
                self.parts=task.result()
                self.scene=None
                self.draw()
        if self.playing and not self.busy and any(self.cfg["assign"]):
            self.phase=(started-self.since)/self.cfg["seconds"]%1
            self.draw()
        self.win.after(max(8,45-round((time.monotonic()-started)*1000)),self.tick)

    def toggle(self):
        if self.busy:
            return
        self.playing=not self.playing
        self.since=time.monotonic()-self.phase*self.cfg["seconds"]
        self.play.setText("Ⅱ 정지" if self.playing else "▶ 재생")

    def seek(self,value):
        if self.playing:
            self.toggle()
        self.phase=value/1000
        self.draw()

    def screen(self,point):
        return QtCore.QPointF(self.origin[0]+point[0]*self.zoom,self.origin[1]+point[1]*self.zoom)

    def canvas(self,e):
        return (e.x-self.origin[0])/self.zoom,(e.y-self.origin[1])/self.zoom

    def joint(self):
        return self.scene.joints.get(self.current) if self.scene else None

    def paint(self,p):
        if self.photo is None:
            return
        w,h=self.app.size
        area=QtCore.QRectF(*self.origin,w*self.zoom,h*self.zoom)
        p.setPen(line_pen(T.DOT,1,[3,7]))
        p.drawRect(area)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(area,self.photo,QtCore.QRectF(self.photo.rect()))
        if self.busy:
            return
        color=T.tint(COLORS[self.current])
        if not self.playing:
            p.setPen(line_pen(color,1.3,[4,3]))
            for part,group in zip(self.app.parts,self.cfg["assign"]):
                if group==self.current and part.visible:
                    p.drawRect(QtCore.QRectF(self.screen((part.x,part.y)),
                                             QtCore.QSizeF(part.image.width*self.zoom,part.image.height*self.zoom)))
        joint=self.joint()
        if joint:
            at=self.screen(joint)
            p.setBrush(QtGui.QColor(T.PANEL))
            p.setPen(line_pen(color,2.5))
            p.drawEllipse(at,8,8)
            p.setBrush(QtGui.QColor(color))
            p.drawEllipse(at,2,2)

    def pick(self):
        self.picking=not self.picking
        self.refresh()
        if self.picking:
            self.say("붙어 있어야 할 자리를 미리보기에서 누르세요. Esc로 취소합니다.")

    def pressed(self,e):
        if self.busy or self.scene is None:
            return
        joint=self.joint()
        if self.picking:
            self.picking=False
            self.change(pivot=list(self.canvas(e)))
            self.refresh()
            self.say(f"움직임 {self.current}의 중심을 정했습니다.")
            return
        if joint and (self.screen(joint)-QtCore.QPointF(e.x,e.y)).manhattanLength()<18:
            self.dragging=True
            self.last=None
            return
        x,y=self.canvas(e)
        for i in reversed(range(len(self.app.parts))):
            part=self.app.parts[i]
            u,v=int(x-part.x),int(y-part.y)
            if (part.visible and part.opacity and x>=part.x and y>=part.y and u<part.image.width and v<part.image.height
                    and part.image.getpixel((u,v))[3]>32):
                self.assign(i)
                return

    def dragged(self,e):
        if self.dragging:
            self.change(pivot=list(self.canvas(e)))

    def released(self,e):
        self.dragging=False
        self.last=None

    # ------------------------------------------------------------ files

    def document(self):
        return dict(version=1,names=self.names,cfg=self.cfg)

    def save(self):
        path=mb.save_file(self.win,"파츠 모션 설정 저장",Path(self.app.folder)/"part-motion.json","파츠 모션",".json")
        if path:
            try:
                Path(path).write_text(json.dumps(self.document(),ensure_ascii=False,indent=2),"utf8")
            except OSError as exc:
                mb.showerror("저장하지 못했어요",str(exc),parent=self.win)
                return
            self.say("설정을 저장했습니다. · "+Path(path).name)

    def load(self,path=None):
        path=path or mb.open_file(self.win,"파츠 모션 설정 열기",self.app.folder,[("파츠 모션","*.json")])
        if not path:
            return
        try:
            cfg=pm.match(json.loads(Path(path).read_text("utf-8-sig")),self.names)
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            mb.showwarning("설정 파일 확인","파츠 모션 설정 파일이 아니거나 내용이 손상됐어요.",parent=self.win)
            return
        self.remember()
        self.cfg=cfg
        self.refresh()
        self.say("설정을 불러왔습니다. 이름이 같은 파츠에만 적용했어요.")

    def render(self):
        """Save full-size frames and the Live2D model in a worker."""
        app=self.app
        if self.busy or app.job or not any(self.cfg["assign"]):
            return
        self.seconds.interpretText()
        BASE.mkdir(parents=True,exist_ok=True)
        root=Path(tempfile.mkdtemp(dir=BASE,prefix="motion-"))
        app.write_file(root/"parts.lms",app.size,app.parts)
        if app.plate is not None:
            app.plate.save(root/"plate.png")
        (root/"scene.json").write_text(json.dumps(self.document(),ensure_ascii=False,indent=2),"utf8")
        with (root/"motion.log").open("wb") as log:
            app.job=subprocess.Popen([sys.executable,"-X","utf8",pm.__file__,root],cwd=root,
                creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log)
        self.busy=True
        self.picking=False
        app.update_tools()
        self.refresh()
        self.finish.set(text="작업 중단",enabled=True,action=lambda:stop_job(self.win,app.job,self.say))
        self.say("미리보기에서 본 움직임을 큰 크기로 저장하고 있어요.")
        self.activity.show("파츠 모션 제작","준비 중")
        def poll():
            code=app.job.poll()
            if code is None:
                try:
                    self.activity.show(self.activity.title,(root/"stage.txt").read_text("utf8"))
                except OSError:
                    pass
                self.win.after(200,poll)
                return
            stopped=getattr(app.job,"stop_requested",False)
            app.job=None
            app.update_tools()
            self.busy=False
            self.activity.hide()
            self.since=time.monotonic()-self.phase*self.cfg["seconds"]
            self.refresh()
            frames=sorted((root/"frames").glob("*.png"))
            if stopped:
                self.say("제작을 중단했어요. 설정은 그대로 있습니다.")
            elif code or not (root/"complete").is_file() or len(frames)<2:
                self.say("모션을 만들지 못했어요. · "+str(root/"motion.log"))
            else:
                self.close()
                app.use_scene(dict(version=app.version,root=root,frames=tuple(frames),fps=pm.FPS,
                                   seconds=self.cfg["seconds"],repeat=0))
                app.activity.celebrate("모션 완성")
        self.win.after(200,poll)

    def escape(self):
        if self.picking:
            self.pick()
            self.say("중심 찍기를 취소했습니다.")
        else:
            self.close()

    def close(self):
        if self.busy:
            self.say("진행 중인 작업은 작업 중단으로 멈출 수 있습니다.")
            return
        # The choices stay with the open picture. Nothing is lost by leaving.
        self.app.motion_setup=deepcopy(self.document())
        self.win.dismiss()
