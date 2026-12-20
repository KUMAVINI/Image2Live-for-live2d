# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Group neighbouring parts, pad hidden seams and scale native motion curves."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from PIL import Image, ImageChops, ImageFilter
import layers
import joints

PROFILES={"Simple":(10,55),"Balanced":(6,75),"Advanced":(0,100)}


def group(parts,mode):
    from part_editor import merge_parts
    result=list(parts)
    if mode=="Advanced":
        return result
    groups=[("topwear","handwear","bottomwear","legwear","footwear","neckwear"),
            ("ears","earwear"),("headwear","headwear detail")]
    if mode=="Simple":
        groups=[groups[0]+("neck","hood back"),("face","nose","ears","earwear"),
                ("front hair","headwear","headwear detail")]
    for names in groups:
        # Only adjacent, fully visible layers can safely collapse without reordering.
        i=0
        while i<len(result)-1:
            pair=result[i:i+2]
            keys=[p.name.strip().lower() for p in pair]
            if all(k in names for k in keys) and all(p.visible and p.opacity==255 and p.image.getbbox() for p in pair):
                base=i+int(names.index(keys[1])<names.index(keys[0]))
                result,_=merge_parts(result,base,[i,i+1])
            else:
                i+=1
    return result


def pad_hidden(size,parts,radius):
    """Grow colour only beneath an opaque neighbour. Leave visible pixels untouched."""
    if radius<=0:
        return list(parts)
    import numpy as np
    from PIL import ImageOps
    radius=max(1,min(32,round(radius*max(size)/1024)))
    covered=Image.new("L",size)
    result=[]
    safe={"topwear","handwear","neck","face","ears","back hair","front hair","hood back",
          "legwear","bottomwear","neckwear","headwear","footwear"}
    for p in reversed(parts):
        result.append(p)
        if not p.visible or not p.opacity:
            continue
        alpha=p.image.getchannel("A")
        if p.name.strip().lower() in safe and p.opacity==255:
            x,y=p.x-radius,p.y-radius
            box=x,y,p.x+p.image.width+radius,p.y+p.image.height+radius
            cover=np.asarray(covered.crop(box))==255
            if cover.any():
                data=np.array(ImageOps.expand(p.image,radius))
                filled=data[:,:,3]>192
                empty=cover & (data[:,:,3]==0)
                # Propagate interior colours in rings without sampling transparent RGB.
                for _ in range(radius):
                    edge=np.asarray(Image.fromarray(filled).convert("L").filter(ImageFilter.MaxFilter(3)))>0
                    rows,cols=np.nonzero(edge & empty)
                    if not len(rows):
                        break
                    known=np.pad(filled,1)
                    rgba=np.pad(data,((1,1),(1,1),(0,0)))
                    sums=np.zeros((len(rows),3),np.int32)
                    count=np.zeros(len(rows),np.int32)
                    for u,v in ((0,1),(1,0),(2,1),(1,2),(0,0),(0,2),(2,0),(2,2)):
                        valid=known[rows+u,cols+v]
                        sums+=rgba[rows+u,cols+v,:3]*valid[:,None]
                        count+=valid
                    data[rows,cols,:3]=sums//count[:,None]
                    data[rows,cols,3]=255
                    filled[rows,cols]=True
                    empty[rows,cols]=False
                image=Image.fromarray(data)
                rect=image.getbbox()
                if rect:
                    result[-1]=layers.Part(p.name,image.crop(rect),x+rect[0],y+rect[1])
        if p.opacity==255:
            covered.paste(255,(p.x,p.y,p.x+alpha.width,p.y+alpha.height),alpha.point(lambda a:255 if a==255 else 0))
    return result[::-1]


def prepare(size,parts,profile,settings=None,reference=None,return_pair=False):
    cfg=settings or joints.DEFAULT
    grouped=group(parts,profile)
    if profile!="Advanced" and cfg["lock"]:
        grouped=joints.bind(grouped)
    fixed=pad_hidden(size,grouped,PROFILES[profile][0])
    if profile!="Advanced":
        fixed=joints.soften(size,fixed,cfg,reference)
    return (grouped,fixed) if return_pair else fixed


def strength(folder):
    try:
        value=int((folder/"strength.txt").read_text("ascii"))
        if 0<=value<=100:
            return value
    except (OSError,ValueError):
        pass
    return 100


def attenuate(template,percent):
    factor=percent/100
    clip=template["clip"]
    clip["name"]="AdjustedMotion"
    for curve in clip["curves"]:
        name=curve["parameter"]
        if not name.startswith(("ParamAngle","ParamBodyAngle","ParamBreath")):
            continue
        neutral=template["parameters"][name]["default"]
        for key in curve["keys"]:
            key["value"]=neutral+(key["value"]-neutral)*factor
            for side in ("in","out"):
                if side in key:
                    key[side][1]*=factor


def render(source,clip,dest,percent,fps):
    import rigging
    def run(*args):
        subprocess.run([rigging.JAVA,"-Djava.awt.headless=true","--enable-native-access=ALL-UNNAMED",
            "-cp",str(rigging.ROOT/"app/*"),"io.github.psd2live.MainKt",*args,"--lang","en"],
            cwd=rigging.ROOT,check=True)
    if percent==100:
        run("export",source,"--target","png-sequence","--output",dest,"--set","size=512",
            "--set","fps="+str(fps),"--set","clip="+clip)
        return
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        spec=Path(tmp)/"motion.json"
        project=Path(tmp)/"character.psd2live"
        run("animation","save-template",source,clip,spec)
        template=json.loads(spec.read_text("utf-8-sig"))
        attenuate(template,percent)
        spec.write_text(json.dumps(template),"utf8")
        run("animation","apply-template",source,spec,project)
        run("export",project,"--target","png-sequence","--output",dest,"--set","size=512",
            "--set","fps="+str(fps),"--set","clip=AdjustedMotion")


def paint_hidden(folder):
    """Run a single local LaMa pass over patches, preserving all visible RGBA."""
    import math
    from background_ai import fill_scene
    jobs=sorted(folder.glob("tile-*.png"))
    if not jobs:
        return
    columns=math.ceil(math.sqrt(len(jobs)))
    cell=1280//columns
    atlas=Image.new("RGB",(cell*columns,cell*columns),"#888888")
    holes=Image.new("L",atlas.size)
    regions=[]
    for i,path in enumerate(jobs):
        with Image.open(path) as im:
            tile=im.convert("RGBA")
        scale=min(1,(cell-12)/max(tile.size))
        dims=tuple(max(1,round(v*scale)) for v in tile.size)
        x,y=i%columns*cell+6,i//columns*cell+6
        atlas.paste(tile.convert("RGB").resize(dims),(x,y))
        holes.paste(tile.getchannel("A").resize(dims),(x,y))
        regions.append((path,(x,y,x+dims[0],y+dims[1]),tile.size))
    filled=fill_scene(atlas,holes)
    for path,rect,dims in regions:
        filled.crop(rect).resize(dims,Image.Resampling.BICUBIC).save(path.with_suffix(".out.png"))


def detail_job(app,original,fixed,done):
    import engine
    temp=tempfile.TemporaryDirectory()
    root=Path(temp.name)
    updates=[]
    for i,(old,new) in enumerate(zip(original,fixed)):
        if old is new:
            continue
        before=Image.new("L",new.image.size)
        before.paste(old.image.getchannel("A"),(old.x-new.x,old.y-new.y))
        extra=ImageChops.subtract(new.image.getchannel("A"),before)
        if extra.histogram()[255]<20:
            continue
        tile=new.image.copy()
        tile.putalpha(extra)
        path=root/f"tile-{i}.png"
        tile.save(path)
        updates.append((path,new,extra))
    if not updates:
        temp.cleanup()
        done()
        return
    version=app.version
    try:
        with (root/"detail.log").open("wb") as log:
            proc=subprocess.Popen([engine.PY,Path(__file__).resolve(),"--fill",root],
                creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log)
    except OSError:
        temp.cleanup()
        done()
        return
    app.job=proc
    app.update_tools()
    app.activity.show("겹치는 부분 보정","Big-LaMa로 숨은 경계를 채우는 중")
    def poll():
        if proc.poll() is None:
            app.after(200,poll)
            return
        app.job=None
        app.update_tools()
        try:
            if app.version!=version:
                app.note("편집 내용이 변경되어 보정 결과를 적용하지 않았어요.")
                return
            if proc.returncode==0:
                for path,new,extra in updates:
                    with Image.open(path.with_suffix(".out.png")) as im:
                        new.image.paste(im.convert("RGBA"),(0,0),extra)
            else:
                from tkinter import messagebox
                if not messagebox.askyesno("AI 경계 보정 실패","기본 경계 확장만 적용하고 리깅할까요?",parent=app):
                    return
            done()
        finally:
            temp.cleanup()
    poll()



def options(app):
    import tkinter as tk
    import themes as T
    from workspace import label,button,row
    if app.job or app.saving:
        app.note("작업이 끝난 뒤 파츠 설정을 변경하세요.")
        return
    win=tk.Toplevel(app,bg=T.PANEL,padx=20,pady=18)
    win.title("파츠와 움직임")
    win.transient(app)
    win.grab_set()
    win.bind("<Escape>",lambda e:win.destroy())
    label(win,"파츠와 움직임",T.FG,True).pack(fill="x")
    combined=len(app.parts)>1
    profile=tk.StringVar(win,app.profile if not combined else "Balanced")
    amount=tk.IntVar(win,app.motion_percent if not combined else 75)
    summary=label(win,"",T.MINT)
    original=app.parts
    cached=getattr(app,"seam_base",None)
    if combined and not cached and app.completed and app.rig_version==app.version:
        folder=app.completed
        if (folder/"unmerged.lms").is_file() and (folder/"profile.txt").is_file():
            try:
                name=(folder/"profile.txt").read_text("ascii")
                size,base=layers.read(folder/"unmerged.lms")
                if size==app.size and name in PROFILES:
                    cached=(app.version,base,name)
            except (ValueError,OSError):
                pass
    if cached and cached[0]==app.version:
        original=cached[1]
        profile.set(cached[2])
        amount.set(app.motion_percent)
    def update():
        name=profile.get()
        width,value=PROFILES[name]
        amount.set(value)
        summary.config(text=f"경계 확장 {width}px  ·  1024px 캔버스 기준")
    for name,text in [("Simple","옷과 장식, 얼굴 주변을 최대한 묶기"),
                      ("Balanced","인접한 옷과 귀 장식을 묶기"),
                      ("Advanced","파츠를 합치지 않고 그대로 유지")]:
        tk.Radiobutton(win,text=name+"   ·   "+text,variable=profile,value=name,command=update,
            anchor="w",bg=T.PANEL,fg=T.FG,selectcolor=T.BG,activebackground=T.SOFT,
            activeforeground=T.ACC,font=("맑은 고딕",-14)).pack(fill="x",pady=4)
    summary.pack(fill="x",pady=6)
    summary.config(text=f"경계 확장 {PROFILES[profile.get()][0]}px  ·  1024px 캔버스 기준")
    tk.Scale(win,label="머리와 몸의 움직임 (%)",from_=10,to=100,resolution=5,variable=amount,
        orient="horizontal",bg=T.PANEL,fg=T.FG,troughcolor=T.SOFT,highlightthickness=0,
        activebackground=T.ACC).pack(fill="x")
    label(win,"눈 깜빡임과 입 모양은 유지합니다. WAV 립싱크에는 적용되지 않습니다.",T.DIM).pack(fill="x",pady=5)
    label(win,"현재 파츠를 정리한 뒤 새 폴더에 리깅합니다. Ctrl+Z로 파츠를 되돌릴 수 있어요." if combined else
          "다음 AI 파츠 분리부터 적용됩니다.",T.DIM).pack(fill="x")
    saved=joints.read(app.completed) if combined and app.completed and app.rig_version==app.version else None
    settings=saved or (app.joint_settings if not combined or cached else joints.DEFAULT)
    variables={key:(tk.BooleanVar if type(value) is bool else tk.IntVar)(win,value)
               for key,value in settings.items()}
    controls=row(win,4)
    for key,caption,maximum in (("amount","경계 보정 (%)",100),("width","내부 블렌딩 (px)",12)):
        tk.Scale(controls,label=caption,from_=0,to=maximum,variable=variables[key],orient="horizontal",
                 bg=T.PANEL,fg=T.FG,troughcolor=T.SOFT,highlightthickness=0,activebackground=T.ACC
                ).pack(side="left",expand=True,fill="x")
    switches=row(win,3)
    for key,caption in (("protect","원본 선 보호"),("lock","목 · 어깨 연결 고정"),("gaps","모션 틈새 보정")):
        tk.Checkbutton(switches,text=caption,variable=variables[key],bg=T.PANEL,fg=T.FG,
             selectcolor=T.BG,activebackground=T.PANEL,activeforeground=T.ACC).pack(side="left")
    def state():
        enabled="disabled" if profile.get()=="Advanced" else "normal"
        for widget in (*controls.winfo_children(),*switches.winfo_children()):
            widget.config(state=enabled)
    state()
    profile.trace_add("write",lambda *_:state())
    ref=None
    if combined:
        if app.seam_base and app.seam_base[0]==app.version:
            ref=app.joint_reference
        elif app.completed and app.rig_version==app.version:
            ref=joints.reference(app.completed,app.size)
        if ref is None:
            from part_editor import merge_reference
            ref=merge_reference(app)
        def load_ref():
            nonlocal ref
            from tkinter import filedialog as fd
            from PIL import ImageOps
            import cutout
            path=fd.askopenfilename(parent=win,title="분리 전 같은 구도의 원본",initialdir=app.folder,
                                    filetypes=[("원본 이미지","*.png *.jpg *.jpeg *.webp")])
            if path:
                try:
                    with Image.open(path) as im:
                        ref=cutout.align(ImageOps.exif_transpose(im).convert("RGBA"),app.size)
                except OSError:
                    status.config(text="원본을 열 수 없어요. 다른 파일을 선택하세요.")
                    return
                status.config(text="원본 색 복원 · "+Path(path).name[:26])
        strip=row(win,2)
        status=label(strip,"원본 색 복원 · 자동 연결" if ref is not None else "원본 없음 · 약한 색 차이만 보정",T.MINT)
        status.pack(side="left")
        button(strip,"원본 선택",load_ref).pack(side="right")

    detail=tk.BooleanVar(win,False)
    if combined:
        import background_ai as ai
        available=ai.LAMA.is_file() and ai.LAMA.stat().st_size==ai.LAMA_SIZE
        tk.Checkbutton(win,text="숨은 경계 AI 채우기 · Big-LaMa" if available else "AI 채우기는 배경 복원에서 Big-LaMa 설치 후 사용 가능",
            variable=detail,anchor="w",bg=T.PANEL,fg=T.FG,selectcolor=T.BG,activebackground=T.PANEL,
            activeforeground=T.ACC,state="normal" if available else "disabled").pack(fill="x",pady=4)
    def apply():
        name=profile.get()
        config={k:v.get() for k,v in variables.items()}
        if combined:
            grouped,fixed=prepare(app.size,original,name,config,ref,True)
            if len(fixed)<2:
                app.note("합치면 한 장만 남아요. Advanced를 선택하세요.")
                win.destroy()
                return
        app.joint_settings=config
        app.profile=name
        app.motion_percent=amount.get()
        win.destroy()
        def commit():
            clip=app.clip if app.clip in app.available else None
            app.record()
            app.parts=fixed
            app.idx=len(fixed)-1
            app.seam_base=(app.version,original,name)
            app.joint_reference=ref
            app.dirty=True
            app.refresh()
            app.rig(clip=clip)
        if combined:
            if detail.get() and name!="Advanced":
                detail_job(app,grouped,fixed,commit)
            else:
                commit()
        else:
            app.note(f"다음 분리 설정 · {name} · 움직임 {app.motion_percent}%")
    actions=row(win,10)
    button(actions,"취소",win.destroy).pack(side="left")
    button(actions,"정리하고 다시 리깅" if combined else "설정 적용",apply,True).pack(side="right")


def background(app):
    import tkinter as tk
    import themes as T
    from tkinter import filedialog as fd
    from workspace import button,label
    from PIL import ImageOps
    if app.job or app.saving:
        app.note("제작 또는 저장이 끝난 뒤 배경을 변경하세요.")
        return
    if app.play:
        app.preview()
    win=tk.Toplevel(app,bg=T.PANEL,padx=18,pady=16)
    win.title("모션 배경")
    win.transient(app)
    win.grab_set()
    win.bind("<Escape>",lambda e:win.destroy())
    label(win,"모션 배경",T.FG,True).pack(fill="x")
    label(win,"현재 모션과 길이를 유지합니다. GIF에도 함께 저장됩니다.",T.DIM).pack(fill="x",pady=7)
    def set_plate(image):
        app.plate=image
        app.plate_cache=None
        app.dirty=True
        win.destroy()
        app.draw()
        app.note("배경을 바꿨어요. Ctrl+S로 LMS 프로젝트에 저장하세요.")
    def choose():
        path=fd.askopenfilename(parent=win,title="모션에 사용할 배경",initialdir=app.folder,
            filetypes=[("배경 이미지","*.png *.jpg *.jpeg *.webp *.bmp")])
        if not path:
            return
        try:
            with Image.open(path) as im:
                bg=ImageOps.fit(ImageOps.exif_transpose(im).convert("RGBA"),app.size,method=Image.Resampling.LANCZOS)
        except (ValueError,OSError):
            app.note("배경 이미지를 읽을 수 없어요.")
            return
        set_plate(bg)
    def restore():
        win.destroy()
        from cutout import Review
        ui=Review(app)
        ui.mode.set("keep")
        ui.mode_changed()
    button(win,"배경 이미지 추가 · 교체",choose,True).pack(fill="x",pady=3)
    if len(app.parts)>1:
        button(win,"원래 배경에서 빈자리 채우기",restore).pack(fill="x",pady=3)
    if app.plate is not None:
        button(win,"배경 제거",lambda:set_plate(None)).pack(fill="x",pady=3)
    button(win,"닫기",win.destroy).pack(fill="x",pady=3)


if __name__=="__main__":
    if sys.argv[1]=="--fill":
        paint_hidden(Path(sys.argv[2]))
    else:
        dest=Path(sys.argv[3])
        render(Path(sys.argv[1]),sys.argv[2],dest,int(sys.argv[4]),int(sys.argv[5]))
        if len(sys.argv)>6:
            folder=Path(sys.argv[6])
            config=joints.read(folder)
            if config:
                joints.repair_frames(dest,folder,config)
