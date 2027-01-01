# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""In-window pages and the separate windows for questions and warnings."""
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets as Q
from PySide6.QtCore import Qt
import shiboken6

from animate import SHADE,turn_page
from language import Raw,tr


def active(root):
    pages=getattr(root,"tool_pages",())
    return pages[-1] if pages else None


def text_input(widget):
    return isinstance(widget,(Q.QLineEdit,Q.QAbstractSpinBox,Q.QTextEdit,Q.QPlainTextEdit))


CODES={0xdb:"[",0xdd:"]",0xbb:"plus",0xbd:"minus",0x6b:"plus",0x6d:"minus",0x60:"0"}
NAMES={Qt.Key.Key_Escape:"Escape",Qt.Key.Key_Space:"Space",Qt.Key.Key_Delete:"Delete",Qt.Key.Key_BracketLeft:"[",
       Qt.Key.Key_BracketRight:"]",Qt.Key.Key_Plus:"plus",Qt.Key.Key_Equal:"plus",Qt.Key.Key_Minus:"minus",
       Qt.Key.Key_Comma:","}


def key_name(event):
    """Shortcut name from the physical key, so Hangul input and Caps Lock do not matter."""
    mods=event.modifiers()
    if mods & (Qt.KeyboardModifier.AltModifier|Qt.KeyboardModifier.MetaModifier):
        return ""
    code,key=event.nativeVirtualKey(),event.key()
    name=NAMES.get(key) or CODES.get(code)
    if not name:
        value=code if 0x30<=code<=0x5a else int(key)
        if not 0x30<=value<=0x5a:
            return ""
        name=chr(value).lower()
    if mods & Qt.KeyboardModifier.ControlModifier:
        shift="Shift+" if mods & Qt.KeyboardModifier.ShiftModifier and len(name)==1 else ""
        return "Ctrl+"+shift+name
    return name


def dispatch(root,event,fallback):
    """Send an unhandled key to the open page, or to the editor when none is open."""
    name=key_name(event)
    if not name or (name!="Escape" and text_input(Q.QApplication.focusWidget())):
        return False
    page=active(root)
    if page is None:
        handler=fallback.get(name)
    else:
        handler=page.shortcuts.get(name) or (page.back if name=="Escape" else None)
    if handler:
        handler()
    return bool(handler)


class Scrim(Q.QWidget):
    """Dims and blocks what is beside an inspector."""
    def __init__(self,root,clicked):
        super().__init__(root)
        self.clicked=clicked

    def paintEvent(self,event):
        painter=QtGui.QPainter(self)
        painter.fillRect(self.rect(),QtGui.QColor(0,0,0,SHADE))
        painter.end()

    def mousePressEvent(self,event):
        self.clicked()


class Panel(Q.QFrame):
    """A full workspace, a right-hand inspector or a page over one area of the main window.

    Add widgets to .content. Set .back to guard unsaved work. An area page is given
    a function that returns its rectangle. It has no header and locks the rest."""
    def __init__(self,parent,title="",*,back=None,width=None,area=None,surface=None,margins=(16,12,16,12)):
        from workspace import button,label,row
        root=parent.window()
        super().__init__(root)
        turn_page(root,self,True)
        self.root=root
        self.width_hint=width
        self.area=area
        self.closed=False
        self.shortcuts={}
        self.done=None  # Called after the page closed on its own.
        self.previous_focus=Q.QApplication.focusWidget()
        self.back=back or self.dismiss
        self.setProperty("surface",surface or ("panel" if width else "bg"))
        self.setProperty("edge","side" if width else "")
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        outer=Q.QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(0)
        if not hasattr(root,"tool_pages"):
            root.tool_pages=[]
        previous=active(root)
        self.scrim=None
        if width:
            self.scrim=Scrim(root,lambda:self.back())
        if not area:
            head=Q.QFrame()
            head.setProperty("surface","panel")
            line=row(None,button("‹  이전" if previous else "‹  작업실",lambda:self.back(),small=True),
                     (label(title,big=True,elide=True),1),label("Esc","dim"),spacing=14,margins=(8,5,12,5))
            head.setLayout(line)
            outer.addWidget(head)
        self.content=Q.QVBoxLayout()
        self.content.setContentsMargins(*margins)
        self.content.setSpacing(8)
        outer.addLayout(self.content,1)
        root.tool_pages.append(self)
        if area:
            self.lock()
        root.installEventFilter(self)
        if self.scrim:
            self.scrim.show()
            self.scrim.raise_()
        self.place()
        self.show()
        self.raise_()
        self.setFocus()
        # The content is added by the caller after this constructor.
        QtCore.QTimer.singleShot(0,self,self.place)

    def place(self):
        if self.closed:
            return
        w,h=self.root.width(),self.root.height()
        if self.scrim:
            self.scrim.setGeometry(0,0,w,h)
        if self.area:
            self.setGeometry(self.area())
        elif self.width_hint:
            width=min(w,self.width_hint)
            self.setGeometry(w-width,0,width,h)
        else:
            self.setGeometry(0,0,w,h)

    def eventFilter(self,watched,event):
        if event.type()==QtCore.QEvent.Type.Resize and not self.closed:
            self.place()
            if self.area:
                # The editor below finishes its own layout after this event.
                QtCore.QTimer.singleShot(0,self,self.place)
        return False

    def after(self,ms,fn,*args):
        from workspace import after
        return after(self,ms,fn,*args)

    def lock(self):
        """Menus stay usable beside an area page. See through(). Only the part list waits."""
        root=self.root
        on=any(page.area for page in root.tool_pages)
        root.list.setEnabled(not on)
        root.workflow()

    def mousePressEvent(self,event):
        event.accept()

    def wheelEvent(self,event):
        event.accept()

    def focusNextPrevChild(self,forward):
        """Tab stays inside this page."""
        start=widget=Q.QApplication.focusWidget() or self
        for _ in range(2000):
            widget=widget.nextInFocusChain() if forward else widget.previousInFocusChain()
            if widget is None or widget is start:
                break
            if (self.isAncestorOf(widget) and widget.isVisible() and widget.isEnabled()
                    and widget.focusPolicy() & Qt.FocusPolicy.TabFocus and widget.focusProxy() is None):
                widget.setFocus(Qt.FocusReason.TabFocusReason if forward else Qt.FocusReason.BacktabFocusReason)
                return True
        return True

    def dismiss(self):
        if self.closed:
            return
        if not getattr(self.root,"quitting",False):
            turn_page(self.root,self,False)
        self.closed=True
        current=active(self.root) is self
        self.root.tool_pages.remove(self)
        self.root.removeEventFilter(self)
        if self.scrim:
            self.scrim.hide()
            self.scrim.deleteLater()
        self.hide()
        self.deleteLater()
        if self.area:
            self.lock()
        if self.done:
            QtCore.QTimer.singleShot(0,self.root,self.done)
        if not current or getattr(self.root,"quitting",False):
            return
        page=active(self.root)
        focus=self.previous_focus
        if focus is not None and shiboken6.isValid(focus) and focus.isVisible() and (page is None or page.isAncestorOf(focus)):
            focus.setFocus()
        else:
            (page or self.root).setFocus()


def through(root,action):
    """Leave the open page first. It may ask about unsaved work or refuse while busy."""
    def run():
        page=active(root)
        if page is not None:
            done,page.done=page.done,None
            page.back()
            if active(root) is not None:
                page.done=done
                return
        action()
    return run


def docked(app,title,back,listing=False):
    """A page on the editor's own preview. The picture keeps its size and place.

    Use .top and .bottom beside the picture, .side for controls and .status for messages.
    Pass the drawing surface to .mount(). A listing takes the place of the part list."""
    from workspace import box,button,label,row
    def area():
        rect=app.center.geometry().united(app.side.geometry())
        return rect.united(app.sidebar.geometry()) if listing else rect
    page=Panel(app,back=back,area=area,margins=(0,0,0,0))
    line=row(page.content,spacing=12)
    if listing:
        page.listing=box("panel",(14,12,14,12),8,app.sidebar.width())
        line.addWidget(page.listing)
    stage=box("bg",spacing=10)
    line.addWidget(stage,1)
    center=app.center.geometry()
    page.top,page.bottom=box(),box()
    page.top.setFixedHeight(app.canvas.y()-center.y()-10)
    page.bottom.setFixedHeight(center.bottom()-app.canvas.geometry().bottom()-10)
    stage.column.addWidget(page.top)
    stage.column.addWidget(page.bottom)
    page.mount=lambda view:stage.column.insertWidget(1,view,1)
    page.side=box("panel",(14,12,14,12),8,app.side.width())
    line.addWidget(page.side)
    row(page.side.column,button("‹  작업실",lambda:page.back(),small=True),(label(title,big=True),1),label("Esc","dim"),spacing=10)
    page.status=label("","mint",wrap=True)
    page.side.column.addWidget(page.status)
    return page


class Dialog(Q.QDialog):
    """A separate modal window for questions, warnings and short input. Add widgets to .body."""
    def __init__(self,parent,title):
        root=parent.window() if parent is not None else Q.QApplication.activeWindow()
        super().__init__(root)
        self.setWindowTitle(tr(title))
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint,False)
        self.body=Q.QVBoxLayout(self)
        self.body.setContentsMargins(22,18,22,16)
        self.body.setSpacing(8)
        # Follow the content, such as an input error that appears later.
        self.body.setSizeConstraint(Q.QLayout.SizeConstraint.SetFixedSize)

    def text(self,value,role=""):
        from workspace import label
        # Zero-width spaces let long file paths wrap.
        item=label(Raw(tr(value).replace("\\","\\\u200b").replace("/","/\u200b")),role,wrap=True)
        item.setFixedWidth(400)
        item.ensurePolished()
        item.setFixedHeight(item.heightForWidth(400))
        self.body.addWidget(item)
        return item

    def run(self):
        self.exec()
        self.deleteLater()


def ask(title,message,choices,parent=None,default=None):
    """Question window whose buttons name the action. The last choice gets the focus."""
    from workspace import button,row
    dialog=Dialog(parent,title)
    result=default
    def finish(value):
        nonlocal result
        result=value
        dialog.accept()
    dialog.text(message)
    items=[button(text,lambda v=value:finish(v),i==0) for i,(text,value) in enumerate(choices)]
    row(dialog.body,None,*reversed(items),spacing=8,margins=(0,10,0,0))
    items[-1].setFocus()
    dialog.run()
    return result


def confirm_leave(parent,message="적용하지 않은 편집이 사라집니다. 이 화면을 닫을까요?"):
    return ask("편집 닫기",message,[("닫기",True),("계속 편집",False)],parent,False)


def askyesno(title,message,parent=None):
    return ask(title,message,[("예",True),("아니요",False)],parent,False)


def askokcancel(title,message,parent=None):
    return ask(title,message,[("계속",True),("취소",False)],parent,False)


def showinfo(title,message,parent=None):
    return ask(title,message,[("확인",True)],parent)


showwarning=showerror=showinfo


IMAGES="*.png *.jpg *.jpeg *.jfif *.webp *.avif *.gif *.bmp"


def open_file(parent,title,folder="",kinds=(("이미지",IMAGES),)):
    filters=";;".join(f"{tr(name)} ({pattern})" for name,pattern in kinds)
    return Q.QFileDialog.getOpenFileName(parent.window(),tr(title),str(folder or ""),filters)[0]


def save_file(parent,title,path,name,extension):
    result=Q.QFileDialog.getSaveFileName(parent.window(),tr(title),str(path),f"{tr(name)} (*{extension})")[0]
    if result and not Path(result).suffix:
        result+=extension
    return result


def open_folder(parent,title,folder=""):
    return Q.QFileDialog.getExistingDirectory(parent.window(),tr(title),str(folder or ""))
