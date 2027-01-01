# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Preview PSD2Live's raster export of the PSD used for rigging."""
import os
import json
import layers
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Lock
from PIL import Image
from PySide6.QtCore import Qt

from animate import deal,swap
import rigging
import limbs
from motion import CLIPS,catalog,recent,separations,trash
from previews import FPS,UNSEEN,finished
from workspace import box, button, check, clear, label, mark, row, scrolled
import panels as mb
from language import Raw,tr

GIF=512
WEBP=768
WRITING=Lock()


def mouth_preview(folder):
    """Keep the resting lip line on the face when PSD2Live distorts small mouths."""
    report=folder/"Cubism/character.psd2live.json"
    try:
        warnings=json.loads(report.read_text("utf-8-sig")).get("warnings",[])
    except (ValueError,OSError,AttributeError):
        return False
    return isinstance(warnings,list) and any("ArtMeshMouth " in str(w) and "neutral pose" in str(w) for w in warnings)


def preview_source(app,key,root=None):
    root=root or app.completed
    if (key in limbs.PERFORMANCE or (key=="talk" and (root/rigging.RIG_MARK).is_file()
            and (root/"Cubism/character.talk.motion3.json").is_file())) and (root/limbs.NAME).is_file():
        return root/limbs.NAME,root/"previews"/(key+"-acting")
    source=rigging.source_for(root)
    # Older frames had the strength in the rig, so hair and hats slid on the head.
    name=key+"-even" if key in limbs.OWN else key
    normal=root/"previews"/name
    sealed=app.rigged()
    clean=[layers.trim_feature(p) for p in sealed]
    changed=any(x is not y for x,y in zip(clean,sealed))
    parts=None
    if key not in ("talk","giggle","startle") and (changed or mouth_preview(root)):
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
    with WRITING:
        if not merged.exists():
            app.write_file(merged,app.size,parts)
    return merged,base/name


def preview_jobs(app,root,keys):
    """What the worker needs to draw motions: the key, the PSD and the folder for the frames."""
    import joints
    from seams import repair_settings,strength
    percent=strength(root)
    end="" if percent==100 else f"-strength-{percent}"
    if repair_settings(root) and joints.read(root) is None:
        end+="-gaps"  # Earlier previews were not repaired.
    jobs=[]
    for key in keys:
        source,folder=preview_source(app,key,root)
        jobs.append((key,source,folder.parent/(folder.name+end)))
    return jobs


class Drawing:
    """The worker that draws the previews of one model. See previews.py."""
    def __init__(self,root):
        self.root=root
        self.log=root/"previews"/"preview.log"
        self.log.parent.mkdir(exist_ok=True)
        with self.log.open("wb") as log:
            self.proc=subprocess.Popen([sys.executable,"-X","utf8",Path(__file__).with_name("previews.py"),root],
                stdin=subprocess.PIPE,stdout=log,stderr=log,
                creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)

    def tell(self,jobs,now=None,more=False):
        try:
            self.proc.stdin.write(json.dumps(dict(draw=jobs,now=now,more=more),default=str).encode()+b"\n")
            self.proc.stdin.flush()
        except OSError:
            pass  # It has ended. poll() tells whoever waits for a motion.

    def close(self):
        """Let it delete what nobody has watched and end."""
        try:
            self.proc.stdin.close()
        except OSError:
            pass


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
    with tempfile.TemporaryDirectory(dir=dest.parent,ignore_cleanup_errors=True) as tmp:
        target=Path(tmp)/dest.name
        if dest.suffix.lower()==".webp":
            # All colours and soft edges, so without a background of its own it stays clear.
            def pictures():
                base=None
                for i in range(count):
                    with Image.open(frames[round(i*(len(frames)-1)/max(1,count-1))]) as im:
                        rgba=im.convert("RGBA")
                    rgba.thumbnail((WEBP,WEBP),Image.Resampling.LANCZOS)
                    if plate is not None:
                        if base is None or base.size!=rgba.size:
                            base=plate.convert("RGBA").resize(rgba.size,Image.Resampling.LANCZOS)
                        rgba=Image.alpha_composite(base,rgba)
                    yield rgba
            stream=pictures()
            next(stream).save(target,save_all=True,append_images=stream,duration=delays,loop=repeat,quality=88,method=0)
            target.replace(dest)
            return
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
                path=frames[round(i*(len(frames)-1)/max(1,count-1))]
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
    drawing=ahead=planned=live=None

    def history(self):
        if self.job:
            self.note("진행 중인 작업이 끝나면 최근 작업을 열 수 있어요.")
            return
        from concurrent.futures import ThreadPoolExecutor
        from datetime import datetime
        from workspace import entry
        from motion import called
        from seams import strength
        d=mb.Panel(self,"최근 작업",width=620,margins=(18,12,18,12))
        d.content.addWidget(label("다시 볼 캐릭터를 고르세요","mint",True))
        d.content.addWidget(label("다시 보정은 최초 AI 분리본을 사용합니다. 삭제한 작업은 Windows 휴지통에서 복원할 수 있어요.","dim",wrap=True))
        search=entry(hint="그림 이름이나 작업 폴더 검색")
        search.setClearButtonEnabled(True)
        d.content.addWidget(search)
        listings={}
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

        def resume(folder):
            refine(folder)
            if self.made==folder:
                self.note("분리한 파츠를 열었어요. 확인하고 모델 만들기를 누르세요.")

        def in_use(folder):
            # The open project still reads frames and the source picture from its folder.
            paths=[self.completed,self.made,self.origin and Path(self.origin).parent]
            return any(p and Path(p)==folder for p in paths)

        def update():
            count=sum(c.isChecked() for c in chosen.values())
            remove.set(text=f"선택한 작업 삭제 ({count})" if count else "선택한 작업 삭제",enabled=count and not deleting)
            visible=sum(not listings[f][0].isHidden() for f in chosen if f in listings)
            search.setEnabled(not deleting)
            every.set(text="선택 해제" if visible and count==visible else "모두 선택",enabled=visible and not deleting)

        def filter_rows():
            query=search.text().casefold().strip()
            for folder,(container,name) in listings.items():
                matches=query in name
                container.setVisible(matches)
                if not matches and folder in chosen:
                    chosen[folder].setChecked(False)
            empty.setVisible(bool(listings) and all(c.isHidden() for c,_ in listings.values()))
            update()

        def fill():
            clear(rows.column)
            chosen.clear()
            listings.clear()
            waiting=separations()
            def written(folder):
                return (folder/("input.psd.json" if folder in waiting else "character.psd")).stat().st_mtime
            items=sorted([*recent(),*waiting],key=written,reverse=True)
            if not items:
                rows.column.addWidget(label("아직 저장된 리깅 결과가 없습니다."))
            for folder in items:
                stamp=datetime.fromtimestamp(written(folder)).strftime("%m.%d  %H:%M")
                amount=strength(folder)
                idle="idle" if amount==100 else f"idle-strength-{amount}"
                cached=any((folder/"previews"/v/(idle+end)/"complete").is_file() for end in ("","-gaps") for v in ("resting-face-v1-stable-eyes","resting-face-v2-stable-eyes","trimmed-features-v2-stable-eyes","resting-face-v2","trimmed-features-v2","resting-face-v1","resting-face-v1-paired","resting-face-v2-paired","trimmed-features-v2-paired",""))
                used=in_use(folder)
                tick=check("",False,update)
                tick.setEnabled(not used)
                tick.setToolTip(tr("현재 열려 있는 작업은 삭제할 수 없어요." if used else "삭제할 작업으로 선택"))
                if not used:
                    chosen[folder]=tick
                state="   ·   사용 중" if used else "   ·   파츠 분리만 완료" if folder in waiting else "   ·   바로 재생" if cached else ""
                b=button(stamp+"    "+folder.name+state,lambda f=folder:(resume if f in waiting else load)(f))
                mark(b,left=True)
                line=[tick,(b,1)]
                if folder not in waiting and all((folder/name).is_file() for name in ("input.psd","input.psd.json","input/src_img.png")):
                    line.append(button("다시 보정",lambda f=folder:refine(f)))
                title=called(folder)
                container=box(spacing=2)
                if title:
                    heading=label(Raw(title.name),"mint",elide=True)
                    heading.setToolTip(title.name)
                    container.column.addWidget(heading)
                row(container.column,*line)
                rows.column.addWidget(container)
                listings[folder]=container,(folder.name+" "+(title.name if title else "")).casefold()
            rows.column.addStretch(1)
            filter_rows()
            deal(rows.parentWidget(),[container for container,_ in listings.values()])

        def select_all():
            shown=[c for f,c in chosen.items() if not listings[f][0].isHidden()]
            value=not all(c.isChecked() for c in shown)
            for c in shown:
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
        empty=label("일치하는 작업이 없습니다.","dim")
        d.content.addWidget(empty)
        search.textChanged.connect(filter_rows)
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
        if requested is None and self.gallery.last in self.available:
            requested=self.gallery.last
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
        # The side turns to another step as a whole.
        shape=start,bool(tip),not done and not self.frames and single,bool(done or self.frames)
        turned=getattr(self.side,"shape",shape)
        self.side.shape=shape
        if shape!=turned:
            swap(self.side)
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
        if shape[3] and not turned[3]:
            deal(self.gallery.view.viewport(),[*self.gallery.own_cards,*self.gallery.cards])
        self.inspector.update()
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
        model=self.completed,self.version
        if not (self.planned and self.planned[0]==model):
            jobs=self.aside("모션 미리보기","모델 준비 중",lambda:preview_jobs(self,self.completed,self.available))
            if not jobs or (self.completed,self.version)!=model:
                return
            self.planned=model,jobs
        jobs=self.planned[1]
        folder=next(f for k,_,f in jobs if k==key)
        frames=finished(folder)
        if frames:
            self.use_clip(key,frames)
            if self.drawing and self.drawing.root==self.completed:
                self.draw_previews(self.completed,jobs)
            return
        if not rigging.ready():
            self.note("PSD2Live가 필요합니다. 환경 설정 → AI 설치에서 설치하세요.")
            return
        self.job=self.draw_previews(self.completed,jobs,folder)
        self.update_tools()
        self.activity.show("모션 미리보기",CLIPS[key][0]+" 프레임 생성 중")
        self.note("PSD2Live에서 "+CLIPS[key][0]+" 모션을 렌더링하고 있어요. 모델 파일은 이미 저장됐습니다.")
        self.after(250,self.poll_clip,key,folder,self.version)

    def draw_previews(self,root,jobs,now=None,more=False):
        """Have motions drawn in the background, the one someone waits for before the others. Returns the worker."""
        if not (self.drawing and self.drawing.root==root and self.drawing.proc.poll() is None):
            self.stop_previews()
            self.drawing=Drawing(root)
        if now:
            (now/"failed").unlink(missing_ok=True)
        if shutil.disk_usage(root).free<4e9:
            jobs=[job for job in jobs if job[2]==now]  # The others are only drawn in advance.
        # Long acting clips are rendered only on demand, not all eight at startup.
        self.drawing.tell([j for j in jobs if j[0] not in limbs.PERFORMANCE or j[2]==now],now,more)
        return self.drawing.proc

    def preview_ahead(self):
        """Start on the previews while the model still gets its joints and more motions."""
        root=self.rig_folder
        if self.drawing or self.version!=self.pending_version or not (root/"Cubism/character.model3.json").is_file():
            return
        if not self.ahead:
            from activity import Task
            wanted=dict.fromkeys((self.requested_clip or "idle","idle","nod","shake"))
            self.ahead=Task(lambda:preview_jobs(self,root,wanted))
        elif self.ahead.poll()==0:
            jobs=self.ahead.result.result()
            self.draw_previews(root,jobs,jobs[0][2],more=True)

    def stop_previews(self):
        self.ahead=None
        if self.drawing:
            self.drawing.close()
            self.drawing=None

    def poll_clip(self,key,folder,version):
        frames=finished(folder)
        if not frames and self.job.poll() is None and not (folder/"failed").is_file():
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
        if self.version!=version:
            return
        if not frames:
            self.note("미리보기 생성 실패 · "+str(self.completed/"previews"/"preview.log"))
            return
        self.use_clip(key,frames)
        self.activity.celebrate("모션 완성")

    def use_clip(self,key,frames,fps=FPS):
        (frames[0].parent/UNSEEN).unlink(missing_ok=True)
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
        view=self.inspector
        path=self.frames[0 if view.first else view.position()]
        if not view.cached or view.cached[0]!=path:
            with Image.open(path) as frame:
                view.cached=path,frame.convert("RGBA")
        im=view.cached[1]
        scale=min(w/im.width,h/im.height)
        return im.resize((max(1,round(im.width*scale)),max(1,round(im.height*scale))),
                         Image.Resampling.BILINEAR,box=view.bounds(im.size))
