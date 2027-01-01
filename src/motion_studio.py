# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Make a motion by taking hold of the character. Every change becomes a pose on the timeline."""
from copy import deepcopy
import json
from math import atan2, cos, degrees, radians, sin
from pathlib import Path
import shutil
import tempfile
import time

from PySide6 import QtCore, QtGui, QtWidgets as Q
from PySide6.QtCore import Qt

from activity import Activity, Task
from animate import Drawer, deal, follow
import keyframes as kf
import layers
import limbs
import live
import motion
import motion_library
import panels as mb
import part_motion
import rigging
import seams
import themes as T
from language import Raw, tr
from workspace import (Button, Dial, Picture, Radios, View, box, button, check, entry, label, line_pen, pixmap, row,
                       scrolled, spin, stack)

# One dial for each thing that people want to move. Left and right go together where a face does so.
CONTROLS=(
    ("head","고개",(("고개 좌우",("AngleX",)),("고개 위아래",("AngleY",)),("고개 기울기",("AngleZ",)))),
    ("body","몸",(("몸 좌우",("BodyAngleX",)),("몸 위아래",("BodyAngleY",)),("몸 기울기",("BodyAngleZ",)),("숙이기",("BodyLean",)),
                 ("앉기",("SkelCrouch",)),("체중 옮기기",("SkelWeight",)),("뛰기",("SkelHop",)))),
    ("eyes","눈과 눈썹",(("시선 좌우",("EyeBallX",)),("시선 위아래",("EyeBallY",)),("눈 뜨기",("EyeLOpen","EyeROpen")),
                     ("눈웃음",("EyeLSmile","EyeRSmile")),("눈썹 높이",("BrowLY","BrowRY")),("눈썹 기울기",("BrowLAngle","BrowRAngle")))),
    ("mouth","입과 볼",(("입 벌리기",("MouthOpenY",)),("입꼬리",("MouthForm",)),("볼 홍조",("Cheek",)),("볼 부풀리기",("CheekPuff",)),
                    ("얼굴 그늘",("Gloom",)))),
    ("arms","팔",(("오른팔 들기",("ArmRA",)),("오른팔 굽히기",("ArmRB",)),("오른손",("HandR",)),
                 ("왼팔 들기",("ArmLA",)),("왼팔 굽히기",("ArmLB",)),("왼손",("HandL",)))),
    ("legs","다리",(("오른다리 위쪽",("LegRA",)),("오른다리 아래쪽",("LegRB",)),("오른발",("FootR",)),
                  ("왼다리 위쪽",("LegLA",)),("왼다리 아래쪽",("LegLB",)),("왼발",("FootL",)),("무릎 모으기",("SkelKneesIn",)))),
)
# What can be taken hold of, the group of dials it opens, and the parameters that a double click resets.
SPOTS={
    "head":("고개   ·   끌어서 돌리기","head",("AngleX","AngleY","AngleZ")),
    "tilt":("고개 기울이기","head",("AngleZ",)),
    "eyes":("시선   ·   끌어서 옮기기","eyes",("EyeBallX","EyeBallY")),
    "mouth":("입   ·   아래로 벌리고 위로 웃기","mouth",("MouthOpenY","MouthForm")),
    "body":("몸   ·   끌어서 움직이기","body",("BodyAngleX","BodyAngleY","BodyAngleZ")),
    "right arm":("오른팔   ·   끌어서 들기","arms",("ArmRA","ArmRB","HandR")),
    "left arm":("왼팔   ·   끌어서 들기","arms",("ArmLA","ArmLB","HandL")),
}
SINGLE={"EyeLOpen":"왼눈 뜨기","EyeROpen":"오른눈 뜨기","EyeLSmile":"왼눈 웃기","EyeRSmile":"오른눈 웃기","BrowLY":"왼눈썹 높이",
        "BrowRY":"오른눈썹 높이","BrowLAngle":"왼눈썹 기울기","BrowRAngle":"오른눈썹 기울기","Breath":"호흡"}
GAP=.05  # Seconds that two poses keep between them.


def full(*names):
    return tuple("Param"+n for n in names)


def ask_length(seconds):
    return max(.4,min(kf.LONGEST,round(seconds,2)))


def open_studio(app,folder=None,start=None):
    """A new motion, the one that was left unfinished, or a saved one to change."""
    if app.job or app.saving:
        app.note("진행 중인 작업이 끝나면 모션을 편집할 수 있어요.")
        return
    if not app.completed or app.rig_version!=app.version:
        app.with_model(lambda:open_studio(app,folder,start))
        return
    if not app.rigger(lambda:open_studio(app,folder,start)):
        return
    source=limbs.project_for(app.completed)
    if not source.is_file():
        mb.showwarning("프로젝트 확인","원본 파일을 찾을 수 없어요.\n"+str(source),parent=app)
        return
    MotionPage(app,folder,start)


class Stage(View):
    """The character. Its own parts are the handles."""
    def __init__(self,page):
        super().__init__(page.paint,page.resized,Qt.CursorShape.ArrowCursor)
        self.page=page

    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.page.reset_spot(self.at(event))


class Strip(Q.QWidget):
    """The poses as small pictures on a line of time."""
    CARD=56
    LINE=74

    def __init__(self,page):
        super().__init__()
        self.page=page
        self.held=self.over=None
        self.setFixedHeight(100)
        self.setMouseTracking(True)
        self.setToolTip(tr("그림을 끌면 시간이 바뀝니다. 빈 곳을 두 번 누르면 자세가 추가됩니다."))

    def x(self,t):
        margin=self.CARD/2+4
        return margin+(self.width()-2*margin)*t/self.page.doc["length"]

    def time(self,x):
        margin=self.CARD/2+4
        return min(1.,max(0.,(x-margin)/max(1,self.width()-2*margin)))*self.page.doc["length"]

    def hit(self,x,y):
        """A pose, "end" for the end of the motion, or None."""
        if y>self.LINE+6:
            return None
        near=min(self.times(),key=lambda t:abs(x-self.x(t)))
        if abs(x-self.x(near))>self.CARD/2:
            return None
        return near if near in self.page.doc["keys"] else "end"

    def times(self):
        return sorted({*self.page.doc["keys"],self.page.doc["length"]})

    def widths(self):
        """Pictures that stand close together get narrower instead of covering each other."""
        times=self.times()
        gaps=[self.x(b)-self.x(a) for a,b in zip(times,times[1:])]
        return {t:max(12.,min(self.CARD,*(g-3 for g in gaps[max(0,i-1):i+1]))) for i,t in enumerate(times)}

    def leaveEvent(self,event):
        self.over=None
        self.update()

    def mousePressEvent(self,event):
        page=self.page
        if page.busy or not page.ready:
            return
        x,y=event.position().x(),event.position().y()
        what=self.hit(x,y)
        if event.button()==Qt.MouseButton.RightButton:
            if what not in (None,"end"):
                page.go(what)
                page.pose_menu(event.globalPosition().toPoint())
            return
        if event.button()!=Qt.MouseButton.LeftButton:
            return
        self.held=dict(what=what,x=x,length=page.doc["length"],start=what,moved=False,tag=object())
        if what is None:
            page.go(self.time(x))
        elif what!="end":
            page.go(what)

    def mouseMoveEvent(self,event):
        x,y=event.position().x(),event.position().y()
        held=self.held
        if not held or not event.buttons() & Qt.MouseButton.LeftButton:
            what=self.hit(x,y) if self.page.ready else None
            if what!=self.over:
                self.over=what
                self.update()
            self.setCursor(Qt.CursorShape.SizeHorCursor if what=="end" else Qt.CursorShape.ArrowCursor if what is None else
                           Qt.CursorShape.PointingHandCursor)
            return
        if held["what"] is None:
            self.page.go(self.time(x))
            return
        if not held["moved"] and abs(x-held["x"])<4:
            return
        held["moved"]=True
        self.over=None
        seconds=(x-held["x"])*held["length"]/max(1,self.width()-self.CARD-8)
        if held["what"]=="end":
            self.page.set_length(held["length"]+seconds,held["tag"])
        else:
            held["what"]=self.page.move_pose(held["what"],held["start"]+seconds,held["tag"])

    def mouseReleaseEvent(self,event):
        self.held=None

    def mouseDoubleClickEvent(self,event):
        page=self.page
        if (event.button()==Qt.MouseButton.LeftButton and page.ready and not page.busy
                and self.hit(event.position().x(),event.position().y()) is None):
            page.go(self.time(event.position().x()))
            page.change({})

    def paintEvent(self,event):
        page=self.page
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        length=page.doc["length"]
        a,b=self.x(0),self.x(length)
        p.setPen(line_pen(T.SOFT,4))
        p.drawLine(QtCore.QPointF(a,self.LINE),QtCore.QPointF(b,self.LINE))
        small=QtGui.QFont(self.font())
        small.setPixelSize(10)
        p.setFont(small)
        step=next(s for s in (.5,1,2,5,10,20) if (b-a)*s/length>=34)
        for i in range(int(length/step+1e-6)+1):
            x=self.x(i*step)
            p.setPen(line_pen(T.DOT))
            p.drawLine(QtCore.QPointF(x,self.LINE+4),QtCore.QPointF(x,self.LINE+8))
            p.setPen(QtGui.QColor(T.DIM))
            p.drawText(QtCore.QRectF(x-20,self.LINE+9,40,14),Qt.AlignmentFlag.AlignCenter,f"{i*step:g}")
        if not page.ready:
            p.end()
            return
        chosen=page.selected()
        widths=self.widths()
        if length not in page.doc["keys"]:
            # Where the motion ends. It shows the first pose again, or the last one that is held.
            p.setOpacity(.42)
            self.card(p,length,page.card(0. if page.doc["loop"] else max(page.doc["keys"])),False,widths[length])
            p.setOpacity(1)
            p.setPen(QtGui.QColor(T.FG))
            name=QtGui.QFont(self.font())
            name.setPixelSize(17)
            name.setBold(True)
            p.setFont(name)
            p.drawText(QtCore.QRectF(b-self.CARD/2,4,self.CARD,self.CARD),Qt.AlignmentFlag.AlignCenter,"↻" if page.doc["loop"] else "■")
        # The chosen pose and the one under the pointer lie on top in full.
        for t in sorted(page.doc["keys"],key=lambda t:(t==self.over,t==chosen,t)):
            self.card(p,t,page.card(t),t==chosen,self.CARD if t in (chosen,self.over) else widths[t])
        x=self.x(min(page.at,length))
        p.setPen(line_pen(T.MINT,2))
        p.drawLine(QtCore.QPointF(x,1),QtCore.QPointF(x,self.LINE+5))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(T.MINT))
        p.drawEllipse(QtCore.QPointF(x,self.LINE),5,5)
        p.end()

    def card(self,p,t,image,chosen,width):
        x=self.x(t)
        area=QtCore.QRectF(x-width/2,4,width,self.CARD)
        p.setPen(line_pen(T.ACC if chosen else T.DOT,2.4 if chosen else 1))
        p.setBrush(QtGui.QColor(T.SELECT if chosen else T.PANEL))
        p.drawRoundedRect(area,7,7)
        if image is not None:
            size=image.size().scaled(self.CARD-6,self.CARD-6,Qt.AspectRatioMode.KeepAspectRatio)
            target=QtCore.QRectF(0,0,size.width(),size.height())
            target.moveCenter(area.center())
            p.save()
            p.setClipRect(area.adjusted(2,2,-2,-2))
            p.drawImage(target,image)
            p.restore()
        p.setPen(line_pen(T.ACC if chosen else T.DIM,1.2))
        p.drawLine(QtCore.QPointF(x,area.bottom()),QtCore.QPointF(x,self.LINE))
        p.setBrush(QtGui.QColor(T.ACC if chosen else T.PANEL))
        p.drawEllipse(QtCore.QPointF(x,self.LINE),3.5,3.5)


class Heading(Button):
    """Its arrow turns down when the part below it opens."""
    indent=16
    opened=False

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.translate(12,self.height()/2)
        p.rotate(90*follow(self,"opened",self.opened,.22))
        p.setPen(line_pen(T.FG if self.isEnabled() else T.OFF,1.8))
        p.drawPolyline([QtCore.QPointF(x,y) for x,y in ((-1.8,-3.6),(1.8,0),(-1.8,3.6))])
        p.end()


class Fold(Q.QWidget):
    """A heading that opens and closes what is below it."""
    def __init__(self,title,shown=False):
        super().__init__()
        column=Q.QVBoxLayout(self)
        column.setContentsMargins(0,0,0,0)
        column.setSpacing(0)
        self.head=Heading(title,lambda:self.open(not self.shown),small=True)
        self.head.setProperty("left",True)
        column.addWidget(self.head)
        self.body=box(spacing=6,margins=(4,6,0,4))
        self.drawer=Drawer(self.body,shown)
        column.addWidget(self.drawer)
        self.head.opened=shown

    @property
    def shown(self):
        return self.drawer.shown

    def open(self,shown=True):
        self.head.opened=shown
        self.head.update()
        self.drawer.open(shown)


class MotionPage:
    def __init__(self,app,folder=None,start=None):
        self.app=app
        self.folder=folder
        self.start=start
        self.doc=kf.fresh()
        self.params={}
        self.ready=self.busy=self.playing=self.fresh_model=False
        self.at=.7
        self.past,self.future=[],[]
        self.last=None
        self.serial=self.kept=0  # Counts changes, and those that are on disk.
        self.begun=self.worked=False  # Worked on: more than a ready motion that nobody changed.
        self.place=None  # The file of this motion while it is unfinished.
        self.named=False
        self.copied=None
        self.pictures={}
        self.cards={}
        self.docs={}  # Motions to start from.
        self.shot=None  # The large picture and the area of the canvas it shows.
        self.film=self.filming=self.path=None
        self.spots={}
        self.hot=self.grab=None
        w,h=app.size
        self.window=self.whole=(0.,0.,float(w),float(h))
        app.edit_view()
        page=self.win=mb.docked(app,"모션 만들기",self.close,listing=True)
        page.studio=self
        page.shortcuts.update({"Escape":self.close,"Space":self.toggle,"Ctrl+z":self.undo,"Ctrl+y":self.redo,"Ctrl+Shift+z":self.redo,
            "Delete":self.remove,"Ctrl+c":self.copy,"Ctrl+v":self.paste,"Ctrl+s":self.save,"[":lambda:self.step(-1),"]":lambda:self.step(1)})
        self.build(page)
        self.sharp=QtCore.QTimer(page)
        self.sharp.setSingleShot(True)
        self.sharp.timeout.connect(lambda:self.look(False))
        self.ahead=QtCore.QTimer(page)
        self.ahead.setSingleShot(True)
        self.ahead.timeout.connect(self.shoot)
        self.keeper=QtCore.QTimer(page)
        self.keeper.setSingleShot(True)
        self.keeper.timeout.connect(self.keep)
        self.clock=QtCore.QTimer(page)
        self.clock.setInterval(33)
        self.clock.timeout.connect(self.tick)
        self.load_model()

    # ------------------------------------------------------------ widgets

    def build(self,page):
        c=page.listing.column
        c.addWidget(label("시작 모션",big=True))
        c.addWidget(label("하나를 고르면 바로 움직입니다. 그대로 저장하거나 자세를 바꾸세요.","dim",wrap=True))
        self.shelf=box("panel",(0,0,4,0))
        self.tiles={}
        self.grid=Q.QGridLayout()
        self.grid.setSpacing(6)
        self.shelf.column.addLayout(self.grid)
        self.shelf.column.addStretch(1)
        c.addWidget(scrolled(self.shelf),1)

        self.hint=label("캐릭터를 직접 끌어 자세를 바꾸세요. 두 번 누르면 원래대로 돌아갑니다.","dim",elide=True)
        self.zooms=[button("전체",lambda:self.look_at("whole"),small=True),button("얼굴 크게",lambda:self.look_at("face"),small=True)]
        self.zooms[0].setToolTip("휠로 확대하고 오른쪽 버튼으로 끌어 옮깁니다.")
        row(page.top.column,(self.hint,1),*self.zooms)
        self.view=Stage(self)
        left,right=Qt.MouseButton.LeftButton,Qt.MouseButton.RightButton
        self.view.press.update({left:self.pressed,right:self.pan_start})
        self.view.drag.update({left:self.dragged,right:self.pan})
        self.view.release=self.released
        self.view.hover=self.hovered
        self.view.leave=lambda:self.point(None)
        self.view.wheel=self.wheel
        page.mount(self.view)
        self.activity=Activity(self.app,self.view,self.stop,self.stoppable)
        page.bottom.setFixedHeight(142)
        self.play=button("▶ 재생",self.toggle,True)
        self.time=label("","dim",elide=True)
        self.adder=button("＋ 다음 자세",self.add)
        self.adder.setToolTip("지금 자세를 이어받은 새 자세를 뒤에 넣습니다.")
        self.twin=button("복제",self.copy_after)
        self.bin=button("삭제",self.remove)
        self.bin.setToolTip("고른 자세 삭제   Delete")
        self.length=spin(1.6,.4,kf.LONGEST,.1,2)
        self.length.wheelEvent=lambda event:event.ignore()
        self.length.setMaximumWidth(84)
        self.length.valueChanged.connect(lambda v:self.set_length(v,"length"))
        row(page.bottom.column,self.play,(self.time,1),self.adder,self.twin,self.bin)
        for item in (self.play,self.adder,self.twin,self.bin):
            item.ensurePolished()
            item.setMinimumWidth(item.sizeHint().width()+4*(item is self.play))  # In a small window the time gives way.
        self.strip=Strip(self)
        page.bottom.column.addWidget(self.strip)

        side=page.side.column
        self.name=entry("","모션 이름")
        self.name.setMaxLength(64)
        self.name.textEdited.connect(self.renamed)
        self.name.returnPressed.connect(page.setFocus)
        self.saver=button("저장하고 재생",self.save,True)
        self.saver.setToolTip("저장   Ctrl+S")
        self.other=button("새 모션으로 저장",lambda:self.save(True))
        self.other.setVisible(bool(self.folder))
        stack(side,self.name,self.saver,self.other)
        panel=self.panel=box("panel",(0,4,6,0),8)
        side.addWidget(scrolled(panel),1)
        c=panel.column
        c.addWidget(label("표정",big=True))
        faces=Q.QGridLayout()
        faces.setSpacing(5)
        self.faces={}
        for i,(key,(title,_)) in enumerate(kf.FACES.items()):
            self.faces[key]=button(title,lambda k=key:self.face(k),small=True)
            faces.addWidget(self.faces[key],i//3,i%3)
        for i in range(3):
            faces.setColumnStretch(i,1)
        c.addLayout(faces)
        c.addSpacing(4)
        self.folds={}
        self.dials={}
        for key,title,rows in CONTROLS:
            fold=self.folds[key]=Fold(title,key=="head")
            for caption,names in rows:
                names=full(*names)
                dial=Dial(caption,-100,100,0,1,"%")
                dial.changed.connect(lambda v,n=names:self.turn(n,v))
                self.dials[names]=dial
                fold.body.column.addWidget(dial)
            c.addWidget(fold)
        c.addWidget(label("전체 다듬기",big=True))
        grid=Q.QGridLayout()
        grid.setSpacing(6)
        for i,(title,action) in enumerate((("더 작게",lambda:self.whole_motion(kf.louder(self.doc,self.params,.8))),
                                           ("더 크게",lambda:self.whole_motion(kf.louder(self.doc,self.params,1.25))),
                                           ("더 느리게",lambda:self.whole_motion(kf.paced(self.doc,1.25))),
                                           ("더 빠르게",lambda:self.whole_motion(kf.paced(self.doc,.8))))):
            grid.addWidget(button(title,action),i//2,i%2)
        c.addLayout(grid)
        self.when=spin(0.,0,kf.LONGEST,.1,2)
        self.when.wheelEvent=lambda event:event.ignore()
        self.when.setMaximumWidth(84)
        self.when.setKeyboardTracking(False)  # Only the finished number counts.
        self.when.setToolTip(tr("아래에서 고른 자세가 나오는 시간입니다. 앞뒤 자세 사이에서 바꿀 수 있어요."))
        self.when.valueChanged.connect(self.retime)
        row(c,label("고른 자세의 시간(초)","dim"),None,self.when)
        row(c,label("길이(초)","dim"),None,self.length)
        self.loop=check("끝나면 처음 자세로 이어지기",True,lambda:self.option("loop",self.loop.isChecked()))
        self.life=check("숨쉬기와 눈 깜빡임 자동",True,lambda:self.option("life",self.life.isChecked()))
        self.life.setToolTip(tr("재생하고 저장할 때 숨쉬기, 눈 깜빡임, 고개를 따라가는 몸의 움직임을 더합니다."))
        stack(c,self.loop,self.life)
        self.build_details(c)
        c.addStretch(1)
        self.enable()

    def build_details(self,c):
        """What few people need."""
        fold=self.folds["more"]=Fold("고급")
        c.addWidget(fold)
        c=fold.body.column
        self.curve=Radios([("natural","자연스럽게"),("smooth","자세마다 멈춤"),("linear","일정한 속도"),("hold","뚝뚝 끊어서")],"natural",
                          lambda:self.option("curve",self.curve.get()))
        c.addWidget(label("자세 사이 움직임","dim"))
        grid=Q.QGridLayout()
        for i,item in enumerate(self.curve.items.values()):
            grid.addWidget(item,i//2,i%2)
        c.addLayout(grid)
        self.fps=spin(24,1,60)
        self.fps.wheelEvent=lambda event:event.ignore()
        self.fps.valueChanged.connect(lambda v:self.option("fps",v))
        row(c,label("저장할 때 1초 프레임 수","dim"),(self.fps,1))
        c.addWidget(label("모든 파라미터","dim"))
        self.search=entry("","파라미터 검색")
        self.search.textChanged.connect(self.list_parameters)
        self.names=Q.QListWidget()
        self.names.setFrameShape(Q.QFrame.Shape.NoFrame)
        self.names.setUniformItemSizes(True)
        self.names.setFixedHeight(150)
        self.names.currentItemChanged.connect(lambda *_:self.show_dials())
        self.single=Dial("",-100,100,0,1,"%")
        self.single.changed.connect(lambda v:self.turn((self.chosen(),),v))
        stack(c,self.search,self.names,self.single)
        row(c,(button("키 파일 열기",self.open_file),1),(button("키 파일 저장",self.save_file),1))

    def list_parameters(self):
        query=self.search.text().lower().strip()
        now=self.chosen()
        self.names.blockSignals(True)
        self.names.clear()
        titles={n:title for _,_,rows in CONTROLS for title,names in rows for n in full(*names) if len(names)==1}
        titles.update(("Param"+n,title) for n,title in SINGLE.items())
        for name,p in sorted(self.params.items(),key=lambda item:item[0] not in titles):
            text=(tr(titles[name])+"   ·   " if name in titles else "")+p["name"]
            if query in (text+name).lower():
                item=Q.QListWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole,name)
                self.names.addItem(item)
                if name==now:
                    self.names.setCurrentItem(item)
        if self.names.currentItem() is None:
            self.names.setCurrentRow(0)
        self.names.blockSignals(False)
        self.show_dials()

    def chosen(self):
        item=self.names.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def enable(self):
        on=self.ready and not self.busy
        for widget in (self.panel,self.shelf,self.strip,self.play,self.adder,self.twin,self.bin,self.length,self.name,self.saver,self.other,*self.zooms):
            widget.setEnabled(on)

    def say(self,text):
        self.win.status.setText(text)

    # ------------------------------------------------------------ the model

    def load_model(self):
        self.live=live.model(self.app,self)
        if self.live.params:
            self.model_ready()
            return
        self.rest_picture()
        self.say("캐릭터를 불러오고 있어요. 몇 초면 됩니다.")
        self.activity.show("모션 만들기","캐릭터를 불러오는 중")

    def rest_picture(self):
        """The character as it is drawn, until PSD2Live is ready."""
        if self.shot is None:
            w,h=self.app.size
            image=layers.render(self.app.size,self.app.parts,min(1.,720/max(w,h)),{})
            self.shot=pixmap(image).toImage(),self.whole

    def model_ready(self):
        self.activity.hide()
        self.params=self.live.params
        again=self.begun
        self.ready=True
        if not again:
            self.find_spots()
            self.fit_controls()
            try:
                self.first_motion()
            except ValueError as exc:
                self.close()
                mb.showwarning("모션 확인",str(exc),parent=self.app)
                return
            self.begun=True
        else:
            self.say("캐릭터를 다시 불러왔어요. 자세는 그대로 있습니다.")
        self.enable()
        self.fill_shelf()
        self.list_parameters()
        self.show_all()
        self.ahead.start(900)

    def model_failed(self,reason):
        self.activity.hide()
        if self.busy:
            return  # Whoever waits for the motion tells about it.
        self.filming=None
        self.ready=False
        self.pause()
        self.enable()
        self.say("캐릭터를 불러오지 못했어요. 만들던 모션은 보관했습니다.")
        self.keep()
        if mb.ask("캐릭터를 불러오지 못했어요",reason[:220],[("다시 시도",True),("닫기",False)],self.win,False):
            self.shot=None
            self.load_model()
        else:
            self.close()

    def first_motion(self):
        """What the page starts with. Unfinished work comes back, and another start leaves it alone."""
        root=self.app.completed
        waiting=[self.start] if isinstance(self.start,Path) and self.start.is_file() else motion.drafts(root) if self.start is None else []
        if self.folder:
            waiting=[self.draft()]
        for place in waiting:
            try:
                self.doc=kf.load(place,self.params)
                self.place=place
                self.named=self.worked=True
                self.at=0.
                self.serial+=1  # Not saved as a motion yet.
                self.kept=self.serial
                self.say("만들던 모션을 이어서 열었어요. 왼쪽에서 시작 모션을 골라도 이 모션은 보관됩니다." if not self.folder else
                         "바꾸던 내용을 이어서 열었어요. 저장하면 이 모션이 바뀝니다.")
                return
            except ValueError:
                pass
        self.place=motion.new_draft(root)
        if self.folder:
            path=next((self.folder/n for n in ("keys.json","take.json") if (self.folder/n).is_file()),None)
            if path is None:
                raise ValueError("자세 정보가 없는 모션이라 편집할 수 없어요.")
            self.doc=kf.load(path,self.params)
            self.doc["name"]=motion.title(self.folder) or self.doc["name"]
            self.named=True
            self.at=0.
            self.say("자세를 고르고 캐릭터를 끌어 바꾸세요. 저장하면 이 모션이 바뀝니다.")
            self.go_on()
        elif isinstance(self.start,Path) and self.start.is_dir():
            mine=self.start.parent==root
            self.doc=kf.load(next(self.start/n for n in ("keys.json","take.json") if (self.start/n).is_file()),self.params,mine)
            self.doc["name"]=self.fresh_name(Raw(motion.title(self.start) or self.doc["name"]))
            self.named=True
            self.at=0.
            self.serial+=1
            self.say("복제한 모션입니다. 바꾼 뒤 저장하면 원래 모션과 따로 보관됩니다." if mine else
                     "다른 작업의 모션을 가져왔어요. 이 캐릭터에 없는 움직임은 빠집니다. 저장하면 이 캐릭터의 모션이 됩니다.")
            self.go_on()
        elif self.start and not isinstance(self.start,Path):
            self.begin(self.start,False)
        else:
            self.doc["name"]=self.fresh_name("내 모션")
            self.say("왼쪽에서 모션을 고르거나 캐릭터를 바로 끌어 보세요.")

    def fresh_name(self,title):
        """A name that no other motion of this model has."""
        taken={m["name"] for m in motion.own(self.app.completed)}
        title,count=tr(title),2
        name=title
        while name in taken:
            name=f"{title} {count}"
            count+=1
        return name

    def hood(self):
        return layers.hooded(self.app.parts)

    def fit_controls(self):
        """Only what this character can do."""
        for names,dial in self.dials.items():
            known=[self.params[n] for n in names if n in self.params]
            dial.setVisible(bool(known))
            if known:
                dial.span(-100 if any(p["min"]<p["default"] for p in known) else 0,
                          100 if any(p["max"]>p["default"] for p in known) else 0,1,0)
        for key,_,rows in CONTROLS:
            self.folds[key].setVisible(any(n in self.params for _,names in rows for n in full(*names)))

    def fill_shelf(self):
        if self.tiles:
            return
        rows=[("blank","빈 모션")]
        for key in kf.STARTERS:
            if key in limbs.ARMS+limbs.LEGS and key not in self.app.available:
                continue
            self.docs[key]=kf.starter(key,self.params,self.hood())
            rows.append((key,motion.CLIPS[key][0]))
        self.docs["blank"]=kf.fresh()
        for i,(key,title) in enumerate(rows):
            tile=self.tiles[key]=Picture(title,lambda k=key:self.begin(k),102)
            tile.entered=lambda k=key:self.act(k)
            self.grid.addWidget(tile,i//2,i%2)
            self.live.small(("tile",key),kf.peak(self.docs[key],self.params),self.bust,176)
        deal(self.shelf.parentWidget(),self.tiles.values())

    def act(self,key):
        """Let the character in a small picture perform its motion."""
        tile,doc=self.tiles[key],self.docs[key]
        if key=="blank" or tile.frames or self.busy:
            return
        tile.frames=[None]*14
        for i in range(14):
            self.live.small(("reel",key,i),kf.pose_at(doc,self.params,doc["length"]*i/14),self.bust,176)

    def model_drew(self,key,image):
        kind=key[0]
        if kind=="stage":
            if not (self.playing and self.film_ready()):
                self.shot=image,key[1]
                self.view.update()
        elif kind=="pose":
            if len(self.pictures)>300:
                self.pictures.clear()
            self.pictures[key[1]]=image
            self.strip.update()
        elif kind=="tile" and key[1] in self.tiles:
            self.tiles[key[1]].show_picture(image)
        elif kind=="reel" and key[1] in self.tiles:
            tile=self.tiles[key[1]]
            tile.frames[key[2]]=image
            tile.run(100)

    # ------------------------------------------------------------ the motion

    def selected(self):
        """The pose at the playhead, if there is one."""
        return None if self.playing else next((t for t in self.doc["keys"] if abs(t-self.at)<.011),None)

    def pose(self):
        return kf.pose_at(self.doc,self.params,self.at if (t:=self.selected()) is None else t)

    def remember(self,tag=None):
        """One undo step for each control, even while it moves."""
        if tag is None or tag!=self.last:
            self.past.append((deepcopy(self.doc),self.at,self.place,self.worked))
            self.past=self.past[-100:]
            self.future.clear()
        self.last=tag

    def edited(self):
        self.serial+=1
        self.worked=True
        self.path=None
        self.keeper.start(700)
        self.ahead.start(250 if self.playing else 900)
        self.show_all()

    def travel(self,source,target,empty,done):
        if self.busy or not self.ready:
            return
        if not source:
            self.say(empty)
            return
        self.pause()
        self.keep()
        target.append((self.doc,self.at,self.place,self.worked))
        before=self.place
        self.doc,self.at,self.place,worked=source.pop()
        self.last=None
        self.edited()
        self.worked=worked or self.place==before
        self.say(done)

    def undo(self):
        self.travel(self.past,self.future,"되돌릴 변경이 없습니다.","직전 변경을 되돌렸습니다.")

    def redo(self):
        self.travel(self.future,self.past,"다시 실행할 변경이 없습니다.","변경을 다시 실행했습니다.")

    def set_aside(self):
        """Something else takes the place of this motion. What was worked on stays in its file."""
        self.pause()
        self.remember()
        self.keep()
        if self.worked and not self.folder and self.place.is_file():
            self.place=motion.new_draft(self.app.completed)

    def begin(self,key,tell=True):
        """Start over with a ready motion. Undo brings the old one back."""
        if tell:
            self.set_aside()
        old=self.doc
        self.doc=deepcopy(self.docs.get(key) or (kf.fresh() if key=="blank" else kf.starter(key,self.params,self.hood())))
        self.doc.update(fps=old["fps"],life=old["life"])
        self.doc["name"]=old["name"] if self.named else self.fresh_name("내 모션" if key=="blank" else motion.CLIPS[key][0])
        self.at=.7 if key=="blank" else 0.
        self.edited()
        self.worked=bool(self.folder)
        self.say("캐릭터를 끌어 자세를 만드세요. 다음 자세를 누르면 움직임이 이어집니다." if key=="blank" else
                 "마음에 들면 바로 저장하세요. 아래 그림을 누르면 그 자세를 바꿀 수 있어요.")
        if key!="blank":
            self.go_on()

    def key_here(self):
        """The pose that a change goes into. Made from the movement when there is none yet."""
        keys=self.doc["keys"]
        if self.doc["loop"] and self.at>self.doc["length"]-GAP:
            self.at=0.
        near=min(keys,key=lambda t:abs(t-self.at))
        if abs(near-self.at)<GAP:
            self.at=near
            return near
        t=round(self.at,2)
        keys[t]=kf.pose_at(self.doc,self.params,self.at)
        self.at=t
        return t

    def change(self,values,tag=None):
        if self.busy or not self.ready:
            return
        self.pause()
        self.remember(tag)
        t=self.key_here()
        self.doc["keys"][t]=kf.neat(self.doc["keys"][t]|{n:v for n,v in values.items() if n in self.params},self.params)
        self.edited()

    def turn(self,names,percent):
        """A dial. 0 is the character at rest."""
        values={}
        for n in names:
            p=self.params.get(n)
            if p:
                values[n]=p["default"]+percent/100*(p["max"]-p["default"] if percent>0 else p["default"]-p["min"])
        self.change(values,("dial",names,self.selected()))

    def percent(self,pose,names):
        shares=[]
        for n in names:
            p=self.params.get(n)
            if p:
                v=pose.get(n,p["default"])-p["default"]
                room=p["max"]-p["default"] if v>0 else p["default"]-p["min"]
                shares.append(100*v/room if room else 0)
        return round(sum(shares)/len(shares)) if shares else 0

    def face(self,key):
        rest={n:self.params[n]["default"] for n in kf.FACE if n in self.params}
        self.change(rest|kf.FACES[key][1])
        if self.ready:
            self.say(f"{kf.FACES[key][0]} 표정을 넣었어요. 스페이스를 누르면 움직임을 볼 수 있습니다.")

    def option(self,key,value):
        if self.ready and not self.busy and self.doc[key]!=value:
            self.remember(key if key=="fps" else None)
            if key=="loop" and not value and max(self.doc["keys"])<self.doc["length"]:
                # Keep the way back as a pose of its own.
                self.doc["keys"][self.doc["length"]]=dict(self.doc["keys"][0.])
            if key=="loop" and value and len(self.doc["keys"])>1 and self.doc["length"] in self.doc["keys"]:
                if self.doc["keys"][self.doc["length"]]==self.doc["keys"][0.]:
                    del self.doc["keys"][self.doc["length"]]
                else:
                    self.doc["length"]=ask_length(self.doc["length"]+.6)
            self.doc[key]=value
            self.edited()

    def whole_motion(self,doc):
        if self.ready and not self.busy:
            self.remember()
            share=self.at/self.doc["length"]
            near=self.selected()
            index=sorted(self.doc["keys"]).index(near) if near is not None else None
            self.doc=doc
            self.at=sorted(doc["keys"])[index] if index is not None else share*doc["length"]
            self.since=time.monotonic()-self.at
            self.edited()

    def set_length(self,seconds,tag=None):
        if self.busy or not self.ready:
            return
        last=max(self.doc["keys"])
        seconds=round(max(last+(.1 if self.doc["loop"] else 0),ask_length(seconds)),3)
        if abs(seconds-self.doc["length"])<.005:
            self.show_all()
            return
        self.remember(tag)
        if not self.doc["loop"] and last==self.doc["length"] and len(self.doc["keys"])>1:
            before=sorted(self.doc["keys"])[-2]
            seconds=round(max(before+GAP,ask_length(seconds)),3)
            self.doc["keys"][seconds]=self.doc["keys"].pop(last)
        self.doc["length"]=seconds
        self.edited()

    def move_pose(self,t,to,tag):
        """Another time for a pose, between its neighbours. Returns where it went."""
        keys=self.doc["keys"]
        if t==0:
            self.say("첫 자세는 시작 지점에 고정됩니다.")
            return t
        order=sorted(keys)
        i=order.index(t)
        final=not self.doc["loop"] and t==self.doc["length"]
        limit=order[i+1]-GAP if i+1<len(order) else kf.LONGEST if final else self.doc["length"]-(.1 if self.doc["loop"] else 0)
        to=round(min(limit,max(order[i-1]+GAP,to)),2)
        if to==t or self.busy:
            return t
        self.remember(tag)
        keys[to]=keys.pop(t)
        if final:
            self.doc["length"]=to
        self.at=to
        self.edited()
        return to

    def retime(self,seconds):
        """The time of the chosen pose as a number."""
        t=self.selected()
        if t:
            self.move_pose(t,seconds,"when")
        self.show_dials()  # A neighbour may have stopped it.

    def insert(self,pose):
        """A pose after the current one. Later ones make room when it gets tight."""
        self.pause()
        self.remember()
        t=self.key_here()
        keys=self.doc["keys"]
        after=min((k for k in keys if k>t),default=self.doc["length"])
        space=after-t
        if space>=.8:
            new=t+min(.6,space/2)
        else:
            extra=.6 if space<GAP else max(0,1.-space)
            self.doc["keys"]=keys={(round(k+extra,3) if k>t else k):v for k,v in keys.items()}
            self.doc["length"]=ask_length(self.doc["length"]+extra)
            new=t+(space+extra)/2 if self.doc["loop"] or after in keys else t+extra
        self.at=round(new,2)
        keys[self.at]=dict(pose)
        self.doc["length"]=max(self.doc["length"],self.at)
        self.edited()

    def add(self):
        if self.ready and not self.busy:
            if self.doc["length"]>kf.LONGEST-1:
                self.say("모션은 60초까지 만들 수 있어요.")
                return
            self.insert(self.pose())
            self.say("새 자세를 넣었어요. 캐릭터를 끌어 바꾸세요.")

    def copy_after(self):
        """The same pose once more, so that the character holds it."""
        if self.ready and not self.busy:
            self.insert(self.pose())
            self.say("같은 자세를 뒤에 넣었어요. 그동안 자세가 유지됩니다.")

    def remove(self):
        if self.busy or not self.ready:
            return
        t=self.selected()
        if t is None:
            self.say("아래에서 삭제할 자세를 먼저 고르세요.")
        elif t==0:
            self.say("첫 자세는 지울 수 없어요. 기본 자세로 되돌리려면 자세를 오른쪽 버튼으로 누르세요.")
        else:
            self.remember()
            del self.doc["keys"][t]
            if not self.doc["loop"] and t==self.doc["length"]:
                self.doc["length"]=ask_length(max(.4,max(self.doc["keys"])))
            self.at=max(k for k in self.doc["keys"] if k<t)
            self.edited()
            self.say("자세를 지웠어요. Ctrl+Z로 되돌릴 수 있습니다.")

    def copy(self):
        if self.ready:
            self.copied=self.pose()
            self.say("자세를 복사했어요. 다른 자세를 고르고 Ctrl+V를 누르세요.")

    def paste(self):
        if self.copied is not None and self.ready and not self.busy:
            rest={n:p["default"] for n,p in self.params.items()}
            self.change(rest|self.copied)
            self.say("복사한 자세를 붙여 넣었어요.")

    def clear_pose(self):
        self.change({n:p["default"] for n,p in self.params.items()})

    def pose_menu(self,at):
        menu=self.menu=Q.QMenu(self.win)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        for title,action,on in (("복제",self.copy_after,True),("자세 복사",self.copy,True),("자세 붙여 넣기",self.paste,self.copied is not None),
                                ("기본 자세로",self.clear_pose,True),("삭제",self.remove,self.selected()!=0)):
            menu.addAction(tr(title),lambda *_,f=action:f()).setEnabled(on)
        menu.popup(at)

    def renamed(self,text):
        self.named=bool(text.strip())
        self.doc["name"]=text.strip()
        self.serial+=1
        self.worked=True
        self.keeper.start(700)

    # ------------------------------------------------------------ show

    def show_all(self):
        doc=self.doc
        if not self.name.hasFocus():
            self.name.setText(doc["name"])
        self.length.blockSignals(True)
        self.length.setMinimum(max(.4,max(doc["keys"]) if doc["loop"] else .4))
        self.length.setValue(doc["length"])
        self.length.blockSignals(False)
        for item,value in ((self.loop,doc["loop"]),(self.life,doc["life"])):
            item.blockSignals(True)
            item.setChecked(value)
            item.blockSignals(False)
        self.fps.blockSignals(True)
        self.fps.setValue(doc["fps"])
        self.fps.blockSignals(False)
        self.curve.set(doc["curve"])
        self.show_dials()
        self.look(True)
        if not self.grab:
            self.ask_cards()

    def show_dials(self):
        if not self.ready:
            return
        pose=self.pose()
        for names,dial in self.dials.items():
            if any(n in self.params for n in names):
                dial.set(self.percent(pose,names))
        name=self.chosen()
        self.single.setEnabled(name is not None)
        if name:
            p=self.params[name]
            self.single.caption=p["name"]
            self.single.span(-100 if p["min"]<p["default"] else 0,100 if p["max"]>p["default"] else 0,1,self.percent(pose,(name,)))
        mine={n:v for n,v in pose.items() if n in kf.FACE}
        for key,(_,face) in kf.FACES.items():
            self.faces[key].set(selected=not self.playing and mine==kf.neat(face,self.params))
        here=self.selected()
        self.bin.setEnabled(self.ready and not self.busy and here not in (None,0.))
        self.when.blockSignals(True)
        self.when.setValue(self.at)
        self.when.blockSignals(False)
        self.when.setEnabled(here not in (None,0.))
        self.adder.set(primary=False)
        self.show_time()

    def show_time(self):
        self.time.setText(f"{self.at:.2f} / {self.doc['length']:g}초")
        self.strip.update()

    def look(self,fast):
        """Draw the pose at the playhead. A quick picture first, then a sharp one."""
        if self.playing or not self.ready:
            return
        edge=max(self.view.width(),self.view.height())*self.view.devicePixelRatioF()
        self.live.show(("stage",self.window),self.pose(),self.window,round(min(480 if fast else 1024,max(240,edge))))
        if fast:
            self.sharp.start(170)
        self.view.update()

    def ask_cards(self):
        for t,pose in self.doc["keys"].items():
            key=tuple(sorted(pose.items()))
            if key not in self.pictures:
                self.live.small(("pose",key),pose,self.bust,128)

    def card(self,t):
        """The small picture of a pose, or the last one it had."""
        image=self.pictures.get(tuple(sorted(self.doc["keys"][t].items())))
        if image is not None:
            self.cards[t]=image
        return image or self.cards.get(t)

    # ------------------------------------------------------------ play

    def go(self,t):
        """Stand still at a moment."""
        self.pause(False)
        near=min(self.doc["keys"],key=lambda k:abs(k-t))
        self.at=near if abs(near-t)<GAP else min(self.doc["length"],max(0.,t))
        self.last=None
        self.show_dials()
        self.look(True)

    def step(self,way):
        if self.ready and not self.busy:
            order=sorted(self.doc["keys"])
            rest=[t for t in order if (t>self.at+.011 if way>0 else t<self.at-.011)]
            self.go((rest[0] if way>0 else rest[-1]) if rest else order[0 if way>0 else -1])

    def toggle(self):
        if self.ready and not self.busy:
            if self.playing:
                self.pause()
            else:
                self.go_on(self.at if self.at<self.doc["length"]-.05 and self.selected() is None else 0.)

    def go_on(self,start=0.):
        self.playing=True
        self.since=time.monotonic()-start
        self.point(None)
        self.play.setText("Ⅱ 정지")
        self.clock.start()

    def pause(self,show=True):
        if not self.playing:
            return
        self.playing=False
        self.clock.stop()
        self.play.setText("▶ 재생")
        near=min(self.doc["keys"],key=lambda t:abs(t-self.at))
        if abs(near-self.at)<.07:
            self.at=near
        if show:
            self.show_dials()
            self.look(True)

    def film_size(self):
        scale=min(self.view.width()/self.window[2],self.view.height()/self.window[3])*max(self.app.size)*self.view.devicePixelRatioF()
        return 480 if scale<560 else 720 if scale<900 else 1024

    def film_ready(self):
        return bool(self.film and self.film[0]==(self.serial,self.film_size()))

    def shoot(self):
        """Swinging hair and clothes need the whole motion. It takes the place of the live poses when it is done."""
        if self.busy or not self.ready or self.grab:
            return
        if self.filming:
            key,task,fps=self.filming
            if task.poll() is None:
                self.ahead.start(60)
                return
            self.filming=None
            self.film=key,task.result.result() if task.poll()==0 else [],fps  # Without it live poses go on.
        if not self.film_ready():
            length=self.doc["length"]
            fps=20 if length<=15 else max(8,round(300/length))
            clip,size,model=kf.clip(self.doc,self.params,live.DRAFT),self.film_size(),self.live
            self.filming=(self.serial,size),Task(lambda:model.film(clip,size,fps)),fps
            self.ahead.start(60)

    def tick(self):
        now=time.monotonic()
        length=self.doc["length"]
        self.at=(now-self.since)%length
        if self.film_ready() and self.film[1]:
            frames,fps=self.film[1:]
            image=QtGui.QImage(str(frames[min(len(frames)-1,round(self.at*fps))]))
            if not image.isNull():
                self.shot=image,self.whole
                self.view.update()
        else:
            if self.path is None or self.path[0]!=self.serial:
                self.path=self.serial,*kf.played(self.doc,self.params)
            _,times,moves=self.path
            place=self.at/length*(len(times)-1)
            i=min(len(times)-2,int(place))
            pose={n:float(v[i]+(v[i+1]-v[i])*(place-i)) for n,v in moves.items()}
            self.live.show(("stage",self.window),pose,self.window,400)
            if not self.film_ready() and not self.ahead.isActive():
                self.ahead.start(250)
        self.show_time()

    # ------------------------------------------------------------ the stage

    def find_spots(self):
        """Where the character can be taken hold of, from the parts it was made of."""
        app=self.app
        copy=app.rigged_copy
        self.parts=[p for p in (copy[1] if copy and copy[0]==app.version else app.parts) if p.visible and p.opacity]
        areas={}
        self.kinds=[]
        for p in self.parts:
            name=p.name.strip().lower()
            kind="body"
            if name.startswith(("irides","eyewhite","eyelash","눈동자","눈흰자","속눈썹")):
                kind="eyes"
            elif name.startswith("mouth") or name=="입":
                kind="mouth"
            elif name.startswith(("handwear","forearm")) and name.endswith(("right","-r","left","-l")):
                kind=("right" if name.endswith(("right","-r")) else "left")+" arm"
            elif part_motion.family(name) in (1,2):
                kind="head"
            if kind.endswith("arm") and "ParamArmRA" not in self.params:
                kind="body"
            self.kinds.append(kind)
            areas.setdefault(kind,[]).append(p)
            if name in ("face","얼굴"):
                areas["face"]=[p]
        def bounds(parts):
            l,t=min(p.x for p in parts),min(p.y for p in parts)
            return l,t,max(p.x+p.image.width for p in parts)-l,max(p.y+p.image.height for p in parts)-t
        self.spots={k:bounds(v) for k,v in areas.items()}
        w,h=app.size
        self.face_area=self.spots.pop("face",None)
        head=self.spots.get("head")
        if self.face_area is None:
            l,t,a,b=head or (w*.3,h*.1,w*.4,h*.3)
            self.face_area=l+a*.2,t+b*.3,a*.6,b*.6
        l,t,a,b=self.face_area
        self.pivot=l+a/2,t+b*.95
        # Small pictures show the head and shoulders.
        top=head[1] if head else t
        side=min(w,h,max((t+b-top)*1.45,(head[2] if head else a)*1.12))
        self.bust=tuple(int(v) for v in (min(w-side,max(0,l+a/2-side/2)),min(h-side,max(0,top-side*.04)),side,side))
        for key in list(self.spots):
            if not any(n in self.params for n in full(*SPOTS[key][2])):
                del self.spots[key]

    def scale(self):
        return min((self.view.width()-16)/self.window[2],(self.view.height()-16)/self.window[3])

    def screen(self,x,y):
        s=self.scale()
        l,t,w,h=self.window
        return QtCore.QPointF((self.view.width()-w*s)/2+(x-l)*s,(self.view.height()-h*s)/2+(y-t)*s)

    def canvas(self,e):
        s=self.scale()
        l,t,w,h=self.window
        return l+(e.x-(self.view.width()-w*s)/2)/s,t+(e.y-(self.view.height()-h*s)/2)/s

    def screen_rect(self,area):
        l,t,w,h=area
        return QtCore.QRectF(self.screen(l,t),self.screen(l+w,t+h))

    def handle(self):
        """The knob above the head that tilts it."""
        if "ParamAngleZ" not in self.params:
            return None
        x,y=self.pivot
        head=self.spots.get("head",self.face_area)
        reach=y-head[1]+.05*self.app.size[1]
        angle=radians(self.pose().get("ParamAngleZ",0.))
        at=self.screen(x+reach*sin(angle),y-reach*cos(angle))
        return QtCore.QPointF(min(self.view.width()-14,max(14,at.x())),min(self.view.height()-14,max(14,at.y())))

    def spot(self,e):
        """What is under the pointer."""
        knob=self.handle()
        if knob and (knob-QtCore.QPointF(e.x,e.y)).manhattanLength()<20:
            return "tilt"
        x,y=self.canvas(e)
        for key,grow in (("mouth",.6),("eyes",.06)):
            if key in self.spots:
                l,t,w,h=self.spots[key]
                more=max(w,h)*grow/2
                if l-more<=x<=l+w+more and t-more<=y<=t+h+more:
                    return key
        for p,kind in zip(reversed(self.parts),reversed(self.kinds)):
            u,v=int(x-p.x),int(y-p.y)
            if x>=p.x and y>=p.y and u<p.image.width and v<p.image.height and p.image.getpixel((u,v))[3]>32:
                kind="head" if kind in ("eyes","mouth") else kind
                return kind if kind in self.spots else None
        return None

    def point(self,spot):
        if spot!=self.hot:
            self.hot=spot
            self.view.setCursor(Qt.CursorShape.OpenHandCursor if spot else Qt.CursorShape.ArrowCursor)
            self.view.update()

    def hovered(self,e):
        if self.ready and not self.busy and not self.playing:
            self.point(self.spot(e))

    def pressed(self,e):
        if not self.ready or self.busy:
            return
        self.pause()
        spot=self.spot(e)
        self.point(spot)
        if spot:
            self.grab=spot,self.canvas(e),self.pose(),object()
            self.view.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.reveal(SPOTS[spot][1])

    def reveal(self,group):
        fold=self.folds[group]
        if not fold.shown:
            for key,other in self.folds.items():
                if key!="more":
                    other.open(key==group)

    def dragged(self,e):
        if not self.grab:
            return
        spot,(x0,y0),start,tag=self.grab
        x,y=self.canvas(e)
        values=self.pull(spot,(x0,y0),(x,y),start)
        if values and max(abs(x-x0),abs(y-y0))*self.scale()>=3:
            self.change({n:min(self.params[n]["max"],max(self.params[n]["min"],v)) for n,v in values.items() if n in self.params},tag)

    def pull(self,spot,before,now,start):
        """The parameters after a drag from one point of the picture to another."""
        dx,dy=now[0]-before[0],now[1]-before[1]
        def at(name):
            name="Param"+name
            return start.get(name,self.params[name]["default"] if name in self.params else 0.)
        l,t,w,h=self.face_area
        if spot=="head":
            return dict(ParamAngleX=at("AngleX")+dx/w*42,ParamAngleY=at("AngleY")-dy/h*42)
        if spot=="tilt":
            return dict(ParamAngleZ=at("AngleZ")+self.swing(self.pivot,before,now))
        if spot=="eyes":
            a,b=self.spots["eyes"][2:]
            return dict(ParamEyeBallX=at("EyeBallX")+dx/a*2.4,ParamEyeBallY=at("EyeBallY")-dy/max(b,a*.25)*1.3)
        if spot=="mouth":
            opened=at("MouthOpenY")+dy/h*4
            return dict(ParamMouthOpenY=max(0.,opened),ParamMouthForm=at("MouthForm")-min(0.,opened)*1.2)
        if spot=="body":
            a=self.spots["body"][2]
            return dict(ParamBodyAngleX=at("BodyAngleX")+dx/a*24,ParamBodyAngleY=at("BodyAngleY")-dy/a*24)
        # An arm turns around its shoulder, the lower half around the elbow.
        side="R" if spot=="right arm" else "L"
        a,b,c,d=self.spots[spot]
        joint=(a+c/2,b+d*.08)
        lower=before[1]>b+d*.5
        turn=self.swing((a+c/2,b+d*.5) if lower else joint,before,now)*(1 if side=="R" else -1)
        name=f"Arm{side}{'B' if lower else 'A'}"
        return {"Param"+name:at(name)+turn}

    @staticmethod
    def swing(center,before,now):
        """Degrees, clockwise, from one point to another around a center."""
        a,b=(atan2(p[1]-center[1],p[0]-center[0]) for p in (before,now))
        return (degrees(b-a)+180)%360-180

    def released(self,e):
        if self.grab:
            self.grab=None
            self.last=None
            self.point(None)
            self.hovered(e)
            self.ask_cards()
            self.ahead.start(900)

    def reset_spot(self,e):
        spot=self.spot(e) if self.ready and not self.busy else None
        if spot:
            self.change({n:self.params[n]["default"] for n in full(*SPOTS[spot][2]) if n in self.params})
            self.say("그 부분을 원래대로 돌렸어요.")

    def look_at(self,what):
        w,h=self.app.size
        if what=="whole":
            self.see(self.whole)
        else:
            l,t,a,b=self.face_area
            self.zoom_to(l+a/2,t+b*.5,max(b*1.35/h,a*1.35/w))

    def zoom_to(self,x,y,share):
        w,h=self.app.size
        share=min(1.,max(.12,share))
        a,b=w*share,h*share
        self.see((min(w-a,max(0.,x-a/2)),min(h-b,max(0.,y-b/2)),a,b))

    def see(self,window):
        self.window=window
        if self.playing:
            self.view.update()
        else:
            self.look(True)

    def wheel(self,e,delta):
        if self.ready and not self.busy:
            x,y=self.canvas(e)
            l,t,w,h=self.window
            share=min(1.,max(.12,w/self.app.size[0]*(.8 if delta>0 else 1.25)))
            a,b=self.app.size[0]*share,self.app.size[1]*share
            # What is under the pointer stays there.
            self.zoom_to(x-(x-l)/w*a+a/2,y-(y-t)/h*b+b/2,share)

    def pan_start(self,e):
        self.pan_from=(e.x,e.y),self.window

    def pan(self,e):
        (x,y),(l,t,w,h)=self.pan_from
        s=self.scale()
        self.zoom_to(l+w/2-(e.x-x)/s,t+h/2-(e.y-y)/s,w/self.app.size[0])

    def resized(self):
        if self.ready:
            self.look(False)

    def paint(self,p):
        area=self.screen_rect(self.whole)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        if self.app.plate is not None:
            if not hasattr(self,"plate"):
                self.plate=pixmap(self.app.plate)
            p.drawPixmap(area,self.plate,QtCore.QRectF(self.plate.rect()))
        p.setPen(line_pen(T.DOT,1,[3,7]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(area)
        if self.shot:
            image,box=self.shot
            p.drawImage(self.screen_rect(box),image)
        if not self.ready or self.busy or self.playing:
            return
        held=self.grab[0] if self.grab else None
        knob=self.handle()
        if knob and held in (None,"tilt"):
            on="tilt" in (held,self.hot)
            p.setPen(line_pen(T.ACC,2 if on else 1.4))
            p.setBrush(QtGui.QColor(T.ACC if on else T.PANEL))
            p.drawEllipse(knob,11,11)
            p.setPen(line_pen(T.BG if on else T.ACC,1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            x,y=knob.x(),knob.y()
            p.drawLine(QtCore.QPointF(x-6,y),QtCore.QPointF(x+6,y))
            for side in (-1,1):
                p.drawPolyline([QtCore.QPointF(x+side*3,y-3),QtCore.QPointF(x+side*6,y),QtCore.QPointF(x+side*3,y+3)])
        if held is None:
            for key,area in self.spots.items():
                l,t,w,h=area
                at=self.screen(l+w/2,t+h/2)
                if key=="head":
                    at=self.screen(l+w/2,(t+self.face_area[1])/2)
                p.setOpacity(.95 if key==self.hot else .55)
                p.setPen(line_pen(T.BG,1.2))
                p.setBrush(QtGui.QColor(T.MINT if key==self.hot else T.ACC))
                p.drawEllipse(at,5,5)
            p.setOpacity(1)
        if self.hot and held is None:
            if self.hot in self.spots:
                p.setPen(line_pen(T.MINT,1.4,[4,3]))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(self.screen_rect(self.spots[self.hot]).adjusted(-4,-4,4,4),8,8)
            text=tr(SPOTS[self.hot][0])
            font=QtGui.QFont(self.view.font())
            font.setBold(True)
            p.setFont(font)
            width=QtGui.QFontMetrics(font).horizontalAdvance(text)+24
            chip=QtCore.QRectF((self.view.width()-width)/2,self.view.height()-40,width,28)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(T.PANEL))
            p.drawRoundedRect(chip,14,14)
            p.setPen(QtGui.QColor(T.MINT))
            p.drawText(chip,Qt.AlignmentFlag.AlignCenter,text)

    # ------------------------------------------------------------ files

    def draft(self):
        """Where work in progress is kept."""
        return self.folder/"draft.json" if self.folder else self.place

    def keep(self):
        """Nothing is lost by leaving, or when the program ends."""
        self.keeper.stop()
        if self.params and self.worked and self.serial!=self.kept:
            try:
                if not self.folder and not kf.moving(self.doc,self.params):
                    self.draft().unlink(missing_ok=True)  # Nothing to come back to.
                    self.kept=self.serial
                    return
                self.draft().write_text(json.dumps(kf.write(dict(self.doc,name=self.doc["name"] or tr("내 모션")),self.params),ensure_ascii=False),"utf8")
                self.kept=self.serial
            except OSError as exc:
                print("Draft:",exc,flush=True)

    def open_file(self):
        path=mb.open_file(self.win,"키 파일 열기",self.app.folder,[("키프레임","*.json")])
        if path:
            try:
                doc=kf.load(Path(path),self.params)
            except ValueError as exc:
                mb.showwarning("키프레임 파일 확인",str(exc),parent=self.win)
                return
            self.set_aside()
            self.doc=doc
            self.named=True
            self.at=0.
            self.edited()
            self.go_on()

    def save_file(self):
        name=self.doc["name"] or tr("내 모션")
        path=mb.save_file(self.win,"키 파일 저장",Path(self.app.folder)/(name+".json"),"키프레임",".json")
        if path:
            try:
                Path(path).write_text(json.dumps(kf.write(dict(self.doc,name=name),self.params),ensure_ascii=False,indent=2),"utf8")
            except OSError as exc:
                mb.showerror("저장하지 못했어요",str(exc),parent=self.win)
                return
            self.say("키 파일을 저장했어요.   ·   "+Path(path).name)

    def save(self,new=False):
        """Draw the motion at full size and put it into the library."""
        app=self.app
        if self.busy or app.job or not self.ready:
            return
        self.length.interpretText()
        if not self.doc["life"] and not kf.moving(self.doc,self.params):
            self.say("아직 움직임이 없어요. 캐릭터를 끌어 자세를 하나 이상 바꾸세요.")
            return
        self.pause()
        doc=self.doc=dict(self.doc,name=self.doc["name"] or self.fresh_name("내 모션"))
        old=None if new else self.folder
        if new and doc["name"]==motion.title(self.folder):
            doc["name"]=self.fresh_name(doc["name"])
        self.keep()
        root=Path(tempfile.mkdtemp(prefix="motion-",dir=app.completed))
        count=round(doc["length"]*doc["fps"])+1
        (root/"unfinished").touch()  # The library leaves it out while this is there.
        (root/"keys.json").write_text(json.dumps(kf.write(doc,self.params),ensure_ascii=False,indent=2),"utf8")
        (root/"sequence.json").write_text(json.dumps(dict(mode="keys",name=doc["name"],fps=doc["fps"],frame_count=count,
                                                        seconds=doc["length"],loop=doc["loop"]),ensure_ascii=False),"utf8")
        clip=kf.clip(doc,self.params,doc["name"])
        model=self.live
        model.forget()
        def work():
            model.save(clip,root,rigging.PREVIEW,doc["fps"])
            config=seams.repair_settings(app.completed)
            if config:
                seams.joints.repair_frames(root/"frames",app.completed,config,"*.png")
            (root/"unfinished").unlink()
        app.job=Task(work)
        self.busy=True
        app.update_tools()
        self.enable()
        self.say("머리카락과 옷의 흔들림까지 넣어 저장하고 있어요.")
        def poll():
            code=app.job.poll()
            if code is None:
                done=sum(1 for _ in (root/"frames").glob("*.png"))
                self.activity.show("모션 저장",f"프레임 {done}/{count}" if done else "움직임 준비 중",min(99,100*done//count) if done else None)
                self.win.after(120,poll)
                return
            stopped=getattr(app.job,"stop_requested",False)
            problem=app.job.result.exception()
            app.job=None
            app.update_tools()
            self.busy=False
            self.activity.hide()
            frames=sorted((root/"frames").glob("*.png"))
            if stopped or problem or len(frames)<2:
                shutil.rmtree(root,ignore_errors=True)
                self.say("저장을 중단했어요. 자세는 그대로 있습니다." if stopped else
                         "모션을 저장하지 못했어요. · "+(str(problem) or type(problem).__name__)[:200])
                if self.live.closed or self.live.error:
                    self.load_model()
                self.enable()
                return
            self.kept=self.serial
            self.draft().unlink(missing_ok=True)
            self.finish()
            if old:
                motion.recycle_motion(app.completed,old)
            motion_library.play(app,root)
            app.activity.celebrate("모션 저장 완료")
            app.note("모션을 저장했어요. GIF 저장이나 내보내기를 누르거나 모션 보관함에서 다시 볼 수 있습니다.")
        self.activity.show("모션 저장","움직임 준비 중")
        self.win.after(60,poll)

    def stoppable(self):
        """For the button on the progress display."""
        return bool(getattr(self.app.job,"stop_requested",False)) if self.busy else None

    def stop(self):
        if self.busy and self.app.job:
            self.app.job.stop_requested=True
            self.live.close()

    def finish(self):
        for timer in (self.clock,self.sharp,self.ahead,self.keeper):
            timer.stop()
        self.live.release()
        self.win.dismiss()

    def close(self):
        if self.busy:
            self.say("진행 중인 작업은 작업 중단으로 멈출 수 있습니다.")
            return
        self.keep()
        self.finish()
        if self.draft() and self.draft().is_file():
            self.app.note("만들던 모션은 보관했어요. 모션 만들기를 누르면 이어서 할 수 있습니다." if not self.folder else
                          "바꾸던 내용은 보관했어요. 이 모션을 다시 편집하면 이어서 할 수 있습니다.")
