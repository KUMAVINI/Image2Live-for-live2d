# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""PSD2Live project tools and exports."""
import json
import os
import shutil
from pathlib import Path

from PySide6 import QtWidgets as Q
import panels as mb

import director
import limbs
from workspace import Radios, box, button, check, clear, label, row, spin


def listing(items=()):
    item=Q.QListWidget()
    item.setFrameShape(Q.QFrame.Shape.NoFrame)
    item.setUniformItemSizes(True)
    item.setMinimumHeight(80)
    item.addItems(list(items))
    return item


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
            file=Path(data["project"])
            # The path was written in full. After the work was moved, the project is still at the same place inside it.
            near=(file,app.custom_folder/file.name,app.completed/file.parent.name/file.name,app.completed/file.name)
            return next((p for p in near if p.is_file()),file),data["clip"]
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
        source=project(app)[0]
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


def tools(app,source,data):
    """What few people need: every motion inside a project, physics and templates."""
    win=mb.Panel(app,"고급 도구   ·   PSD2Live",surface="panel")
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
                shutil.copyfile(folder/"template.json",dest)  # director.create shows an OSError.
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
            open_tool(app,tools,Path(path))

    row(c,*[(button(title,lambda m=mode:run(m),mode=="preview"),1) for title,mode in
            [("선택 재생","preview"),("물리 굽기","physics"),("템플릿 저장","template"),("템플릿 적용","apply")]])
    clips.itemDoubleClicked.connect(lambda *_:run("preview"))
    c.addWidget(label("물리 굽기는 흔들림과 잔동작을 새 모션에 기록합니다.","dim"))
    row(c,button("프로젝트 열기…",browse),None)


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
