# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Model-aware keyframe authoring and PSD2Live project tools."""
import json
import os
import shutil
from pathlib import Path
import tkinter as tk
from tkinter import filedialog as fd, messagebox as mb

import director
import rigging
import themes as T
from workspace import label, button, row, FONT


def field(parent, value, width=8):
    e=tk.Entry(parent,width=width,bg=T.BG,fg=T.FG,insertbackground=T.ACC,
               relief="flat",font=FONT)
    e.insert(0,value)
    e.pack(side="left",ipady=5,padx=4)
    return e


def put(e,value):
    e.delete(0,"end")
    e.insert(0,value)


def listbox(parent,height):
    box=tk.Listbox(parent,height=height,exportselection=False,activestyle="none",
                   font=FONT,relief="flat",bg=T.BG,fg=T.FG,highlightthickness=0,
                   selectbackground=T.SELECT,selectforeground=T.MINT)
    box.pack(fill="both",expand=True,pady=5)
    return box


def dialog(app,title):
    win=tk.Toplevel(app,bg=T.PANEL,padx=18,pady=14)
    win.title(title)
    win.transient(app)
    win.grab_set()
    win.bind("<Escape>",lambda e:win.destroy())
    return win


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


NAMES={"Angle X":"고개 좌우","Angle Y":"고개 위아래","Angle Z":"고개 기울기",
       "Cheek":"볼 홍조","Gloom":"그늘","Left Eye Open":"왼눈 뜨기","Right Eye Open":"오른눈 뜨기",
       "EyeBall X":"시선 좌우","EyeBall Y":"시선 위아래","Mouth Open":"입 벌리기",
       "Mouth Form":"입꼬리","Breath":"호흡","Body Angle X":"몸 좌우","Body Angle Z":"몸 기울기"}


def compose(app,source,data):
    params={p["id"]:p for p in data["parameters"] if p["min"]<p["max"]}
    if not params:
        mb.showwarning("키프레임","조절할 수 있는 파라미터가 없습니다.")
        return
    win=dialog(app,"모션 만들기   ·   PSD2Live")
    bar=row(win,(0,8))
    label(bar,"모션 이름").pack(side="left")
    name=field(bar,"새 모션",19)
    label(bar,"FPS").pack(side="left",padx=(8,0))
    fps=field(bar,20,4)
    label(bar,"최대 60초   ·   마지막 키가 종료 시점",T.DIM).pack(side="right")
    label(win,"시간을 입력하고 자세를 조절한 뒤 키를 추가하세요. 같은 시간에 추가하면 기존 키가 바뀝니다.",T.MINT).pack(fill="x")
    body=row(win,8)
    left=tk.Frame(body,bg=T.PANEL,width=225,height=330)
    left.pack(side="left",fill="y",padx=(0,14))
    left.pack_propagate(False)
    right=tk.Frame(body,bg=T.PANEL,width=455,height=330)
    right.pack(side="left",fill="both",expand=True)
    right.pack_propagate(False)
    line=row(left)
    label(line,"시간 (초)").pack(side="left")
    time=field(line,"1.0",6)
    keys={0.:{}}
    pose={}
    actions=tk.Frame(left,bg=T.PANEL)
    actions.pack(side="bottom",fill="x")
    timeline=listbox(left,7)
    line=row(right)
    label(line,"파라미터 검색",T.DIM).pack(side="left")
    search=field(line,"",16)
    dial=tk.Frame(right,bg=T.PANEL)
    dial.pack(side="bottom",fill="x")
    info=label(dial,"",T.ACC)
    info.pack(fill="x")
    line=row(dial)
    scale=tk.Scale(line,orient="horizontal",showvalue=False,bg=T.PANEL,troughcolor=T.BG,
                   activebackground=T.MINT,highlightthickness=0,bd=0,sliderlength=16)
    scale.pack(side="left",expand=True,fill="x")
    value=field(line,"0",8)
    tracks=listbox(right,7)
    ids=[]
    current=[None]
    line_curve=row(win,2)
    label(line_curve,"키 사이 움직임",T.DIM).pack(side="left")
    curve=tk.StringVar(value="linear")
    for mode,title in [("linear","직선"),("smooth","부드럽게"),("hold","유지 후 전환")]:
        tk.Radiobutton(line_curve,text=title,variable=curve,value=mode,bg=T.PANEL,fg=T.FG,
                       selectcolor=T.BG,activebackground=T.PANEL,activeforeground=T.ACC,
                       command=lambda:plot()).pack(side="left",padx=5)
    graph=tk.Canvas(win,bg=T.BG,height=53,highlightthickness=0,cursor="hand2")
    graph.pack(fill="x",pady=4)
    status=label(win,"",T.DIM)
    status.pack(fill="x")

    def plot(event=None):
        graph.delete("all")
        k=current[0]
        if not k or not keys:
            return
        p=params[k]
        width=max(1,graph.winfo_width()-24)
        end=max(.2,max(keys))
        points=[]
        for t in sorted(keys):
            y=44-35*(keys[t].get(k,p["default"])-p["min"])/(p["max"]-p["min"])
            points.append((12+width*t/end,y))
        graph.create_line(12,26,width+12,26,fill=T.SOFT)
        for (x,y),(xx,yy) in zip(points,points[1:]):
            if curve.get()=="smooth":
                coords=[]
                for i in range(21):
                    u=i/20
                    coords.extend((x+(xx-x)*u,y+(yy-y)*u*u*(3-2*u)))
            elif curve.get()=="hold":
                coords=[x,y,xx,y,xx,yy]
            else:
                coords=[x,y,xx,yy]
            graph.create_line(*coords,fill=T.ACC,width=2)
        for x,y in points:
            graph.create_polygon(x-5,y,x,y-5,x+5,y,x,y+5,fill=T.MINT)

    def pick(event):
        if keys:
            t=max(.2,max(keys))*(event.x-12)/max(1,graph.winfo_width()-24)
            times=sorted(keys)
            index=min(range(len(keys)),key=lambda i:abs(times[i]-t))
            timeline.selection_clear(0,"end")
            timeline.selection_set(index)
            timeline.see(index)
            load_pose()

    graph.bind("<Configure>",plot)
    graph.bind("<Button-1>",pick)

    def redraw():
        plot()
        timeline.delete(0,"end")
        for t in sorted(keys):
            timeline.insert("end",f"  {t:6.2f} 초      ·    {len(keys[t])}개 변경")
        status.config(text=f"키 {len(keys)}개    ·    길이 {max(keys,default=0):g}초    ·    현재 자세에서 변경한 값 {len(pose)}개")

    def change(v):
        k=current[0]
        if not k:
            return
        if v==params[k]["default"]:
            pose.pop(k,None)
        else:
            pose[k]=v
        put(value,f"{v:g}")
        status.config(text="현재 자세에서 변경한 값 "+str(len(pose))+"개    ·    키 추가로 확정하세요.")

    def select(e=None):
        sel=tracks.curselection()
        if not sel:
            return
        k=current[0]=ids[sel[0]]
        p=params[k]
        v=pose.get(k,p["default"])
        info.config(text=f'{p["name"]}    {p["min"]:g} ~ {p["max"]:g}    기본 {p["default"]:g}')
        scale.config(from_=p["min"],to=p["max"],resolution=.01)
        scale.set(v)
        put(value,f"{v:g}")
        plot()

    def filter_tracks(e=None):
        q=search.get().lower().strip()
        ids.clear()
        tracks.delete(0,"end")
        for k,p in params.items():
            title=NAMES.get(p["name"],"")
            if q in (title+p["name"]+k).lower():
                ids.append(k)
                tracks.insert("end","  "+(title+"   ·   " if title else "")+p["name"])
        if ids:
            i=ids.index(current[0]) if current[0] in ids else 0
            tracks.select_set(i)
            tracks.see(i)
            select()
        else:
            current[0]=None
            info.config(text="검색 결과 없음")

    def commit(e=None):
        if current[0]:
            p=params[current[0]]
            try:
                v=number(value.get(),p["min"],p["max"])
            except ValueError as err:
                status.config(text=str(err))
                select()
                return False
            scale.set(v)
            change(v)
        return True

    def load_pose(e=None):
        if timeline.curselection():
            t=sorted(keys)[timeline.curselection()[0]]
            put(time,f"{t:g}")
            pose.clear()
            pose.update(keys[t])
            select()
            status.config(text="선택한 키를 수정하거나 시간을 바꿔 복사할 수 있어요.")

    def add():
        if not commit():
            return
        try:
            t=round(number(time.get(),0,60),3)
        except ValueError as err:
            status.config(text=str(err))
            return
        keys[t]=pose.copy()
        redraw()
        timeline.select_set(sorted(keys).index(t))
        timeline.see(sorted(keys).index(t))

    def remove():
        if timeline.curselection():
            del keys[sorted(keys)[timeline.curselection()[0]]]
            redraw()

    def save(render):
        try:
            spec=take(name.get(),fps.get(),keys,params)
            if render:
                win.destroy()
                director.create(app,dict(mode="record",take=interpolate(spec,curve.get()),
                    keys=dict(spec,curve=curve.get()),name=spec["name"],fps=spec["fps"],
                    existing=[c["id"] for c in data["clips"]],frame_count=round(spec["duration"]*spec["fps"])+1),source)
            else:
                path=fd.asksaveasfilename(parent=win,defaultextension=".json",filetypes=[("키프레임","*.json")])
                if path:
                    Path(path).write_text(json.dumps(dict(spec,curve=curve.get()),ensure_ascii=False,indent=2),"utf8")
        except (ValueError,OSError) as err:
            mb.showwarning("모션 확인",str(err),parent=win if win.winfo_exists() else app)

    def read(path=None):
        path=path or fd.askopenfilename(parent=win,filetypes=[("키프레임","*.json")])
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
        put(name,spec["name"])
        put(fps,spec["fps"])
        redraw()
        timeline.select_set(0)
        load_pose()

    search.bind("<KeyRelease>",filter_tracks)
    tracks.bind("<<ListboxSelect>>",select)
    timeline.bind("<<ListboxSelect>>",load_pose)
    scale.bind("<B1-Motion>",lambda e:win.after_idle(lambda:change(scale.get())))
    scale.bind("<ButtonRelease-1>",lambda e:change(scale.get()))
    scale.bind("<KeyRelease>",lambda e:change(scale.get()))
    value.bind("<Return>",commit)
    value.bind("<FocusOut>",commit)
    value.bind("<Tab>",commit)
    button(line,"자세 초기화",lambda:(pose.clear(),select())).pack(side="left")
    button(actions,"＋ 키 추가 / 수정",add,True).pack(side="left",expand=True,fill="x")
    button(actions,"삭제",remove).pack(side="right",padx=(4,0))
    bar=row(win,(10,0))
    button(bar,"키 파일 열기",read).pack(side="left")
    button(bar,"키 파일 저장",lambda:save(False)).pack(side="left",padx=5)
    button(bar,"모션 생성 후 재생",lambda:save(True),True).pack(side="right")
    filter_tracks()
    redraw()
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
    return rigging.source_for(app.completed),app.clip or "idle"


def open_tool(app,page,source=None):
    if app.job:
        return
    if not app.completed or app.rig_version!=app.version or not rigging.ready():
        mb.showinfo("리깅 필요","먼저 현재 파츠로 모델을 만들어 주세요.",parent=app)
        return
    if source is None:
        source=rigging.source_for(app.completed) if page==compose else project(app)[0]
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
    win=dialog(app,"모션 보관함   ·   PSD2Live")
    label(win,"프로젝트 모션",T.FG,True).pack(fill="x")
    label(win,source.name,T.DIM).pack(fill="x")
    clips=listbox(win,6)
    active=project(app)[1]
    selected=0
    for i,c in enumerate(data["clips"]):
        clips.insert("end","  "+c["name"])
        if active.lower() in (c["name"].lower(),c["id"].lower()):
            selected=i
    clips.selection_set(selected)
    line=row(win,5)
    label(line,"FPS").pack(side="left")
    fps=field(line,20,4)
    label(line,"물리 잔동작 (초)").pack(side="left",padx=(10,0))
    tail=field(line,.5,5)

    def run(mode):
        spec=dict(mode=mode,existing=[c["id"] for c in data["clips"]])
        if mode=="apply":
            path=fd.askopenfilename(parent=win,filetypes=[("PSD2Live 템플릿","*.json")])
            if not path:
                return
            spec["template"]=path
        elif not clips.curselection():
            return
        else:
            spec["clip"]=data["clips"][clips.curselection()[0]]["id"]
            spec["baked"]=baked(app) and spec["clip"]==active and source==project(app)[0]
        try:
            spec["fps"]=number(fps.get(),1,60,int)
            if mode=="physics":
                spec["tail"]=number(tail.get(),0,10)
        except ValueError as err:
            mb.showwarning("입력 확인",str(err),parent=win)
            return
        if mode=="template":
            dest=fd.asksaveasfilename(parent=win,defaultextension=".json",filetypes=[("PSD2Live 템플릿","*.json")])
            if not dest:
                return
            def copied(folder):
                shutil.copyfile(folder/"template.json",dest)
                app.note("템플릿 저장 완료   ·   "+dest)
            win.destroy()
            director.create(app,spec,source,copied)
        else:
            win.destroy()
            director.create(app,spec,source)

    def browse():
        path=fd.askopenfilename(parent=win,filetypes=[("PSD2Live","*.psd2live")])
        if path:
            win.destroy()
            open_tool(app,library,Path(path))

    line=row(win,4)
    for title,mode in [("선택 재생","preview"),("물리 굽기","physics"),("템플릿 저장","template"),("템플릿 적용","apply")]:
        button(line,title,lambda m=mode:run(m),mode=="preview").pack(side="left",padx=2,fill="x",expand=True)
    label(win,"물리 굽기는 흔들림과 잔동작을 새 모션에 기록합니다.",T.DIM).pack(fill="x")
    label(win,"이 모델에서 만든 모션",T.FG,True).pack(fill="x",pady=(12,0))
    saved=listbox(win,4)
    items=[]
    for meta in sorted(app.completed.glob("motion-*/sequence.json"),key=lambda p:p.stat().st_mtime,reverse=True):
        folder=meta.parent
        if not (folder/"frames").is_dir():
            continue
        try:
            spec=json.loads(meta.read_text("utf8"))
            selection=folder/"selected.json"
            title=json.loads(selection.read_text("utf8"))["name"] if selection.exists() else "WAV 립싱크"
            if not selection.exists() and "wav" not in spec:
                continue
            items.append((folder,title,spec["fps"]))
            saved.insert("end",f"  {title}   ·   {spec['fps']} FPS   ·   {folder.name}")
        except (KeyError,ValueError,OSError):
            continue
    def replay(e=None):
        if saved.curselection():
            folder,title,rate=items[saved.curselection()[0]]
            frames=sorted((folder/"frames").glob("*.png"))
            if frames:
                win.destroy()
                app.edit_view()
                app.custom_folder,app.custom_name=folder,title
                app.use_clip("custom",frames,rate)
    if items:
        saved.selection_set(0)
    else:
        saved.insert("end","  아직 저장된 모션이 없습니다.")
    saved.bind("<Double-1>",replay)
    line=row(win,4)
    button(line,"프로젝트 열기…",browse).pack(side="left")
    button(line,"저장한 모션 재생",replay).pack(side="right")


FORMATS=[
    ("Live2D",["moc3","cmo3","vtube-studio","psd-pose"]),
    ("이미지",["png-sequence","sprite-sheet","gif","apng","webp"]),
    ("동영상",["mp4","webm","mov"]),
    ("게임 / 웹",["spine","dragonbones","gltf","unity","web","p2lrt"]),
]
RASTER=FORMATS[1][1]+FORMATS[2][1]
TITLES={"psd-pose":"포즈 PSD","png-sequence":"PNG 연속","sprite-sheet":"시트",
        "vtube-studio":"VTube Studio","dragonbones":"DragonBones"}


def native_export(app):
    if not app.completed or app.rig_version!=app.version or app.job:
        mb.showinfo("리깅 필요","현재 파츠로 모델을 만든 뒤 이용하세요.",parent=app)
        return
    source,clip=project(app)
    if not source.is_file():
        mb.showwarning("프로젝트 확인",str(source),parent=app)
        return
    win=dialog(app,"PSD2Live 내보내기")
    label(win,"출력 형식",T.FG,True).pack(fill="x")
    label(win,"원본 프로젝트 기준입니다. 배경 합성·재생 길이·반복은 메인 화면의 GIF 저장을 사용하세요.",T.DIM).pack(fill="x",pady=6)
    buttons={}
    def select(k):
        target.set(k)
        for key,b in buttons.items():
            b.config(bg=T.SELECT if key==k else T.SOFT,fg=T.MINT if key==k else T.FG)
            b.normal_color=b["bg"]
        for child in opts.winfo_children():
            child.destroy()
        settings.clear()
        label(opts,"선택한 모션   ·   "+str(getattr(app,"custom_name","") if app.clip=="custom" else clip),T.ACC).pack(fill="x")
        line=row(opts,6)
        if k in RASTER or k in ("spine","dragonbones","gltf","unity"):
            label(line,"FPS").pack(side="left")
            settings["fps" if k in RASTER else "frame_rate" if k=="dragonbones" else "clip_fps"]=(field(line,24,5),1,60,int)
        if k in RASTER:
            label(line,"긴 변 (px)").pack(side="left")
            settings["size"]=(field(line,1024),16,8192,int)
        if k=="psd-pose":
            label(line,"시점 (초)").pack(side="left")
            settings["time"]=(field(line,0),0,3600,float)
            label(line,"배율").pack(side="left")
            settings["scale"]=(field(line,1),.25,2,float)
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
            v=tk.BooleanVar(value=not (key=="physics" and baked(app)))
            tk.Checkbutton(line,text=title,variable=v,bg=T.PANEL,fg=T.FG,activebackground=T.PANEL,
                           activeforeground=T.ACC,selectcolor=T.BG,font=FONT).pack(side="left")
            settings[key]=v
        if k=="vtube-studio":
            v=tk.StringVar(value="standard")
            settings["vts_mouth"]=v
            line=row(opts)
            label(line,"입 추적").pack(side="left")
            for option in ("standard","voice","voice_hybrid","vbridger"):
                tk.Radiobutton(line,text=option,value=option,variable=v,bg=T.PANEL,fg=T.FG,
                               selectcolor=T.BG,activebackground=T.PANEL,activeforeground=T.ACC).pack(side="left")
        if k in ("mp4","webm","mov","apng","webp"):
            label(opts,"FFmpeg가 없으면 자동 설치하거나 실행 파일을 직접 선택할 수 있습니다.",T.DIM).pack(fill="x")
    target=tk.StringVar()
    settings={}
    for title,group in FORMATS:
        line=row(win,3)
        label(line,title,T.DIM).pack(side="left")
        for k in reversed(group):
            b=buttons[k]=button(line,TITLES.get(k,k.upper()),lambda k=k:select(k))
            b.config(padx=8)
            b.pack(side="right",padx=2)
    opts=row(win,12)
    select("moc3")
    def export():
        k=target.get()
        options={}
        try:
            for key,item in settings.items():
                if isinstance(item,tuple):
                    options[key]=number(item[0].get(),*item[1:])
                else:
                    options[key]=str(item.get()).lower()
        except ValueError as err:
            mb.showwarning("입력 확인",str(err),parent=win)
            return
        if k in RASTER or k=="psd-pose":
            options["clip"]=clip
        import setup_tools
        auto=False
        if k in ("mp4","webm","mov","apng","webp"):
            path=setup_tools.ffmpeg_path()
            if not path:
                auto=mb.askyesnocancel("FFmpeg 설치","FFmpeg를 전용 폴더에 설치할까요?\n예 — 자동 설치     아니요 — 파일 직접 선택",parent=win)
                if auto is None:
                    return
                path=str(setup_tools.FFMPEG) if auto else fd.askopenfilename(parent=win,title="FFmpeg 선택",filetypes=[("FFmpeg","ffmpeg.exe")])
                if not path:
                    return
            options["ffmpeg"]=path
        dest=fd.askdirectory(parent=win,title="새 결과 폴더를 만들 위치")
        if not dest:
            return
        win.destroy()
        def convert():
            director.create(app,dict(mode="export",target=k,settings=options),source,
                            lambda folder:os.startfile(folder),Path(dest))
        if auto:
            app.start_install("ffmpeg",convert)
        else:
            convert()
    button(win,"저장 위치 선택 후 내보내기",export,True).pack(fill="x")
