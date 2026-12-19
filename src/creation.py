# SPDX-License-Identifier: GPL-3.0-only
"""Single-image workflow and optional installation UI."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import themes as T
from tkinter import filedialog as fd, messagebox as mb


import engine
import external
import layers
import cutout
import rigging



def split_hood(original,parts):
    """A hood can be behind hair while the collar must cover the neck."""
    import numpy as np
    from PIL import Image
    names=[p.name.strip().lower() for p in parts]
    if any(names.count(name)!=1 for name in ("topwear","neck","back hair","face")):
        return parts
    cloth,neck,hair,face=(names.index(k) for k in ("topwear","neck","back hair","face"))
    if max(neck,hair)>=cloth or face<=cloth:
        return parts
    garment=parts[cloth]
    chin=parts[face].y+parts[face].image.height
    if garment.y>=parts[neck].y or chin>=garment.y+garment.image.height:
        return parts
    # Compare the two possible draw orders only where they visibly differ.
    behind=[p for i,p in enumerate(parts) if i!=cloth]
    behind.insert(min(neck,hair),garment)
    x,y=garment.x,garment.y
    w,h=garment.image.size
    box=(x,y,x+w,y+h)
    ref=np.asarray(original.crop(box),dtype=np.int16)
    def error(order):
        rgba=np.asarray(layers.render(original.size,order).crop(box),dtype=np.int16)
        return np.abs(rgba[:,:,:3]-ref[:,:,:3]).mean(axis=2,dtype=np.float32)
    gain=error(parts)-error(behind)
    gain[(ref[:,:,3]<160)|(np.abs(gain)<8)]=0
    # Find one transition per column from hood (back) to collar (front).
    # Smooth evidence horizontally to ignore individual strands and texture noise.
    radius=max(2,w//180)
    padded=np.pad(gain,((0,0),(radius+1,radius)))
    acc=np.cumsum(padded,axis=1)
    scores=np.cumsum(acc[:,2*radius+1:]-acc[:,:-2*radius-1],axis=0)
    best=scores.max(axis=0)
    valid=(best>100*radius)&(best-scores[-1]>50*radius)
    if valid.sum()<max(6,w//30):
        return parts
    col=np.arange(w)
    seam=np.interp(col,col[valid],scores.argmax(axis=0)[valid]+1)
    seam=np.median(np.lib.stride_tricks.sliding_window_view(
        np.pad(seam,radius,mode="edge"),radius*2+1),axis=1)
    front=np.arange(h)[:,None]>=seam
    if gain[~front].sum()<max(5000,w*h*.03):
        return parts
    def piece(name,keep):
        image=garment.image.copy()
        image.putalpha(Image.fromarray(np.where(keep,np.asarray(image.getchannel("A")),0).astype("uint8")))
        bounds=image.getbbox()
        if bounds is None:
            return None
        return layers.Part(name,image.crop(bounds),x+bounds[0],y+bounds[1],garment.visible,garment.opacity)
    # Give the moving head and torso overlapping fabric instead of a butt joint.
    # Taper the extension before it reaches the outer contour.
    from PIL import ImageFilter
    margin=max(4,parts[face].image.height//10)
    extension=np.clip(1-(np.arange(h)[:,None]-seam)/margin,0,1)
    hood=piece("hood back",extension>0)
    collar=piece(garment.name,front)
    if not hood or not collar:
        return parts
    # Keep the fine neck/collar edge from the reference where neither face nor
    # front hair is visible. Do not print a second copy of the face on the hood.
    a=np.asarray(garment.image.getchannel("A"))
    offset=hood.y-y
    height=hood.image.height
    left=hood.x-x
    region=np.s_[offset:offset+height,left:left+hood.image.width]
    alpha=Image.fromarray((extension[region]*a[region]).astype("uint8"))
    hood.image.putalpha(alpha)
    upper=layers.render(original.size,parts[cloth+1:]).getchannel("A").crop(box)
    clear=np.asarray(upper.filter(ImageFilter.MaxFilter(7)))<8
    edge=np.abs(np.arange(h)[:,None]-seam)<max(4,margin//2)
    safe=clear & edge & (ref[:,:,3]>240) & (a>230)
    for p in (hood,collar):
        xx,yy=p.x-x,p.y-y
        patch=(xx,yy,xx+p.image.width,yy+p.image.height)
        source=original.crop(box).crop(patch)
        mask=Image.fromarray(safe.astype("uint8")*255).crop(patch)
        # Only repair exposed lining and the clothing side of the seam.
        if p is hood:
            under=layers.render(original.size,parts[min(neck,hair):cloth]).getchannel("A").crop(box).crop(patch)
            mask.paste(0,mask=under.point(lambda n:255 if n>16 else 0))
        opacity=p.image.getchannel("A")
        p.image=Image.composite(source,p.image,mask)
        p.image.putalpha(opacity)
    result=parts.copy()
    # At the crown the rim may cover hair. Restrict the correction to pixels
    # where the reference favours the garment, not the exposed hair below.
    crown=np.arange(h)[:,None] < parts[face].y-y+parts[face].image.height*.45
    rim=Image.fromarray(np.where(crown & (gain < -5),255,0).astype("uint8"))
    if rim.getbbox():
        rim=rim.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.2))
        back=parts[hair]
        u,v=back.x-x,back.y-y
        blocked=rim.crop((u,v,u+back.image.width,v+back.image.height))
        image=back.image.copy()
        image.paste((0,0,0,0),mask=blocked)
        result[hair]=layers.Part(back.name,image,back.x,back.y,back.visible,back.opacity)
    result[cloth]=collar
    result.insert(min(neck,hair),hood)
    return result


def restore_hood(folder,size,parts):
    """Recover the reference only for a matching, uncorrected local rig."""
    names=[p.name.strip().lower() for p in parts]
    if "hood back" in names or not {"back hair","neck","face","topwear"}.issubset(names):
        return parts
    if names.index("topwear")<max(names.index("back hair"),names.index("neck")):
        return parts
    from PIL import Image
    import motion
    signature=motion.signature(size,parts)
    for item in dict.fromkeys([folder,*motion.recent()]):
        source=item/"input/src_img.png"
        if not source.is_file():
            continue
        try:
            if signature!=motion.signature(*layers.read(item/"character.psd")):
                continue
            with Image.open(source) as img:
                if img.size==size:
                    return split_hood(img.convert("RGBA"),parts)
        except (ValueError,OSError):
            continue
    return parts


def refine(folder,size,parts):
    from PIL import Image, ImageChops, ImageFilter
    # The depth pass can leave low-alpha pixels far away from the actual eyes.
    clean=[]
    for p in parts:
        p=layers.trim_feature(p)
        alpha=p.image.getchannel("A")
        box=alpha.point(lambda v:255 if v>32 else 0).getbbox()
        if not box:
            continue
        l,t,r,b=box
        l,t=max(0,l-3),max(0,t-3)
        p.image=p.image.crop((l,t,min(p.image.width,r+3),min(p.image.height,b+3)))
        p.x+=l
        p.y+=t
        clean.append(p)
    # Restore missing silhouette details only for illustrations with transparent backgrounds.
    src=folder/"input/src_img.png"
    if src.is_file() and clean:
        with Image.open(src) as im:
            original=im.convert("RGBA")
        if original.size==size:
            clean=split_hood(original,clean)
        if original.size==size and original.getchannel("A").histogram()[0]>.1*size[0]*size[1]:
            coverage=layers.render(size,clean).getchannel("A")
            missing=ImageChops.subtract(original.getchannel("A"),coverage)
            mask=missing.point(lambda v:255 if v>110 else 0).filter(ImageFilter.MaxFilter(9))
            original.putalpha(ImageChops.multiply(original.getchannel("A"),mask))
            box=original.getbbox()
            if box:
                clean.insert(0,layers.Part("원본 윤곽 보완",original.crop(box),*box[:2]))
    return clean


def output(folder):
    candidates=[p for p in folder.rglob("*.psd") if not p.stem.lower().endswith(("_depth","_wdepth"))]
    if not candidates:
        raise ValueError("파츠 PSD가 생성되지 않았습니다.")
    path=min(candidates,key=lambda p:(p.name.lower()!="input.psd",len(p.parts),p.name))
    size,parts=layers.read(path)
    if (path.with_suffix(".psd.json")).exists():
        parts=refine(folder,size,parts)
    if len(parts)<2:
        raise ValueError("분리한 파츠가 부족합니다. 정면 캐릭터 그림으로 다시 시도하세요.")
    return size,cutout.protect(folder,size,parts)


def progress(folder):
    try:
        with (folder/"run.log").open("rb") as log:
            info=log.read().decode("utf8","replace")
    except OSError:
        return "AI 시작 중"
    for name,text in [("Running PSD assembly","3/3  PSD 조립"),("Building Marigold","2/3  깊이와 순서 계산"),
                      ("Running LayerDiff3D","1/3  몸과 얼굴 파츠 분리")]:
        if name in info:
            tail=info.split(name)[-1]
            if name=="Running LayerDiff3D":
                text="1/3  얼굴 파츠 분리" if (folder/"input"/"head.png").exists() else "1/3  몸 파츠 분리"
            steps=re.findall(r"(\d+)%\|[^\r\n]*?\s(\d+)/(\d+)\s",tail)
            if steps:
                pct,i,n=steps[-1]
                return f"{text}    {i}/{n}  ·  {pct}%"
            return text
    return "모델을 GPU에 불러오는 중"


class Creation:
    def update_tools(self):
        self.managed=engine.ready()
        script=engine.SCRIPT if self.configs.get("nf4",True) else "inference/scripts/inference_psd.py"
        self.custom=bool(self.configs.get("root") and self.configs.get("python")
                         and Path(self.configs["python"]).is_file() and (Path(self.configs["root"])/script).is_file())
        self.split.config(text="설치 중…" if self.installing else "작업 중…" if self.job else
                          "✦   이미지 한 장으로 AI 제작" if self.managed or self.custom else "✦   이미지 한 장으로 시작하기",
                          state="disabled" if self.job else "normal")
        self.state_ai.config(text="See-through NF4   •   준비 완료" if self.managed and not self.custom else
                             "직접 지정한 See-through" if self.custom else "See-through   •   설치 필요",
                             fg=T.MINT if self.managed else T.ACC)
        self.workflow()
        if not self.job and not self.saving:
            self.activity.hide()

    def setup(self,page="일반"):
        from preferences import open_settings
        self.update_tools()
        open_settings(self,page)

    def start_install(self):
        engine.BASE.mkdir(parents=True,exist_ok=True)
        exe=Path(sys.executable).with_name("python.exe")
        with (engine.BASE/"install.log").open("wb") as log:
            self.job=subprocess.Popen([str(exe),"-X","utf8",engine.__file__],cwd=engine.BASE,
                                      stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        self.installing=True
        self.activity.show("AI 엔진 설치","전용 Python과 모델 준비")
        self.update_tools()
        self.note("AI 설치 시작   ·   전용 환경을 준비하고 있어요.")
        self.after(800,self.poll)

    def install_rig(self):
        if self.job:
            return
        self.rig_folder=rigging.BASE
        self.activity.show("PSD2Live 설치","포터블판 다운로드 및 검증")
        self.job=rigging.start(self.rig_folder)
        self.update_tools()
        self.note("PSD2Live 3.15.0 다운로드 및 설치 중…")
        self.after(500,self.poll_rig,True)

    def rig(self,folder=None,*,clip=None):
        if self.job:
            return
        if folder is None:
            if len(self.parts)<2:
                self.note("파츠가 한 개입니다. 먼저 현재 그림으로 AI 제작을 눌러 주세요.")
                return
            parent=engine.BASE.parent/"results"
            parent.mkdir(parents=True,exist_ok=True)
            folder=Path(tempfile.mkdtemp(prefix="rig-",dir=parent))
            self.write_file(folder/"character.lms",self.size,self.parts,self.plate)
        if self.plate is not None:
            self.plate.save(folder/"background.png")
        self.requested_clip=clip
        self.requested_timing=self.gallery.prompted if clip else None
        self.pending_version=self.version
        self.rig_folder=folder
        source=folder/"character.psd"
        self.write_file(source,self.size,[layers.trim_feature(p) for p in self.parts])
        self.job=rigging.start(folder,source)
        self.activity.show("PSD2Live 자동 리깅","모델 준비 중",log=folder/"rigging.log")
        self.update_tools()
        self.note("PSD2Live   ·   메시, 움직임, 물리 효과와 Cubism 모델 생성 중…")
        self.after(500,self.poll_rig,False)

    def poll_rig(self,install_only):
        code=self.job.poll()
        if code is None:
            self.after(500,self.poll_rig,install_only)
            return
        self.job=None
        self.update_tools()
        folder=self.rig_folder
        if code:
            self.note("PSD2Live 작업 실패   ·   "+str(folder/"rigging.log"))
            if mb.askyesno("PSD2Live","작업을 완료하지 못했습니다. 로그 폴더를 열까요?"):
                os.startfile(folder)
        elif install_only:
            self.note("PSD2Live 설치 완료   ·   자동 리깅을 사용할 수 있어요.")
        else:
            log=(folder/"rigging.log").read_text("utf8",errors="replace")
            warnings=[s for s in log.splitlines() if "Warning:" in s]
            labels=[label for token,label in (("ArtMeshMouth","입 모양"),("DrawOrdersRenumbered","그리기 순서"),
                    ("AtlasPageNotRecomposed","텍스처 배치")) if token in log]
            detail=" · ".join(labels)
            note=f"   ·   경고 {len(warnings)}건 {detail}   ·   rigging.log 확인" if warnings else ""
            self.note("CMO3 · MOC3 생성 완료"+note+"   ·   "+str(folder))
            if self.version==self.pending_version:
                self.connect_result(folder,note or "모델 저장 완료",
                                    self.requested_clip,self.requested_timing)
            else:
                os.startfile(folder)

    def ai(self,current=False):
        if self.job:
            return
        self.update_tools()
        if not self.managed and not self.custom:
            self.setup("AI 설치")
            return
        if not current:
            path=fd.askopenfilename(title="캐릭터 한 명이 그려진 그림을 선택하세요",initialdir=self.folder,
                                    filetypes=[("일러스트","*.png *.jpg *.jpeg *.webp")])
            if not path or not self.discard():
                return
            size,parts=layers.read(path)
            self.origin=Path(path)
            self.folder=self.origin.parent
            self.reset(size,parts,self.origin.name)
        self.review_input()

    def review_input(self):
        if self.job:
            return
        if getattr(self,"review",None) and self.review.winfo_exists():
            self.review.lift()
            return
        cutout.Review(self)

    def start_separation(self,fg,plate,hat,pause):
        if self.job:
            return
        if not self.managed and not self.custom:
            self.setup("AI 설치")
            return
        root=engine.BASE.parent/"results"
        root.mkdir(parents=True,exist_ok=True)
        self.result=Path(tempfile.mkdtemp(prefix="character-",dir=root))
        source=self.result/"input.png"
        fg=fg.copy()
        fg.paste((0,0,0,0),mask=fg.getchannel("A").point(lambda a:255 if not a else 0))
        fg.save(source)
        if plate is not None:
            plate.save(self.result/"scene.png")
        if hat is not None:
            hat.save(self.result/"accessory.png")
        self.review_parts=pause
        config=self.configs if self.custom else engine.config()
        self.job=external.separate(config,source,self.result)
        self.submitted=self.version
        self.activity.show("AI 파츠 분리","모델을 불러오는 중")
        self.update_tools()
        self.note("AI 제작 시작   ·   로컬에서 파츠를 분리합니다.")
        self.after(1000,self.poll)

    def poll(self):
        code=self.job.poll()
        if code is None:
            if self.installing:
                try:
                    message=(engine.BASE/"status.txt").read_text("utf8")
                    self.activity.show("AI 엔진 설치",message)
                    self.note("AI 설치   ·   "+message)
                except OSError:
                    pass
            else:
                message=progress(self.result)
                value=re.search(r"(\d+)%",message)
                self.activity.show("AI 파츠 분리",message.split("·")[0].strip(),int(value.group(1)) if value else None)
                self.note(message+"   ·   다른 그림을 열면 결과는 별도 폴더에 저장합니다.")
            self.after(1000,self.poll)
            return
        self.job=None
        installing=self.installing
        self.installing=False
        self.update_tools()
        if code or (installing and not (self.managed and rigging.ready())):
            log=engine.BASE/"install.log" if installing else self.result/"run.log"
            tip="인터넷 연결, 디스크 공간과 NVIDIA 드라이버를 확인하세요." if installing else "GPU 메모리와 모델 설치 상태를 확인하세요."
            self.note("작업 실패   ·   "+str(log))
            if mb.askyesno("AI 작업 실패",tip+"\n로그가 있는 폴더를 열까요?"):
                os.startfile(log.parent)
            return
        if installing:
            self.note("AI 준비 완료   ·   오른쪽 이미지 한 장으로 AI 제작을 눌러 시작하세요.")
            return
        if self.submitted!=self.version:
            self.note("편집 중인 그림을 유지했어요. 결과 폴더에서 input.psd를 열 수 있어요.")
            os.startfile(self.result)
            return
        try:
            size,parts=output(self.result)
        except Exception as exc:
            self.note("결과 읽기 실패   ·   "+str(self.result))
            mb.showerror("AI 결과 확인",str(exc)+"\n"+str(self.result))
            return
        plate=None
        if (self.result/"scene.png").is_file():
            from PIL import Image
            with Image.open(self.result/"scene.png") as im:
                plate=cutout.align(im.convert("RGBA"),size)
        self.reset(size,parts,"AI 캐릭터",plate)
        self.origin=None
        self.dirty=True
        self.write_file(self.result/"character.lms",self.size,self.parts,self.plate)
        self.folder=self.result
        if getattr(self,"review_parts",False):
            self.note("파츠 확인 · 눈 아이콘과 순서 버튼으로 소품을 확인한 뒤 ‘현재 파츠로 Live2D 만들기’를 누르세요.")
            return
        self.rig(self.result)
