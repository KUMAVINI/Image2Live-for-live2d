# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Model-aware keyframe authoring and PSD2Live project tools."""
import base64
import json
import os
import shutil
import tempfile
import threading
import time as clock
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets as Q
from PySide6.QtCore import Qt
import panels as mb

import director
import limbs
import rig_project
import themes as T
from language import tr
from workspace import (Dial, Radios, box, button, check, clear, entry, label, line_pen, row, spin, stack)


def number(value,low,high,kind=float):
    try:
        result=kind(value)
        if low<=result<=high:
            return result
    except (TypeError,ValueError,OverflowError):
        pass
    raise ValueError(f"{low} ~ {high} 범위의 숫자를 입력하세요. ({str(value)[:30]})")


def take(name,fps,keys,parameters):
    if not name.strip() or len(name)>64:
        raise ValueError("모션 이름을 1~64자로 입력하세요.")
    if len(keys)<2 or min(keys)!=0 or max(keys)<.2:
        raise ValueError("0초와 0.2초 이후에 자세를 각각 추가하세요.")
    used=set().union(*(pose.keys() for pose in keys.values()))
    if used-parameters.keys():
        raise ValueError("이 모델에 없는 파라미터가 있어요. "+next(iter(used-parameters.keys())))
    tracks={k:p for k,p in parameters.items() if k in used and
            any(pose.get(k,p["default"])!=p["default"] for pose in keys.values())}
    if not tracks:
        raise ValueError("파라미터를 조절한 뒤 해당 시점에 자세를 추가하세요.")
    samples=[]
    for t,pose in sorted(keys.items()):
        values={k:number(pose.get(k,p["default"]),p["min"],p["max"]) for k,p in tracks.items()}
        samples.append(dict(time=number(t,0,60),values=values))
    return dict(name=name.strip(),fps=number(fps,1,60,int),duration=max(keys),samples=samples)


def interpolate(spec,curve):
    """Keep authoring keys sparse. Record easing as native parameter samples."""
    if curve=="linear":
        return spec
    samples=spec["samples"]
    result=[samples[0]]
    for a,b in zip(samples,samples[1:]):
        seconds=b["time"]-a["time"]
        steps=max(1,round(seconds*spec["fps"]))
        for i in range(1,steps):
            t=i/steps
            u=t*t*(3-2*t) if curve=="smooth" else 0
            values={k:v+(b["values"][k]-v)*u for k,v in a["values"].items()}
            result.append(dict(time=a["time"]+t*seconds,values=values))
        result.append(b)
    return dict(spec,samples=result)


def pose_at(keys,params,mode,t):
    """The pose between two keys, as interpolate() writes it."""
    times=sorted(keys)
    if not times:
        return {}
    before=max((k for k in times if k<=t),default=times[0])
    after=min((k for k in times if k>t),default=before)
    a,b=keys[before],keys[after]
    u=max(0.,(t-before)/(after-before)) if after>before else 0.
    u=u*u*(3-2*u) if mode=="smooth" else 0. if mode=="hold" else u
    first=lambda pose,k:pose.get(k,params[k]["default"])
    return {k:first(a,k)+(first(b,k)-first(a,k))*u for k in a.keys()|b.keys() if k in params}


NAMES={"Angle X":"고개 좌우","Angle Y":"고개 위아래","Angle Z":"고개 기울기",
       "Cheek":"볼 홍조","Gloom":"그늘","Left Eye Open":"왼눈 뜨기","Right Eye Open":"오른눈 뜨기",
       "EyeBall X":"시선 좌우","EyeBall Y":"시선 위아래","Mouth Open":"입 벌리기",
       "Mouth Form":"입꼬리","Breath":"호흡","Body Angle X":"몸 좌우","Body Angle Z":"몸 기울기",
       "Eye L Smile":"왼눈 웃기", "Eye R Smile":"오른눈 웃기", "Left Brow Y":"왼눈썹 높이", "Right Brow Y":"오른눈썹 높이",
       "Brow L Angle":"왼눈썹 기울기", "Brow R Angle":"오른눈썹 기울기", "Cheek Puff":"볼 부풀리기", "Body Angle Y":"몸 위아래",
       "Left Upper arm":"왼팔 위쪽", "Left Forearm":"왼팔 아래쪽", "Left Hand":"왼손", "Right Upper arm":"오른팔 위쪽",
       "Right Forearm":"오른팔 아래쪽", "Right Hand":"오른손", "Upper body":"상체", "Lower body":"하체",
       "Left Thigh":"왼다리 위쪽", "Left Shin":"왼다리 아래쪽", "Left Foot":"왼발", "Right Thigh":"오른다리 위쪽",
       "Right Shin":"오른다리 아래쪽", "Right Foot":"오른발", "Crouch":"앉기", "Weight Shift":"체중 옮기기", "Hop":"뛰기"}


def listing(items=()):
    item=Q.QListWidget()
    item.setFrameShape(Q.QFrame.Shape.NoFrame)
    item.setUniformItemSizes(True)
    item.setMinimumHeight(80)
    item.addItems(list(items))
    return item


class Curve(Q.QWidget):
    """Keys of the selected parameter over time."""
    def __init__(self,data,pick):
        super().__init__()
        self.data=data
        self.pick=pick
        self.setFixedHeight(64)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self,event):
        self.pick((event.position().x()-12)/max(1,self.width()-24))

    def paintEvent(self,event):
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(),QtGui.QColor(T.BG))
        keys,param,mode=self.data()
        if param and keys:
            width=max(1,self.width()-24)
            end=max(.2,max(keys))
            points=[]
            for t in sorted(keys):
                part=(keys[t].get(param["id"],param["default"])-param["min"])/(param["max"]-param["min"])
                points.append(QtCore.QPointF(12+width*t/end,54-44*part))
            p.setPen(line_pen(T.SOFT))
            p.drawLine(12,32,width+12,32)
            p.setPen(line_pen(T.ACC,2))
            for a,b in zip(points,points[1:]):
                if mode=="smooth":
                    steps=[QtCore.QPointF(a.x()+(b.x()-a.x())*i/20,a.y()+(b.y()-a.y())*(i/20)**2*(3-i/10)) for i in range(21)]
                elif mode=="hold":
                    steps=[a,QtCore.QPointF(b.x(),a.y()),b]
                else:
                    steps=[a,b]
                p.drawPolyline(steps)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(T.MINT))
            for point in points:
                x,y=point.x(),point.y()
                p.drawPolygon([QtCore.QPointF(x-5,y),QtCore.QPointF(x,y-5),QtCore.QPointF(x+5,y),QtCore.QPointF(x,y+5)])
        p.end()


class PoseView(Q.QWidget):
    """The model in the pose being edited. PSD2Live draws it in the background."""
    arrived=QtCore.Signal(bytes,str)

    def __init__(self,page,source,size):
        super().__init__()
        self.page,self.source,self.size_=page,Path(source),size
        self.picture=None
        self.note="자세 미리보기를 준비하고 있어요."
        self.wanted={}
        self.changed=threading.Event()
        self.changed.set()
        self.setMinimumSize(200,200)
        self.arrived.connect(self.receive)
        threading.Thread(target=self.work,daemon=True).start()

    def ask(self,pose):
        """Only the newest pose is drawn, so dragging never queues up."""
        self.wanted=dict(pose)
        self.changed.set()

    def work(self):
        try:
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,rig_project.Server(Path(tmp)/"store") as server:
                server.refresh()
                if self.source.suffix.lower()==".psd":
                    server.edit("project_import_psd",path=str(self.source.resolve()))
                else:
                    server.edit("project_open",path=str(self.source.resolve()))
                view=dict(mode="canvas_rect",left=0,top=0,width=self.size_[0],height=self.size_[1])
                while not self.page.closed:
                    if not self.changed.wait(.2):
                        continue
                    self.changed.clear()
                    reply=server.rpc("tools/call",dict(name="view_render_model",arguments=dict(
                        request=dict(parameters=self.wanted,viewport=view,target_long_edge=720))))
                    data=next((c["data"] for c in reply["content"] if c["type"]=="image"),None)
                    if data is None:
                        raise RuntimeError("PSD2Live returned no picture")
                    self.arrived.emit(base64.b64decode(data),"")
        except Exception as err:
            # The page may be gone. Keys can still be edited without the picture.
            try:
                self.arrived.emit(b"",str(err))
            except RuntimeError:
                pass

    def receive(self,data,error):
        if data:
            self.picture=QtGui.QImage.fromData(data)
        else:
            print("Pose preview:",error,flush=True)
            self.note="자세 미리보기를 열지 못했어요. 키 편집은 그대로 할 수 있어요."
            self.picture=None
        self.update()

    def paintEvent(self,event):
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(),QtGui.QColor(T.STAGE))
        if self.picture is None:
            p.setPen(QtGui.QColor(T.DIM))
            p.drawText(self.rect().adjusted(16,16,-16,-16),Qt.AlignmentFlag.AlignCenter|Qt.TextFlag.TextWordWrap,tr(self.note))
        else:
            size=self.picture.size().scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio)
            p.drawImage(QtCore.QRect((self.width()-size.width())//2,(self.height()-size.height())//2,size.width(),size.height()),self.picture)
        p.end()


def compose(app,source,data):
    order={name:i for i,name in enumerate(NAMES)}
    # Parameters people pose by hand come first.
    params={p["id"]:p for p in sorted(data["parameters"],key=lambda p:order.get(p["name"],len(order))) if p["min"]<p["max"]}
    if not params:
        mb.showwarning("키프레임","조절할 수 있는 파라미터가 없습니다.",parent=app)
        return
    keys={0.:{}}
    pose={}
    saved=None
    current=next(iter(params))
    def document():
        return name.text(),fps.value(),curve.get(),{t:dict(v) for t,v in keys.items()}
    def leave():
        if document()==saved or mb.confirm_leave(win,"저장하지 않은 키프레임이 사라집니다. 이 화면을 닫을까요?"):
            win.dismiss()
    win=mb.Panel(app,"모션 만들기   ·   PSD2Live",back=leave,surface="panel")
    top=win.content
    name=entry(tr("새 모션"))
    name.setMaxLength(64)
    name.setMaximumWidth(240)
    fps=spin(20,1,60)
    row(top,label("모션 이름"),(name,1),label("FPS"),fps,None,label("최대 60초   ·   마지막 키가 종료 시점","dim"),spacing=10)
    top.addWidget(label("시간을 입력하고 자세를 조절한 뒤 키를 추가하세요. 같은 시간에 추가하면 기존 키가 바뀝니다.","mint",wrap=True))
    body=row(top,spacing=14)
    top.setStretch(top.count()-1,1)
    left=box(width=240)
    body.addWidget(left)
    right=box()
    body.addWidget(right,1)
    scene=PoseView(win,source,app.size)
    body.addWidget(scene,1)
    time=spin(1.,0,60,.1,3)
    row(left.column,label("시간 (초)"),(time,1))
    timeline=listing()
    left.column.addWidget(timeline,1)
    search=entry("","파라미터 검색")
    right.column.addWidget(search)
    tracks=listing()
    right.column.addWidget(tracks,1)
    info=label("","accent",elide=True)
    right.column.addWidget(info)
    dial=Dial("",-1,1,0,.01)
    dial.shown.hide()
    value=spin(0,-1,1,1,2)
    value.setMinimumWidth(90)
    curve=Radios([("linear","직선"),("smooth","부드럽게"),("hold","유지 후 전환")],"linear",lambda:graph.update())
    row(top,label("키 사이 움직임","dim"),*curve.items.values(),None,spacing=12)
    between=top.itemAt(top.count()-1).layout()
    status=label("","dim",elide=True)

    def pick(position):
        t=max(.2,max(keys,default=0))*position
        if keys:
            times=sorted(keys)
            timeline.setCurrentRow(min(range(len(times)),key=lambda i:abs(times[i]-t)))
            load_pose()
    started=None
    ticker=QtCore.QTimer(win)
    ticker.setInterval(40)
    def step():
        end=max(keys,default=0)
        if end<=0:
            play()
            return
        scene.ask(pose_at(keys,params,curve.get(),(clock.monotonic()-started)%end))
    ticker.timeout.connect(step)
    def play():
        """Move through the keys without rendering anything first."""
        nonlocal started
        if ticker.isActive():
            ticker.stop()
            scene.ask(pose)
        elif max(keys,default=0)>0:
            started=clock.monotonic()
            ticker.start()
        else:
            status.setText("키를 두 개 이상 추가하면 움직임을 볼 수 있어요.")
        player.setText("■ 정지" if ticker.isActive() else "▶ 움직임 보기")
    player=button("▶ 움직임 보기",play)
    def show_pose():
        if ticker.isActive():
            play()
        else:
            scene.ask(pose)
    graph=Curve(lambda:(keys,params.get(current),curve.get()),pick)
    stack(top,graph,status)

    def redraw(selected=None):
        graph.update()
        timeline.clear()
        for t in sorted(keys):
            timeline.addItem(tr(f"{t:6.2f} 초      ·    {len(keys[t])}개 변경"))
        if selected in keys:
            timeline.setCurrentRow(sorted(keys).index(selected))
        status.setText(f"키 {len(keys)}개    ·    길이 {max(keys,default=0):g}초    ·    현재 자세에서 변경한 값 {len(pose)}개")

    def show(v):
        for item,change in ((dial,lambda:dial.set(v)),(value,lambda:value.setValue(v))):
            item.blockSignals(True)
            change()
            item.blockSignals(False)

    def change(v):
        if current not in params:
            return
        v=round(float(v),2)
        if v==params[current]["default"]:
            pose.pop(current,None)
        else:
            pose[current]=v
        show(v)
        show_pose()
        status.setText("현재 자세에서 변경한 값 "+str(len(pose))+"개    ·    키 추가로 확정하세요.")

    def select(*_):
        nonlocal current
        item=tracks.currentItem()
        enabled=item is not None
        for widget in (dial,value):
            widget.setEnabled(enabled)
        if not enabled:
            current=None
            info.setText("검색 결과 없음")
            graph.update()
            return
        current=item.data(Qt.ItemDataRole.UserRole)
        p=params[current]
        info.setText(f'{p["name"]}    {p["min"]:g} ~ {p["max"]:g}    기본 {p["default"]:g}')
        value.blockSignals(True)
        value.setRange(p["min"],p["max"])
        value.setSingleStep(max(.01,round((p["max"]-p["min"])/60,2)))
        value.blockSignals(False)
        dial.span(p["min"],p["max"],.01,p["default"])
        show(pose.get(current,p["default"]))
        graph.update()

    def filter_tracks(*_):
        query=search.text().lower().strip()
        wanted=current
        tracks.blockSignals(True)
        tracks.clear()
        for k,p in params.items():
            title=NAMES.get(p["name"],"")
            if query in (title+tr(title)+p["name"]+k).lower():
                item=Q.QListWidgetItem((tr(title)+"   ·   " if title else "")+p["name"])
                item.setData(Qt.ItemDataRole.UserRole,k)
                tracks.addItem(item)
                if k==wanted:
                    tracks.setCurrentItem(item)
        if tracks.currentItem() is None and tracks.count():
            tracks.setCurrentRow(0)
        tracks.blockSignals(False)
        select()

    def load_pose(*_):
        index=timeline.currentRow()
        if index>=0:
            t=sorted(keys)[index]
            time.setValue(t)
            pose.clear()
            pose.update(keys[t])
            show_pose()
            select()
            status.setText("선택한 키를 수정하거나 시간을 바꿔 복사할 수 있어요.")

    def add():
        for item in (value,time):
            item.interpretText()
        t=round(time.value(),3)
        keys[t]=pose.copy()
        redraw(t)

    def remove():
        index=timeline.currentRow()
        if index>=0:
            del keys[sorted(keys)[index]]
            redraw()

    def reset_pose():
        pose.clear()
        show_pose()
        select()

    def save(render):
        nonlocal saved
        try:
            spec=take(name.text(),fps.value(),keys,params)
            if render:
                win.dismiss()
                director.create(app,dict(mode="record",take=interpolate(spec,curve.get()),
                    keys=dict(spec,curve=curve_mode()),name=spec["name"],fps=spec["fps"],
                    existing=[c["id"] for c in data["clips"]],frame_count=round(spec["duration"]*spec["fps"])+1),source)
            else:
                path=mb.save_file(win,"키 파일 저장",Path(app.folder)/(spec["name"]+".json"),"키프레임",".json")
                if path:
                    Path(path).write_text(json.dumps(dict(spec,curve=curve.get()),ensure_ascii=False,indent=2),"utf8")
                    saved=document()
                    status.setText("키 파일을 저장했어요.   ·   "+Path(path).name)
        except (ValueError,OSError) as err:
            mb.showwarning("모션 확인",str(err),parent=app)
    def curve_mode():
        return curve.get()

    def read(path=None):
        nonlocal saved
        path=path or mb.open_file(win,"키 파일 열기",app.folder,[("키프레임","*.json")])
        if not path:
            return
        try:
            doc=json.loads(Path(path).read_text("utf-8-sig"))
            loaded={number(s["time"],0,60):dict(s["values"]) for s in doc["samples"]}
            spec=take(doc["name"],doc["fps"],loaded,params)
        except (ValueError,TypeError,KeyError,AttributeError,OSError) as err:
            mb.showwarning("키프레임 파일 확인",str(err),parent=win)
            return
        curve.set(doc.get("curve") if doc.get("curve") in ("smooth","hold") else "linear")
        keys.clear()
        keys.update({s["time"]:{k:v for k,v in s["values"].items() if v!=params[k]["default"]} for s in spec["samples"]})
        name.setText(spec["name"])
        fps.setValue(spec["fps"])
        redraw(min(keys))
        load_pose()
        saved=document()

    between.addWidget(player)
    row(right.column,(dial,1),value,button("자세 초기화",reset_pose))
    row(left.column,(button("＋ 키 추가 / 수정",add,True),1),button("삭제",remove))
    search.textChanged.connect(filter_tracks)
    tracks.currentItemChanged.connect(select)
    timeline.itemClicked.connect(load_pose)
    timeline.itemActivated.connect(load_pose)
    dial.changed.connect(change)
    value.valueChanged.connect(change)
    row(top,button("키 파일 열기",lambda:read()),button("키 파일 저장",lambda:save(False)),None,
        button("모션 생성 후 재생",lambda:save(True),True))
    filter_tracks()
    redraw()
    saved=document()
    if app.clip=="custom":
        for filename in ("keys.json","take.json"):
            if (app.custom_folder/filename).is_file():
                read(app.custom_folder/filename)
                break


def baked(app):
    if app.clip=="custom":
        path=app.custom_folder/"selected.json"
        if path.is_file():
            return json.loads(path.read_text("utf8")).get("baked",False)
    return False


def project(app):
    if app.clip=="custom":
        path=app.custom_folder/"selected.json"
        if path.is_file():
            data=json.loads(path.read_text("utf8"))
            return Path(data["project"]),data["clip"]
        return app.custom_folder/"motion.psd2live","Audio Lip Sync"
    return limbs.project_for(app.completed),app.clip if app.clip and app.clip!="parts" else "idle"


def open_tool(app,page,source=None):
    if app.job:
        app.note("진행 중인 작업이 끝나면 모션을 편집할 수 있어요.")
        return
    if not app.completed or app.rig_version!=app.version:
        mb.showinfo("리깅 필요","먼저 현재 파츠로 모델을 만들어 주세요.",parent=app)
        return
    if not app.rigger(lambda:open_tool(app,page,source)):
        return
    if source is None:
        source=limbs.project_for(app.completed) if page==compose else project(app)[0]
    if not source.is_file():
        mb.showwarning("프로젝트 확인","원본 파일을 찾을 수 없어요.\n"+str(source),parent=app)
        return
    key=(source,source.stat().st_mtime_ns)
    cache=getattr(app,"native_catalog",{})
    if key in cache:
        page(app,source,cache[key])
        return
    def ready(folder):
        data=json.loads((folder/"model.json").read_text("utf8"))
        app.native_catalog={key:data}
        page(app,source,data)
    director.create(app,dict(mode="inspect"),source,ready)


def library(app,source,data):
    win=mb.Panel(app,"모션 보관함   ·   PSD2Live",surface="panel")
    c=win.content
    c.addWidget(label("프로젝트 모션",big=True))
    c.addWidget(label(source.name,"dim",elide=True))
    clips=listing(clip["name"] for clip in data["clips"])
    c.addWidget(clips,3)
    active=project(app)[1]
    clips.setCurrentRow(next((i for i,clip in enumerate(data["clips"])
                              if active.lower() in (clip["name"].lower(),clip["id"].lower())),0))
    fps=spin(20,1,60)
    tail=spin(.5,0,10,.1,1)
    row(c,label("FPS"),fps,label("물리 잔동작 (초)"),tail,None,spacing=10)

    def run(mode):
        spec=dict(mode=mode,existing=[clip["id"] for clip in data["clips"]],fps=fps.value())
        if mode=="apply":
            path=mb.open_file(win,"템플릿 적용",app.folder,[("PSD2Live 템플릿","*.json")])
            if not path:
                return
            spec["template"]=path
        elif clips.currentRow()<0:
            return
        else:
            spec["clip"]=data["clips"][clips.currentRow()]["id"]
            spec["baked"]=baked(app) and spec["clip"]==active and source==project(app)[0]
        if mode=="physics":
            spec["tail"]=tail.value()
        if mode=="template":
            dest=mb.save_file(win,"템플릿 저장",Path(app.folder)/(spec["clip"]+".json"),"PSD2Live 템플릿",".json")
            if not dest:
                return
            def copied(folder):
                shutil.copyfile(folder/"template.json",dest)
                app.note("템플릿 저장 완료   ·   "+dest)
            win.dismiss()
            director.create(app,spec,source,copied)
        else:
            win.dismiss()
            director.create(app,spec,source)

    def browse():
        path=mb.open_file(win,"프로젝트 열기",app.folder,[("PSD2Live","*.psd2live")])
        if path:
            win.dismiss()
            open_tool(app,library,Path(path))

    row(c,*[(button(title,lambda m=mode:run(m),mode=="preview"),1) for title,mode in
            [("선택 재생","preview"),("물리 굽기","physics"),("템플릿 저장","template"),("템플릿 적용","apply")]])
    clips.itemDoubleClicked.connect(lambda *_:run("preview"))
    c.addWidget(label("물리 굽기는 흔들림과 잔동작을 새 모션에 기록합니다.","dim"))
    c.addSpacing(8)
    c.addWidget(label("이 모델에서 만든 모션",big=True))
    saved=listing()
    c.addWidget(saved,2)
    items=[]
    for meta in sorted(app.completed.glob("motion-*/sequence.json"),key=lambda p:p.stat().st_mtime,reverse=True):
        folder=meta.parent
        if not (folder/"frames").is_dir():
            continue
        try:
            spec=json.loads(meta.read_text("utf8"))
            # Stopped while it was drawn. Older ones have no mark, only fewer frames than planned.
            if ((folder/"unfinished").exists()
                    or sum(1 for _ in (folder/"frames").glob("*.png"))<.9*spec.get("frame_count",0)):
                continue
            selection=folder/"selected.json"
            title=json.loads(selection.read_text("utf8"))["name"] if selection.exists() else tr("WAV 립싱크")
            if not selection.exists() and "wav" not in spec:
                continue
            items.append((folder,title,spec["fps"]))
            saved.addItem(f"{title}   ·   {spec['fps']} FPS   ·   {folder.name}")
        except (KeyError,ValueError,OSError):
            continue
    def replay(*_):
        if items and saved.currentRow()>=0:
            folder,title,rate=items[saved.currentRow()]
            frames=sorted((folder/"frames").glob("*.png"))
            if frames:
                win.dismiss()
                app.edit_view()
                app.custom_folder,app.custom_name=folder,title
                app.use_clip("custom",frames,rate)
    if items:
        saved.setCurrentRow(0)
    else:
        saved.addItem(tr("아직 저장된 모션이 없습니다."))
        saved.setEnabled(False)
    saved.itemDoubleClicked.connect(replay)
    again=button("저장한 모션 재생",replay)
    again.setEnabled(bool(items))
    row(c,button("프로젝트 열기…",browse),None,again)


FORMATS=[
    ("Live2D",["moc3","cmo3","vtube-studio","psd-pose"]),
    ("이미지",["png-sequence","sprite-sheet","gif","apng","webp"]),
    ("동영상",["mp4","webm","mov"]),
    ("게임 / 웹",["spine","dragonbones","gltf","unity","web","p2lrt"]),
]
RASTER=FORMATS[1][1]+FORMATS[2][1]
MEDIA=("mp4","webm","mov","apng","webp")
TITLES={"psd-pose":"포즈 PSD","png-sequence":"PNG 연속","sprite-sheet":"시트",
        "vtube-studio":"VTube Studio","dragonbones":"DragonBones"}


def native_export(app):
    if not app.completed or app.rig_version!=app.version or app.job:
        mb.showinfo("리깅 필요","현재 파츠로 모델을 만든 뒤 이용하세요.",parent=app)
        return
    if not app.rigger(lambda:native_export(app)):
        return
    source,clip=project(app)
    if not source.is_file():
        mb.showwarning("프로젝트 확인",str(source),parent=app)
        return
    win=mb.Panel(app,"PSD2Live 내보내기",surface="panel")
    c=win.content
    c.addWidget(label("출력 형식",big=True))
    c.addWidget(label("원본 프로젝트 기준입니다. 배경 합성·재생 길이·반복은 메인 화면의 GIF 저장을 사용하세요.","dim",wrap=True))
    buttons={}
    settings={}
    target=None
    grid=Q.QGridLayout()
    grid.setSpacing(6)
    c.addLayout(grid)
    for i,(title,group) in enumerate(FORMATS):
        grid.addWidget(label(title,"dim"),i,0)
        for j,k in enumerate(group):
            buttons[k]=button(TITLES.get(k,k.upper()),lambda k=k:select(k))
            grid.addWidget(buttons[k],i,j+1)
    for j in range(1,max(len(group) for _,group in FORMATS)+1):
        grid.setColumnStretch(j,1)
    c.addSpacing(8)
    opts=box(spacing=8)
    c.addWidget(opts)
    c.addStretch(1)
    def select(k):
        nonlocal target
        target=k
        for key,b in buttons.items():
            b.set(selected=key==k)
        clear(opts.column)
        settings.clear()
        opts.column.addWidget(label("선택한 모션   ·   "+str(getattr(app,"custom_name","") if app.clip=="custom" else clip),"accent",elide=True))
        items=[]
        def field(key,title,item):
            settings[key]=item.value
            items.extend((label(title),item))
        if k in RASTER or k in ("spine","dragonbones","gltf","unity"):
            field("fps" if k in RASTER else "frame_rate" if k=="dragonbones" else "clip_fps","FPS",spin(24,1,60))
        if k in RASTER:
            field("size","긴 변 (px)",spin(1024,16,8192,64))
        if k=="psd-pose":
            field("time","시점 (초)",spin(0.,0,3600,.1,2))
            field("scale","배율",spin(1.,.25,2,.25,2))
        flags=[]
        if k in RASTER or k in ("moc3","vtube-studio"):
            flags.append(("physics","물리 효과"))
        if k in ("moc3","vtube-studio"):
            flags.extend([("user_data","사용자 데이터"),("display_info","표시 정보")])
        if k in ("cmo3","spine","dragonbones","gltf","unity"):
            flags.append(("clips","모션 포함"))
        if k=="spine":
            flags.append(("atlas","아틀라스"))
        for key,title in flags:
            item=check(title,not (key=="physics" and baked(app)))
            settings[key]=item.isChecked
            items.append(item)
        row(opts.column,*items,None,spacing=12)
        if k=="vtube-studio":
            mouth=opts.mouth=Radios([(v,v) for v in ("standard","voice","voice_hybrid","vbridger")],"standard")
            settings["vts_mouth"]=mouth.get
            row(opts.column,label("입 추적"),*mouth.items.values(),None,spacing=12)
        if k in MEDIA:
            opts.column.addWidget(label("FFmpeg가 없으면 자동 설치하거나 실행 파일을 직접 선택할 수 있습니다.","dim",wrap=True))
    def export():
        k=target
        options={}
        for key,read in settings.items():
            value=read()
            options[key]=str(value).lower() if isinstance(value,bool) else value
        if k in RASTER or k=="psd-pose":
            options["clip"]=limbs.clip_name(source,clip)
        import setup_tools
        auto=False
        if k in MEDIA:
            path=setup_tools.ffmpeg_path()
            if not path:
                auto=mb.ask("FFmpeg 설치","영상 변환에 FFmpeg가 필요합니다. 전용 폴더에 자동으로 설치할 수 있어요.",
                            [("자동 설치",True),("파일 직접 선택",False),("취소",None)],win)
                if auto is None:
                    return
                path=str(setup_tools.FFMPEG) if auto else mb.open_file(win,"FFmpeg 선택","",[("FFmpeg","ffmpeg.exe")])
                if not path:
                    return
            options["ffmpeg"]=path
        dest=mb.open_folder(win,"새 결과 폴더를 만들 위치",app.folder)
        if not dest:
            return
        win.dismiss()
        def convert():
            director.create(app,dict(mode="export",target=k,settings=options),source,
                            lambda folder:os.startfile(folder),Path(dest))
        if auto:
            app.start_install("ffmpeg",convert)
        else:
            convert()
    c.addWidget(button("저장 위치 선택 후 내보내기",export,True))
    select("moc3")
