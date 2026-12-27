# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
from concurrent.futures import ThreadPoolExecutor
import re
import os
import subprocess
from pathlib import Path
import time
from math import cos, sin

from PySide6 import QtCore, QtGui, QtWidgets as Q
from PySide6.QtCore import Qt
import themes as T
from language import tr
from workspace import after, line_pen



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
            "Validation complete":"모델 검증 완료","Adding motions":"관절과 모션 추가"}.get(detail.strip(),detail[:32]),int(value)


class Task:
    """Work in a thread that the window treats like a worker process."""
    def __init__(self,work):
        pool=ThreadPoolExecutor(1)
        self.result=pool.submit(work)
        pool.shutdown(wait=False)

    def poll(self):
        return int(self.result.exception() is not None) if self.result.done() else None


def stop_job(widget,proc,report):
    """Stop just this worker tree. Its usual poller owns final UI cleanup."""
    if proc is None or getattr(proc,"stop_requested",False):
        return
    proc.stop_requested=True
    report("작업 중단 중…")
    if proc.poll() is not None or isinstance(proc,Task):
        return  # Completed but the next stage has not yet been dispatched. A thread ends by itself.
    try:
        exe=Path(os.environ["SystemRoot"])/"System32"/"taskkill.exe"
        killer=subprocess.Popen([exe,"/PID",str(proc.pid),"/T","/F"],
                                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError:
        proc.stop_requested=False
        report("작업 중단에 실패했어요. 다시 시도하세요.")
        return
    def check():
        if killer.poll() is None:
            after(widget,100,check)
        elif killer.returncode and proc.poll() is None:
            proc.stop_requested=False
            report("작업 중단에 실패했어요. 다시 시도하세요.")
    after(widget,100,check)


def cancelled(app):
    if not getattr(app.job,"stop_requested",False):
        return False
    app.job=app.sending=None
    app.update_tools()
    app.draw()
    app.note("제작을 중단했습니다. 완료되지 않은 결과는 적용하지 않았어요.")
    return True


def measure(text):
    """Split a worker message into (step, steps), detail and percent. Never invents a number."""
    step=re.search(r"(?:^|\s)(\d)/(\d)\s{2,}",text)
    percent=re.search(r"(\d{1,3})%",text)
    count=re.search(r"·\s*(\d+)/(\d+)\s*$",text)
    value=None
    if percent:
        value=int(percent.group(1))
    elif count and int(count.group(2)):
        value=int(100*int(count.group(1))/int(count.group(2)))
    detail=text[:step.start()]+"  "+text[step.end():] if step else text
    detail=re.sub(r"\s*·?\s*\d{1,3}%","",detail)
    return ((int(step.group(1)),int(step.group(2))) if step and int(step.group(2)) else None,
            re.sub(r"\s{2,}","  ",detail).strip(" ·"),None if value is None else min(100,value))


class Activity(Q.QWidget):
    """Live progress over a preview. The picture lights up as the current stage advances."""
    HEIGHT=132

    def __init__(self,app,view=None,stop=None,state=None):
        # state() is None when the work cannot be stopped, True while it is stopping.
        self.view=view or app.canvas
        super().__init__(self.view)
        self.app=app
        self.active=False
        self.title=self.desc=self.cheer=""
        self.percent=self.log=self.step=None
        self.shown=0.
        self.since=0
        self.state=state or self.job_state
        self.clock=QtCore.QTimer(self)
        self.clock.setInterval(40)
        self.clock.timeout.connect(self.refresh)
        self.stop=Q.QPushButton(tr("작업 중단"),self)
        self.stop.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stop.setStyleSheet("QPushButton{background:#493046;color:#ffd0db;padding:3px 10px}"
                                "QPushButton:hover{background:#69354d;color:white}"
                                "QPushButton:disabled{background:#33283a;color:#a58f9c}")
        self.stop.clicked.connect(lambda *_:stop() if stop else stop_job(app,app.job,app.note))
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.view.installEventFilter(self)
        super().hide()

    def job_state(self):
        if not self.app.job or self.app.installing or self.title=="PSD2Live 설치":
            return None
        return bool(getattr(self.app.job,"stop_requested",False))

    def eventFilter(self,watched,event):
        if event.type()==QtCore.QEvent.Type.Resize and self.isVisible():
            self.refresh()
        return False

    def mousePressEvent(self,event):
        event.accept()

    def show(self,title,desc="",percent=None,log=None):
        self.title,self.log=title,log
        self.step,self.desc,found=measure(desc)
        self.percent=found if percent is None else percent
        if not self.active:
            self.active=True
            self.cheer=""
            self.shown=0.
            self.since=time.monotonic()
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents,False)
            self.clock.start()
            super().show()
            self.raise_()
        self.refresh()

    def hide(self):
        self.active=False
        if not self.cheer:
            self.clock.stop()
            super().hide()

    def celebrate(self,text):
        """A short finish effect that never blocks the preview."""
        if self.active:
            return
        self.cheer=text
        self.since=time.monotonic()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.clock.start()
        super().show()
        self.raise_()
        self.refresh()

    def card(self):
        width=max(250,min(self.width()-32,520))
        return QtCore.QRectF((self.width()-width)/2,self.height()-self.HEIGHT-16,width,self.HEIGHT)

    def refresh(self):
        self.setGeometry(self.view.rect())
        if self.cheer and time.monotonic()-self.since>1.4:
            self.cheer=""
            self.hide()
            return
        if self.active and self.log:
            stage,self.percent=current_stage(self.log)
            self.desc=stage or self.desc
        target=self.percent or 0
        # Ease forward. A new stage starts again from its own value.
        self.shown=target if target<self.shown else min(target,self.shown+max(.4,(target-self.shown)*.12))
        state=self.state() if self.active else None
        self.stop.setVisible(state is not None)
        if state is not None:
            self.stop.setText(tr("중단 중…" if state else "작업 중단"))
            self.stop.setEnabled(not state)
            size=self.stop.sizeHint()
            card=self.card()
            self.stop.setGeometry(round(card.center().x()-size.width()/2),round(card.bottom()-size.height()-10),size.width(),size.height())
        self.update()

    def paintEvent(self,event):
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        t=time.monotonic()-self.since
        if self.active:
            self.paint_scene(p,t)
            self.paint_card(p,t)
        elif self.cheer:
            self.paint_cheer(p,t)
        p.end()

    @staticmethod
    def color(value,alpha):
        result=QtGui.QColor(value)
        result.setAlpha(max(0,min(255,round(alpha))))
        return result

    def paint_edge(self,p,angle,strength=1.):
        """Light that runs around the preview frame."""
        sweep=QtGui.QConicalGradient(self.rect().center(),angle)
        for at,value,alpha in ((0,T.ACC,255),(.12,T.MINT,200),(.3,T.MINT,0),(.5,T.ACC,0),(.62,T.ACC,170),(.8,T.MINT,0),(1,T.ACC,255)):
            sweep.setColorAt(at,self.color(value,alpha*strength))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for width,opacity in ((9,.25),(3,1.)):
            p.setOpacity(opacity)
            p.setPen(QtGui.QPen(QtGui.QBrush(sweep),width))
            p.drawRect(QtCore.QRectF(self.rect()).adjusted(2,2,-2,-2))
        p.setOpacity(1)

    def paint_scene(self,p,t):
        w,h=self.width(),self.height()
        if self.percent is None:
            line=h*(.5+.5*cos(t*1.6))
            p.fillRect(self.rect(),self.color(T.BG,130))
        else:
            line=h*(1-self.shown/100)
            p.fillRect(QtCore.QRectF(0,0,w,line),self.color(T.BG,170))
            p.fillRect(QtCore.QRectF(0,line,w,h-line),self.color(T.MINT,14))
        # The scan line glows above and below the part that is being worked on.
        glow=QtGui.QLinearGradient(0,line-46,0,line+46)
        glow.setColorAt(0,self.color(T.MINT,0))
        glow.setColorAt(.5,self.color(T.MINT,95+30*sin(t*5)))
        glow.setColorAt(1,self.color(T.MINT,0))
        p.fillRect(QtCore.QRectF(0,line-46,w,92),glow)
        p.fillRect(QtCore.QRectF(0,line-1,w,2),self.color(T.MINT,235))
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(30):
            life=(t*(.16+i%5*.035)+i*.618)%1
            x=w*((i*.381966+.07)%1)+9*sin(t*1.7+i)
            p.setBrush(self.color(T.ACC if i%3 else T.MINT,210*sin(life*3.1416)))
            size=1.3+i%4*.7
            p.drawEllipse(QtCore.QPointF(x,h*(1-life)),size,size)
        self.paint_edge(p,-t*110)

    def text(self,p,x,y,w,h,value,color,size,align=Qt.AlignmentFlag.AlignLeft):
        font=QtGui.QFont(self.font())
        font.setPixelSize(size)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QtGui.QColor(color))
        value=QtGui.QFontMetrics(font).elidedText(tr(value),Qt.TextElideMode.ElideRight,int(w))
        p.drawText(QtCore.QRectF(x,y,w,h),align|Qt.AlignmentFlag.AlignVCenter,value)

    def paint_card(self,p,t):
        card=self.card()
        p.setPen(line_pen(T.DOT))
        p.setBrush(self.color(T.PANEL,238))
        p.drawRoundedRect(card,12,12)
        p.save()
        p.translate(card.topLeft())
        width=card.width()
        right=Qt.AlignmentFlag.AlignRight
        side=106
        self.text(p,20,10,width-side-28,26,self.title,T.FG,18)
        self.text(p,20,36,width-side-28,22,self.desc,T.DIM,13)
        if self.percent is None:
            dots="●"*(1+int(t*2.5)%3)
            self.text(p,width-side-18,14,side,24,"처리 중",T.MINT,18,right)
            self.text(p,width-side-18,38,side,18,dots,T.ACC,11,right)
        else:
            self.text(p,width-side-18,10,side,40,f"{round(self.shown)}%",T.MINT,34,right)
        length=width-40
        track=QtCore.QRectF(20,66,length,12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(T.SOFT))
        p.drawRoundedRect(track,6,6)
        if self.percent is None:
            part=length*.28
            fill=QtCore.QRectF(20+(length-part)*(.5+.5*sin(t*2.4)),66,part,12)
        else:
            fill=QtCore.QRectF(20,66,length*self.shown/100,12)
        if fill.width()>0:
            paint=QtGui.QLinearGradient(fill.topLeft(),fill.topRight())
            paint.setColorAt(0,QtGui.QColor(T.ACC))
            paint.setColorAt(1,QtGui.QColor(T.MINT))
            clip=QtGui.QPainterPath()
            clip.addRoundedRect(fill,6,6)
            p.fillPath(clip,paint)
            p.save()
            p.setClipPath(clip)
            shine=20+(length+120)*(t*.55%1)-120
            light=QtGui.QLinearGradient(shine,0,shine+120,0)
            light.setColorAt(0,QtGui.QColor(255,255,255,0))
            light.setColorAt(.5,QtGui.QColor(255,255,255,130))
            light.setColorAt(1,QtGui.QColor(255,255,255,0))
            p.fillRect(QtCore.QRectF(shine,66,120,12),light)
            p.restore()
        # Long work has several stages. The percentage belongs to the bright one.
        if self.step:
            now,total=self.step
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(1,total+1):
                p.setBrush(self.color(T.MINT if i<now else T.ACC if i==now else T.DOT,255 if i!=now else 175+80*sin(t*5)))
                p.drawRoundedRect(QtCore.QRectF(20+(i-1)*15,105,11,5),2.5,2.5)
            self.text(p,20,84,100,18,f"{now}/{total} 단계",T.ACC,12)
        elif self.percent is not None:
            self.text(p,20,96,90,18,"단계 진행률",T.ACC,12)
        self.text(p,width-110,96,90,18,f"경과  {int(t)//60:02}:{int(t)%60:02}",T.DIM,12,right)
        p.restore()

    def paint_cheer(self,p,t):
        fade=max(0.,1-t/1.4)
        center=QtCore.QPointF(self.rect().center())
        self.paint_edge(p,-t*400,fade)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for delay in (0,.18):
            grow=max(0.,t-delay)
            p.setPen(QtGui.QPen(self.color(T.MINT,200*fade),3))
            p.drawEllipse(center,grow*self.width()*.55,grow*self.width()*.55)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(36):
            angle=i*2.39996
            reach=(90+i%6*34)*(1-(1-min(1,t/1.2))**3)
            p.setBrush(self.color(T.ACC if i%2 else T.MINT,255*fade))
            p.drawEllipse(center+QtCore.QPointF(cos(angle)*reach,sin(angle)*reach),2.2+i%3,2.2+i%3)
        p.setOpacity(min(1,fade*2))
        chip=QtCore.QRectF(center.x()-110,center.y()-24,220,48)
        p.setBrush(self.color(T.PANEL,240))
        p.drawRoundedRect(chip,24,24)
        self.text(p,chip.x()+10,chip.y(),200,48,"✓  "+self.cheer,T.MINT,18,Qt.AlignmentFlag.AlignHCenter)
        p.setOpacity(1)
