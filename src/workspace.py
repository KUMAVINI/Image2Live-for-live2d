# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Shared Qt widgets and the desktop layout for the layer and motion workspace."""
from collections import namedtuple
from pathlib import Path
import sys

from PySide6 import QtCore, QtGui, QtWidgets as Q
from PySide6.QtCore import Qt
import language
import themes as T
from animate import allowed, calm, follow, jump, mix, roll, scene_over, spring
from language import tr

Point = namedtuple("Point","x y")


def stylesheet():
    """Only simple surfaces use QSS. Fusion draws inputs and scroll bars from the palette, Button paints itself."""
    return f"""
    QFrame[surface="bg"] {{ background:{T.BG}; }}
    QFrame[surface="panel"] {{ background:{T.PANEL}; }}
    QFrame[surface="soft"] {{ background:{T.SOFT}; border-radius:8px; }}
    QFrame[surface="rule"] {{ background:{T.SOFT}; }}
    QFrame[edge="side"] {{ border-left:1px solid {T.DOT}; }}
    QLabel {{ background:transparent; color:{T.FG}; }}
    QLabel[role="dim"] {{ color:{T.DIM}; }}
    QLabel[role="accent"] {{ color:{T.ACC}; }}
    QLabel[role="mint"] {{ color:{T.MINT}; }}
    QLabel[role="warn"] {{ color:{T.WARN}; }}
    QLabel[big="true"] {{ font-size:17px; font-weight:bold; }}
    QPushButton {{ border:1px solid transparent; padding:6px 10px; font-weight:bold; }}
    QPushButton[small="true"] {{ padding:3px 6px; }}
    QMenu {{ background:{T.PANEL}; color:{T.FG}; border:1px solid {T.DOT}; padding:4px; }}
    QMenu::item {{ padding:6px 22px; }}
    QMenu::item:selected {{ background:{T.SELECT}; color:{T.ACC}; }}
    QMenu::item:disabled {{ color:{T.OFF}; }}
    QToolTip {{ background:{T.PANEL}; color:{T.FG}; border:1px solid {T.DOT}; }}
    """


def style():
    app=Q.QApplication.instance()
    colors=QtGui.QPalette()
    R=QtGui.QPalette.ColorRole
    for role,value in ((R.Window,T.PANEL),(R.WindowText,T.FG),(R.Base,T.BG),(R.AlternateBase,T.SOFT),
                       (R.Text,T.FG),(R.Button,T.SOFT),(R.ButtonText,T.FG),(R.BrightText,T.MINT),
                       (R.Highlight,T.ACC),(R.HighlightedText,T.BG),(R.PlaceholderText,T.DIM),
                       (R.ToolTipBase,T.PANEL),(R.ToolTipText,T.FG),(R.Link,T.ACC),(R.Accent,T.ACC)):
        colors.setColor(role,QtGui.QColor(value))
    for role in (R.WindowText,R.Text,R.ButtonText):
        colors.setColor(QtGui.QPalette.ColorGroup.Disabled,role,QtGui.QColor(T.OFF))
    colors.setColor(QtGui.QPalette.ColorGroup.Disabled,R.Highlight,QtGui.QColor(T.DOT))
    app.setPalette(colors)
    app.setStyleSheet(stylesheet())


class Look(Q.QProxyStyle):
    """Fusion outlines a check box darker than its surface, which vanishes on a black theme."""
    def drawPrimitive(self,element,option,painter,widget=None):
        radio=element==Q.QStyle.PrimitiveElement.PE_IndicatorRadioButton
        if not radio and element!=Q.QStyle.PrimitiveElement.PE_IndicatorCheckBox:
            super().drawPrimitive(element,option,painter,widget)
            return
        S=Q.QStyle.StateFlag
        on=bool(option.state&S.State_On)
        if isinstance(widget,(Q.QCheckBox,Q.QRadioButton)):
            on=follow(widget,"on",on,.2 if on else .12)
        enabled=bool(option.state&S.State_Enabled)
        active=bool(option.state&(S.State_HasFocus|S.State_MouseOver))
        fill=T.ACC if enabled else T.OFF
        side=min(option.rect.width(),option.rect.height())-1.
        area=QtCore.QRectF(0,0,side,side)
        area.moveCenter(QtCore.QRectF(option.rect).center())
        painter.save()
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        edge=fill if active and enabled else T.DIM if enabled else T.OFF
        painter.setPen(line_pen(mix(edge,fill,on)))
        painter.setBrush(mix(T.BG,T.BG if radio else fill,on))
        radius=side/2 if radio else 3
        painter.drawRoundedRect(area,radius,radius)
        if on and radio:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QtGui.QColor(fill))
            painter.drawEllipse(area.center(),side*.26*on,side*.26*on)
        elif on:
            # The tick is written from its short end to its long one.
            a,b,c=(area.topLeft()+QtCore.QPointF(side*u,side*v) for u,v in ((.24,.53),(.43,.71),(.77,.31)))
            first,second=min(1.,on/.35),max(0.,on-.35)/.65
            painter.setPen(line_pen(T.BG,2))
            painter.drawPolyline([a,a+(b-a)*first,*([b+(c-b)*second] if second else [])])
        painter.restore()


def application():
    app=Q.QApplication.instance()
    if app is None:
        app=Q.QApplication(sys.argv[:1])
    if not app.property("image2live"):
        app.setProperty("image2live",True)
        app.setStyle(Look("Fusion"))
        speak(app)
        style()
    return app


def speak(app,code=None):
    """Use one language for new widgets, their font and Qt's own texts."""
    code=language.use(code)
    font=QtGui.QFont()
    font.setFamilies({"ja":["Yu Gothic UI","Meiryo"],"en":["Segoe UI"]}.get(code,[])+["맑은 고딕","Malgun Gothic"])
    font.setPixelSize(13)
    app.setFont(font)
    old=getattr(app,"translation",None)
    if old:
        app.removeTranslator(old)
    app.translation=QtCore.QTranslator(app)
    if app.translation.load("qtbase_"+code,QtCore.QLibraryInfo.path(QtCore.QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(app.translation)


def after(owner,ms,fn,*args):
    """Run once on the UI thread. Stops with its owner. Call .stop() to cancel."""
    timer=QtCore.QTimer(owner)
    timer.setSingleShot(True)
    def fire():
        timer.deleteLater()
        if not getattr(owner,"closed",False):
            fn(*args)
    timer.timeout.connect(fire)
    timer.start(int(ms))
    return timer


def mark(widget,**values):
    """Change style properties and repaint."""
    changed=False
    for key,value in values.items():
        if widget.property(key)!=value:
            widget.setProperty(key,value)
            changed=True
    if changed:
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()


class ElideLabel(Q.QLabel):
    """One line that never widens its parent. The full text stays in the tooltip."""
    def __init__(self,text="",mode=Qt.TextElideMode.ElideRight):
        super().__init__()
        self.mode=mode
        self.full=""
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(Q.QSizePolicy.Policy.Ignored,Q.QSizePolicy.Policy.Preferred)
        self.setText(text)

    def setText(self,text):
        self.full=tr(text)
        self.fit()

    def fit(self):
        shown=self.fontMetrics().elidedText(self.full.replace("\n"," "),self.mode,max(20,self.width()-2))
        super().setText(shown)
        self.setToolTip(self.full if shown!=self.full else "")

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.fit()


class Label(Q.QLabel):
    def __init__(self,text=""):
        super().__init__(tr(text))

    def setText(self,text):
        super().setText(tr(text))


def label(text="",role="",big=False,wrap=False,elide=False):
    item=ElideLabel(text) if elide else Label(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setProperty("role",role)
    item.setProperty("big",big)
    item.setWordWrap(wrap)
    if elide:
        item.ensurePolished()
    return item


class Button(Q.QPushButton):
    """Takes focus from Tab only, so Space keeps controlling playback after a click.

    Its colours glide from one state to the next, and it gives way under the pointer."""
    ink=None  # A text colour of its own.
    indent=0

    def __init__(self,text,action,primary=False,small=False):
        super().__init__(tr(text))
        self.action=action
        self.setProperty("primary",primary)
        self.setProperty("small",small)
        self.setAutoDefault(False)  # Enter belongs to the focused control.
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(lambda *_:self.action() if self.action else None)

    def setText(self,text):
        super().setText(tr(text))

    def setToolTip(self,text):
        super().setToolTip(tr(text))

    def keyPressEvent(self,event):
        if event.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(event)

    def set(self,text=None,enabled=None,primary=None,selected=None,action=None):
        if text is not None:
            self.setText(text)
        if enabled is not None:
            self.setEnabled(bool(enabled))
        if primary is not None:
            mark(self,primary=primary)
        if selected is not None:
            mark(self,selected=selected)
        if action is not None:
            self.action=action

    def colors(self):
        """Surface, surface under the pointer and text. Then surface and text while it cannot be used."""
        main=follow(self,"main",bool(self.property("primary")))
        chosen=follow(self,"chosen",bool(self.property("selected")),.2)
        back=mix(mix(T.SOFT,T.ACC,main),T.SELECT,chosen)
        # A choice stays recognizable under the pointer.
        over=mix(mix(T.HOVER,T.MINT,main),mix(T.SELECT,T.ACC,.12),chosen)
        return back,over,QtGui.QColor(self.ink) if self.ink else mix(mix(T.FG,T.BG,main),T.ACC,chosen),T.SOFT,T.OFF

    def paintEvent(self,event):
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        on=self.isEnabled()
        over=follow(self,"over",on and self.underMouse(),.14)
        focus=follow(self,"focus",self.hasFocus())
        off=follow(self,"off",not on,.2)
        down=sink(self,p)
        back,lit,ink,dull,faint=self.colors()
        back=mix(mix(mix(back,lit,over),"black",.13*down),dull,off)
        area=QtCore.QRectF(self.rect())
        if focus:
            edge=QtGui.QColor(T.FG if self.property("primary") else T.ACC)
            edge.setAlphaF(focus)
            p.setPen(line_pen(edge))
            area.adjust(.5,.5,-.5,-.5)
        else:
            p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(back)
        p.drawRoundedRect(area,6,6)
        if self.text():
            side=7 if self.property("small") else 11
            p.setFont(self.font())
            p.setPen(mix(ink,faint,off))
            p.drawText(self.rect().adjusted(side+self.indent,0,-side,0) if self.property("left") else self.rect(),
                       Qt.AlignmentFlag.AlignVCenter|Qt.TextFlag.TextHideMnemonic|
                       (Qt.AlignmentFlag.AlignLeft if self.property("left") else Qt.AlignmentFlag.AlignHCenter),self.text())
        p.end()


def sink(item,p):
    """Let a button give way while it is held, and spring back. Returns how far it is down."""
    held=item.isDown()
    down=follow(item,"down",held,.07 if held else .26,curve=calm if held else spring,whole=True)
    if down:
        # A few pixels, however wide it is.
        size=1-min(.04,6/max(1,item.width()))*down
        middle=QtCore.QRectF(item.rect()).center()
        p.translate(middle.x(),middle.y()+.7*down)
        p.scale(size,size)
        p.translate(-middle)
    return max(0.,down)


class Picture(Q.QAbstractButton):
    """A picture that works like a button and moves while the pointer is over it."""
    def __init__(self,text,action,height):
        super().__init__()
        self.caption=tr(text)
        self.action=action
        self.image=None
        self.frames=[]
        self.at=0
        self.chosen=False
        self.entered=None
        self.setFixedHeight(height)
        self.setAccessibleName(self.caption)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.clicked.connect(lambda *_:self.action() if self.action else None)
        self.timer=QtCore.QTimer(self)
        self.timer.timeout.connect(self.advance)

    def show_picture(self,image):
        self.image=image
        self.update()
        scene=scene_over(self)
        if scene:
            jump(self,"seen",True)
            scene.renew(self)

    def run(self,pause):
        """Play the frames once all of them are here."""
        if self.underMouse() and self.frames and all(f is not None for f in self.frames):
            self.at=0
            self.timer.start(pause)

    def advance(self):
        self.at=(self.at+1)%max(1,len(self.frames))
        self.update()

    def enterEvent(self,event):
        super().enterEvent(event)
        self.update()
        if self.entered and self.isEnabled():
            self.entered()
        self.run(self.timer.interval() or 100)

    def leaveEvent(self,event):
        super().leaveEvent(event)
        self.timer.stop()
        self.update()

    def paintEvent(self,event):
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        over=follow(self,"over",self.isEnabled() and (self.underMouse() or self.hasFocus()),.18)
        lit=max(over,follow(self,"chosen",self.chosen,.2))
        sink(self,p)
        p.setPen(line_pen(mix(T.DOT,T.ACC,lit),1+lit))
        p.setBrush(QtGui.QColor(T.STAGE))
        p.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(1,1,-1,-1),8,8)
        room=QtCore.QRectF(self.rect()).adjusted(4,4,-4,-22 if self.caption else -4)
        image=self.frames[self.at] if self.timer.isActive() and self.at<len(self.frames) else self.image
        full=1. if self.isEnabled() else .5
        here=image is not None and not image.isNull()
        seen=follow(self,"seen",here,.3)
        if here:
            size=image.size().scaled(room.size().toSize(),Qt.AspectRatioMode.KeepAspectRatio)
            # It comes a little closer under the pointer.
            near=1+.05*over
            target=QtCore.QRectF(0,0,size.width()*near,size.height()*near)
            target.moveCenter(room.center())
            p.save()
            p.setClipRect(room)
            p.setOpacity(full*seen)
            p.drawImage(target,image)
            p.restore()
        else:
            p.setOpacity(full)
            p.setPen(QtGui.QColor(T.DIM))
            p.drawText(room,Qt.AlignmentFlag.AlignCenter,"▶")
        p.setOpacity(full)
        if self.caption:
            p.setPen(mix(T.FG,T.ACC,lit))
            line=QtCore.QRect(4,self.height()-22,self.width()-8,18)
            p.drawText(line,Qt.AlignmentFlag.AlignCenter,self.fontMetrics().elidedText(self.caption,Qt.TextElideMode.ElideRight,line.width()))
        p.end()


def button(text,action=None,primary=False,small=False):
    return Button(text,action,primary,small)


def box(surface="",margins=(0,0,0,0),spacing=6,width=None):
    """A frame with a vertical layout in .column."""
    frame=Q.QFrame()
    frame.setProperty("surface",surface)
    frame.column=Q.QVBoxLayout(frame)
    frame.column.setContentsMargins(*margins)
    frame.column.setSpacing(spacing)
    if width:
        frame.setFixedWidth(width)
    return frame


def row(parent,*items,spacing=6,margins=(0,0,0,0)):
    """Add a horizontal line. Items are widgets, (widget, stretch) pairs or None for a spacer."""
    line=Q.QHBoxLayout()
    line.setContentsMargins(*margins)
    line.setSpacing(spacing)
    for item in items:
        if item is None:
            line.addStretch(1)
        elif isinstance(item,tuple):
            line.addWidget(*item)
        else:
            line.addWidget(item)
    if parent is not None:
        parent.addLayout(line)
    return line


def stack(parent,*items):
    for item in items:
        parent.addWidget(item)


def rule():
    line=Q.QFrame()
    line.setProperty("surface","rule")
    line.setFixedHeight(1)
    return line


class Scroll(Q.QScrollArea):
    """The wheel rolls the content instead of jumping from line to line."""
    def wheelEvent(self,event):
        turn=event.angleDelta().y()
        bar=self.verticalScrollBar()
        # Touch pads send small steps that are smooth already.
        if abs(turn)<120 or event.modifiers() or bar.minimum()==bar.maximum() or not allowed():
            super().wheelEvent(event)
            return
        roll(bar,-turn/120*Q.QApplication.wheelScrollLines()*bar.singleStep())
        event.accept()


def scrolled(content,width=None):
    """Keep every control reachable in a short window."""
    area=Scroll()
    area.setWidget(content)
    area.setWidgetResizable(True)
    area.setFrameShape(Q.QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    if width:
        area.setFixedWidth(width)
    return area


def clear(layout):
    while layout.count():
        item=layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


def check(text,value=False,action=None):
    item=Q.QCheckBox(tr(text))
    item.setChecked(bool(value))
    item.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    if action:
        item.toggled.connect(lambda *_:action())
    return item


def spin(value,low,high,step=1,decimals=0):
    item=Q.QDoubleSpinBox() if decimals else Q.QSpinBox()
    if decimals:
        item.setDecimals(decimals)
    item.setRange(low,high)
    item.setSingleStep(step)
    item.setValue(value)
    item.setMinimumHeight(28)
    return item


def entry(text="",hint=""):
    item=Q.QLineEdit(str(text))
    item.setPlaceholderText(tr(hint))
    item.setMinimumHeight(30)
    return item


class Radios:
    """A set of radio buttons that reads like one value. Only user clicks call the action."""
    def __init__(self,options,value,action=None):
        self.group=Q.QButtonGroup()
        self.items={}
        for key,text in options:
            item=self.items[key]=Q.QRadioButton(tr(text))
            item.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.group.addButton(item)
        self.set(value)
        if action:
            self.group.buttonClicked.connect(lambda *_:action())

    def get(self):
        return next((k for k,item in self.items.items() if item.isChecked()),None)

    def set(self,value):
        self.items[value].setChecked(True)


class Slider(Q.QSlider):
    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setMinimumHeight(20)

    def wheelEvent(self,event):
        event.ignore()  # Scrolling a panel must not change its settings.

    def paintEvent(self,event):
        option=Q.QStyleOptionSlider()
        self.initStyleOption(option)
        C=Q.QStyle.ComplexControl.CC_Slider
        at=self.style().subControlRect(C,option,Q.QStyle.SubControl.SC_SliderHandle,self).center().x()+.5
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        knob(self,p,at,self.height()/2,3,self.width()-3,self.isSliderDown(),self.hasFocus())
        p.end()


def knob(item,p,x,y,begin,end,held=False,focus=False):
    """A line with a round handle. A halo grows around the handle under the pointer and while it is held."""
    on=item.isEnabled()
    over=follow(item,"over",on and (item.underMouse() or focus))
    down=follow(item,"down",held,.12)
    color=QtGui.QColor(T.ACC if on else T.OFF)
    p.setPen(line_pen(T.SOFT,4))
    p.drawLine(QtCore.QPointF(begin,y),QtCore.QPointF(end,y))
    p.setPen(line_pen(color,4))
    p.drawLine(QtCore.QPointF(begin,y),QtCore.QPointF(max(begin,x),y))
    p.setPen(Qt.PenStyle.NoPen)
    halo=QtGui.QColor(color)
    halo.setAlphaF(.14*over+.14*down)
    p.setBrush(halo)
    p.drawEllipse(QtCore.QPointF(x,y),6+1.3*over+1.3*down,6+1.3*over+1.3*down)
    p.setBrush(color)
    p.drawEllipse(QtCore.QPointF(x,y),5.5+.7*over,5.5+.7*over)


class Dial(Q.QWidget):
    """Caption, current value and slider. Supports fractional steps."""
    changed=QtCore.Signal(float)

    def __init__(self,caption,low,high,value,step=1,suffix=""):
        super().__init__()
        self.caption=caption
        self.suffix=tr(suffix)
        column=Q.QVBoxLayout(self)
        column.setContentsMargins(0,0,0,0)
        column.setSpacing(2)
        self.text=label("")
        self.shown=label("","accent")
        row(column,self.text,None,self.shown)
        self.slider=Slider()
        column.addWidget(self.slider)
        self.slider.valueChanged.connect(self.moved)
        self.span(low,high,step,value)

    def span(self,low,high,step,value):
        self.low,self.high,self.step=low,high,step
        self.slider.blockSignals(True)
        self.slider.setRange(0,round((high-low)/step))
        self.slider.blockSignals(False)
        self.set(value)

    def value(self):
        raw=self.low+self.slider.value()*self.step
        return int(raw) if isinstance(self.step,int) else round(raw,4)

    def set(self,value,quiet=True):
        self.slider.blockSignals(quiet)
        self.slider.setValue(round((value-self.low)/self.step))
        self.slider.blockSignals(False)
        self.show_value()

    def nudge(self,delta):
        self.set(max(self.low,min(self.high,self.value()+delta)),False)

    def show_value(self):
        self.text.setText(self.caption)
        self.shown.setText(f"{self.value():g}{self.suffix}")

    def moved(self,*_):
        self.show_value()
        self.changed.emit(self.value())


def pixmap(image,ratio=1.):
    """PIL image to a pixmap whose pixels match the screen."""
    if image.mode!="RGBA":
        image=image.convert("RGBA")
    data=image.tobytes()
    raw=QtGui.QImage(data,image.width,image.height,image.width*4,QtGui.QImage.Format.Format_RGBA8888)
    result=QtGui.QPixmap.fromImage(raw)
    result.setDevicePixelRatio(ratio)
    return result


def line_pen(color,width=1.,dash=None):
    pen=QtGui.QPen(QtGui.QColor(color),width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    if dash:
        pen.setDashPattern(dash)
    return pen


class View(Q.QWidget):
    """A drawing surface. Owners assign the handlers they need."""
    def __init__(self,paint,resized=None,cursor=Qt.CursorShape.CrossCursor):
        super().__init__()
        self.paint=paint
        self.resized=resized
        self.press={}
        self.drag={}
        self.release=self.hover=self.leave=self.wheel=None
        self.setCursor(cursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setMinimumSize(60,60)

    @staticmethod
    def at(event):
        return Point(event.position().x(),event.position().y())

    def paintEvent(self,event):
        painter=QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(),QtGui.QColor(T.STAGE))
        self.paint(painter)
        painter.end()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if self.resized:
            self.resized()

    def mousePressEvent(self,event):
        handler=self.press.get(event.button())
        if handler:
            handler(self.at(event))

    def mouseMoveEvent(self,event):
        for key,handler in self.drag.items():
            if event.buttons() & key:
                handler(self.at(event))
                return
        if self.hover:
            self.hover(self.at(event))

    def mouseReleaseEvent(self,event):
        if self.release and event.button()==Qt.MouseButton.LeftButton:
            self.release(self.at(event))

    def leaveEvent(self,event):
        if self.leave:
            self.leave()

    def wheelEvent(self,event):
        if self.wheel and event.angleDelta().y():
            self.wheel(self.at(event),event.angleDelta().y())


def prompt(parent,title,description,initial=None,limits=None,accept="적용"):
    """Ask in a separate window. Returns True, the entered value or None."""
    from panels import Dialog
    dialog=Dialog(parent,title)
    dialog.text(description)
    result=None
    focus=None
    if initial is not None:
        error=label("","warn")
        error.hide()
        if limits:
            fraction=type(initial) is float
            focus=spin(initial,*limits,.1 if fraction else 1,1 if fraction else 0)
            dial=Dial("",*limits,initial,.1 if fraction else 1)
            dial.shown.hide()
            dial.changed.connect(lambda v:focus.setValue(type(initial)(v)))
            focus.valueChanged.connect(dial.set)
            stack(dialog.body,focus,dial)
            line=focus.lineEdit()
        else:
            focus=line=entry(initial)
            dialog.body.addWidget(focus)
        dialog.body.addWidget(error)
        line.returnPressed.connect(lambda:submit())
    def submit():
        nonlocal result
        if initial is None:
            result=True
        elif limits:
            focus.interpretText()
            result=type(initial)(focus.value())
        else:
            result=focus.text().strip()
            if not result:
                result=None
                error.setText("이름을 입력하세요.")
                error.show()
                return
        dialog.accept()
    cancel=button("취소",dialog.reject)
    row(dialog.body,None,cancel,button(accept,submit,True),spacing=8,margins=(0,10,0,0))
    (focus or cancel).setFocus()
    if focus:
        focus.selectAll()
    dialog.run()
    return result


# ---------------------------------------------------------------- main window

class Stage(View):
    """Character preview with its backdrop."""
    def __init__(self,app):
        super().__init__(self.picture,app.draw,Qt.CursorShape.SizeAllCursor)
        self.app=app
        self.back=None
        self.key=None
        left=Qt.MouseButton.LeftButton
        self.press[left]=app.start_drag
        self.drag[left]=app.drag
        self.release=app.end_drag

    def backdrop(self):
        w,h,ratio=self.width(),self.height(),self.devicePixelRatioF()
        key=(w,h,ratio,self.app.backdrop,T.STAGE)
        if key!=self.key:
            self.key=key
            self.back=QtGui.QPixmap(round(w*ratio),round(h*ratio))
            self.back.setDevicePixelRatio(ratio)
            bg,dot,halo=[(T.STAGE,T.DOT,T.HALO),("#f3eeff","#d7ceed","#e5dafa"),("#181a20","#32353f","#232630")][self.app.backdrop]
            self.back.fill(QtGui.QColor(bg))
            p=QtGui.QPainter(self.back)
            p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            r=min(w,h)*.415
            p.setPen(line_pen(dot))
            p.setBrush(QtGui.QColor(halo))
            p.drawEllipse(QtCore.QPointF(w/2,h/2),r,r)
            for i in range(12,w,24):
                for j in range(12,h,24):
                    p.fillRect(i,j,2,2,QtGui.QColor(dot))
            p.end()
            self.dot=dot
        return self.back

    def picture(self,p):
        a=self.app
        p.drawPixmap(0,0,self.backdrop())
        if a.photo is None:
            return
        x,y,w,h=a.sprite
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(line_pen(self.dot,1,[3,7]))
        p.drawRect(QtCore.QRectF(x,y,w,h))
        p.drawPixmap(QtCore.QPointF(x,y),a.photo)
        part=a.part
        if not a.play and not a.frames and part.visible:
            p.setPen(line_pen(T.MINT,1.2,[4,3]))
            p.drawRect(QtCore.QRectF(x+part.x*a.scale,y+part.y*a.scale,
                                     part.image.width*a.scale,part.image.height*a.scale))


class Timeline(Q.QWidget):
    def __init__(self,app):
        super().__init__()
        self.app=app
        self.setFixedHeight(30)
        self.setMinimumWidth(80)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def paintEvent(self,event):
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        w=self.width()
        if self.app.frames:
            held=self.underMouse() and bool(Q.QApplication.mouseButtons()&Qt.MouseButton.LeftButton)
            knob(self,p,9+(w-18)*(self.app.phase or 0),15,5,w-5,held)
        else:
            p.setPen(line_pen(T.SOFT,4))
            p.drawLine(5,15,w-5,15)
        p.end()

    def mousePressEvent(self,event):
        if self.app.frames:
            self.app.seek((event.position().x()-9)/max(1,self.width()-18))

    def mouseMoveEvent(self,event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.mousePressEvent(event)


class Rows(Q.QWidget):
    HEIGHT=46

    def __init__(self,app,owner):
        super().__init__()
        self.app=app
        self.owner=owner
        self.cache={}
        self.over=None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def at(self,y):
        i=len(self.app.parts)-1-int(y//self.HEIGHT)
        return i if 0<=i<len(self.app.parts) else None

    def on_eye(self,x,y):
        return x>=self.width()-38 and 6<=y%self.HEIGHT<=38

    def choose(self,x,y):
        i=self.at(y)
        if i is None:
            return
        self.app.idx=i
        if self.on_eye(x,y) and not self.app.locked():
            self.app.toggle()
        else:
            self.app.update_selection()
            if not self.app.frames:
                self.app.draw()

    def double(self,x,y):
        # Two quick clicks on the eye are two toggles, not a rename.
        if self.on_eye(x,y):
            self.choose(x,y)
        elif self.at(y) is not None:
            self.app.rename()

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.choose(event.position().x(),event.position().y())

    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.double(event.position().x(),event.position().y())

    def mouseMoveEvent(self,event):
        row=int(event.position().y()//self.HEIGHT)
        if row!=self.over:
            self.over=row
            self.update()

    def leaveEvent(self,event):
        self.over=None
        self.update()

    def glow(self,p,row):
        """Light up the row under the pointer."""
        lit=follow(self,row,self.isEnabled() and row==self.over,.12 if row==self.over else .3)
        if lit:
            color=QtGui.QColor(T.HOVER)
            color.setAlphaF(.5*lit)
            p.fillRect(0,row*self.HEIGHT,self.width(),44,color)

    def thumbnail(self,part):
        key=id(part.image)
        if key not in self.cache:
            ratio=self.devicePixelRatioF()
            limit=34*ratio/max(part.image.size)
            small=part.image if limit>=1 else part.image.resize(tuple(max(1,round(v*limit)) for v in part.image.size))
            self.cache[key]=pixmap(small,ratio if limit<1 else max(1.,ratio))
        return self.cache[key]

    def paintEvent(self,event):
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        w=self.width()
        name=QtGui.QFont(self.font())
        name.setPixelSize(14)
        small=QtGui.QFont(self.font())
        small.setPixelSize(11)
        # The mark slides to the chosen part.
        y=follow(self,"chosen",(len(self.app.parts)-1-self.app.idx)*self.HEIGHT,.2)
        p.fillRect(QtCore.QRectF(0,y,w,44),QtGui.QColor(T.SELECT))
        p.fillRect(QtCore.QRectF(0,y,3,44),QtGui.QColor(T.ACC))
        for n,part in enumerate(reversed(self.app.parts)):
            y=n*self.HEIGHT
            if not event.rect().intersects(QtCore.QRect(0,y,w,self.HEIGHT)):
                continue
            if part is not self.app.part:
                self.glow(p,n)
            image=self.thumbnail(part)
            size=image.deviceIndependentSize()
            p.drawPixmap(QtCore.QPointF(25-size.width()/2,y+22-size.height()/2),image)
            room=w-49-42
            p.setFont(name)
            p.setPen(QtGui.QColor(T.FG if part.visible else T.DIM))
            text=QtGui.QFontMetrics(name).elidedText(part.name,Qt.TextElideMode.ElideRight,room)
            p.drawText(QtCore.QRect(49,y+3,room,21),Qt.AlignmentFlag.AlignVCenter,text)
            p.setFont(small)
            p.setPen(QtGui.QColor(T.DIM))
            p.drawText(QtCore.QRect(49,y+23,room,18),Qt.AlignmentFlag.AlignVCenter,
                       f"{part.image.width} × {part.image.height}" if part.visible else tr("숨김"))
            eye=QtCore.QPointF(w-21,y+22)
            p.setPen(line_pen(T.DIM,1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(eye,8,5)
            if part.visible:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QtGui.QColor(T.ACC))
                p.drawEllipse(eye,3,3)
            else:
                p.drawLine(eye+QtCore.QPointF(-8,7),eye+QtCore.QPointF(8,-7))
        p.end()


class Stack(Scroll):
    def __init__(self,app):
        super().__init__()
        self.app=app
        self.rows=Rows(app,self)
        self.setWidget(self.rows)
        self.setWidgetResizable(True)
        self.setFrameShape(Q.QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.verticalScrollBar().setSingleStep(Rows.HEIGHT//2)
        self.setMinimumHeight(Rows.HEIGHT*2)

    def rebuild(self):
        a=self.app
        used={id(p.image) for p in a.parts}
        self.rows.cache={k:v for k,v in self.rows.cache.items() if k in used}
        self.rows.setMinimumHeight(len(a.parts)*Rows.HEIGHT)
        self.rows.update()
        self.ensureVisible(0,(len(a.parts)-1-a.idx)*Rows.HEIGHT+22,0,24)


def layout(a):
    import motion_studio
    import motion_ui
    import seams
    from gallery import Gallery,Review
    from part_editor import open_editor, open_merge
    screen=a.screen().availableGeometry()
    a.setMinimumSize(985,650)
    if a.centralWidget() is None:  # A language change keeps the window size.
        a.resize(min(1280,screen.width()-30),min(810,screen.height()-60))
    page=box("bg",spacing=0)
    a.setCentralWidget(page)

    bar=a.topbar=box("panel",(17,9,17,9))
    page.column.addWidget(bar)
    brand=Q.QLabel()
    brand.setPixmap(QtGui.QIcon(str(Path(__file__).with_name("image2live.ico"))).pixmap(32,32))
    a.undo_btn=button("↶",a.undo)
    a.undo_btn.setToolTip("실행 취소   Ctrl+Z")
    a.redo_btn=button("↷",a.redo)
    a.redo_btn.setToolTip("다시 실행   Ctrl+Y")
    save=button("저장",lambda:a.export("lms"))
    save.setToolTip("LMS 프로젝트 저장   Ctrl+S")
    a.parts_btn=button("파츠 모션",lambda:motion_ui.open_page(a))
    a.gif_button=button("GIF 저장",lambda:a.export("gif"),True)
    row(bar.column,brand,label("Image2Live",big=True),label("for Live2D","dim"),save,a.undo_btn,a.redo_btn,
        button("리깅 설정",lambda:seams.options(a)),button("배경 합성",lambda:seams.background(a)),
        a.parts_btn,None,button("내보내기",a.exports),a.gif_button)

    middle=row(page.column,spacing=12,margins=(12,12,12,0))
    page.column.setStretch(1,1)

    left=a.sidebar=box("panel",(14,12,14,12),width=242)
    middle.addWidget(left)
    c=left.column
    row(c,(button("파일 열기",a.load),1),(button("최근 작업",a.history),1))
    c.addWidget(rule())
    a.count=label("","accent")
    row(c,label("파츠",big=True),None,a.count)
    row(c,(button("＋ 파츠 추가",lambda:a.load(True)),1),(button("파츠 합치기",lambda:open_merge(a)),1))
    c.addWidget(button("파츠 영역 편집",lambda:open_editor(a)))
    a.list=Stack(a)
    c.addWidget(a.list,1)
    a.name=label("",big=True,elide=True)
    a.pos=label("","dim",elide=True)
    a.effects=button("불투명도",a.effect_menu)
    stack(c,a.name,a.pos,a.effects)
    up,down=button("↑",lambda:a.move(1),small=True),button("↓",lambda:a.move(-1),small=True)
    up.setToolTip("한 칸 위로")
    down.setToolTip("한 칸 아래로")
    row(c,(up,1),(down,1),(button("이름",a.rename,small=True),1),(button("삭제",a.remove,small=True),1),spacing=4)
    c.addWidget(button("환경 설정",a.setup))

    center=a.center=Q.QVBoxLayout()
    center.setSpacing(10)
    middle.addLayout(center,1)
    a.info=label("","dim",elide=True)
    row(center,(a.info,1),button("배경 제거 / 모자",a.review_input),button("미리보기 배경",a.cycle))
    a.canvas=Stage(a)
    center.addWidget(a.canvas,1)
    a.inspector=Review(a,center)
    a.canvas.wheel=a.inspector.wheel
    a.player=button("▶   미리보기",a.preview)
    a.progress=Timeline(a)
    a.clock=label("","dim")
    row(center,a.player,(a.progress,1),a.clock,spacing=14)

    right=a.side=box("panel",(14,12,14,12),width=316)
    middle.addWidget(right)
    content=box("panel",spacing=5)
    right.column.addWidget(scrolled(content),1)
    c=content.column
    a.step=label("",big=True)
    a.state_ai=label("","mint",elide=True)
    a.quick=button("모델 만들기",a.next_action,True)
    a.split=button("다른 그림 열기",a.ai)
    a.prepare_row=box()
    a.manual=button("배경 직접 보정",lambda:a.review_input(refine=True))
    a.parts_only=button("파츠 분리만",lambda:a.review_input(auto=True,parts_only=True))
    row(a.prepare_row.column,(a.manual,1),(a.parts_only,1))
    a.help=label("","dim",wrap=True)
    stack(c,a.step,a.state_ai,a.quick,a.prepare_row,a.split,a.help)
    a.guide=box(spacing=2)
    for title,detail in [("01   그림 준비","이미지 한 장이나 레이어 PSD를 창에 끌어다 놓거나, 복사한 그림을 Ctrl+V로 붙여넣으세요."),
                         ("02   모델 만들기","파츠 위치를 확인하고 리깅하세요."),
                         ("03   모션 만들기","파츠 모션, 기본 모션, 키프레임, 음성을 사용할 수 있어요."),
                         ("04   내보내기","GIF, 영상, Live2D 모델로 저장하세요.")]:
        a.guide.column.addSpacing(8)
        stack(a.guide.column,label(title,"accent"),label(detail,"dim",wrap=True))
    c.addWidget(a.guide)
    a.motion_panel=box()
    a.compose=button("모션 만들기",lambda:a.with_model(lambda:motion_studio.open_studio(a)),True)
    a.director=button("WAV 립싱크",lambda:a.with_model(a.direct))
    row(a.motion_panel.column,(a.compose,1),(a.director,1))
    a.gallery=Gallery(a,a.motion_panel.column)
    c.addWidget(a.motion_panel)
    # A finished result still offers every way to start again.
    a.more=box()
    a.more.column.addWidget(label("다른 작업",big=True))
    a.more_buttons=[button("파츠 모션",lambda:motion_ui.open_page(a)),
                    button("파츠 다시 분리",lambda:a.review_input(parts_only=True)),
                    button("배경 직접 보정",lambda:a.review_input(refine=True)),
                    button("다른 그림 열기",a.ai)]
    for i in (0,2):
        row(a.more.column,*[(b,1) for b in a.more_buttons[i:i+2]])
    c.addWidget(a.more)
    c.addStretch(1)
    a.editor=button("PSD2Live 열기 ↗",a.launch)
    a.folder_btn=button("결과 폴더",a.open_result)
    row(right.column,(a.editor,1),(a.folder_btn,1))

    from panels import active,through
    for item in bar.findChildren(Button)+left.findChildren(Button):
        if item not in (a.undo_btn,a.redo_btn,a.parts_btn):
            item.action=through(a,item.action)
    def parts_page():
        if not hasattr(active(a),"motion_page"):
            through(a,lambda:motion_ui.open_page(a))()
    def travel(key,fallback):
        page=active(a)
        (page.shortcuts.get(key,lambda:None) if page else fallback)()
    a.parts_btn.action=parts_page
    a.undo_btn.action=lambda:travel("Ctrl+z",a.undo)
    a.redo_btn.action=lambda:travel("Ctrl+y",a.redo)
    a.status=label("","dim",elide=True)
    row(page.column,(a.status,1),margins=(16,7,16,7))
