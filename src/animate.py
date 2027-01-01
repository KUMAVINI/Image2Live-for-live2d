# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Small movements of the interface.

Whatever changes is in force at once. Only its picture takes a moment, so no click or key ever waits."""
import ctypes
import os
import time

from PySide6 import QtCore, QtGui, QtWidgets as Q
from PySide6.QtCore import Qt
import shiboken6

CARD=.26  # Seconds that a card takes to its place.
SHADE=105  # How much a side page darkens what is beside it.
STEP=.034  # A busy window slows a movement down instead of skipping it.


def allowed():
    """False when Windows is set to show no animations."""
    if os.name!="nt":
        return True
    value=ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042,0,ctypes.byref(value),0)
    return bool(value.value)


def calm(t):
    return 1-(1-t)**3


def swift(t):
    return 1-(1-t)**4


def spring(t):
    """Passes its goal a little and comes back."""
    return 1+2.9*(t-1)**3+1.9*(t-1)**2


def mix(a,b,t):
    """A colour between two others."""
    a,b=QtGui.QColor(a),QtGui.QColor(b)
    t=min(1.,max(0.,t))
    return a if t==0 else b if t==1 else QtGui.QColor(*(round(x+(y-x)*t) for x,y in zip(a.getRgb(),b.getRgb())))


class Clock(QtCore.QObject):
    """One beat for everything that moves. It rests when nothing does."""
    def __init__(self,app):
        super().__init__(app)
        self.moving={}
        self.last=0.
        self.timer=QtCore.QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.beat)

    def add(self,key,owner,step):
        """Call step(seconds) until it returns False or its owner is gone."""
        self.moving[key]=owner,step
        if not self.timer.isActive():
            self.last=time.monotonic()
            self.timer.start(max(7,min(16,int(1000/max(1.,owner.screen().refreshRate())))))

    def beat(self):
        now=time.monotonic()
        passed,self.last=min(STEP,now-self.last),now
        for key,(owner,step) in list(self.moving.items()):
            self.moving.pop(key,None)  # A step that fails does not come again.
            if shiboken6.isValid(owner) and step(passed):
                self.moving.setdefault(key,(owner,step))
        if not self.moving:
            self.timer.stop()


def clock():
    app=Q.QApplication.instance()
    if not hasattr(app,"clock"):
        app.clock=Clock(app)
    return app.clock


# ---------------------------------------------------------------- values for painters

class Glide:
    def __init__(self,widget,value):
        self.widget=widget
        self.value=self.start=self.goal=value
        self.at=1.
        self.waiting=None

    def go(self,goal,seconds,curve):
        self.start,self.goal,self.at=self.value,goal,0.
        self.seconds,self.curve=seconds,curve
        clock().add(self,self.widget,self.step)

    def step(self,passed):
        self.at=min(1.,self.at+passed/self.seconds)
        self.value=self.goal if self.at==1 else self.start+(self.goal-self.start)*self.curve(self.at)
        self.widget.update()
        if self.at==1 and self.waiting:
            waiting,self.waiting=self.waiting,None
            self.go(*waiting)
        return self.at<1


def follow(widget,key,goal,seconds=.15,curve=calm,whole=False):
    """What a painter should show now of a value that has just become goal. It repaints until both are equal.

    The first time shows the goal itself. With whole a movement that has begun ends before the next one,
    so that even a quick click is seen."""
    goal=float(goal)
    glides=widget.__dict__.setdefault("glides",{})
    glide=glides.get(key)
    if glide is None:
        glides[key]=Glide(widget,goal)
        return goal
    last=glide.waiting[0] if glide.waiting else glide.goal
    if goal!=last:
        if not (widget.isVisible() and allowed()):
            glide.at,glide.waiting=1.,None
            glide.value=glide.goal=goal
        elif whole and glide.at<1:
            glide.waiting=goal,seconds,curve
        else:
            glide.waiting=None
            glide.go(goal,seconds,curve)
    return glide.value


def jump(widget,key,value):
    """Show a value from now on without a glide."""
    widget.__dict__.setdefault("glides",{})[key]=Glide(widget,float(value))


# ---------------------------------------------------------------- opening and closing

class Drawer(Q.QWidget):
    """Opens and closes its content like a drawer. What is below moves along."""
    def __init__(self,body,shown=True):
        super().__init__()
        self.body=body
        self.shown=shown
        self.at=1.
        column=Q.QVBoxLayout(self)
        column.setContentsMargins(0,0,0,0)
        column.addWidget(body)
        self.setVisible(shown)

    def open(self,shown):
        if shown==self.shown:
            return
        begin=self.height() if self.isVisible() else 0
        self.shown=shown
        parent=self.parentWidget()
        if not (parent and parent.isVisible() and allowed()):
            self.rest()
            return
        full=max(self.body.sizeHint().height(),self.body.minimumSizeHint().height())
        self.body.setMinimumHeight(full)  # The content is covered, not squeezed.
        self.begin,self.goal,self.at=begin,full if shown else 0,0.
        self.setFixedHeight(begin)
        self.show()
        clock().add(self,self,self.step)

    def step(self,passed):
        self.at=min(1.,self.at+passed/.22)
        if self.at==1:
            self.rest()
            return False
        self.setFixedHeight(round(self.begin+(self.goal-self.begin)*calm(self.at)))
        if self.shown:
            self.reveal()
        return True

    def rest(self):
        self.at=1.
        self.body.setMinimumHeight(0)
        self.setMinimumHeight(0)
        self.setMaximumHeight(16777215)
        self.setVisible(self.shown)

    def reveal(self):
        """Scroll along, so that what opens at the lower end does not open unseen."""
        area=self.parentWidget()
        while area and not isinstance(area,Q.QScrollArea):
            area=area.parentWidget()
        if area and area.widget():
            area.widget().layout().activate()
            top=self.parentWidget().mapTo(area.widget(),QtCore.QPoint(0,0)).y()
            bottom=self.mapTo(area.widget(),QtCore.QPoint(0,self.height())).y()
            bar=area.verticalScrollBar()
            bar.setValue(max(bar.value(),min(top,bottom+8-area.viewport().height())))


def roll(bar,distance):
    """Scroll by a distance. More turns of the wheel add to the one that is under way."""
    move=getattr(bar,"rolling",None)
    busy=bool(move and move["at"]<1 and bar.value()==move["now"])
    goal=(move["goal"] if busy else bar.value())+distance
    move=bar.rolling=dict(start=bar.value(),goal=max(bar.minimum(),min(bar.maximum(),round(goal))),now=bar.value(),at=0.)
    def step(passed):
        # Whoever else moves the bar has the last word.
        if bar.rolling is not move or bar.isSliderDown() or bar.value()!=move["now"]:
            return False
        move["at"]=min(1.,move["at"]+passed/.2)
        bar.setValue(round(move["start"]+(move["goal"]-move["start"])*calm(move["at"])))
        move["now"]=bar.value()
        return move["at"]<1
    clock().add(("roll",id(bar)),bar,step)


# ---------------------------------------------------------------- from one look to the next

class Scene(Q.QWidget):
    """Lies over a widget for a moment and leads from its old look to the new one.

    It is a picture of both. The widget below it is complete, and clicks go there."""
    def __init__(self,host,before=None):
        super().__init__(host)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        super().hide()
        self.host=host
        self.before=before
        self.page=self.area=None
        self.opening=True
        self.cards=[]
        self.wait()

    def wait(self):
        """Begin when the caller has finished, and before the window is painted again."""
        self.pending=True
        self.after=None
        self.hide()
        QtCore.QCoreApplication.postEvent(self,QtCore.QEvent(QtCore.QEvent.Type.User),Qt.EventPriority.HighEventPriority.value)

    def customEvent(self,event):
        if self.pending:
            self.pending=False
            try:
                self.begin()
            except Exception:
                self.end()
                raise

    def begin(self):
        host=self.host
        if not host.isVisible():
            self.end()
            return
        for other in host.findChildren(Scene):
            if other is not self:
                other.end()
        if self.page is not None and shiboken6.isValid(self.page) and not self.page.closed:
            self.page.place()
            self.area=self.page.geometry()
        finish(host)
        self.after=host.grab()
        if self.before is not None and self.before.size()!=self.after.size():
            self.before=None
        self.deal()
        if self.before is None and not self.dealt:
            self.end()
            return
        self.time=0.
        self.seconds=(.26 if self.opening else .2) if self.slides() else .2 if self.opening else .16
        self.length=max([self.seconds if self.before is not None else 0.,*(at+CARD for _,_,at,_ in self.dealt)])
        self.setGeometry(host.rect())
        self.show()
        self.raise_()
        clock().add(self,self,self.step)
        QtCore.QTimer.singleShot(1500,self,self.end)  # Whatever happens, the window below comes back.

    def slides(self):
        """A page at the side comes in from there. Others only change into each other."""
        return bool(self.area and self.area.width()<self.host.width() and self.area.right()==self.host.width()-1
                    and self.area.height()==self.host.height())

    def deal(self):
        """Lift the cards out of the new picture. They come one after the other."""
        self.dealt=[]
        self.looks={}
        found=[]
        for card in self.cards:
            if shiboken6.isValid(card) and card.isVisible():
                seen=card.visibleRegion().boundingRect()
                if seen.width()>8 and seen.height()>8:
                    found.append((card,seen.translated(card.mapTo(self.host,QtCore.QPoint(0,0)))))
        if not found:
            return
        ratio=self.after.devicePixelRatio()
        image=self.after.toImage()
        self.under=QtGui.QPixmap(self.after)
        p=QtGui.QPainter(self.under)
        for _,r in found:
            # The colour just beside a card is what lies under it. At the edge its round corner shows it.
            at=(r.x()-1,r.center().y()) if r.x() else (0,r.y())
            p.fillRect(r,image.pixelColor(round(at[0]*ratio),round(at[1]*ratio)))
        p.end()
        first=found[0][1].center()
        pause=min(.03,.2/len(found))
        late=.04 if self.before is not None else 0.
        for i,(card,r) in enumerate(found):
            # Spread out from the first card.
            way=QtCore.QPointF(first-r.center())*.3
            size=max(1.,(way.x()**2+way.y()**2)**.5)
            self.dealt.append((card,r,late+i*pause,way*min(1.,46/size) if i else QtCore.QPointF(0,14)))

    def renew(self,widget):
        """Something on a card has changed while it is on its way."""
        for card,r,_,_ in () if self.pending else self.dealt:
            if shiboken6.isValid(card) and (card is widget or card.isAncestorOf(widget)):
                self.looks[card]=card.grab(r.translated(-card.mapTo(self.host,QtCore.QPoint(0,0))))

    def step(self,passed):
        self.time+=passed
        if self.time>=self.length or self.host.rect()!=self.rect():
            self.end()
            return False
        self.update()
        return True

    def end(self):
        self.pending=False
        if self.host.__dict__.get("passing") is self:
            self.host.passing=None
        self.hide()
        self.deleteLater()

    def paintEvent(self,event):
        p=QtGui.QPainter(self)
        t=min(1.,self.time/self.seconds)
        new=self.under if self.dealt else self.after
        shift=QtCore.QPointF()
        if self.before is None:
            p.drawPixmap(0,0,new)
        elif self.slides():
            e=swift(t)
            e=e if self.opening else 1-e
            page,rest=(new,self.before) if self.opening else (self.before,new)
            shift=QtCore.QPointF((1-e)*self.area.width(),0)
            p.drawPixmap(0,0,rest)
            p.setClipRect(QtCore.QRect(0,0,self.area.x(),self.height()))
            p.setOpacity(e)
            p.drawPixmap(0,0,page)
            p.setOpacity(1)
            p.setClipping(False)
            p.fillRect(self.area,QtGui.QColor(0,0,0,round(SHADE*e)))
            self.piece(p,page,self.area,shift)
        else:
            e=calm(t)
            # A page that fills the window rises a little. It is there before it comes to rest, so that
            # two pages are hardly seen at once. One beside the tools stays where it is.
            full=self.area==self.rect()
            rise=18 if full else 0
            p.drawPixmap(0,0,self.before if self.opening else new)
            p.setOpacity(min(1.,e*(1.4 if full else 1)) if self.opening else 1-e)
            shift=QtCore.QPointF(0,rise*(1-e if self.opening else e))
            p.drawPixmap(shift,new if self.opening else self.before)
        for card,r,at,way in self.dealt:
            e=calm(min(1.,max(0.,(self.time-at)/CARD)))
            p.setOpacity(min(1.,e*1.3))
            if card in self.looks:
                p.drawPixmap(QtCore.QPointF(r.topLeft())+shift+way*(1-e),self.looks[card])
            else:
                self.piece(p,self.after,r,shift+way*(1-e))
        p.end()

    @staticmethod
    def piece(p,picture,area,shift):
        ratio=picture.devicePixelRatio()
        area=QtCore.QRectF(area)
        p.drawPixmap(area.translated(shift),picture,
                     QtCore.QRectF(area.x()*ratio,area.y()*ratio,area.width()*ratio,area.height()*ratio))


def finish(host):
    """Qt shows and arranges what was just added a moment later. The picture of it cannot wait."""
    kind=QtCore.QEvent.Type
    for child in host.findChildren(Q.QWidget):
        if child.isHidden():
            QtCore.QCoreApplication.sendPostedEvents(child,kind.MetaCall)
    for _ in range(3):
        QtCore.QCoreApplication.sendPostedEvents(None,kind.LayoutRequest)


def scene_over(widget):
    while widget is not None:
        found=widget.__dict__.get("passing")
        if found is not None and shiboken6.isValid(found):
            return found
        widget=widget.parentWidget()
    return None


def possible(host):
    return host.isVisible() and not host.window().isMinimized() and allowed()


def start(host):
    """The scene over a widget, begun with its present look. None when something larger already changes."""
    scene=scene_over(host)
    if scene is None:
        scene=host.passing=Scene(host,host.grab())
    elif scene.host is not host:
        return None
    elif not scene.pending:
        scene.before=scene.grab()  # Go on from what can be seen now.
        scene.cards=[]
        scene.wait()
    return scene


def turn_page(root,page,opening):
    """Call before a page opens, or before it closes."""
    if possible(root):
        scene=start(root)
        scene.opening=opening
        scene.page=page if opening else None
        scene.area=None if opening else page.geometry()


def swap(host):
    """Call before the content of a widget changes. The old look turns into the new one."""
    if possible(host):
        start(host)


def deal(area,cards):
    """Let cards come one after the other. Call when they are in place. A page that opens brings its own."""
    scene=scene_over(area)
    if scene is None and possible(area):
        scene=area.passing=Scene(area)
    if scene is not None and scene.pending:
        scene.cards=[*scene.cards,*cards]
