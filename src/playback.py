# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Preview PSD2Live's raster export of the PSD used for rigging."""
import os
import json
import layers
from pathlib import Path
import subprocess
import tempfile
from PIL import Image
from PySide6.QtCore import Qt

import rigging
import limbs
from motion import CLIPS,catalog,recent,trash
from workspace import box, button, check, clear, label, mark, row, scrolled
import panels as mb
from language import Raw,tr

FPS=20
MODEL="model-1024"
GIF=512


def mouth_preview(folder):
    """Keep the resting lip line on the face when PSD2Live distorts small mouths."""
    report=folder/"Cubism/character.psd2live.json"
    try:
        warnings=json.loads(report.read_text("utf-8-sig")).get("warnings",[])
    except (ValueError,OSError,AttributeError):
        return False
    return isinstance(warnings,list) and any("ArtMeshMouth " in str(w) and "neutral pose" in str(w) for w in warnings)


def preview_source(app,key):
    root=app.completed
    made=root/limbs.NAME
    if made.is_file() and not mouth_preview(root):
        # The finished project moves exactly like the exported model.
        return made,root/"previews"/MODEL/key
    source=rigging.source_for(root)
    normal=root/"previews"/key
    sealed=app.rigged()
    clean=[layers.trim_feature(p) for p in sealed]
    changed=any(x is not y for x,y in zip(clean,sealed))
    parts=None
    if key!="talk" and (changed or mouth_preview(root)):
        parts=layers.resting_face(clean)
    if parts is None and not changed:
        if source.parent==root or layers.preview_eyes(clean) is clean:
            return source,normal
        changed=True
    # Existing projects may contain old, oversized feature layers and cached frames.
    if parts is None:
        parts=clean
        variant="trimmed-features-v2"
    else:
        variant="resting-face-v2" if changed else "resting-face-v1"
    if source.parent!=root:
        stable=layers.preview_eyes(parts)
        if stable is parts:
            parts=layers.rig_parts(parts)
            variant+="-paired"
        else:
            parts=layers.split_eye_pairs(layers.rig_parts(stable))
            variant+="-stable-eyes"
    base=root/"previews"/variant
    base.mkdir(parents=True,exist_ok=True)
    merged=base/"character.psd"
    if not merged.exists():
        app.write_file(merged,app.size,parts)
    return merged,base/key


def render_clip(source,clip,dest,percent=100,rig_folder=None):
    if clip not in CLIPS:
        raise ValueError(clip)
    dest.mkdir(parents=True,exist_ok=True)
    with (dest/"preview.log").open("wb") as log:
        if percent!=100 or rig_folder or clip in limbs.OWN or Path(source).suffix.lower()==".psd2live":
            import sys
            return subprocess.Popen([sys.executable,"-X","utf8",Path(__file__).with_name("seams.py"),
                source,clip,dest,str(percent),str(FPS),*([rig_folder] if rig_folder else [])],stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        return subprocess.Popen([rigging.JAVA,"-Djava.awt.headless=true","--enable-native-access=ALL-UNNAMED",
            "-cp",str(rigging.ROOT/"app/*"),"io.github.psd2live.MainKt","export",source,
            "--lang","en","--target","png-sequence","--output",dest,
            "--set",f"size={rigging.PREVIEW}","--set",f"fps={FPS}","--set","clip="+clip],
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
                if max(rgba.size)>GIF:
                    rgba.thumbnail((GIF,GIF),Image.Resampling.LANCZOS)
                if base is None or base.size!=rgba.size:
                    base=background(rgba.size)
                bg=base.copy()
                bg.paste(rgba,mask=rgba.getchannel("A"))
                yield bg.quantize(palette=palette,dither=Image.Dither.NONE)
        stream=images()
        opts={"loop":0} if repeat==0 else {"loop":repeat-1} if repeat>1 else {}
        next(stream).save(target,save_all=True,append_images=stream,duration=delays,optimize=False,**opts)
        target.replace(dest)


class Playback:
    frames=()
    clip=None
    completed=None
    rig_version=None
    part_motion=None
    motion_setup=None
    preview_version=None
    duration=1
    repeat=1
    available=None

    def history(self):
        if self.job:
            self.note("진행 중인 작업이 끝나면 최근 작업을 열 수 있어요.")
            return
        from concurrent.futures import ThreadPoolExecutor
        from datetime import datetime
        from seams import strength
        d=mb.Panel(self,"최근 작업",width=620,margins=(18,12,18,12))
        d.content.addWidget(label("다시 볼 캐릭터를 고르세요","mint",True))
        d.content.addWidget(label("다시 보정은 최초 AI 분리본을 사용합니다. 삭제한 작업은 Windows 휴지통에서 복원할 수 있어요.","dim",wrap=True))
        rows=box("panel",(0,0,6,0),6)
        d.content.addWidget(scrolled(rows),1)
        status=label("","dim",wrap=True)
        d.content.addWidget(status)
        chosen={}
        deleting=False

        def load(folder):
            if not deleting:
                d.dismiss()
                self.load(path=folder/"character.psd")
        def refine(folder):
            if deleting:
                return
            d.dismiss()
            if not self.discard():
                return
            profile_path=folder/"profile.txt"
            profile=profile_path.read_text("ascii").strip() if profile_path.is_file() else "Balanced"
            self.load_separation(folder,profile,reuse=True)

        def in_use(folder):
            # The open project still reads frames and the source picture from its folder.
            paths=[self.completed,self.folder,self.origin and Path(self.origin).parent]
            return any(p and Path(p)==folder for p in paths)

        def update():
            count=sum(c.isChecked() for c in chosen.values())
            remove.set(text=f"선택한 작업 삭제 ({count})" if count else "선택한 작업 삭제",enabled=count and not deleting)
            every.set(text="선택 해제" if chosen and count==len(chosen) else "모두 선택",enabled=chosen and not deleting)

        def fill():
            clear(rows.column)
            chosen.clear()
            items=recent()
            if not items:
                rows.column.addWidget(label("아직 저장된 리깅 결과가 없습니다."))
            for folder in items:
                stamp=datetime.fromtimestamp((folder/"character.psd").stat().st_mtime).strftime("%m.%d  %H:%M")
                amount=strength(folder)
                idle="idle" if amount==100 else f"idle-strength-{amount}"
                cached=any((folder/"previews"/v/(idle+end)/"complete").is_file() for end in ("","-gaps") for v in ("resting-face-v1-stable-eyes","resting-face-v2-stable-eyes","trimmed-features-v2-stable-eyes","resting-face-v2","trimmed-features-v2","resting-face-v1","resting-face-v1-paired","resting-face-v2-paired","trimmed-features-v2-paired",""))
                cached=cached or any((folder/"previews"/MODEL/name/"complete").is_file() for name in ("idle","idle-gaps"))
                used=in_use(folder)
                tick=check("",False,update)
                tick.setEnabled(not used)
                tick.setToolTip(tr("현재 열려 있는 작업은 삭제할 수 없어요." if used else "삭제할 작업으로 선택"))
                if not used:
                    chosen[folder]=tick
                state="   ·   사용 중" if used else "   ·   바로 재생" if cached else ""
                b=button(stamp+"    "+folder.name+state,lambda f=folder:load(f))
                mark(b,left=True)
                line=[tick,(b,1)]
                if all((folder/name).is_file() for name in ("input.psd","input.psd.json","input/src_img.png")):
                    line.append(button("다시 보정",lambda f=folder:refine(f)))
                row(rows.column,*line)
            rows.column.addStretch(1)
            update()

        def select_all():
            value=not all(c.isChecked() for c in chosen.values())
            for c in chosen.values():
                c.setChecked(value)

        def delete():
            nonlocal deleting
            folders=[f for f,c in chosen.items() if c.isChecked()]
            if not folders or deleting:
                return
            if self.job or self.saving:
                status.setText("진행 중인 작업이나 저장이 끝난 뒤 삭제하세요.")
                return
            names=folders[0].name if len(folders)==1 else f"{folders[0].name} 외 {len(folders)-1}개"
            if not mb.ask("최근 작업 삭제",names+" 작업을 휴지통으로 옮길까요?\n모델, 파츠, 미리보기와 이 작업에서 만든 모션이 함께 이동합니다.",
                          [("휴지통으로 이동",True),("취소",False)],d,False):
                return
            deleting=True
            update()
            status.setText(f"{len(folders)}개 작업을 휴지통으로 옮기는 중…")
            pool=ThreadPoolExecutor(1)
            task=pool.submit(trash,folders)
            pool.shutdown(wait=False)
            def finish():
                nonlocal deleting
                if not task.done():
                    d.after(100,finish)
                    return
                deleting=False
                left=[f for f in folders if f.exists()] if task.exception() else task.result()
                fill()
                done=len(folders)-len(left)
                status.setText((f"{done}개 작업을 휴지통으로 옮겼어요." if done else "")+
                    (f" {len(left)}개는 옮기지 못했어요. 폴더나 파일을 연 프로그램을 닫고 다시 시도하세요." if left else ""))
            finish()

        def leave():
            if deleting:
                status.setText("휴지통으로 옮기는 중이에요. 잠시만 기다려 주세요.")
            else:
                d.dismiss()
        d.back=leave
        every=button("모두 선택",select_all)
        remove=button("선택한 작업 삭제",delete)
        row(d.content,None,every,remove)
        fill()

    def connect_result(self,folder,note="저장된 결과",requested=None,timing=None):
        from seams import strength
        self.motion_percent=strength(folder)
        self.completed=folder
        self.rig_version=self.version
        self.rig_note=note
        self.rigs[self.version]=folder,note
        self.available=catalog(folder)
        self.workflow()
        if requested and requested not in self.available:
            self.note("수정된 모델에는 선택한 모션이 없습니다. 목록에서 다른 모션을 선택하세요.")
        elif self.available:
            self.gallery.prompted=timing
            self.show_clip(requested or ("idle" if "idle" in self.available else next(iter(self.available))))
        else:
            self.note("모델에서 재생할 수 있는 원본 모션을 찾지 못했습니다.")

    def return_to_rig(self):
        """Use the model already built from these parts after undo or redo."""
        folder,note=self.rigs.get(self.version,(None,""))
        if not folder or folder==self.completed and self.rig_version==self.version:
            return
        available=catalog(folder)
        if available and (folder/"character.psd").is_file():
            from seams import strength
            self.motion_percent=strength(folder)
            self.completed,self.rig_version,self.rig_note,self.available=folder,self.version,note,available

    def workflow(self):
        if not self.parts:
            return
        single=len(self.parts)==1
        done=self.completed is not None
        valid=done and self.rig_version==self.version
        if self.frames:
            action="파츠 편집으로 돌아가기"
            tip="" if valid or self.clip=="parts" else "파츠가 바뀌었어요. 다시 리깅하세요."
        elif single:
            action="자동 배경 제거 후 제작"
            tip="배경을 유지하려면 그림 위의 배경 제거 / 모자에서 설정하세요."
        elif valid:
            action="기본 모션 재생"
            tip=""
        else:
            action="변경 사항으로 다시 리깅" if done else "모델 만들기"
            tip="고개와 표정은 모델 만들기로, 고른 파츠만 움직이려면 파츠 모션으로 만드세요."
        self.step.setText("모션 작업실" if valid or self.frames else "그림 준비" if single else "모델 제작")
        idle=not self.job
        self.quick.set(text=action,enabled=idle,primary=not valid)
        start=single and not self.frames
        for widget in (self.prepare_row,self.split,self.state_ai):
            widget.setVisible(start)
        for widget in (self.manual,self.parts_only):
            widget.setEnabled(idle)
        self.help.setText(tip)
        self.help.setVisible(bool(tip))
        self.guide.setVisible(not done and not self.frames and single)
        self.motion_panel.setVisible(bool(done or self.frames))
        self.more.setVisible(not start)
        for widget in self.more_buttons:
            widget.setEnabled(idle)
        for widget in (self.director,self.compose):
            widget.setEnabled(idle)
        self.editor.setEnabled(idle and valid)
        self.folder_btn.setEnabled(bool(done or self.motion_ready()))
        self.gif_button.setEnabled(bool(idle and self.frames and not self.saving))
        # An open page has its own history.
        page=bool(self.tool_pages)
        self.undo_btn.setEnabled(page or bool(self.past))
        self.redo_btn.setEnabled(page or bool(self.future))
        self.canvas.setCursor(Qt.CursorShape.ArrowCursor if self.frames or self.job else Qt.CursorShape.SizeAllCursor)
        self.gallery.update(done)
        title="모션 선택" if not self.clip else Raw(getattr(self,"custom_name",tr("내 모션"))) if self.clip=="custom" else "파츠 모션" if self.clip=="parts" else CLIPS[self.clip][0]
        if done and not valid and self.clip!="parts":
            title="모션 선택"
        self.preview_title.setText(title)
        mark(self.preview_title,role="mint" if self.clip else "")

    def with_model(self,action):
        """Run a tool that needs a current rig, or offer to build it."""
        if self.job:
            return
        if self.completed and self.rig_version==self.version:
            action()
        elif len(self.parts)==1:
            self.note("먼저 파츠를 분리하세요. 오른쪽의 자동 제작이나 파츠 분리를 사용할 수 있어요.")
        elif mb.ask("모델 필요","현재 파츠로 만든 모델이 없어요. 지금 모델을 만들까요?",
                    [("모델 만들기",True),("취소",False)],self,False):
            self.rig()

    def motion_ready(self):
        return bool(self.part_motion and self.part_motion["version"]==self.version)

    def use_scene(self,motion=None):
        """Play a finished part motion with the editor's own player and exports."""
        if motion:
            self.part_motion=motion
        motion=self.part_motion
        self.edit_view()
        if not all(f.is_file() for f in motion["frames"]):
            self.part_motion=None
            self.note("모션 파일이 없어요. 파츠 모션에서 다시 만들어 주세요.")
            return
        self.custom_name="파츠 모션"
        self.preview_version=self.version
        self.clip_fps=motion["fps"]
        self.clip="parts"
        self.frames=motion["frames"]
        self.gallery.prompted=("parts",motion["seconds"],motion["repeat"])
        self.gallery.loaded("parts",motion["seconds"])
        self.workflow()
        error=motion["root"]/"model-error.txt"
        self.note("파츠 모션 완성 · GIF를 저장할 수 있어요. Live2D 모델은 만들지 못했어요. "+error.read_text("utf8")[:110] if error.is_file() else
                  "파츠 모션 완성 · GIF 저장이나 내보내기의 파츠 모션 모델로 저장하세요.")
        self.preview()

    def next_action(self):
        if self.frames:
            self.edit_view()
        elif len(self.parts)==1:
            self.ai(True,auto=True)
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
        self.player.setText("▶   미리보기")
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
        from seams import repair_settings,strength
        # The project has its strength built in.
        percent=100 if source.name==limbs.NAME else strength(self.completed)
        if percent!=100:
            folder=folder.parent/(folder.name+"-strength-"+str(percent))
        import joints
        repair=repair_settings(self.completed)
        if repair and joints.read(self.completed) is None:
            folder=folder.parent/(folder.name+"-gaps")  # Earlier previews were not repaired.
        frames=sorted(folder.glob("character_*.png"))
        if (folder/"complete").is_file() and len(frames)>1 and all(f.stat().st_size for f in frames):
            self.use_clip(key,frames)
            return
        if not rigging.ready():
            self.note("PSD2Live가 필요합니다. 환경 설정 → AI 설치에서 설치하세요.")
            return
        self.job=render_clip(source,key,folder,percent,self.completed if repair else None)
        self.update_tools()
        self.activity.show("모션 미리보기",CLIPS[key][0]+" 프레임 생성 중")
        self.note("PSD2Live에서 "+CLIPS[key][0]+" 모션을 렌더링하고 있어요. 모델 파일은 이미 저장됐습니다.")
        self.after(250,self.poll_clip,key,folder,self.version)

    def poll_clip(self,key,folder,version):
        code=self.job.poll()
        if code is None:
            # PSD2Live writes the frames one by one.
            count=sum(1 for _ in folder.glob("character_*.png"))
            total=round(self.available.get(key,0)*FPS)+1
            self.activity.show("모션 미리보기",CLIPS[key][0]+" 프레임 생성 중"+(f"  {count}장" if count else ""),
                               min(99,int(100*count/total)) if count and total>1 else None)
            self.after(250,self.poll_clip,key,folder,version)
            return
        from activity import cancelled
        if cancelled(self):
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
            self.activity.celebrate("모션 완성")

    def use_clip(self,key,frames,fps=FPS):
        self.preview_version=self.version
        self.clip_fps=fps
        self.clip=key
        self.frames=frames
        self.gallery.loaded(key,self.available.get(key,max(1,len(frames)-1)/fps))
        self.workflow()
        self.note("PSD2Live   ·   "+self.preview_title.full+"   ·   "+self.rig_note)
        self.preview()

    def clip_image(self,w,h):
        """The current frame, fitted to w × h screen pixels."""
        i=round((self.phase or 0)*(len(self.frames)-1))
        with Image.open(self.frames[i]) as im:
            scale=min(w/im.width,h/im.height)
            return im.convert("RGBA").resize((max(1,round(im.width*scale)),max(1,round(im.height*scale))),
                                             Image.Resampling.BILINEAR)
