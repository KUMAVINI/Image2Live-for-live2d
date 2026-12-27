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


CRACK=2
FEATURES={"eyewhite","irides","eyelash","eyebrow","mouth","nose","입","코","눈썹","속눈썹"}


def pad_hidden(size,parts,radius,crack=CRACK,every=False):
    """Grow colour only beneath an upper neighbour. Leave exposed pixels untouched.

    Known surfaces, or `every` layer but the face features, grow `radius` under
    fully opaque cover so motion does not open a gap. Every other non-facial layer grows `crack` px, which also fills
    under the soft edge of the part above. Two anti-aliased edges that meet
    otherwise let the background show through as a thin line."""
    if radius<=0 and crack<=0:
        return list(parts)
    import numpy as np
    from PIL import ImageOps
    scale=max(size)/1024
    radius=max(1,min(32,round(radius*scale))) if radius>0 else 0
    crack=max(1,round(crack*scale)) if crack>0 else 0
    # Inside the silhouette, including thin cracks, but not its outer soft edge.
    k=2*crack+1
    solid=layers.render(size,parts).getchannel("A").point(lambda v:255 if v else 0)
    closed=solid.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.MinFilter(k))
    interior=joints.inside(closed,crack+1) if crack else Image.new("L",size)
    covered=Image.new("L",size)
    # Without separate arms and legs. What grows under those shows when they lift.
    still=Image.new("L",size)
    result=[]
    safe={"topwear","handwear","neck","face","ears","back hair","front hair","hood back",
          "legwear","bottomwear","neckwear","headwear","footwear"}
    if any(p.name.strip().lower() in ("hood back","headwear hood") for p in parts):
        safe.discard("back hair")  # The hood closes the gap. Hair below the collar would show beside it.
    for p in reversed(parts):
        result.append(p)
        if not p.visible or not p.opacity:
            continue
        alpha=p.image.getchannel("A")
        key=layers.kind(p.name)
        # A limb of its own lifts, and added colour would show.
        limb=key!=p.name.strip().lower()
        reach=0 if limb else max(radius if key in safe or every and key not in FEATURES else 0,0 if key in FEATURES else crack)
        if reach and p.opacity==255:
            x,y=p.x-reach,p.y-reach
            box=x,y,p.x+p.image.width+reach,p.y+p.image.height+reach
            above=np.asarray(covered.crop(box))
            inner=np.asarray(interior.crop(box))==255
            # Fully hidden pixels at any reach. Soft upper edges only within the crack reach.
            cover=(above>=250)|((above>0)&inner)
            data=np.array(ImageOps.expand(p.image,reach))
            ring=np.asarray(ImageOps.expand(alpha.point(lambda v:255 if v else 0),reach)
                            .filter(ImageFilter.MaxFilter(2*crack+1)))>0 if crack else np.zeros(cover.shape,bool)
            cover&=(np.asarray(still.crop(box))>=250)|ring
            if cover.any():
                filled=data[:,:,3]>192
                soft=cover & filled & (data[:,:,3]<255)
                data[soft,3]=255
                empty=cover & ~filled
                # Propagate interior colours in rings without sampling transparent RGB.
                # `empty` already bounds the area. Extra rings cross a wide soft band.
                for _ in range(reach+8):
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
        effective=alpha if p.opacity==255 else alpha.point(lambda v:v*p.opacity//255)
        rect=(p.x,p.y,p.x+alpha.width,p.y+alpha.height)
        covered.paste(ImageChops.screen(covered.crop(rect),effective),(p.x,p.y))
        if not limb:
            still.paste(ImageChops.screen(still.crop(rect),effective),(p.x,p.y))
    return result[::-1]


def prepare(size,parts,profile,settings=None,reference=None,return_pair=False):
    cfg=settings or joints.DEFAULT
    if profile!="Advanced":
        from limbs import separate
        parts=separate(size,parts)  # Separate arms and legs do not merge into the clothes.
    # Close soft cuts first. Merging two layers would bake the thin line into one.
    grouped=group(pad_hidden(size,parts,0),profile)
    if profile=="Advanced":
        return (grouped,grouped) if return_pair else grouped
    if cfg["lock"]:
        grouped=joints.bind(grouped)
    fixed=joints.soften(size,pad_hidden(size,grouped,PROFILES[profile][0]),cfg,reference)
    return (grouped,fixed) if return_pair else fixed


def seal(size,parts):
    """Parts that were opened, cut or moved by hand. Only hidden pixels are added."""
    return pad_hidden(size,parts,PROFILES["Balanced"][0])


def repair_settings(folder):
    """None when the rig asked for untouched parts."""
    config=joints.read(folder)
    if config is None:
        profile=folder/"profile.txt"
        if not (profile.is_file() and profile.read_text("ascii").strip()=="Advanced"):
            config=joints.DEFAULT
    if config and config["gaps"] and config["amount"] and config["width"] and (folder/"character.lms").is_file():
        return config
    return None


def strength(folder):
    try:
        value=int((folder/"strength.txt").read_text("ascii"))
        if 0<=value<=100:
            return value
    except (OSError,ValueError):
        pass
    return 100


def attenuate(template,percent):
    template["clip"]["name"]="AdjustedMotion"
    weaken(template["clip"],percent,{k:v["default"] for k,v in template["parameters"].items()})


def weaken(clip,percent,neutrals=None):
    """Turn the head and body less. Hair, eyes and hats follow by the same share.

    A smaller range in the rig would hold back the head alone, and the rest would slide on it."""
    factor=percent/100
    for curve in clip["curves"]:
        name=curve["parameter"]
        if not name.startswith(("ParamAngle","ParamBodyAngle","ParamBreath")):
            continue
        neutral=(neutrals or {}).get(name,0.)
        for key in curve["keys"]:
            key["value"]=neutral+(key["value"]-neutral)*factor
            for side in ("in","out"):
                if side in key:
                    key[side][1]*=factor


def render(source,clip,dest,percent,fps):
    import limbs
    import rigging
    source,dest=Path(source),Path(dest)
    if source.suffix.lower()==".psd2live" or clip in limbs.OWN:
        limbs.render(source,clip,dest,percent,fps)
        return
    def run(*args):
        subprocess.run([rigging.JAVA,"-Djava.awt.headless=true","--enable-native-access=ALL-UNNAMED",
            "-cp",str(rigging.ROOT/"app/*"),"io.github.psd2live.MainKt",*args,"--lang","en"],
            cwd=rigging.ROOT,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    import rig_project
    source=rig_project.adjusted(dest.parent,source,100)  # A hood hides the eyes behind it.
    if percent==100:
        run("export",source,"--target","png-sequence","--output",dest,"--set",f"size={rigging.PREVIEW}",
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
        run("export",project,"--target","png-sequence","--output",dest,"--set",f"size={rigging.PREVIEW}",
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
        from activity import cancelled
        if cancelled(app):
            temp.cleanup()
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
                import panels as messagebox
                if not messagebox.askyesno("AI 경계 보정 실패","기본 경계 확장만 적용하고 리깅할까요?",parent=app):
                    return
            done()
        finally:
            temp.cleanup()
    poll()



def options(app):
    from panels import Panel, open_file
    from workspace import Dial, Radios, box, button, check, label, row, scrolled, stack
    if app.job or app.saving:
        app.note("작업이 끝난 뒤 파츠 설정을 변경하세요.")
        return
    win=Panel(app,"파츠와 움직임",width=650,margins=(0,0,0,12))
    page=box("panel",(16,12,16,6),8)
    win.content.addWidget(scrolled(page),1)
    c=page.column
    combined=len(app.parts)>1
    start=app.profile if not combined else "Balanced"
    percent=app.motion_percent if not combined else 75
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
        start=cached[2]
        percent=app.motion_percent
    def describe():
        summary.setText(f"경계 확장 {max(PROFILES[profile.get()][0],CRACK)}px  ·  1024px 캔버스 기준")
        for item in switches:
            item.setEnabled(profile.get()!="Advanced")
    def picked():
        amount.set(PROFILES[profile.get()][1])
        describe()
    profile=Radios([("Simple","Simple   ·   옷과 장식, 얼굴 주변을 최대한 묶기"),
                    ("Balanced","Balanced   ·   인접한 옷과 귀 장식을 묶기"),
                    ("Advanced","Advanced   ·   파츠를 합치지 않고 그대로 유지")],start,picked)
    stack(c,*profile.items.values())
    summary=label("","mint")
    c.addWidget(summary)
    amount=Dial("머리와 몸의 움직임",10,100,percent,5,"%")
    stack(c,amount,label("눈 깜빡임과 입 모양은 유지합니다. WAV 립싱크에는 적용되지 않습니다.","dim",wrap=True),
          label("현재 파츠를 정리한 뒤 새 폴더에 리깅합니다. Ctrl+Z로 파츠를 되돌릴 수 있어요." if combined else
                "다음 AI 파츠 분리부터 적용됩니다.","dim",wrap=True))
    saved=joints.read(app.completed) if combined and app.completed and app.rig_version==app.version else None
    settings=dict(saved or (app.joint_settings if not combined or cached else joints.DEFAULT))
    amounts={"amount":Dial("경계 보정",0,100,settings["amount"],suffix="%"),
             "width":Dial("내부 블렌딩",0,12,settings["width"],suffix="px")}
    row(c,*[(d,1) for d in amounts.values()],spacing=18)
    flags={"protect":check("원본 선 보호",settings["protect"]),"lock":check("목 · 어깨 연결 고정",settings["lock"]),
           "gaps":check("모션 틈새 보정",settings["gaps"])}
    row(c,*flags.values(),None,spacing=16)
    switches=[*amounts.values(),*flags.values()]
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
            from PIL import ImageOps
            import cutout
            path=open_file(win,"분리 전 같은 구도의 원본",app.folder)
            if path:
                try:
                    with Image.open(path) as im:
                        ref=cutout.align(ImageOps.exif_transpose(im).convert("RGBA"),app.size)
                except OSError:
                    status.setText("원본을 열 수 없어요. 다른 파일을 선택하세요.")
                    return
                status.setText("원본 색 복원 · "+Path(path).name)
        status=label("원본 색 복원 · 자동 연결" if ref is not None else "원본 없음 · 약한 색 차이만 보정","mint",elide=True)
        row(c,(status,1),button("원본 선택",load_ref))
    detail=None
    if combined:
        import background_ai as ai
        import engine
        available=engine.has("torch","cv2") and ai.LAMA.is_file() and ai.LAMA.stat().st_size==ai.LAMA_SIZE
        detail=check("숨은 경계 AI 채우기 · Big-LaMa" if available else "AI 채우기는 배경 복원에서 Big-LaMa 설치 후 사용 가능")
        detail.setEnabled(available)
        c.addWidget(detail)
    c.addStretch(1)
    describe()
    def apply():
        name=profile.get()
        config={**settings,**{k:d.value() for k,d in amounts.items()},**{k:f.isChecked() for k,f in flags.items()}}
        if combined:
            grouped,fixed=prepare(app.size,original,name,config,ref,True)
            if len(fixed)<2:
                app.note("합치면 한 장만 남아요. Advanced를 선택하세요.")
                win.dismiss()
                return
        fill=bool(detail and detail.isChecked())
        app.joint_settings=config
        app.profile=name
        app.motion_percent=amount.value()
        win.dismiss()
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
            if fill and name!="Advanced":
                detail_job(app,grouped,fixed,commit)
            else:
                commit()
        else:
            app.note(f"다음 분리 설정 · {name} · 움직임 {app.motion_percent}%")
    row(win.content,button("취소",win.dismiss),None,
        button("정리하고 다시 리깅" if combined else "설정 적용",apply,True),margins=(16,0,16,0))


def background(app):
    from PIL import ImageOps
    from panels import Panel, IMAGES, open_file
    from workspace import button, label
    if app.job or app.saving:
        app.note("제작 또는 저장이 끝난 뒤 배경을 변경하세요.")
        return
    if app.play:
        app.preview()
    win=Panel(app,"모션 배경",width=480)
    win.content.addWidget(label("현재 모션과 길이를 유지합니다. GIF에도 함께 저장됩니다.","dim",wrap=True))
    def set_plate(image):
        app.plate=image
        app.plate_cache=None
        app.dirty=True
        win.dismiss()
        app.draw()
        app.note("배경을 바꿨어요. Ctrl+S로 LMS 프로젝트에 저장하세요." if image is not None else "배경을 제거했어요.")
    def choose():
        path=open_file(win,"모션에 사용할 배경",app.folder,[("배경 이미지",IMAGES+" *.bmp")])
        if not path:
            return
        try:
            with Image.open(path) as im:
                bg=ImageOps.fit(ImageOps.exif_transpose(im).convert("RGBA"),app.size,method=Image.Resampling.LANCZOS)
        except (ValueError,OSError):
            note.setText("배경 이미지를 읽을 수 없어요. 다른 파일을 선택하세요.")
            return
        set_plate(bg)
    def restore():
        win.dismiss()
        from cutout import Review
        ui=Review(app)
        ui.mode.set("keep")
        ui.mode_changed()
    win.content.addWidget(button("배경 이미지 추가 · 교체",choose,True))
    if len(app.parts)>1:
        win.content.addWidget(button("원래 배경에서 빈자리 채우기",restore))
    if app.plate is not None:
        win.content.addWidget(button("배경 제거",lambda:set_plate(None)))
    win.content.addWidget(button("닫기",win.dismiss))
    note=label("","warn",wrap=True)
    win.content.addWidget(note)
    win.content.addStretch(1)


if __name__=="__main__":
    if sys.argv[1]=="--fill":
        paint_hidden(Path(sys.argv[2]))
    else:
        dest=Path(sys.argv[3])
        render(Path(sys.argv[1]),sys.argv[2],dest,int(sys.argv[4]),int(sys.argv[5]))
        if len(sys.argv)>6:
            folder=Path(sys.argv[6])
            config=repair_settings(folder)
            if config:
                joints.repair_frames(dest,folder,config)
