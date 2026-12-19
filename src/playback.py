# SPDX-License-Identifier: GPL-3.0-only
"""Preview PSD2Live's raster export of the PSD used for rigging."""
import os
import json
import layers
from pathlib import Path
import subprocess
import tempfile
from PIL import Image

import rigging
from motion import CLIPS,catalog,recent
from workspace import label, button
import themes as T
import tkinter as tk
from tkinter import messagebox as mb

FPS=20


def mouth_preview(folder):
    """Keep the resting lip line on the face when PSD2Live distorts small mouths."""
    report=folder/"Cubism/character.psd2live.json"
    try:
        warnings=json.loads(report.read_text("utf-8-sig")).get("warnings",[])
    except (ValueError,OSError,AttributeError):
        return False
    return isinstance(warnings,list) and any("ArtMeshMouth" in str(w) and "neutral pose" in str(w) for w in warnings)


def preview_source(app,key):
    root=app.completed
    source=root/"character.psd"
    normal=root/"previews"/key
    clean=[layers.trim_feature(p) for p in app.parts]
    changed=any(x is not y for x,y in zip(clean,app.parts))
    parts=None
    if key in ("idle","blink","nod","shake") and (changed or mouth_preview(root)):
        parts=layers.resting_face(clean)
    if parts is None and not changed:
        return source,normal
    # Existing projects may contain old, oversized feature layers and cached frames.
    if parts is None:
        parts=clean
        variant="trimmed-features-v2"
    else:
        variant="resting-face-v2" if changed else "resting-face-v1"
    base=root/"previews"/variant
    base.mkdir(parents=True,exist_ok=True)
    merged=base/"character.psd"
    if not merged.exists():
        app.write_file(merged,app.size,parts)
    return merged,base/key


def render_clip(source,clip,dest):
    if clip not in CLIPS:
        raise ValueError(clip)
    dest.mkdir(parents=True,exist_ok=True)
    with (dest/"preview.log").open("wb") as log:
        return subprocess.Popen([rigging.JAVA,"-Djava.awt.headless=true","--enable-native-access=ALL-UNNAMED",
            "-cp",str(rigging.ROOT/"app/*"),"io.github.psd2live.MainKt","export",source,
            "--lang","en","--target","png-sequence","--output",dest,
            "--set","size=512","--set",f"fps={FPS}","--set","clip="+clip],
            cwd=rigging.ROOT,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)


def write_clip(dest,frames,seconds,repeat,plate=None):
    def background(size):
        canvas=Image.new("RGB",size,"#25283a")
        if plate is not None:
            image=plate.resize(size,Image.Resampling.LANCZOS)
            canvas.paste(image,mask=image.getchannel("A"))
        return canvas
    # GIF timestamps use 1/100 s. Sample the original frames without synthesizing motion.
    count=min(len(frames),max(2,round(seconds*50)))
    delays=[10*(round((i+1)*seconds*100/count)-round(i*seconds*100/count)) for i in range(count)]
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        target=Path(tmp)/dest.name
        # Use one palette across the clip to avoid frame-to-frame color flicker.
        sample=Image.new("RGB",(512,512),"#25283a")
        base=background((128,128))
        for j in range(16):
            with Image.open(frames[round(j*(len(frames)-1)/15)]) as im:
                thumb=im.convert("RGBA").resize((128,128),Image.Resampling.BILINEAR)
                tile=base.copy()
                tile.paste(thumb,mask=thumb)
                sample.paste(tile,((j%4)*128,(j//4)*128))
        palette=sample.quantize(256)
        def images():
            base=None
            for i in range(count):
                path=frames[round(i*(len(frames)-1)/(count-1))]
                with Image.open(path) as im:
                    rgba=im.convert("RGBA")
                if base is None or base.size!=rgba.size:
                    base=background(rgba.size)
                bg=base.copy()
                bg.paste(rgba,mask=rgba.getchannel("A"))
                yield bg.quantize(palette=palette,dither=Image.Dither.NONE)
        stream=images()
        opts={"loop":repeat-1} if repeat>1 else {}
        next(stream).save(target,save_all=True,append_images=stream,duration=delays,optimize=False,**opts)
        target.replace(dest)


class Playback:
    frames=()
    clip=None
    completed=None
    rig_version=None
    preview_version=None
    duration=1
    repeat=1
    available=None

    def history(self):
        if self.job:
            return
        from datetime import datetime
        d=tk.Toplevel(self,bg=T.PANEL,padx=18,pady=16)
        d.title("최근 Live2D 결과")
        d.transient(self)
        d.grab_set()
        label(d,"다시 볼 캐릭터를 고르세요",T.MINT,True).pack(fill="x")
        items=recent()
        if not items:
            label(d,"아직 저장된 리깅 결과가 없습니다.").pack(pady=12)
        def load(folder):
            d.destroy()
            self.load(path=folder/"character.psd")
        for folder in items[:10]:
            stamp=datetime.fromtimestamp((folder/"character.psd").stat().st_mtime).strftime("%m.%d  %H:%M")
            cached=any((folder/"previews"/v/"idle/complete").is_file() for v in ("resting-face-v2","trimmed-features-v2","resting-face-v1",""))
            button(d,stamp+"    "+folder.name+("   ·   바로 재생" if cached else ""),lambda f=folder:load(f)).pack(fill="x",pady=3)

    def connect_result(self,folder,note="저장된 결과",requested=None,timing=None):
        self.completed=folder
        self.rig_version=self.version
        self.rig_note=note
        self.available=catalog(folder)
        self.workflow()
        if requested and requested not in self.available:
            self.note("수정된 모델에는 선택한 모션이 없습니다. 목록에서 다른 모션을 선택하세요.")
        elif self.available:
            self.gallery.prompted=timing
            self.show_clip(requested or ("idle" if "idle" in self.available else next(iter(self.available))))
        else:
            self.note("모델에서 재생할 수 있는 원본 모션을 찾지 못했습니다.")

    def workflow(self):
        if not hasattr(self,"parts"):
            return
        single=len(self.parts)==1
        done=self.completed is not None
        valid=done and self.rig_version==self.version
        active="disabled" if self.job else "normal"
        if self.frames:
            action="편집 화면으로 돌아가기"
            tip=("마지막 리깅 결과를 재생 중이에요.\n최근 파츠 수정은 반영되지 않았어요." if not valid else
                 "리깅 완료 · 아래에서 모션을 보세요.\n세부 수정은 PSD2Live에서 할 수 있어요.")
        elif single:
            action="현재 그림으로 AI 제작"
            tip="한 장이면 AI가 파츠를 분리하고\nPSD2Live가 자동으로 리깅해요."
        elif valid:
            action="리깅 결과 보기"
            tip="리깅 완료 · 아래에서 모션을 보세요.\n세부 수정은 PSD2Live에서 할 수 있어요."
        elif done:
            action="수정한 파츠 다시 리깅"
            tip="모션을 선택하면 수정한 파츠로\n다시 리깅하고 새 폴더에 저장해요."
        else:
            action="현재 파츠로 Live2D 만들기"
            tip="파츠가 이미 나뉘어 있으면 이 버튼으로\n바로 PSD2Live 리깅을 시작하세요."
        self.quick.config(state=active,text=action,command=self.next_action)
        self.help.config(text=tip)
        self.director.config(state=active if valid else "disabled")
        self.editor.config(state=active if valid else "disabled",text="모델 편집 ↗")
        self.folder_btn.config(state="normal" if done else "disabled")
        self.gif_button.config(state=active if self.frames and not self.saving else "disabled")
        self.gallery.update(done)
        title="모션 선택" if not self.clip else "WAV 립싱크" if self.clip=="custom" else CLIPS[self.clip][0]
        if done and not valid:
            title="모션 선택"
        self.preview_title.config(text=title,fg=T.MINT if self.clip else T.FG)

    def next_action(self):
        if self.frames:
            self.edit_view()
        elif len(self.parts)==1:
            self.ai(True)
        elif self.rig_version==self.version:
            self.show_clip("idle" if "idle" in self.available else next(iter(self.available),""))
        else:
            self.rig()

    def edit_view(self):
        if self.play:
            self.preview()
        self.phase=None
        self.frames=()
        self.clip=None
        self.duration=1
        self.workflow()
        self.draw()

    def show_clip(self,key):
        if self.job or not self.completed or key not in self.available:
            return
        if self.rig_version!=self.version:
            self.rig(clip=key)
            return
        self.edit_view()
        source,folder=preview_source(self,key)
        frames=sorted(folder.glob("character_*.png"))
        if (folder/"complete").is_file() and len(frames)>1 and all(f.stat().st_size for f in frames):
            self.use_clip(key,frames)
            return
        if not rigging.ready():
            self.note("PSD2Live가 필요합니다. 설정 → AI 설치에서 설치하세요.")
            return
        self.job=render_clip(source,key,folder)
        self.update_tools()
        self.activity.show("모션 미리보기",CLIPS[key][0]+" 프레임 생성 중")
        self.note("PSD2Live에서 "+CLIPS[key][0]+" 모션을 렌더링하고 있어요. 모델 파일은 이미 저장됐습니다.")
        self.after(250,self.poll_clip,key,folder,self.version)

    def poll_clip(self,key,folder,version):
        code=self.job.poll()
        if code is None:
            self.after(250,self.poll_clip,key,folder,version)
            return
        self.job=None
        self.update_tools()
        frames=sorted(folder.glob("character_*.png"))
        if code or len(frames)<2:
            self.note("미리보기 생성 실패 · "+str(folder/"preview.log"))
            return
        (folder/"complete").touch()
        if self.version==version:
            self.use_clip(key,frames)

    def use_clip(self,key,frames,fps=FPS):
        self.preview_version=self.version
        self.clip_fps=fps
        self.clip=key
        self.frames=frames
        self.gallery.loaded(key,self.available.get(key,max(1,len(frames)-1)/fps))
        self.workflow()
        self.note("PSD2Live   ·   "+self.preview_title["text"]+"   ·   "+self.rig_note)
        self.preview()

    def clip_image(self,w,h):
        i=round((self.phase or 0)*(len(self.frames)-1))
        with Image.open(self.frames[i]) as im:
            scale=min((w-38)/im.width,(h-38)/im.height)
            return im.convert("RGBA").resize((max(1,round(im.width*scale)),max(1,round(im.height*scale))),
                                             Image.Resampling.BILINEAR)
