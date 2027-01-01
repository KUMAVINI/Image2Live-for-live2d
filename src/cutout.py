# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Interactive foreground and accessory review before See-through inference."""
import json
import subprocess
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageOps
from PySide6 import QtCore
from PySide6.QtCore import Qt

import engine
import background_ai as ai
import panels as messagebox
import layers
import people
import segment
import themes as T
from language import tr
from activity import Activity, stop_job
from workspace import Dial, Radios, View, box, button, check, label, line_pen, pixmap, prompt, row, scrolled, stack


def align(image,size):
    # Match See-through's center_square_pad_resize, including odd dimensions.
    w,h=image.size
    side=max(w,h)
    if size[0]!=size[1]:
        return image.resize(size,Image.Resampling.LANCZOS)
    square=Image.new(image.mode,(side,side))
    square.paste(image,((side-w)//2,(side-h)//2))
    return square.resize(size,Image.Resampling.LANCZOS)


def framed(alpha):
    """Whether a picture still has its background. A figure leaves gaps in its outline.

    A photo fills it, also with round corners or an empty margin around it."""
    small=alpha.copy()
    small.thumbnail((256,256),Image.Resampling.BOX)
    solid=np.asarray(small)>=128
    rows=np.flatnonzero(solid.any(1))
    if not len(rows):
        return False
    edges=solid.argmax(1)[rows],solid.shape[1]-solid[:,::-1].argmax(1)[rows]
    points=sorted({(int(x),int(y)+k) for edge in edges for x,y in zip(edge,rows) for k in (0,1)})
    def half(points):
        line=[]
        for x,y in points:
            while len(line)>1 and (line[-1][0]-line[-2][0])*(y-line[-2][1])<=(line[-1][1]-line[-2][1])*(x-line[-2][0]):
                line.pop()
            line.append((x,y))
        return line[:-1]
    hull=half(points)+half(points[::-1])
    area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(hull,hull[1:]+hull[:1])))/2
    return bool(solid.sum()>.97*area)


def protect(folder,size,parts):
    guard=folder/"accessory.png"
    if not guard.exists():
        return parts
    with Image.open(folder/"input.png") as raw:
        source=align(raw.convert("RGBA"),size)
    with Image.open(guard) as raw:
        painted=align(raw.convert("L"),size)
    hat=next((p for p in reversed(parts) if p.name.strip().lower()=="headwear"),None)
    # Limit automatic colour restoration to the visible portion of the predicted hat.
    if hat is not None:
        alpha=Image.new("L",size)
        alpha.paste(hat.image.getchannel("A"),(hat.x,hat.y))
        for other in parts[parts.index(hat)+1:]:
            if other.visible:
                cover=Image.new("L",size)
                cover.paste(other.image.getchannel("A"),(other.x,other.y))
                alpha=ImageChops.subtract(alpha,cover)
        mask=ImageChops.multiply(source.getchannel("A"),alpha)
        mask=mask.crop((hat.x,hat.y,hat.x+hat.image.width,hat.y+hat.image.height))
        fresh=source.crop((hat.x,hat.y,hat.x+hat.image.width,hat.y+hat.image.height))
        original_alpha=hat.image.getchannel("A")
        hat.image=Image.composite(fresh,hat.image,mask)
        hat.image.putalpha(original_alpha)
    if painted.getbbox():
        source.putalpha(ImageChops.multiply(source.getchannel("A"),painted))
        box=source.getbbox()
        if box:
            parts.append(layers.Part("headwear detail",source.crop(box),*box[:2]))
    return parts


class Review:
    def __init__(self,app,auto=False,refine=False,parts_only=False):
        self.app=app
        self.original=layers.render(app.size,app.parts)
        self.alpha=self.original.getchannel("A")
        self.mask=Image.new("L",app.size,255)
        self.marks=Image.new("L",app.size)
        self.history=[]
        self.future=[]
        self.edited=False
        self.zoom=1.
        self.pan=(0,0)
        self.tool=2
        self.busy=False
        self.auto=False
        self.tried=False  # Removing the background was started on this page.
        self.looked=False  # Whether there is more than one person is settled.
        self.people=None  # The person of every pixel, for a click on the picture.
        self.kind=""
        self.last=self.anchor=self.photo=self.mouse=None
        self.path_points=[]
        self.strokes=[]
        self.plate=app.plate
        self.scene_source=self.scene_path=None
        self.generated=False
        self.temp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.path=Path(self.temp.name)
        win=self.win=messagebox.docked(app,"배경과 소품",self.leave)
        app.review=win
        self.overlay=check("제거 영역 표시",False,self.draw)
        self.zoom_text=label("","dim")
        row(win.top.column,self.overlay,None,self.zoom_text,button("−",lambda:self.magnify(1/1.4),small=True),
            button("＋",lambda:self.magnify(1.4),small=True),button("맞춤",self.fit,small=True))
        self.edge=Dial("경계 기준",0,99,50,suffix="%")
        self.edge.changed.connect(self.edge_changed)
        self.soft=button("원래 경계",lambda:self.edge.set(0,False),small=True)
        self.plate_bar=box()
        self.other_bar=box()
        self.fast=check("간편 채우기",False,self.change_fill)
        self.alone=check("배경만 보기",False,self.draw)
        self.scene_save=button("배경 PNG 저장",self.save_scene,small=True)
        row(self.plate_bar.column,self.fast,self.alone,None)
        self.plate_bar.column.addWidget(self.scene_save)
        view=self.view=View(self.paint_view,self.draw)
        view.press={Qt.MouseButton.LeftButton:self.begin,Qt.MouseButton.MiddleButton:self.pan_begin}
        view.drag={Qt.MouseButton.LeftButton:self.paint,Qt.MouseButton.MiddleButton:self.pan_drag}
        view.release=self.release
        view.hover=self.cursor
        view.leave=lambda:self.cursor(None)
        view.wheel=lambda point,delta:self.magnify(1.3 if delta>0 else 1/1.3,point)
        win.mount(view)
        self.proc=None
        self.activity=Activity(app,view,lambda:stop_job(win,self.proc,self.say),
                               lambda:None if self.proc is None else bool(getattr(self.proc,"stop_requested",False)))
        self.note=win.status
        self.history_buttons=[button("↶ 실행 취소",self.undo,small=True),button("↷ 다시 실행",self.redo,small=True)]
        self.history_buttons[0].setToolTip("Ctrl+Z")
        self.history_buttons[1].setToolTip("Ctrl+Y")
        row(win.bottom.column,*self.history_buttons,None,button("원본으로",self.reset,small=True))
        self.update_history()
        win.shortcuts.update({
            "Ctrl+z":self.undo,"Ctrl+y":self.redo,"Ctrl+Shift+z":self.redo,"Escape":self.escape,
            "b":lambda:self.choose(1),"e":lambda:self.choose(2),"h":lambda:self.choose(3),"l":lambda:self.choose(4),
            "[":lambda:self.width.nudge(-2),"]":lambda:self.width.nudge(2),
            "plus":lambda:self.magnify(1.3),"minus":lambda:self.magnify(1/1.3),"0":self.fit})

        side=win.side
        panel=box("panel",(0,4,8,4),6)
        self.scroll=scrolled(panel)
        side.column.addWidget(self.scroll,1)
        c=panel.column
        c.addWidget(label("01    배경",big=True))
        self.mode=Radios([("remove","투명하게 제거"),("keep","원래 배경 유지 · AI로 빈자리 채우기"),
                          ("file","다른 배경 이미지 선택")],"file" if app.plate is not None else "remove",self.mode_changed)
        stack(c,*self.mode.items.values())
        self.backend=ai.selected()
        self.models={k:button("",lambda k=k:self.pick_model(k),small=True) for k in ("anime","biref","mask")}
        row(c,*[(b,1) for b in self.models.values()],spacing=4)
        self.show_models()
        c.addWidget(button("배경 자동으로 지우기",lambda:self.run("mask")))
        c.addWidget(self.plate_bar)
        c.addSpacing(6)
        c.addWidget(label("02    경계와 소품",big=True))
        self.buttons=[button(text,lambda n=k:self.choose(n),small=True)
                      for k,text in [(1,"복원 B"),(2,"지우기 E"),(3,"모자 H"),(4,"올가미 L")]]
        row(c,*[(b,1) for b in self.buttons],spacing=4)
        row(c,(self.edge,1),self.soft,spacing=12)
        self.width=Dial("브러시 크기   [  /  ]",2,110,24,suffix="px")
        self.width.changed.connect(lambda *_:self.view.update())
        c.addWidget(self.width)
        self.headwear=check("모자 착용 · 머리 분석 범위 확대")
        self.guard=check("모자 · 머리 장식 원본 색 유지")
        self.check=check("파츠 분리만 · 자동 리깅 끄기",parts_only,lambda:None if self.busy else self.refresh_scene())
        self.hint=label("","dim",wrap=True)
        stack(c,self.headwear,self.guard,self.check,self.hint)
        c.addSpacing(6)
        c.addWidget(label("03    다른 사람",big=True))
        self.find=button("자동으로 찾기",self.look,small=True)
        self.pick=button("직접 고르기",self.choose_other,small=True)
        row(c,(self.find,1),(self.pick,1),spacing=4)
        c.addWidget(self.other_bar)
        self.stay=check("그림에 그대로 남기기",True)
        self.stay.setToolTip("끄면 다른 사람을 그림에서 뺍니다. 가려져 있던 부분은 새로 그리지 않습니다.")
        self.front=check("캐릭터보다 앞에 있음")
        self.front.setToolTip("움직일 때 겹치는 순서입니다. 제작한 뒤 파츠 목록에서도 바꿀 수 있어요.")
        stack(self.other_bar.column,self.stay,self.front,button("모두 한 캐릭터예요",self.join,small=True))
        self.other_bar.hide()
        c.addStretch(1)
        foot=box("panel",spacing=6)
        side.column.addWidget(foot)
        foot.column.addWidget(button("캐릭터만 PNG 저장",self.export))
        if len(app.parts)>1:
            foot.column.addWidget(button("기존 파츠에 배경만 적용",self.apply_only))
        self.accept_btn=button("이대로 AI 제작",self.accept,True)
        foot.column.addWidget(self.accept_btn)
        self.locked_controls=[self.edge,self.soft,self.fast,self.alone,self.accept_btn,*self.mode.items.values(),
                              self.find,self.pick,self.other_bar]
        self.transparent=not framed(self.alpha)
        self.choose(2)
        self.say("기존 투명 영역을 유지합니다. 필요하면 경계를 다듬으세요." if self.transparent else
                 "배경 자동으로 지우기를 누르거나, 지우기와 올가미로 직접 지우세요.")
        self.refresh_scene()
        if auto:
            win.after(0,self.accept)
        elif refine or not self.transparent and len(app.parts)==1:
            win.after(0,self.run,"mask")

    def show_models(self):
        for key,name in (("anime","Anime"),("biref","BiRefNet"),("mask","기본")):
            active=key==self.backend
            self.models[key].set(text=("✓ " if active else "")+name+("" if ai.ready(key) else " ↓"),selected=active)
            self.models[key].setToolTip("" if ai.ready(key) else "처음 선택할 때 모델을 내려받습니다.")

    def pick_model(self,key):
        if self.busy:
            return
        if not ai.ready(key):
            if not engine.has("torch","torchvision","safetensors") or not engine.UV.is_file():
                self.say("환경 설정 → AI 설치에서 기본 환경을 먼저 설치하세요.")
                return
            name="Anime Segmentation (204 MB)" if key=="anime" else "BiRefNet HR-Matting (444 MB) 및 timm"
            if messagebox.askyesno("배경 제거 모델 설치",name+"을 설치할까요? 모델과 실행 코드를 내려받고 이후에는 오프라인으로 처리합니다.",parent=self.win):
                self.fetch(key,name,lambda:self.run("mask"))
            return
        self.say({"anime":"Anime · 애니 캐릭터 전용","biref":"BiRefNet · 고정밀 경계","mask":"기본 · OpenCV"}[key])
        self.use(key)
        if self.tried or not self.transparent:
            self.run("mask")

    def fetch(self,key,name,then):
        """Download a model, then go on with what needed it."""
        sam=key=="sam"
        ready=segment.ready if sam else lambda:ai.ready(key)
        self.say(name+" 설치 중…")
        try:
            proc=subprocess.Popen([engine.PY,segment.__file__ if sam else ai.__file__,"install" if sam else key],
                                  creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            self.say("AI 환경의 Python 실행 경로를 확인하세요.")
            return
        self.lock(True)
        self.proc=proc
        self.activity.show("SAM 2.1 Tiny 설치" if sam else "배경 제거 모델 설치",name)
        def wait():
            if proc.poll() is None:
                self.win.after(250,wait)
                return
            self.proc=None
            self.lock(False)
            self.refresh_scene()
            self.activity.hide()
            if getattr(proc,"stop_requested",False):
                self.say("설치를 중단했어요. 모델을 다시 선택하면 이어서 받습니다.")
                return
            if proc.returncode or not ready():
                self.say("모델 설치 실패 · 인터넷 연결과 저장 공간을 확인하고 다시 선택하세요.")
                return
            if not sam:
                self.use(key)
            then()
        wait()

    def better_model(self,then):
        """The basic way often leaves the background. Offer a model once. True unless the basic way goes on."""
        if ai.saved()=="mask" or not engine.has("torch","torchvision","safetensors") or not engine.UV.is_file():
            return False
        answer=messagebox.ask("배경 제거 모델 설치","기본 방식은 배경이 남기 쉬워요. 애니 캐릭터용 모델(204 MB)을 한 번 받으면 훨씬 깨끗하게 지웁니다.",
                              [("받고 계속","get"),("기본 방식으로 계속","basic")],self.win)
        if answer=="get":
            self.fetch("anime","Anime Segmentation (204 MB)",then)
        elif answer:
            self.use("mask")
        return answer!="basic"

    def others(self):
        """Where the people are who will not move, or None."""
        area=self.marks.point(lambda x:255 if x==5 else 0)
        return area if area.getbbox() else None

    def set_others(self,area):
        """Mark these people. What was erased by hand stays erased."""
        self.marks=self.marks.point(lambda x:0 if x==5 else x)
        area=ImageChops.multiply(area,self.foreground().getchannel("A").point(lambda x:255 if x else 0))
        self.marks.paste(5,mask=ImageChops.multiply(area,self.marks.point(lambda x:0 if x==2 else 255)))
        self.order()
        self.draw()
        # The choices about them may lie below the visible part of a small window.
        self.win.after(0,self.scroll.ensureWidgetVisible,self.other_bar)

    def order(self):
        solid=np.asarray(self.foreground().getchannel("A"))>128
        other=np.asarray(self.marks)==5
        self.front.setChecked(people.in_front(solid&~other,solid&other))

    def labelled(self,chosen):
        return Image.fromarray(np.isin(self.people,chosen).astype(np.uint8)*255)

    def look(self,then=None):
        """Find out whether other people are in the picture, in the background. True when that has started.

        It goes on with `then` when there is only one, or waits for a choice."""
        if self.busy:
            return False
        if not engine.has("cv2","numpy","PIL"):
            if not then:
                self.say("환경 설정 → AI 설치에서 기본 환경을 먼저 설치하세요.")
            return False
        if framed(self.foreground().getchannel("A")):
            self.say("배경 자동으로 지우기를 누르거나, 지우기와 올가미로 직접 지우세요.")
            return False
        self.say("그림에 다른 사람이 있는지 확인하고 있어요…")
        mask=self.foreground().getchannel("A")
        def write():
            self.original.save(self.path/"source.png",compress_level=1)
            mask.save(self.path/"mask.png",compress_level=1)
            for name in ("people.json","people.png"):
                (self.path/name).unlink(missing_ok=True)
        if not self.aside("인물 확인","그림을 준비하는 중",write):
            return True
        try:
            with (self.path/"people.log").open("wb") as log:
                proc=subprocess.Popen([engine.PY,"-X","utf8",people.__file__,self.path],
                                      stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            return False
        self.lock(True)
        self.proc=proc
        self.activity.show("인물 확인","캐릭터가 몇 명인지 찾는 중")
        def wait():
            if proc.poll() is None:
                self.win.after(100,wait)
                return
            self.proc=None
            self.activity.hide()
            self.lock(False)
            self.refresh_scene()
            if getattr(proc,"stop_requested",False):
                self.say("인물 확인을 중단했어요. 제작 버튼을 다시 누르면 처음부터 확인합니다.")
                return
            self.looked=True
            try:
                found=json.loads((self.path/"people.json").read_text("ascii"))
                with Image.open(self.path/"people.png") as im:
                    label=np.array(im.convert("L"))
            except (OSError,ValueError):
                found=dict(kind="failed",count=0)
            self.found(found["kind"],found["count"],label if found["kind"] in ("people","piece") else None,then)
        wait()
        return True

    def found(self,kind,count,label,then):
        """Show who was found. The choice is up to the user."""
        if kind=="model":
            answer=messagebox.ask("여러 명이 있는 그림",f"캐릭터를 {count}명 찾았어요. 한 명씩 나누려면 SAM 2.1 Tiny(156 MB)가 필요합니다. 한 번만 받으면 됩니다.",
                                  [("받고 계속","get"),("나누지 않고 계속" if then else "닫기","go")],self.win)
            if answer=="get":
                self.fetch("sam","SAM 2.1 Tiny (156 MB)",lambda:self.look(then))
            elif answer and then:
                then()
            return
        if label is None:
            if then:
                then()
            else:
                self.say("인물 확인 실패 · 직접 고르기로 표시하세요." if kind=="failed" else
                         "다른 사람을 찾지 못했어요. 있다면 직접 고르기로 표시하세요.")
            return
        edited=self.edited
        self.remember(False)
        self.edited=edited
        self.kind,self.people=kind,label
        # The largest one is most likely the character to move.
        main=int(np.bincount(label[label>0]).argmax())
        self.overlay.setChecked(False)
        self.choose(5)
        self.set_others(self.labelled([i for i in range(1,label.max()+1) if i!=main]))
        self.say(f"캐릭터를 {count}명 찾았어요. 움직일 캐릭터를 클릭한 뒤 제작 버튼을 누르세요. 분홍색은 움직이지 않습니다." if kind=="people" else
                 "분홍색 부분은 다른 사람으로 보여요. 맞으면 제작 버튼을, 같은 캐릭터라면 분홍색을 클릭하세요.")

    def choose_person(self,x,y):
        """A click on a person who was found."""
        who=int(self.people[y,x])
        if not who:
            return
        if self.kind=="people":
            chosen=[i for i in range(1,self.people.max()+1) if i!=who]
        else:
            if who==1:
                return
            chosen=[i for i in range(2,self.people.max()+1)
                    if (np.asarray(self.marks)[self.people==i]==5).any()!=(i==who)]
        self.remember(False)
        self.set_others(self.labelled(chosen))

    def choose_other(self):
        """Mark somebody by hand with SAM, the lasso or a brush."""
        if self.busy or self.last:
            return
        from part_editor import Editor
        def accept(area):
            self.remember(False)
            self.people=None
            self.looked=True
            self.choose(2)
            self.set_others(area)
            self.say("분홍색으로 표시한 사람은 움직이지 않습니다. 이대로 제작하거나 다시 고르세요.")
        Editor(self.app,selection=dict(name=tr("다른 사람 고르기"),image=self.foreground(),
                                       mask=self.others() or Image.new("L",self.mask.size),accept=accept))

    def join(self):
        """Everything belongs to one character."""
        if self.busy:
            return
        self.remember(False)
        self.people=None
        self.looked=True
        self.choose(2)
        self.set_others(Image.new("L",self.mask.size))
        self.say("그림 전체를 한 캐릭터로 제작합니다.")

    def use(self,key):
        self.backend=key
        self.show_models()
        try:
            ai.ROOT.mkdir(exist_ok=True,parents=True)
            ai.PREF.write_text(key,"ascii")
        except OSError:
            self.say("이번 창에서만 선택한 모델을 사용합니다.")

    def say(self,text):
        self.note.setText(text)

    def leave(self):
        if self.busy:
            self.say("작업이 끝나면 닫을 수 있어요." if self.proc is None else "진행 중인 작업은 작업 중단으로 멈출 수 있습니다.")
        elif not (self.edited and self.history) or messagebox.confirm_leave(self.win):
            self.close()

    def close(self):
        if not self.busy:
            self.win.dismiss()
            self.temp.cleanup()

    def choose(self,k):
        if self.busy or self.last:
            return
        self.view.setFocus()
        self.tool=k
        for i,b in enumerate(self.buttons,1):
            b.set(selected=i==k)
        self.hint.setText({5:"움직일 캐릭터를 그림에서 클릭하세요. 분홍색은 움직이지 않습니다.",1:"빠진 머리카락이나 옷을 칠해 복원하세요.",
            2:"지우려는 곳만 칠하세요. 실수한 부분은 복원 브러시로 되돌릴 수 있어요.",
            4:"지울 영역을 둘러 그린 뒤 놓으세요. 시작점과 끝점을 연결해 안쪽만 지웁니다.",
            3:"모자나 소품의 보이는 면을 칠하세요. 표시한 부분은 맨 위에 별도 파츠로 추가됩니다."}[k])
        self.view.update()

    def apply_only(self):
        if self.busy:
            return
        if self.mode.get()=="keep" and not self.generated:
            self.accept()
            return
        if not (self.generated and self.mode.get()=="keep") and (self.mask.getextrema()!=(255,255) or self.marks.getbbox()):
            self.say("배경만 적용할 때는 브러시 편집이 반영되지 않습니다. 원본으로 돌아간 뒤 적용하세요.")
            return
        app=self.app
        app.plate=self.current_plate()
        app.plate_cache=None
        app.dirty=True
        self.close()
        app.draw()
        app.note("고정 배경을 변경했어요. Ctrl+S로 프로젝트에 저장하세요.")

    def current_plate(self):
        if self.mode.get()=="file" or (self.mode.get()=="keep" and self.generated):
            return self.plate
        return None

    def refresh_scene(self):
        keep=self.mode.get()=="keep"
        plate=self.current_plate() is not None
        self.plate_bar.setVisible(keep or plate)
        if not plate:
            self.alone.setChecked(False)
        self.scene_save.setEnabled(plate)
        self.fast.setEnabled(keep and not self.busy)
        self.alone.setEnabled(plate and not self.busy)
        pending=keep and not self.generated
        only=self.check.isChecked()
        self.accept_btn.setText("배경 채우기 미리보기" if pending else "파츠 분리만 실행" if only else "이대로 AI 제작")

    def save_scene(self):
        plate=self.current_plate()
        if self.busy or plate is None:
            return
        dest=messagebox.save_file(self.win,"배경 저장",Path(self.app.folder)/"background.png","PNG",".png")
        if dest:
            if any(path and Path(path).resolve()==Path(dest).resolve() for path in (self.app.origin,self.app.source,self.scene_path)):
                self.say("원본을 보존하려면 다른 이름을 선택하세요.")
                return
            if self.write_png(plate,dest):
                self.say("캐릭터가 없는 배경을 PNG로 저장했어요.")

    def write_png(self,image,dest):
        """True when the picture was saved. Otherwise a message has told why."""
        if Path(dest).suffix.lower()!=".png":
            messagebox.showwarning("저장 위치 확인",".png 확장자를 쓰고 원본과 다른 파일명을 선택하세요.",parent=self.win)
            return False
        return self.aside("파일 저장","큰 그림은 몇 초 걸릴 수 있어요",lambda:image.save(dest))

    def change_fill(self):
        self.invalidate_plate()
        self.draw()
        self.say("간편 채우기는 주변 색을 사용합니다." if self.fast.isChecked() else "Big-LaMa로 배경 무늬를 추정합니다.")

    def invalidate_plate(self):
        if self.generated:
            self.generated=False
            self.plate=None
            self.refresh_scene()

    def mode_changed(self):
        if self.busy:
            return
        self.alone.setChecked(False)
        if self.mode.get()=="file":
            path=messagebox.open_file(self.win,"고정 배경",self.app.folder)
            if path:
                try:
                    self.plate=ImageOps.fit(layers.picture(path),self.original.size)
                    self.generated=False
                except OSError:
                    self.say("배경 이미지를 열지 못했어요. 다른 파일을 선택하세요.")
                    if self.plate is None:
                        self.mode.set("remove")
                    self.refresh_scene()
                    return
            elif self.plate is None:
                self.mode.set("remove")
            elif self.generated:
                self.mode.set("keep")
        self.refresh_scene()
        self.say("배경 채우기 미리보기를 누르세요. 이미 분리된 그림은 배경이 있는 원본을 선택하세요." if self.mode.get()=="keep" else "체크 무늬는 투명 영역입니다.")
        self.draw()

    def fill_background(self):
        task="plate" if self.fast.isChecked() else "lama"
        if not self.python(task):
            return
        if self.transparent and self.scene_source is None:
            path=messagebox.open_file(self.win,"분리 전 원본 그림 선택 · 같은 구도와 크기",self.app.folder)
            if not path:
                self.say("원래 배경을 채우려면 배경이 있는 같은 구도의 원본 그림이 필요합니다.")
                return
            try:
                scene=layers.picture(path)
            except OSError:
                self.say("원본을 열지 못했어요. PNG, JPG 또는 WEBP 파일을 확인하세요.")
                return
            if not framed(scene.getchannel("A")):
                self.say("투명 배경입니다. 분리 전 배경이 포함된 원본을 선택하세요.")
                return
            self.scene_source=align(scene,self.original.size)
            self.scene_path=path
        if not self.transparent and self.mask.getextrema()==(255,255):
            self.run("mask",fill=True)
            return
        if self.foreground().getchannel("A").getextrema()[0]>8:
            self.say("배경 영역이 없어요. 지우기로 캐릭터 주변 배경을 먼저 분리하세요.")
            return
        if task=="lama" and not (ai.LAMA.is_file() and ai.LAMA.stat().st_size==ai.LAMA_SIZE):
            if not messagebox.askyesno("AI 배경 채우기","Big-LaMa 모델(206 MB)을 설치할까요? 설치 후 오프라인에서 실행합니다. 간편 채우기는 별도 모델이 필요 없습니다.",parent=self.win):
                return
        (self.scene_source or self.original).save(self.path/"scene-source.png")
        self.run(task)

    def edge_changed(self,*_):
        self.edge.caption="경계 기준" if self.edge.value() else "부드러운 경계"
        self.edge.show_value()
        self.invalidate_plate()
        self.say("오른쪽으로 갈수록 배경을 더 지워요. 머리카락이 잘리면 왼쪽으로 옮기세요.")
        self.draw()

    def effective_mask(self):
        level=self.edge.value()
        if not level:
            return self.mask
        cutoff=(level*255+99)//100
        return self.mask.point([0]*cutoff+[255]*(256-cutoff))

    def foreground(self):
        fg=self.original.copy()
        fg.putalpha(ImageChops.multiply(self.alpha,self.effective_mask()))
        return fg

    def cursor(self,point):
        self.mouse=point
        self.view.update()

    def fit(self):
        if self.last:
            return
        self.zoom=1.
        self.pan=(0,0)
        self.draw()

    def magnify(self,factor,point=None):
        if self.photo is None or self.last:
            return
        w,h=self.view.width(),self.view.height()
        x,y=point or (w/2,h/2)
        zoom=min(16.,max(1.,self.zoom*factor))
        ratio=zoom/self.zoom
        self.pan=tuple((v-center)*(1-ratio)+offset*ratio for v,center,offset in
                       [(x,w/2,self.pan[0]),(y,h/2,self.pan[1])])
        self.zoom=zoom
        self.draw()

    def pan_begin(self,e):
        self.anchor=e

    def pan_drag(self,e):
        if self.last or not self.anchor:
            return
        self.pan=(self.pan[0]+e.x-self.anchor.x,self.pan[1]+e.y-self.anchor.y)
        self.anchor=e
        self.draw()

    def draw(self,*_):
        w,h=self.view.width(),self.view.height()
        if min(w,h)<5:
            return
        self.strokes=[]
        self.scale=min(w/self.original.width,h/self.original.height)*self.zoom
        self.zoom_text.setText(f"{self.zoom:.1f}×")
        full=tuple(max(1,round(v*self.scale)) for v in self.original.size)
        limits=[max(0,(v-c)/2) for v,c in zip(full,(w,h))]
        self.pan=tuple(max(-limit,min(limit,d)) for limit,d in zip(limits,self.pan))
        self.x,self.y=[round((c-v)/2+d) for v,c,d in zip(full,(w,h),self.pan)]
        self.corner=max(0,self.x),max(0,self.y)
        size=min(w,full[0]),min(h,full[1])
        # Sample only the visible rectangle, even at maximum zoom.
        left,top=max(0,-self.x)/self.scale,max(0,-self.y)/self.scale
        area=(min(left,self.original.width-.01),min(top,self.original.height-.01),
              min(self.original.width,left+size[0]/self.scale),min(self.original.height,top+size[1]/self.scale))
        density=self.view.devicePixelRatioF()
        pixels=tuple(max(1,round(v*density)) for v in size)
        def tile(image,method=Image.Resampling.BILINEAR):
            return image.resize(pixels,method,box=area)
        other=self.others()
        self.other_bar.setVisible(other is not None)
        im=tile(self.original)
        method=Image.Resampling.NEAREST if self.edge.value() and self.scale>=1 else Image.Resampling.BILINEAR
        mask=tile(self.effective_mask(),method)
        if self.overlay.isChecked():
            im=Image.composite(im,Image.blend(im,Image.new("RGBA",pixels,"#ff4068"),.47),mask)
            im.putalpha(tile(self.alpha))
        else:
            im.putalpha(ImageChops.multiply(im.getchannel("A"),mask))
        back=Image.new("RGBA",pixels,T.SOFT)
        brush=ImageDraw.Draw(back)
        for y in range(0,pixels[1],18):
            for x in range(18*((y//18)%2),pixels[0],36):
                brush.rectangle((x,y,x+17,y+17),fill=T.HOVER)
        if self.current_plate() is not None:
            back.alpha_composite(tile(self.plate))
        if not self.alone.isChecked():
            back.alpha_composite(im)
            tint=tile(self.marks,Image.Resampling.NEAREST).point(lambda x:100 if x==3 else 0)
            back.paste(T.ACC,(0,0,*pixels),tint)
            if other:
                back.paste("#ff3d9a",(0,0,*pixels),tile(other).point(lambda x:x*120//255))
        self.photo=pixmap(back,density)
        self.view.update()

    def paint_view(self,p):
        if self.photo is None:
            return
        p.drawPixmap(*self.corner,self.photo)
        for x,y,xx,yy,color,width in self.strokes:
            p.setPen(line_pen(color,width))
            p.drawLine(QtCore.QPointF(x,y),QtCore.QPointF(xx,yy))
        if self.tool==4:
            if self.last and len(self.path_points)>1:
                p.setPen(line_pen(T.FG,1,[4,3]))
                p.drawLine(QtCore.QPointF(*self.path_points[-1]),QtCore.QPointF(*self.path_points[0]))
        elif self.mouse and self.tool!=5 and not self.busy and not self.last:
            r=self.width.value()/2
            p.setBrush(Qt.BrushStyle.NoBrush)
            for pad,color in ((1,"#161620"),(0,"#ffffff")):
                p.setPen(line_pen(color))
                p.drawEllipse(QtCore.QPointF(*self.mouse),r+pad,r+pad)

    def update_history(self):
        for item,saved in zip(self.history_buttons,(self.history,self.future)):
            item.setEnabled(bool(saved))

    def remember(self,outline=True):
        """Keep this state for undo. Marking people leaves the outline and so the filled background."""
        self.edited=True
        if outline:
            self.invalidate_plate()
        self.future.clear()
        self.history.append((self.mask.copy(),self.marks.copy()))
        self.history=self.history[-max(1,min(14,48000000//(self.mask.width*self.mask.height))):]
        self.update_history()

    def escape(self):
        if self.last:
            self.undo()
        else:
            self.leave()

    def undo(self):
        if self.busy:
            return self.say("작업을 중단하거나 완료한 뒤 실행 취소할 수 있어요.")
        if self.last:
            self.last=None
            if self.tool==4:
                self.path_points=[]
                self.draw()
                return self.say("그리던 올가미를 취소했어요.")
        self.travel(self.history,self.future,"실행 취소")

    def redo(self):
        if self.busy or self.last:
            return
        self.travel(self.future,self.history,"다시 실행")

    def travel(self,source,target,title):
        if not source:
            return self.say(title+"할 편집이 없어요.")
        self.invalidate_plate()
        target.append((self.mask,self.marks))
        before=self.others()
        self.mask,self.marks=source.pop()
        after=self.others()
        if after and (not before or after.tobytes()!=before.tobytes()):
            self.order()
        self.alone.setChecked(False)
        self.update_history()
        self.view.setFocus()
        self.draw()
        self.say(f"{title}   ·   되돌리기 {len(self.history)}회   ·   다시 실행 {len(self.future)}회")

    def reset(self):
        if self.busy:
            return
        self.remember()
        self.overlay.setChecked(False)
        self.people=None
        self.looked=False
        if self.tool==5:
            self.choose(2)
        self.mask.paste(255,(0,0,*self.mask.size))
        self.marks.paste(0,(0,0,*self.mask.size))
        self.draw()

    def begin(self,e):
        if self.busy or self.alone.isChecked() or self.photo is None:
            return
        if not (self.x<=e.x<self.x+self.mask.width*self.scale and
                self.y<=e.y<self.y+self.mask.height*self.scale):
            return
        if self.tool==5:
            if self.people is not None:
                self.choose_person(*(min(limit-1,int(v/self.scale)) for v,limit in
                                     zip((e.x-self.x,e.y-self.y),self.mask.size)))
            return
        self.last=e
        if self.tool==4:
            self.path_points=[e]
        else:
            self.remember()
            self.paint(e)

    def release(self,e):
        if self.busy or not self.last:
            return
        if self.tool==4:
            pts=[(round((x-self.x)/self.scale),round((y-self.y)/self.scale)) for x,y in self.path_points+[e]]
            if len(set(pts))>=3:
                self.remember()
                ImageDraw.Draw(self.mask).polygon(pts,fill=0)
                ImageDraw.Draw(self.marks).polygon(pts,fill=2)
                self.say("올가미 영역을 지웠어요. Ctrl+Z로 되돌릴 수 있어요.")
            self.path_points=[]
        self.last=None
        self.mouse=e
        self.draw()

    def paint(self,e):
        if self.busy or not self.last:
            return
        if self.tool==4:
            self.path_points.append(e)
            self.strokes.append((*self.last,*e,"#ff7799",2))
        else:
            width=self.width.value()
            points=[(round((x-self.x)/self.scale),round((y-self.y)/self.scale)) for x,y in (self.last,e)]
            radius=width/self.scale/2
            for image,value in [(self.mask,0 if self.tool==2 else 255),(self.marks,self.tool)]:
                b=ImageDraw.Draw(image)
                b.line(points,fill=value,width=max(1,round(radius*2)))
                for x,y in points:
                    b.ellipse((x-radius,y-radius,x+radius,y+radius),fill=value)
            self.strokes.append((*self.last,*e,{1:T.MINT,2:"#ff7799",3:T.ACC}[self.tool],width))
        self.last=e
        self.view.update()

    def lock(self,busy):
        self.busy=busy
        for control in self.locked_controls:
            control.setEnabled(not busy)

    def aside(self,title,text,work):
        """Read or write large pictures in a thread. The page stays drawn but locked. True when that worked."""
        self.lock(True)
        self.activity.show(title,text)
        try:
            return self.app.aside(title,text,lambda:work() or True)
        except (OSError,ValueError) as exc:
            reason=str(exc)
        finally:
            self.activity.hide()
            self.lock(False)
            self.refresh_scene()
        messagebox.showerror("저장하지 못했어요",reason,parent=self.win)

    def python(self,task):
        """The Python that can run this step, or None after telling what is missing."""
        if engine.has(*(("torch",) if task in ("anime","biref","lama") else ()),"cv2","PIL","numpy"):
            return engine.PY
        custom=Path(self.app.configs.get("python",""))
        if custom.is_file():
            return custom
        self.say("AI 설치가 끝나지 않았습니다. 환경 설정 → AI 설치에서 설치를 마치세요." if engine.PY.is_file() else
                 "자동 분리에는 환경 설정 → AI 설치가 필요합니다. 브러시로 직접 지울 수도 있어요.")
        return None

    def run(self,task,auto=False,fill=False):
        if self.busy or self.win.closed:
            return
        removing=task=="mask"
        if removing:
            if self.backend=="mask" and self.better_model(lambda:self.run("mask",auto,fill)):
                return
            task=self.backend
            self.tried=True
        exe=self.python(task)
        if not exe:
            return
        self.say("배경을 지우고 있어요. 끝나면 바로 제작합니다." if auto else "캐릭터 영역을 분리한 뒤 배경을 채웁니다." if fill else
                 "Big-LaMa · 배경을 복원하고 있어요…" if task=="lama" else "배경을 지우고 있어요…" if removing else "배경을 계산하고 있어요…")
        mask=self.foreground().getchannel("A")
        def write():
            if not (self.path/"source.png").exists():
                self.original.save(self.path/"source.png",compress_level=1)
            self.marks.save(self.path/"marks.png",compress_level=1)
            mask.save(self.path/"mask.png",compress_level=1)
        title="배경 제거" if removing else "배경 채우기"
        if not self.aside(title,"그림을 준비하는 중",write):
            return
        self.lock(True)
        self.auto=auto
        try:
            with (self.path/"matte.log").open("wb") as log:
                proc=subprocess.Popen([exe,Path(__file__).with_name("matte.py"),self.path,task],
                    stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            self.auto=False
            self.lock(False)
            self.refresh_scene()
            self.say("AI 환경의 Python 실행 경로를 확인해 주세요.")
            return
        self.proc=proc
        self.activity.show(title,
                           {"lama":"Big-LaMa로 빈자리를 그리는 중","plate":"주변 색으로 빈자리를 채우는 중",
                            "anime":"Anime · 캐릭터 경계를 찾는 중","biref":"BiRefNet · 머리카락 경계를 찾는 중"}.get(task,"캐릭터 경계를 찾는 중"))
        def wait():
            if proc.poll() is None:
                self.win.after(100,wait)
                return
            self.proc=None
            self.activity.hide()
            proceed=self.auto
            self.auto=False
            self.lock(False)
            self.refresh_scene()
            if getattr(proc,"stop_requested",False):
                self.say("배경 작업을 중단했어요. 이전 선택을 유지합니다.")
                return
            if proc.returncode and task in ("lama","plate"):
                self.say("배경 채우기 실패 · 주변 배경을 충분히 남기거나 간편 채우기를 선택하세요.")
                return
            if proc.returncode and task in ai.FILES:
                err=(self.path/"matte.log").read_text("utf8",errors="replace").lower()
                self.say("GPU 메모리가 부족합니다. 다른 GPU 작업을 종료하거나 기본 모드를 선택하세요." if "out of memory" in err else
                         "AI 배경 제거 실패 · 다른 모델이나 기본 모드로 다시 시도하세요.")
                return
            if proc.returncode:
                self.say("분리 실패 · 캐릭터와 배경을 각각 표시하거나 AI 환경의 OpenCV 설치를 확인하세요.")
                return
            if task in ("plate","lama"):
                with Image.open(self.path/"plate.png") as im:
                    self.plate=im.convert("RGBA")
                if self.scene_source is not None:
                    self.plate.putalpha(self.scene_source.getchannel("A"))
                self.generated=True
                self.overlay.setChecked(False)
                self.refresh_scene()
                self.draw()
                self.say("배경만 보기로 확인한 뒤 ‘이대로 AI 제작’을 누르세요. 배경은 모션과 GIF에서 고정됩니다." if len(self.app.parts)==1 else "배경만 보기로 확인한 뒤 ‘기존 파츠에 배경만 적용’을 누르세요.")
                return
            edited=self.edited
            self.remember()
            self.edited=edited  # Only work by hand is worth a question before leaving.
            with Image.open(self.path/"auto.png") as im:
                self.mask=im.convert("L")
            self.mask.paste(255,mask=self.marks.point(lambda x:255 if x in (1,3,5) else 0))
            self.mask.paste(0,mask=self.marks.point(lambda x:255 if x==2 else 0))
            self.looked=self.others() is not None  # There is a new outline to look at.
            self.overlay.setChecked(False)
            self.draw()
            if fill:
                if self.mask.getextrema()==(255,255):
                    self.say("배경을 찾지 못했어요. 지우기 브러시로 배경을 표시하세요.")
                    return
                self.accept()
                return
            left=self.foreground().getchannel("A")
            hist=left.histogram()
            if sum(hist[64:])<.02*sum(hist) or framed(left):
                self.say("배경과 캐릭터를 구분하지 못했어요. 다른 모델을 누르거나, 지우기와 올가미로 직접 지우세요.")
                return
            if proceed and task in ai.FILES:
                self.accept()
                return
            self.choose(2 if proceed else 1)
            if proceed:
                self.say("기본 방식은 배경이 남기 쉬워 제작 전에 멈췄어요. 남은 배경을 지운 뒤 아래 제작 버튼을 누르세요.")
                return
            if task in ai.FILES:
                device="GPU" if " cuda" in (self.path/"matte.log").read_text("utf8",errors="replace") else "CPU"
                self.say(("Anime" if task=="anime" else "BiRefNet")+" · "+device+"  |  빠진 부분은 복원으로, 남은 배경은 지우기로 다듬으세요. 휠로 확대 · 휠 버튼으로 이동")
                return
            self.say("체크무늬는 투명 영역입니다. 복원과 지우기로 고치세요. 휠로 확대 · 휠 버튼으로 이동")
        wait()

    def export(self):
        if self.busy:
            return
        dest=messagebox.save_file(self.win,"캐릭터 저장",Path(self.app.folder)/"foreground.png","PNG",".png")
        if dest:
            if self.app.source and Path(dest).resolve()==Path(self.app.source).resolve():
                self.say("원본을 보존하려면 다른 이름을 선택하세요.")
                return
            fg=self.foreground()
            if self.others():
                fg=people.part(fg,self.others(),self.front.isChecked(),False)[0]
            if self.write_png(fg,dest):
                self.edited=False
                self.say("투명 PNG를 저장했어요.")

    def accept(self):
        if self.busy or self.win.closed:
            return
        fg=self.foreground()
        if not fg.getbbox():
            self.say("남은 캐릭터가 없어요. 복원하거나 원본으로 돌아가세요.")
            return
        if self.mode.get()=="keep" and not self.generated:
            self.fill_background()
            return
        if not self.app.managed and not self.app.custom:
            self.say("환경 설정 → AI 설치에서 먼저 엔진을 설치하세요. 현재 결과는 PNG로 저장할 수 있습니다.")
            return
        if framed(fg.getchannel("A")):
            # No way leads to the AI with a background that nobody asked to keep.
            choice="remove" if not self.tried else messagebox.ask("배경이 남아 있어요","배경째 만들면 배경까지 파츠에 섞입니다. 지우고 만들까요?",
                [("배경 지우고 제작","remove"),("배경째 제작","keep"),("취소",None)],self.win)
            if choice=="remove":
                self.run("mask",auto=True)
            if choice!="keep":
                return
            self.looked=True  # People cannot be told from the background.
        others=self.others()
        if not others and not self.looked and self.look(self.accept):
            return
        if others:
            fg,other=people.part(fg,others,self.front.isChecked(),self.stay.isChecked())
            if not fg.getbbox():
                self.say("움직일 캐릭터가 남지 않았어요. 다른 사람 표시를 다시 고르세요.")
                return
        import rigging
        painted=bool(self.marks.histogram()[3])
        if not rigging.ready() and not (self.headwear.isChecked() or self.guard.isChecked() or self.check.isChecked() or painted):
            if not messagebox.askokcancel("PSD2Live 설치","자동 리깅을 위해 PSD2Live 포터블판을 다운로드합니다.",parent=self.win):
                return
        if len(self.app.parts)>1:
            if not prompt(self.win,"새로 분리하기","현재 파츠를 한 장으로 합쳐 다시 분리합니다. 저장하지 않은 편집은 대체됩니다.",accept="새로 분리"):
                return
        hat=self.marks.point(lambda x:255 if x==3 else 0)
        if not self.guard.isChecked() and not hat.getbbox():
            hat=None
        plate=self.current_plate()
        headwear=self.headwear.isChecked() or painted
        pause=headwear or self.check.isChecked() or hat is not None
        self.close()
        self.app.start_separation(fg,plate,hat,pause,headwear,
                                  (other,self.front.isChecked()) if others else None)
