# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Non-destructive selection until Apply. Masks use source layer pixel coordinates."""
import json
import math
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw
from PySide6 import QtCore, QtGui, QtWidgets as Q
from PySide6.QtCore import Qt

import engine
import layers
import panels
from activity import Activity
import segment
import themes as T
from language import Raw,tr
from workspace import Dial, View, box, button, check, clear, entry, label, line_pen, pixmap, row, scrolled


def trim(part,im):
    box=im.getchannel("A").getbbox()
    if box is None:
        return None
    return layers.Part(part.name,im.crop(box),part.x+box[0],part.y+box[1],part.visible,part.opacity)


def transfer(parts,index,mask,target,name):
    src=parts[index]
    if target==index:
        raise ValueError("현재 파츠와 다른 대상을 선택하세요.")
    mask=mask.point(lambda a:255 if a>=128 else 0)
    empty=Image.new("RGBA",src.image.size)
    cut=trim(src,Image.composite(src.image,empty,mask))
    if cut is None:
        raise ValueError("선택 영역에 보이는 픽셀이 없습니다.")
    remain=trim(src,Image.composite(empty,src.image,mask))
    result=list(parts)
    if target is None:
        if not name.strip():
            raise ValueError("새 파츠 이름을 입력하세요.")
        cut.name=name.strip()[:120]
        target=len(result)
        result.append(cut)
    else:
        dest=parts[target]
        # Retain stacking order and bake each part's own opacity once.
        if not src.visible or not dest.visible or not src.opacity or not dest.opacity:
            raise ValueError("이동할 파츠와 대상 파츠를 모두 표시하세요.")
        pair=[cut,dest] if index<target else [dest,cut]
        merged,_=merge_parts(pair,int(index<target),[0,1])
        result[target]=merged[0]
    if remain is None:
        result.pop(index)
        target-=int(target>index)
    else:
        result[index]=remain
    return result,target


class Editor:
    def __init__(self,app,*,selection=None):
        self.app=app
        self.selection=selection
        self.part=app.part if selection is None else layers.Part(selection["name"],selection["image"])
        self.image=self.part.image
        self.version=app.version
        self.mask=Image.new("L",self.image.size)
        self.alpha=self.image.getchannel("A").point(lambda v:255 if v else 0)
        self.points=[]
        self.options=[]
        self.stack=[]
        self.future=[]
        self.stroke=[]
        self.trail=[]
        self.photo=self.proc=None
        self.tool=0
        self.pending=False
        self.temp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.folder=Path(self.temp.name)
        title=selection["name"] if selection is not None else "영역 재분리 · 파츠 이동"
        win=self.win=panels.Panel(app,title,back=self.leave,margins=(0,0,0,0))
        win.shortcuts.update({
            "Ctrl+z":self.undo,"Ctrl+y":self.redo,"Ctrl+Shift+z":self.redo,
            "Escape":lambda:self.undo() if self.stroke else self.leave(),
            "b":lambda:self.mode(2),"e":lambda:self.mode(3),"l":lambda:self.mode(1),
            "[":lambda:self.width.nudge(-2),"]":lambda:self.width.nudge(2)})
        main=row(win.content,spacing=0)
        left=box("bg",(10,10,10,10),8)
        main.addWidget(left,1)
        c=self.canvas=View(self.paint,self.draw)
        button_left,button_right=Qt.MouseButton.LeftButton,Qt.MouseButton.RightButton
        c.press={button_left:self.begin,button_right:lambda e:self.click(e,0)}
        c.drag={button_left:self.drag}
        c.release=self.end
        left.column.addWidget(c,1)
        self.activity=Activity(app,c,state=lambda:None)
        self.status=label("","dim",wrap=True)
        self.status.setMinimumHeight(36)
        left.column.addWidget(self.status)
        outer=box("panel",(0,0,0,12),6,330)
        main.addWidget(outer)
        panel=box("panel",(15,12,15,4),7)
        outer.column.addWidget(scrolled(panel),1)
        foot=box("panel",(15,0,15,0),6)
        outer.column.addWidget(foot)
        side=panel.column
        side.addWidget(label(Raw("01    "+self.part.name),big=True,elide=True))
        side.addWidget(label("선택한 파츠만 확대해서 표시합니다.","dim"))
        self.modes=[button(text,lambda i=k:self.mode(i),small=True)
                    for k,text in enumerate(["SAM 클릭","올가미 L","추가 B","빼기 E"])]
        row(side,*[(b,1) for b in self.modes],spacing=4)
        self.width=Dial("브러시 크기   [  /  ]",2,90,18,suffix="px")
        side.addWidget(self.width)
        self.action=button("선택 영역만 SAM 재분리",self.refine)
        side.addWidget(self.action)
        self.candidates=row(side,spacing=4)
        self.history_buttons=[button(text,fn,small=True) for text,fn in
                              [("취소 Ctrl+Z",self.undo),("다시 Ctrl+Y",self.redo),("초기화",self.clear)]]
        row(side,*[(b,1) for b in self.history_buttons],spacing=4)
        self.update_history()
        side.addSpacing(6)
        if selection is not None:
            self.mask=selection["mask"].copy()
            side.addWidget(label("02    다른 사람 영역 확인",big=True))
            side.addWidget(label("움직일 캐릭터가 아닌 사람을 고르세요. 왼쪽 클릭은 포함, 오른쪽 클릭은 제외입니다. 팔이나 손만 보이면 그 부분만 고르면 됩니다.","dim",wrap=True))
            accept,cancel="이 영역으로 지정","선택 취소"
        else:
            side.addWidget(label("02    선택 영역 보내기",big=True))
            self.targets=[None]+[i for i in reversed(range(len(app.parts))) if i!=app.idx]
            self.dest=Q.QComboBox()
            self.dest.setMinimumHeight(30)
            self.dest.setSizeAdjustPolicy(Q.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            self.dest.addItems([tr("＋ 새 파츠")]+[f"{i+1}   {app.parts[i].name}" for i in self.targets[1:]])
            self.dest.setCurrentIndex(next((n for n,i in enumerate(self.targets)
                                            if i is not None and app.parts[i].name.lower()=="headwear"),0))
            self.dest.currentIndexChanged.connect(self.destination)
            self.entry=entry("headwear" if self.part.name.lower()=="topwear" else "detail","새 파츠 이름")
            self.description=label("","dim",wrap=True)
            for item in (self.dest,self.entry,self.description):
                side.addWidget(item)
            self.destination()
            accept,cancel="선택한 픽셀 이동","닫기"
        side.addStretch(1)
        self.apply_btn=button(accept,self.apply,True)
        foot.column.addWidget(button(cancel,self.leave))
        foot.column.addWidget(self.apply_btn)
        self.mode(0 if segment.ready() and engine.has("torch","transformers") else 1)
        self.update_action()

    def destination(self,*_):
        new=self.targets[self.dest.currentIndex()] is None
        self.entry.setEnabled(new)
        self.description.setText("이름을 입력하세요. 새 파츠는 맨 위에 놓입니다." if new else
            "대상 위에 합치며 대상의 불투명도와 표시 상태를 따릅니다.")

    def say(self,text):
        self.status.setText(text)

    def mode(self,k):
        if self.pending or self.stroke:
            return
        self.canvas.setFocus()
        self.tool=k
        for i,b in enumerate(self.modes):
            b.set(selected=i==k)
        self.say(["왼쪽 클릭은 포함, 오른쪽 클릭은 제외합니다. 여러 점으로 범위를 좁히세요.",
                  "영역을 둘러 그리면 선택에 추가됩니다. 선택 영역만 SAM으로 다시 나눌 수 있습니다.",
                  "선택할 부분을 칠하세요.","선택에서 빼고 싶은 부분을 칠하세요."][k])

    def update_action(self):
        self.action.setText("선택 영역만 SAM 재분리" if segment.ready() else "SAM 2.1 Tiny 설치 · 156 MB")

    def draw(self):
        w,h=self.canvas.width(),self.canvas.height()
        if min(w,h)<5:
            return
        self.trail=[]
        self.scale=min(w/self.image.width,h/self.image.height)
        size=tuple(v*self.scale for v in self.image.size)
        self.x,self.y=(w-size[0])/2,(h-size[1])/2
        density=self.canvas.devicePixelRatioF()
        pixels=tuple(max(1,round(v*density)) for v in size)
        im=self.image.resize(pixels,Image.Resampling.BILINEAR)
        overlay=Image.new("RGBA",pixels,T.ACC)
        overlay.putalpha(self.mask.resize(pixels).point(lambda v:v*0.55))
        im.alpha_composite(overlay)
        self.photo=pixmap(im,density)
        self.canvas.update()

    def paint(self,p):
        if self.photo is None:
            return
        p.drawPixmap(QtCore.QPointF(self.x,self.y),self.photo)
        for x,y,xx,yy,color,width in self.trail:
            p.setPen(line_pen(color,width))
            p.drawLine(QtCore.QPointF(x,y),QtCore.QPointF(xx,yy))
        for x,y,kind in self.points:
            p.setPen(line_pen(T.BG,2))
            p.setBrush(QtGui.QColor(T.MINT if kind else "#ff6680"))
            p.drawEllipse(QtCore.QPointF(self.x+x*self.scale,self.y+y*self.scale),5,5)

    def point(self,e):
        return math.floor((e.x-self.x)/self.scale),math.floor((e.y-self.y)/self.scale)

    def update_history(self):
        for item,saved in zip(self.history_buttons,(self.stack,self.future)):
            item.setEnabled(bool(saved))

    def remember(self):
        self.future.clear()
        self.stack.append((self.mask.copy(),self.points.copy()))
        self.stack=self.stack[-max(1,min(16,48000000//(self.image.width*self.image.height))):]
        self.update_history()

    def undo(self):
        self.travel(self.stack,self.future,"실행 취소")

    def redo(self):
        if not self.stroke:
            self.travel(self.future,self.stack,"다시 실행")

    def travel(self,source,target,title):
        if self.pending:
            return self.say("영역 분석이 끝나면 편집을 되돌릴 수 있어요.")
        if not source:
            return self.say(title+"할 편집이 없어요.")
        self.stroke=[]
        target.append((self.mask,self.points))
        self.mask,self.points=source.pop()
        self.reset_options()
        self.update_history()
        self.canvas.setFocus()
        self.draw()
        self.say(f"{title}   ·   되돌리기 {len(self.stack)}회   ·   다시 실행 {len(self.future)}회")

    def clear(self):
        if not self.pending:
            self.remember()
            self.mask=Image.new("L",self.image.size)
            self.points=[]
            self.reset_options()
            self.draw()

    def reset_options(self):
        self.options=[]
        self.choices=[]
        clear(self.candidates)

    def begin(self,e):
        if self.pending:
            return
        if self.tool==0:
            self.click(e,1)
            return
        self.remember()
        self.points=[]
        self.reset_options()
        self.stroke=[self.point(e)]
        self.drag(e)

    def drag(self,e):
        if self.pending or not self.stroke:
            return
        p=self.point(e)
        prev=self.stroke[-1]
        self.stroke.append(p)
        w=self.width.value()
        if self.tool!=1:
            draw=ImageDraw.Draw(self.mask)
            radius=w/self.scale/2
            value=255 if self.tool==2 else 0
            draw.line([prev,p],fill=value,width=max(1,round(radius*2)))
            for x,y in (prev,p):
                draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=value)
        self.trail.append((self.x+prev[0]*self.scale,self.y+prev[1]*self.scale,e.x,e.y,
                           T.ACC if self.tool!=3 else "#ff6680",2 if self.tool==1 else w))
        self.canvas.update()

    def end(self,e):
        if not self.stroke:
            return
        if self.tool==1 and len(self.stroke)>=3:
            ImageDraw.Draw(self.mask).polygon(self.stroke,fill=255)
        self.stroke=[]
        self.mask=ImageChops.darker(self.mask,self.alpha)
        self.draw()

    def click(self,e,kind):
        if self.pending or self.tool!=0:
            return
        x,y=self.point(e)
        if not (0<=x<self.image.width and 0<=y<self.image.height):
            return
        if not self.points and not kind:
            self.say("먼저 포함할 부분을 왼쪽으로 클릭하세요.")
            return
        if self.ensure():
            self.remember()
            self.points.append((x,y,kind))
            self.request(None)

    def runtime(self):
        if not engine.has("torch","transformers"):
            self.say("환경 설정 → AI 설치에서 전용 Python을 준비하세요. 올가미와 브러시는 바로 사용 가능합니다.")
            return False
        return True

    def ensure(self):
        if not self.runtime():
            return False
        if not segment.ready():
            self.say("SAM 설치 버튼을 누르세요. 최초 다운로드에만 인터넷이 필요합니다.")
            return False
        return True

    def refine(self):
        if self.pending or not self.runtime():
            return
        if not segment.ready():
            self.pending=True
            self.say("SAM 2.1 Tiny를 다운로드하고 파일을 확인합니다…")
            from concurrent.futures import ThreadPoolExecutor
            pool=ThreadPoolExecutor(1)
            task=pool.submit(segment.install)
            pool.shutdown(wait=False)
            self.activity.show("SAM 2.1 Tiny 설치","다운로드 및 파일 확인 중  ·  156 MB")
            def done():
                if not task.done():
                    self.win.after(150,done)
                    return
                self.pending=False
                self.activity.hide()
                self.update_action()
                self.say("SAM 설치 실패 · 인터넷 연결을 확인하세요." if task.exception() else "설치 완료 · SAM 클릭을 선택하세요.")
            done()
            return
        bounds=self.mask.getbbox()
        if bounds is None:
            self.say("먼저 올가미나 브러시로 재분리할 범위를 선택하세요.")
        elif self.ensure():
            self.remember()
            self.points=[]
            self.request(bounds)

    def request(self,area):
        self.pending=True
        self.reset_options()
        self.draw()
        self.say("SAM이 영역을 찾고 있어요. 첫 선택은 모델을 불러오는 시간이 필요합니다.")
        marker=self.folder/"done"
        marker.unlink(missing_ok=True)
        try:
            if self.proc is None or self.proc.poll() is not None:
                self.image.save(self.folder/"source.png")
                log=segment.MODEL/"last-run.log"
                with log.open("wb") as stream:
                    self.proc=subprocess.Popen([engine.PY,"-X","utf8",segment.__file__,self.folder],
                        stdin=subprocess.PIPE,stdout=stream,stderr=stream,creationflags=subprocess.CREATE_NO_WINDOW)
            bounds=(0,0,*self.image.size)
            if area:
                l,t,r,b=area
                pad=max(10,max(r-l,b-t)//6)
                bounds=(max(0,l-pad),max(0,t-pad),min(r+pad,self.image.width),min(b+pad,self.image.height))
            self.proc.stdin.write((json.dumps(dict(points=self.points,box=area,bounds=bounds))+"\n").encode())
            self.proc.stdin.flush()
        except OSError:
            self.pending=False
            self.say("SAM을 실행할 수 없습니다. AI 설치 상태를 확인하세요.")
            return
        # Quick selections finish before the effect would only flicker.
        self.win.after(450,lambda:self.pending and self.activity.show("영역 찾기","SAM이 선택한 부분의 경계를 찾는 중"))
        def poll():
            if not marker.exists() and self.proc.poll() is None:
                self.win.after(100,poll)
                return
            self.pending=False
            self.activity.hide()
            if not marker.exists():
                self.say("SAM 실행 실패 · sam2.1-tiny/last-run.log를 확인하세요. 올가미도 사용할 수 있습니다.")
                return
            limit=self.mask if area else self.alpha
            for i in range(3):
                path=self.folder/f"mask-{i}.png"
                if path.exists():
                    with Image.open(path) as im:
                        candidate=ImageChops.darker(im.convert("L"),limit)
                    if candidate.getbbox():
                        self.options.append(candidate)
            if not self.options:
                self.say("분리된 영역이 없습니다. 다른 위치를 선택하세요.")
                return
            self.choices=[button(f"후보 {i+1}",lambda n=i:self.select(n),small=True) for i in range(len(self.options))]
            for item in self.choices:
                self.candidates.addWidget(item,1)
            self.select(0,initial=True)
            self.say("후보를 고른 뒤 추가·빼기로 경계를 다듬거나 대상 파츠로 옮기세요.")
        poll()

    def select(self,index,initial=False):
        if not initial:
            self.remember()
        self.mask=self.options[index].copy()
        for i,b in enumerate(self.choices):
            b.set(selected=i==index)
        self.draw()

    def apply(self):
        if self.pending or self.app.version!=self.version:
            return
        if not self.mask.getbbox():
            self.say("먼저 옮길 영역을 선택하세요.")
            return
        if self.selection is not None:
            self.close()
            self.selection["accept"](self.mask.copy())
            return
        try:
            parts,index=transfer(self.app.parts,self.app.idx,self.mask,self.targets[self.dest.currentIndex()],self.entry.text())
        except ValueError as err:
            self.say(str(err))
            return
        self.app.record()
        self.app.parts,self.app.idx=parts,index
        self.app.dirty=True
        self.close()
        self.app.refresh()
        self.app.note("픽셀 이동 완료 · Ctrl+Z로 되돌리거나 모션을 선택해 다시 리깅하세요.")

    def leave(self):
        if not self.stack or panels.confirm_leave(self.win):
            self.close()

    def close(self):
        if self.proc is not None:
            if self.proc.poll() is None:
                self.proc.terminate()
                self.proc.wait()
            try:
                self.proc.stdin.close()
            except OSError:
                pass
        self.win.dismiss()
        self.temp.cleanup()


def merge_parts(parts,base,indices,reference=None):
    """Composite in stack order in local coordinates, including off-canvas pixels."""
    chosen=set(indices)|{base}
    group=[part for i,part in enumerate(parts) if i in chosen]
    if len(group)<2:
        raise ValueError("합칠 파츠를 한 개 이상 선택하세요.")
    if any(not p.visible or not p.opacity for p in group):
        raise ValueError("숨겨진 파츠는 먼저 표시한 뒤 합치세요.")
    x=min(p.x for p in group)
    y=min(p.y for p in group)
    w=max(p.x+p.image.width for p in group)-x
    h=max(p.y+p.image.height for p in group)-y
    if w*h>layers.LIMIT:
        raise ValueError("선택 영역이 너무 큽니다. 파츠 위치를 확인하세요.")
    local=[layers.Part(p.name,p.image,p.x-x,p.y-y,True,p.opacity) for p in group]
    merged=layers.render((w,h),local)
    if reference is not None:
        # Restore only visible opaque pixels. Keep underpainting for motion.
        box=(x,y,x+w,y+h)
        source=reference.crop(box)
        alpha=merged.getchannel("A")
        mask=ImageChops.darker(alpha,source.getchannel("A"))
        for i,p in enumerate(parts):
            if i>base and i not in chosen and p.visible and p.opacity:
                cover=Image.new("L",(w,h))
                cover.paste(p.image.getchannel("A"),(p.x-x,p.y-y))
                mask=ImageChops.subtract(mask,cover)
        merged=Image.composite(source,merged,mask.point(lambda a:255 if a>=240 else 0))
        merged.putalpha(alpha)
    result=trim(layers.Part(parts[base].name,merged,x,y),merged)
    if result is None:
        raise ValueError("합칠 픽셀이 없습니다.")
    result.opacity=255
    kept=[p for i,p in enumerate(parts) if i not in chosen]
    pos=base-sum(i<base for i in chosen)
    kept.insert(pos,result)
    return kept,pos


def merge_reference(app):
    import motion
    for folder in dict.fromkeys((getattr(app,"completed",None),app.folder)):
        if not folder:
            continue
        folder=Path(folder)
        src=folder/"input/src_img.png"
        if not src.is_file():
            continue
        for path in (folder/"character.lms",folder/"character.psd"):
            if not path.is_file():
                continue
            try:
                if motion.signature(*layers.read(path))!=motion.signature(app.size,app.parts):
                    continue
                with Image.open(src) as im:
                    if im.size==app.size:
                        return im.convert("RGBA")
            except (OSError,ValueError):
                continue
    return None


def open_merge(app):
    if app.job or app.saving:
        app.note("작업이 끝난 뒤 합칠 수 있어요.")
        return
    if len(app.parts)<2 or not app.part.visible or not app.part.opacity:
        app.note("보이는 파츠가 두 개 이상 필요해요. 기준 파츠의 눈 아이콘과 불투명도를 확인하세요.")
        return
    base=app.idx
    win=panels.Panel(app,"파츠 합치기")
    win.content.addWidget(label(Raw(tr("파츠 합치기")+"   /   "+app.part.name),big=True,elide=True))
    win.content.addWidget(label("기준 파츠의 이름과 순서를 유지합니다. 합친 파츠는 함께 움직입니다.","dim"))
    choices=Q.QListWidget()
    choices.setFixedWidth(250)
    choices.setFrameShape(Q.QFrame.Shape.NoFrame)
    choices.setSelectionMode(Q.QAbstractItemView.SelectionMode.NoSelection)
    for i in reversed(range(len(app.parts))):
        p=app.parts[i]
        usable=bool(p.visible and p.opacity)
        item=Q.QListWidgetItem(p.name+tr("   ·   기준" if i==base else "" if usable else "   ·   숨김"))
        item.setData(Qt.ItemDataRole.UserRole,i)
        item.setSizeHint(QtCore.QSize(0,34))
        item.setCheckState(Qt.CheckState.Checked if i==base else Qt.CheckState.Unchecked)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled if usable and i!=base else Qt.ItemFlag.NoItemFlags)
        choices.addItem(item)
    picture=None
    def paint(p):
        if picture is not None:
            size=picture.deviceIndependentSize()
            p.drawPixmap(QtCore.QPointF((view.width()-size.width())/2,(view.height()-size.height())/2),picture)
    pending=None
    reference=merge_reference(app)
    def refresh():
        nonlocal pending,picture
        pending=None
        selected={choices.item(n).data(Qt.ItemDataRole.UserRole) for n in range(choices.count())
                  if choices.item(n).checkState()==Qt.CheckState.Checked}
        try:
            pending=merge_parts(app.parts,base,selected,reference if restore.isChecked() else None)
        except ValueError as exc:
            note.setText(str(exc))
        parts,index=pending or (app.parts,base)
        apply.set(text=f"{len(selected)}개 합치기" if pending else "합치기",enabled=pending is not None)
        if pending:
            between=max(selected)-min(selected)+1>len(selected)
            msg="중간에 다른 파츠가 있어 겹치는 순서가 달라질 수 있어요. 전체 모습도 확인하세요." if between else "현재 불투명도를 반영합니다. 합친 뒤 Ctrl+Z로 되돌릴 수 있어요."
            if len(parts)==1:
                msg="한 장으로 합치면 리깅 전에 파츠를 다시 분리해야 합니다."
            note.setText(msg)
        if solo.isChecked():
            part=parts[index]
            im=part.image.copy()
            if part.opacity!=255:
                im.putalpha(im.getchannel("A").point(lambda a:a*part.opacity//255))
        else:
            im=layers.render(app.size,parts)
        density=view.devicePixelRatioF()
        w,h=max(1,view.width()-20),max(1,view.height()-20)
        factor=min(w/im.width,h/im.height,4)*density
        picture=pixmap(im.resize((max(1,round(im.width*factor)),max(1,round(im.height*factor))),Image.Resampling.LANCZOS),density)
        view.update()
    view=View(paint,cursor=Qt.CursorShape.ArrowCursor)
    row(win.content,choices,(view,1),spacing=12)
    win.content.setStretch(2,1)
    note=label("","dim",wrap=True)
    win.content.addWidget(note)
    solo=check("선택만 보기",True,refresh)
    restore=check("원본 색 복원",False,refresh)
    restore.setVisible(reference is not None)
    def commit():
        if not pending:
            return
        app.record()
        app.parts,app.idx=pending
        app.dirty=True
        win.dismiss()
        app.refresh()
        app.note("파츠 합치기 완료 · Ctrl+Z로 되돌릴 수 있어요. 모션 사용 시 다시 리깅하세요.")
    apply=button("합치기",commit,True)
    row(win.content,solo,restore,None,button("취소",win.dismiss),apply)
    def toggle(item):
        # The row and its check box act the same.
        if item.flags() & Qt.ItemFlag.ItemIsEnabled:
            on=item.checkState()==Qt.CheckState.Checked
            item.setCheckState(Qt.CheckState.Unchecked if on else Qt.CheckState.Checked)
            refresh()
    choices.itemClicked.connect(toggle)
    choices.scrollToItem(choices.item(len(app.parts)-1-base))
    view.resized=refresh
    refresh()


def open_editor(app):
    if app.job:
        app.note("진행 중인 작업이 끝나면 파츠를 선택하세요.")
        return
    if app.frames:
        app.edit_view()
    Editor(app)
