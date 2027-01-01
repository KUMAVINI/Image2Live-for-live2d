# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""All motions of a character as moving pictures: play, change, name, save as GIF or delete them."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets as Q
from PySide6.QtCore import Qt

from activity import Task
from animate import deal, follow, mix, swap
import keyframes as kf
import layers
import live
import motion
import panels as mb
from previews import finished
import rigging
import themes as T
from language import Raw, tr
from workspace import Picture, box, button, entry, label, line_pen, prompt, row, scrolled

SIDE=176
STEPS=14


def open_library(app):
    if app.job:
        app.note("진행 중인 작업이 끝나면 모션을 볼 수 있어요.")
    elif not app.completed or app.rig_version!=app.version:
        app.with_model(lambda:open_library(app))
    else:
        Library(app)


def play(app,folder):
    """Show a saved motion in the main preview."""
    item=next((m for m in motion.own(folder.parent) if m["folder"]==folder),None)
    if item is None:
        app.note("모션 파일이 없어요. 지웠거나 옮겼는지 확인하세요.")
        return False
    app.edit_view()
    app.custom_folder,app.custom_name=folder,item["name"]
    app.gallery.forget()
    frames=sorted((folder/"frames").glob("*.png"))
    # What ends as it began goes on until it is stopped, here and in a GIF.
    app.gallery.prompted="custom",item["seconds"],0 if item["loop"] else 1
    app.use_clip("custom",frames,max(1,len(frames)-1)/item["seconds"])
    return True


class Reader(QtCore.QObject):
    """Loads small pictures of frames without holding up the window."""
    read=QtCore.Signal(object,int,object)

    def __init__(self,owner,done):
        super().__init__(owner)
        self.pool=ThreadPoolExecutor(2)
        self.closed=False
        self.done=done
        self.read.connect(self.deliver)

    def deliver(self,key,index,image):
        self.done(key,index,image)

    def ask(self,key,index,path,edge):
        def work():
            if self.closed:
                return
            reader=QtGui.QImageReader(str(path))
            reader.setScaledSize(reader.size().scaled(edge,edge,Qt.AspectRatioMode.KeepAspectRatio))
            image=reader.read()
            try:
                self.read.emit(key,index,image)
            except RuntimeError:
                pass  # The page is gone.
        self.pool.submit(work)

    def close(self):
        self.closed=True
        self.pool.shutdown(wait=False,cancel_futures=True)


class Flow(Q.QWidget):
    """As many cards in a line as fit."""
    def __init__(self):
        super().__init__()
        self.items=[]
        self.grid=Q.QGridLayout(self)
        self.grid.setContentsMargins(0,0,0,0)
        self.grid.setSpacing(12)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignTop)
        self.columns=0

    def fill(self,items):
        for item in self.items:
            if item not in items:
                item.hide()
                item.deleteLater()
        self.items=items
        self.columns=0
        self.arrange()

    def arrange(self):
        columns=max(1,(self.width()+12)//(SIDE+20+12))
        if columns==self.columns:
            return
        self.columns=columns
        for item in self.items:
            self.grid.removeWidget(item)
        for i,item in enumerate(i for i in self.items if not i.gone):
            self.grid.addWidget(item,i//columns,i%columns)
            item.show()

    def filter(self,query):
        for item in self.items:
            item.gone=query not in item.words
            item.setVisible(not item.gone)
        self.columns=0
        self.arrange()
        return sum(not i.gone for i in self.items)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.arrange()


class Tile(Q.QFrame):
    """One motion: its picture plays under the pointer, a click plays it large."""
    def __init__(self,name,detail,chosen,buttons):
        super().__init__()
        self.gone=False
        self.words=name.casefold()
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFixedWidth(SIDE+20)
        column=Q.QVBoxLayout(self)
        column.setContentsMargins(10,10,10,8)
        column.setSpacing(5)
        self.picture=Picture("",None,SIDE)
        self.picture.setToolTip(tr("눌러서 재생"))
        self.picture.setAccessibleName(name)
        self.picture.chosen=chosen
        column.addWidget(self.picture)
        self.title=label(Raw(name),"accent" if chosen else "",elide=True)
        self.title.setStyleSheet("font-weight:bold")
        column.addWidget(self.title)
        column.addWidget(label(detail,"dim",elide=True))
        row(column,*buttons,spacing=5)
        column.addStretch(1)

    def paintEvent(self,event):
        """The card under the pointer lights up as a whole."""
        over=follow(self,"over",self.isEnabled() and self.underMouse(),.18)
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setPen(line_pen(mix(T.SOFT,T.ACC,.55*over)))
        p.setBrush(mix(T.SOFT,T.HOVER,.5*over))
        p.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),8,8)
        p.end()


class Library:
    def __init__(self,app):
        self.app=app
        self.live=None
        self.tiles={}
        self.frames={}
        self.docs={}
        page=self.win=mb.Panel(app,"모션 보관함",back=self.close,surface="panel")
        page.library=self
        self.reader=Reader(page,self.arrived)
        c=page.content
        self.search=entry("","모션 이름 검색")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(260)
        self.search.textChanged.connect(self.filter)
        from motion_lab import open_tool,tools
        self.more=button("고급 도구",lambda:self.leave(lambda:open_tool(app,tools)))
        self.more.setToolTip("PSD2Live 프로젝트 안의 모션, 물리 굽기, 템플릿")
        row(c,button("＋ 새 모션 만들기",lambda:self.make("blank"),True),self.search,None,self.more,spacing=10)
        self.status=label("그림 위에 마우스를 올리면 움직이고, 누르면 크게 재생합니다.","mint",elide=True)
        c.addWidget(self.status)
        inner=box("panel",(0,0,8,0),10)
        self.mine_title=label("",big=True)
        inner.column.addWidget(self.mine_title)
        self.empty=label("아직 만든 모션이 없어요. 새 모션 만들기를 누르거나 아래 기본 모션을 바꿔 보세요.","dim",wrap=True)
        inner.column.addWidget(self.empty)
        self.mine=Flow()
        inner.column.addWidget(self.mine)
        self.others_title=label("다른 작업에서 만든 모션",big=True)
        inner.column.addWidget(self.others_title)
        self.others=Flow()
        inner.column.addWidget(self.others)
        inner.column.addSpacing(8)
        self.base_title=label("기본 모션",big=True)
        inner.column.addWidget(self.base_title)
        self.base=Flow()
        inner.column.addWidget(self.base)
        self.nothing=label("일치하는 모션이 없습니다.","dim")
        inner.column.addWidget(self.nothing)
        inner.column.addStretch(1)
        self.area=scrolled(inner)
        c.addWidget(self.area,1)
        self.fill_mine()
        self.fill_base()
        self.filter()
        deal(self.area.viewport(),[*self.mine.items,*self.base.items])
        self.find_others()

    # ------------------------------------------------------------ cards

    def fill_mine(self):
        app=self.app
        items=[]
        self.waiting=motion.drafts(app.completed)
        for path in self.waiting:
            name=kf.name(path)
            bin=button("삭제",lambda f=path,n=name:self.delete(f,n),small=True)
            tile=Tile(name,"만들던 모션",False,((button("이어서 만들기",lambda f=path:self.make(f),small=True),1),bin))
            tile.picture.setToolTip(tr("이어서 만들기"))
            tile.picture.action=lambda f=path:self.make(f)
            self.connect(path,tile,[])
            items.append(tile)
        found=motion.own(app.completed)
        for m in found:
            folder=m["folder"]
            change=button("편집",lambda f=folder:self.edit(f),small=True)
            change.setEnabled(m["editable"])
            if not m["editable"]:
                change.setToolTip("음성이나 고급 도구로 만든 모션은 자세를 편집할 수 없어요.")
            gif=button("GIF",lambda f=folder:self.gif(f),small=True)
            gif.setToolTip("재생하고 GIF로 저장")
            dots=button("⋯",None,small=True)
            dots.action=lambda f=folder,b=dots,m=m:self.menu_for(f,m,b)
            dots.setToolTip("이름 변경, 복제, 삭제")
            dots.setFixedWidth(34)
            tile=Tile(m["name"],f"{m['seconds']:.1f}초"+(" · 음성 립싱크" if m["voice"] else ""),app.clip=="custom" and app.custom_folder==folder,
                      ((change,1),(gif,1),dots))
            tile.picture.action=lambda f=folder:self.show(f)
            self.connect(folder,tile,sorted((folder/"frames").glob("*.png")))
            items.append(tile)
        self.mine.fill(items)
        self.mine_title.setText(f"내가 만든 모션   {len(items)}")
        self.empty.setVisible(not items)
        if self.live and self.live.params:
            self.pose(self.waiting)

    def find_others(self):
        """What was made for other characters. Reading many folders takes a moment."""
        task=Task(lambda:[(m,sorted((m["folder"]/"frames").glob("*.png"))) for m in motion.others(self.app.completed)])
        def show():
            if task.poll() is None:
                self.win.after(40,show)
                return
            items=[]
            for m,frames in task.result.result() if task.poll()==0 else ():
                use=button("이 캐릭터에 쓰기",lambda f=m["folder"]:self.make(f),small=True)
                use.setToolTip("같은 자세를 이 캐릭터로 옮겨서 엽니다. 원래 모션은 그대로 있습니다.")
                tile=Tile(m["name"],Raw((m["work"].stem+" · " if m["work"] else "")+tr(f"{m['seconds']:.1f}초")),False,((use,1),))
                tile.picture.setToolTip(tr("이 캐릭터에 쓰기"))
                tile.picture.action=lambda f=m["folder"]:self.make(f)
                self.connect(m["folder"],tile,frames)
                items.append(tile)
            if items:
                swap(self.area.viewport())
            self.others.fill(items)
            self.filter()
            deal(self.area.viewport(),items)
        self.win.after(0,show)

    def fill_base(self):
        """The motions that every model has, from the frames that are drawn already."""
        app=self.app
        plan=app.planned
        folders={key:folder for key,_,folder in plan[1]} if plan and plan[0]==(app.completed,app.version) else {}
        items,bare=[],[]
        for key,length in app.available.items():
            name=tr(motion.CLIPS[key][0])
            buttons=()
            if key in kf.STARTERS:
                change=button("바꿔서 내 모션으로",lambda k=key:self.make(k),small=True)
                change.setToolTip("이 움직임에서 시작해 자세를 바꿉니다. 기본 모션은 그대로 있습니다.")
                buttons=((change,1),)
            tile=Tile(name,f"{length:.1f}초",key==app.clip,buttons)
            tile.picture.action=lambda k=key:self.show_basic(k)
            frames=finished(folders[key]) if key in folders else []
            self.connect(key,tile,frames)
            if not frames:
                bare.append(key)
            items.append(tile)
        self.base.fill(items)
        self.bare=bare
        if (self.bare or self.waiting) and rigging.ready():
            # Motions that nobody has played yet are posed by the model itself.
            self.live=live.model(app,self)
            if self.live.params:
                self.model_ready()

    def connect(self,key,tile,frames):
        self.tiles[key]=tile
        self.frames[key]=frames
        tile.picture.entered=lambda:self.move(key)
        if frames:
            # Motions begin at rest. A third of the way in tells more.
            self.reader.ask(key,-1,frames[len(frames)*36//100],2*SIDE)

    def move(self,key):
        picture=self.tiles[key].picture
        if picture.frames:
            return
        if frames:=self.frames[key]:
            picture.frames=[None]*min(STEPS*2,len(frames))
            for i in range(len(picture.frames)):
                self.reader.ask(key,i,frames[i*len(frames)//len(picture.frames)],SIDE)
        elif key in self.docs:
            picture.frames=[None]*STEPS
            for i in range(STEPS):
                doc=self.docs[key]
                self.live.small((key,i),kf.pose_at(doc,self.live.params,doc["length"]*i/STEPS),(0,0,*self.app.size),SIDE)

    def arrived(self,key,index,image):
        tile=self.tiles.get(key)
        if tile is None or image.isNull():
            return
        if index<0:
            tile.picture.show_picture(image)
        elif index<len(tile.picture.frames):
            tile.picture.frames[index]=image
            seconds=self.app.available.get(key) or (self.docs[key]["length"] if key in self.docs else len(self.frames[key])/20)
            tile.picture.run(max(40,round(1000*seconds/len(tile.picture.frames))))

    def model_ready(self):
        self.pose([*self.waiting,*self.bare])

    def pose(self,keys):
        """Pictures for motions that have no frames."""
        params=self.live.params
        hood=layers.hooded(self.app.parts)
        for key in keys:
            try:
                self.docs[key]=(kf.load(key,params) if isinstance(key,Path) else
                                kf.starter(key,params,hood) if key in kf.STARTERS else kf.glimpse(key,params))
            except ValueError:
                continue
            self.live.small((key,-1),kf.peak(self.docs[key],params),(0,0,*self.app.size),SIDE)

    def model_drew(self,key,image):
        self.arrived(*key,image)

    def model_failed(self,reason):
        self.live=None  # These cards stay without a picture. They still play.

    def filter(self,*_):
        query=self.search.text().casefold().strip()
        mine,others,base=(flow.filter(query) for flow in (self.mine,self.others,self.base))
        self.mine_title.setVisible(bool(mine) or not query)
        self.empty.setVisible(not self.mine.items and not query)
        self.others_title.setVisible(bool(others))
        self.others.setVisible(bool(others))
        self.base_title.setVisible(bool(base))
        self.nothing.setVisible(bool(query) and not mine and not others and not base)

    # ------------------------------------------------------------ actions

    def leave(self,action):
        self.close()
        action()

    def make(self,start=None):
        from motion_studio import open_studio
        self.leave(lambda:open_studio(self.app,None,start))

    def edit(self,folder):
        from motion_studio import open_studio
        self.leave(lambda:open_studio(self.app,folder))

    def show(self,folder):
        self.leave(lambda:play(self.app,folder))

    def show_basic(self,key):
        self.leave(lambda:self.app.show_clip(key))

    def gif(self,folder):
        self.leave(lambda:play(self.app,folder) and self.app.export("gif"))

    def menu_for(self,folder,item,at):
        menu=self.menu=Q.QMenu(self.win)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        for title,action,on in (("이름 변경",lambda:self.rename(folder,item["name"]),True),
                                ("복제해서 편집",lambda:self.make(folder),item["editable"]),
                                ("폴더 열기",lambda:os.startfile(folder),True),
                                ("삭제",lambda:self.delete(folder,item["name"]),True)):
            menu.addAction(tr(title),lambda *_,f=action:f()).setEnabled(on)
        menu.popup(at.mapToGlobal(QtCore.QPoint(0,at.height())))

    def refresh(self):
        app=self.app
        app.gallery.forget()
        app.workflow()
        self.fill_mine()
        self.filter()

    def rename(self,folder,name):
        new=prompt(self.win,"이름 변경","모션 이름",name)
        if new and new[:64]!=name:
            try:
                motion.rename(folder,new[:64])
            except (OSError,ValueError) as exc:
                mb.showerror("저장하지 못했어요",str(exc),parent=self.win)
                return
            if self.app.clip=="custom" and self.app.custom_folder==folder:
                self.app.custom_name=new[:64]
            self.refresh()
            self.status.setText("이름을 바꿨어요.")

    def delete(self,folder,name):
        app=self.app
        if app.saving:
            self.status.setText("저장이 끝난 뒤 삭제하세요.")
            return
        if not mb.ask("모션 삭제",name+" 모션을 휴지통으로 옮길까요?",[("휴지통으로 이동",True),("취소",False)],self.win,False):
            return
        if app.clip=="custom" and app.custom_folder==folder:
            app.edit_view()
        self.tiles[folder].setEnabled(False)
        self.status.setText("휴지통으로 옮기는 중이에요. 잠시만 기다려 주세요.")
        task=Task(lambda:motion.recycle_motion(app.completed,folder))
        def finish():
            if task.poll() is None:
                self.win.after(60,finish)
                return
            self.refresh()
            self.status.setText("모션을 휴지통으로 옮겼어요." if not folder.exists() else
                                "모션을 옮기지 못했어요. 폴더나 파일을 연 프로그램을 닫고 다시 시도하세요.")
        finish()

    def close(self):
        self.reader.close()
        if self.live:
            self.live.release()
        self.win.dismiss()
