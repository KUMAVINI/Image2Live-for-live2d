# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
import os
import sys
from pathlib import Path


if __name__ == "__main__":
    def startup_error(kind, error, tb):
        import ctypes
        import traceback

        try:
            from language import tr
        except Exception:
            tr = str
        try:
            from paths import APPDATA
            log = APPDATA/"startup.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text("".join(traceback.format_exception(kind, error, tb)), encoding="utf8")
            detail = f"오류 기록: {log}"
        except (ImportError, OSError):
            detail = "오류 기록을 저장할 수 없습니다."
        if sys.stderr is not None:
            traceback.print_exception(kind, error, tb)
        if os.name == "nt":
            ctypes.windll.user32.MessageBoxW(0, tr(f"{error}\n\n{detail}"), tr("Image2Live 실행 오류"), 16)

    sys.excepthook = startup_error

import tempfile
import time
from copy import copy

from PIL import Image
from PySide6 import QtGui, QtWidgets as Q
from PySide6.QtCore import Qt

import themes as T
import panels as mb
import external
import rigging
import layers
import live
import motion
from activity import Activity,stop_job
from animate import scene_over
from creation import Creation, restore_hood
from director import direct
from playback import Playback, write_clip
from workspace import after, application, button, label, layout, pixmap, prompt, speak, stack
from language import Raw, tr

VERSION="2.6"


class Studio(Playback,Creation,Q.QMainWindow):
    direct=direct
    def __init__(self):
        application()
        super().__init__()
        if os.name=="nt":
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Image2Live.Live2D.Studio")
        self.setWindowIcon(QtGui.QIcon(str(Path(__file__).with_name("image2live.ico"))))
        self.setWindowTitle("Image2Live for Live2D   /   "+VERSION)
        self.setAcceptDrops(True)
        self.configs = external.settings()
        self.folder = Path.home()
        self.source = None  # What the work was made from. Unlike origin, it stays when the AI has made the parts.
        self.separating = None
        self.tool_pages = []
        self.quitting = self.dirty = self.play = self.installing = False
        import joints
        self.joint_settings=joints.DEFAULT.copy()
        self.profile="Balanced"
        self.motion_percent=75
        self.version=self.latest=0
        self.rigs={}
        self.job = self.origin = self.project = self.phase = self.saving = self.sending = None
        self.photo = self.drag_at = self.timer = None
        self.sprite = (0,0,0,0)
        self.scale = 1.
        self.parts, self.idx, self.size = [], 0, (1,1)
        self.sealed_copy = self.composite = self.sealing = self.seal_timer = None
        self.backdrop = self.configs.get("backdrop")
        if self.backdrop not in (0,1,2):
            self.backdrop = 0
        self.past, self.future = [], []
        self.keys={"Ctrl+,":self.setup,"Ctrl+o":self.load,"Ctrl+v":self.paste,"Ctrl+s":lambda:self.export("lms"),
                   "Ctrl+z":self.undo,"Ctrl+y":self.redo,"Ctrl+Shift+z":self.redo,
                   "Ctrl+e":self.exports,"Space":self.preview,"Delete":self.remove,
                   "[":lambda:self.inspector.step(-1),"]":lambda:self.inspector.step(1)}
        layout(self)
        self.activity=Activity(self)
        self.update_tools()
        self.reset(*layers.demo(),"쿠마   /   기본 일러스트")
        self.note("파일을 열고 자동 제작 또는 직접 배경 제거를 선택하세요. PSD는 현재 파츠로 리깅할 수 있어요.")

    def after(self,ms,fn,*args):
        return after(self,ms,fn,*args)

    def keyPressEvent(self,event):
        if not mb.dispatch(self,event,self.keys):
            super().keyPressEvent(event)

    @staticmethod
    def carried(data):
        """The first file that can be opened among those that were dropped or copied."""
        paths=[Path(url.toLocalFile()) for url in data.urls() if url.isLocalFile()] if data else []
        kinds={".lms",".psd",*(kind[1:] for kind in mb.IMAGES.split())}
        return next((p for p in paths if p.suffix.lower() in kinds and p.is_file()),None)

    def dragEnterEvent(self,event):
        if self.carried(event.mimeData()):
            event.acceptProposedAction()

    def dropEvent(self,event):
        path=self.carried(event.mimeData())
        if path:
            event.acceptProposedAction()
            # Explorer waits until this event is over. Questions come after it.
            self.after(0,mb.through(self,lambda:self.load(path=path)))

    def paste(self):
        """Open a copied picture, or a picture file that was copied in Explorer."""
        data=Q.QApplication.clipboard().mimeData()
        path=self.carried(data)
        image=QtGui.QImage(data.imageData()) if not path and data and data.hasImage() else None
        if path:
            self.load(path=path)
        elif image is None or image.isNull():
            self.note("복사한 그림이 없어요. 그림이나 그림 파일을 복사한 뒤 Ctrl+V를 누르세요.")
        else:
            folder=self.folder
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                path=Path(tmp)/(tr("붙여넣은 그림")+".png")
                image.save(str(path))
                self.load(path=path)
            self.folder=folder  # Files are not saved next to a copy that is gone.

    def arrangement(self):
        """Identifies the visible stack. Holds the images, so an id is never reused."""
        return self.size,[(p.image,p.x,p.y,p.visible,p.opacity) for p in self.parts]

    def same(self,saved):
        size,rows=self.arrangement()
        return bool(saved and saved[0]==size and len(saved[1])==len(rows) and all(
            a[0] is b[0] and a[1:]==b[1:] for a,b in zip(saved[1],rows)))

    def sealed(self):
        """The parts with colour carried on beneath their neighbours, so no line shows between them.

        The editable parts stay as they are. Parts prepared by the AI step are already closed."""
        if len(self.parts)<2 or self.seam_base and self.seam_base[0]==self.version:
            return self.parts
        parts,saved=self.parts,self.sealed_copy
        if not (saved and self.same(saved[0])):
            import seams
            saved=self.sealed_copy=self.arrangement(),seams.seal(self.size,[copy(p) for p in parts])
        # Names do not change the pixels.
        return [copy(q) if q.name==p.name else layers.Part(p.name,q.image,q.x,q.y,q.visible,q.opacity)
                for p,q in zip(parts,saved[1])]

    rigged_copy=None
    def rigged(self):
        """What the model is made of. Arms and legs of an opened file come apart where the pose allows."""
        if len(self.parts)<2 or self.seam_base and self.seam_base[0]==self.version:
            return self.sealed()
        version=self.version
        if not (self.rigged_copy and self.rigged_copy[0]==version):
            import limbs
            import seams
            names=[p.name for p in self.parts]
            parts=limbs.separate(self.size,[copy(p) for p in self.parts])
            parts=self.sealed() if [p.name for p in parts]==names else seams.seal(self.size,parts)
            if self.version!=version:
                return parts  # Edited in the meantime. Whoever asked has no more use for it.
            self.rigged_copy=version,parts
        return [copy(p) for p in self.rigged_copy[1]]

    unsealed=None  # The parts whose seams could not be closed, for example because memory ran out.
    def seal_soon(self):
        """Close the seams of the picture on screen without delaying the edit."""
        if (len(self.parts)<2 or self.sealing or self.seam_base and self.seam_base[0]==self.version
                or self.sealed_copy and self.same(self.sealed_copy[0]) or self.same(self.unsealed)):
            return
        if self.seal_timer:
            self.seal_timer.stop()
        self.seal_timer=self.after(150,self.seal_start)

    def seal_start(self):
        self.seal_timer=None
        if self.sealing or self.frames:
            return
        import seams
        from concurrent.futures import ThreadPoolExecutor
        key=self.arrangement()
        pool=ThreadPoolExecutor(1)
        self.sealing=pool.submit(seams.seal,self.size,[copy(p) for p in self.parts])
        pool.shutdown(wait=False)
        def check():
            if not self.sealing.done():
                self.after(40,check)
                return
            task,self.sealing=self.sealing,None
            if task.exception():
                print("Seams:",repr(task.exception()),flush=True)
                self.unsealed=key  # The picture stays as it is instead of failing at every redraw.
            elif self.same(key):
                self.sealed_copy=key,task.result()
                self.composite=None
            if not self.frames:
                self.draw()
        self.after(40,check)

    def still(self,scale):
        """The whole character at once. Parts scaled one by one let the background through."""
        target=tuple(max(1,round(v*scale)) for v in self.size)
        if self.sending and self.sending[0]==self.version:
            return self.sending[1].resize(target,Image.Resampling.BILINEAR)
        if self.drag_at and self.drag_at[4] or self.size[0]*self.size[1]>9000000 and not (self.sealed_copy and self.same(self.sealed_copy[0])):
            image=layers.render(self.size,self.parts,scale,self.scaled)
        else:
            if not (self.composite and self.same(self.composite[0])):
                ready=self.sealed_copy and self.same(self.sealed_copy[0])
                self.composite=self.arrangement(),layers.render(self.size,self.sealed_copy[1] if ready else self.parts)
            image=self.composite[1]
            if image.size!=target:
                image=image.resize(target,Image.Resampling.BILINEAR)
        if not (self.drag_at and self.drag_at[4]):
            self.seal_soon()
        return image

    def touch(self):
        """Give the changed parts a version of their own. Undo returns to an earlier one."""
        self.latest=max(self.latest,self.version)+1
        self.version=self.latest

    def snapshot(self):
        return [copy(p) for p in self.parts],self.idx,self.version,self.seam_base,self.joint_reference

    def record(self,visual=True):
        self.past.append(self.snapshot())
        self.past=self.past[-30:]
        self.future.clear()
        if visual:
            self.touch()

    def restore(self,src,dest):
        if src:
            self.drag_at=None  # A drag that is still held must not move the restored part.
            dest.append(self.snapshot())
            self.parts,self.idx,self.version,self.seam_base,self.joint_reference=src.pop()
            self.dirty=True
            self.return_to_rig()
            self.refresh()

    def locked(self):
        """True after a message while the AI or PSD2Live works on this picture. Its result fits only these parts."""
        busy=bool(self.job and self.job is not self.elsewhere and not self.installing)
        if busy:
            self.note("작업이 끝난 뒤 파츠를 바꿀 수 있어요.")
        return busy

    def undo(self):
        if not self.locked():
            self.restore(self.past,self.future)

    def redo(self):
        if not self.locked():
            self.restore(self.future,self.past)

    def exports(self):
        import motion_lab
        d=mb.Panel(self,"내보내기",width=408,margins=(20,16,20,16))
        def choice(text,action,primary=False):
            def run():
                d.dismiss()
                action()
            b=button(text,run,primary)
            d.content.addWidget(b)
            return b
        d.content.addWidget(label("현재 작업 저장",big=True))
        choice("GIF   ·   배경과 반복 포함",lambda:self.export("gif"),True).setEnabled(bool(self.frames))
        choice("WebP   ·   더 선명한 움짤, 투명 배경",lambda:self.export("webp")).setEnabled(bool(self.frames))
        if self.frames:
            choice("PNG   ·   현재 프레임 전체",lambda:self.export("frame"))
        choice("PNG   ·   기본 자세",lambda:self.export("png"))
        choice("PSD   ·   파츠 레이어",lambda:self.export("psd"))
        d.content.addSpacing(12)
        d.content.addWidget(label("PSD2Live",big=True))
        choice("모델 만들기   ·   CMO3 + MOC3",self.rig).setEnabled(len(self.parts)>1 and not self.job)
        ready=bool(self.completed and self.rig_version==self.version and not self.job)
        choice("모델 / 동영상 / 이미지 변환…",lambda:motion_lab.native_export(self),True).setEnabled(ready)
        if self.motion_ready() and (self.part_motion["root"]/"Scene.live2d.zip").is_file():
            choice("파츠 모션 모델   ·   Live2D ZIP",self.save_scene,True)
        elif not ready:
            d.content.addWidget(label("리깅을 마치면 형식을 선택할 수 있어요.","dim",wrap=True))
        d.content.addStretch(1)

    def reset(self,size,parts,title,plate=None):
        self.inspector.reset()
        self.stop_previews()
        live.close(self)
        self.made=None  # The folder that the parts came from.
        self.seam_base=None
        self.sealed_copy=self.rigged_copy=self.composite=self.sending=None
        self.joint_reference=None
        self.plate=plate
        self.plate_cache=None
        self.touch()
        self.rigs={}
        self.completed=self.rig_version=self.part_motion=self.motion_setup=None
        self.available={}
        if self.play:
            self.preview()
        self.frames=()
        self.clip=None
        self.duration=1
        self.phase=None
        self.scaled={}
        self.past.clear()
        self.future.clear()
        self.size,self.parts,self.idx = size,parts,len(parts)-1
        self.dirty = False
        self.elsewhere = self.job  # What still runs belongs to the picture before this one.
        self.project=None
        self.player.setText("▶   미리보기")
        self.show_title(title)
        self.refresh()

    def translate(self,code):
        """Build the window again in another language. The work stays as it is."""
        if self.play:
            self.preview()
        demo=self.parts[0].name==tr("쿠마") and not self.origin and not self.dirty
        speak(application(),code)
        old=self.activity
        old.clock.stop()
        pending=self.gallery.prompted
        layout(self)
        self.activity=Activity(self)
        if old.active:
            self.activity.show(old.title,"",old.percent,old.log)
            self.activity.step,self.activity.desc,self.activity.since=old.step,old.desc,old.since
        if demo:
            self.parts[0].name=tr("쿠마")
        self.update_tools()
        self.gallery.prompted=pending
        if self.frames:
            self.gallery.seconds.setValue(self.duration)
            self.gallery.repeat.setValue(self.repeat)
        self.show_title(self.heading)
        self.refresh()
        self.setFocus()

    def show_title(self,title):
        self.heading=title
        self.info.setText(f"{self.size[0]} × {self.size[1]}     /     {title}")

    @property
    def part(self):
        return self.parts[self.idx]

    def update_selection(self):
        self.list.rebuild()
        self.name.setText(Raw(self.part.name))
        self.effects.setText(f"불투명도   {round(self.part.opacity*100/255)}%")

    def refresh(self):
        self.scaled={id(p.image):self.scaled[id(p.image)] for p in self.parts if id(p.image) in self.scaled}
        self.update_selection()
        self.count.setText(f"{len(self.parts)}개")
        if self.frames and self.version!=self.preview_version:
            self.edit_view()
        self.workflow()
        self.draw()

    def cycle(self):
        self.backdrop=(self.backdrop+1)%3
        self.draw()
        self.note("미리보기 배경은 저장되지 않아요. 결과물에 배경을 넣으려면 상단의 배경 합성을 누르세요.")

    def timeline(self):
        self.inspector.timeline()
        self.clock.setText(f"{(self.phase or 0)*self.duration:.2f} / {self.duration:.2f} s" if self.frames else "")
        self.progress.update()

    def seek(self,phase):
        if not self.frames:
            return
        if self.play:
            self.preview()
        self.phase=min(1,max(0,phase))
        self.draw()

    def preview(self):
        if not self.play and not self.frames:
            if self.motion_ready():
                self.use_scene()
            elif self.completed and self.available:
                self.show_clip("idle" if "idle" in self.available else next(iter(self.available)))
            else:
                self.note("재생할 모션이 없어요. 그림 한 장은 자동 배경 제거 후 제작, 여러 파츠는 모델 만들기나 파츠 모션을 먼저 누르세요.")
            return
        self.play=not self.play
        self.player.setText("Ⅱ   일시 정지" if self.play else "▶   미리보기")
        if self.play:
            self.started=time.monotonic()-(self.phase if self.phase and self.phase<1 else 0)*self.duration
            self.tick()
        else:
            if self.timer:
                self.timer.stop()
                self.timer=None
            self.draw()

    def tick(self):
        self.timer=None
        if not self.play:
            return
        elapsed=(time.monotonic()-self.started)/self.duration
        if self.repeat and elapsed>=self.repeat:
            self.phase=1
            self.play=False
            self.player.setText("▶   다시 재생")
            self.draw()
            return
        self.phase=elapsed%1
        before=time.monotonic()
        if not scene_over(self.canvas):  # Nobody sees it while a page opens or closes.
            self.draw()
        pause=(round(1000/self.clip_fps) if self.frames else 33)-round((time.monotonic()-before)*1000)
        self.timer=self.after(max(5,pause),self.tick)

    def draw(self):
        c=self.canvas
        w,h=c.width(),c.height()
        if min(w,h)<40 or not self.parts:
            return
        ratio=c.devicePixelRatioF()
        self.scale=min((w-38)/self.size[0],(h-38)/self.size[1])
        if self.frames:
            try:
                im=self.clip_image((w-38)*ratio,(h-38)*ratio)
            except OSError:
                # The frames were deleted or moved while they played.
                self.frames=()
                self.edit_view()
                self.note("모션 파일을 읽을 수 없어 재생을 멈췄어요. 모션을 다시 고르거나 새로 만들어 주세요.")
                return
        else:
            im=self.still(self.scale*ratio)
        if self.plate is not None and self.frames and self.inspector.zoom>1:
            plate=self.plate.resize(im.size,Image.Resampling.BILINEAR,box=self.inspector.bounds(self.plate.size))
            im=Image.alpha_composite(plate,im)
        elif self.plate is not None:
            if self.plate_cache is None or self.plate_cache.size!=im.size:
                self.plate_cache=self.plate.resize(im.size,Image.Resampling.LANCZOS)
            im=Image.alpha_composite(self.plate_cache,im)
        self.photo=pixmap(im,ratio)
        width,height=im.width/ratio,im.height/ratio
        self.sprite=((w-width)/2,(h-height)/2,width,height)
        c.update()
        p=self.part
        self.pos.setText(f"X  {p.x}     Y  {p.y}     ·     {p.image.width} × {p.image.height}")
        self.timeline()

    def start_drag(self,e):
        self.drag_at=None
        if self.activity.active:
            return
        if self.frames:
            self.inspector.anchor=e.x,e.y,self.inspector.center
            return
        u=(e.x-self.sprite[0])/self.scale
        v=(e.y-self.sprite[1])/self.scale
        for i in reversed(range(len(self.parts))):
            p=self.parts[i]
            x,y=int(u-p.x),int(v-p.y)
            if p.visible and p.opacity and 0<=x<p.image.width and 0<=y<p.image.height and p.image.getpixel((x,y))[3]>32:
                self.idx=i
                self.drag_at=e.x,e.y,p.x,p.y,False
                break
        self.update_selection()
        self.draw()

    def drag(self,e):
        if self.frames and self.inspector.anchor:
            self.inspector.pan(e)
            return
        if not self.drag_at:
            return
        x,y,a,b,moving=self.drag_at
        dx,dy=round((e.x-x)/self.scale),round((e.y-y)/self.scale)
        if not moving:
            if dx==dy==0:
                return
            self.record()
            self.drag_at=x,y,a,b,True
            self.workflow()
        self.part.x,self.part.y=a+dx,b+dy
        self.touch()
        self.dirty=True
        self.draw()

    def end_drag(self,e):
        if self.frames and self.inspector.anchor:
            x,y,_=self.inspector.anchor
            self.inspector.anchor=None
            if abs(x-e.x)+abs(y-e.y)<4:
                self.preview()
            return
        moved=self.drag_at and self.drag_at[4]
        self.drag_at=None
        if moved:
            self.draw()

    def note(self, text):
        self.status.setText(text)

    def report_error(self, typ, exc, tb):
        import paths
        import traceback
        log=paths.APPDATA/"last-error.log"
        try:
            log.parent.mkdir(parents=True,exist_ok=True)
            log.write_text("".join(traceback.format_exception(typ,exc,tb)),encoding="utf8")
            detail=f"\n\n오류 기록  {log}"
        except OSError:
            detail=""
        # Leave the failed signal handler before waiting for an answer.
        self.after(0,lambda:mb.showerror("작업 중 오류",f"{typ.__name__}  {exc}"+detail,parent=self))

    def move(self,d):
        j = self.idx+d
        if 0 <= j < len(self.parts) and not self.locked():
            self.record()
            self.parts.insert(j,self.parts.pop(self.idx))
            self.idx = j
            self.dirty = True
            self.refresh()

    def toggle(self):
        if self.locked():
            return
        self.record()
        self.part.visible = not self.part.visible
        self.dirty = True
        self.refresh()

    def remove(self):
        if self.locked():
            return
        if len(self.parts)<2:
            self.note("마지막 파츠는 삭제할 수 없어요.")
        elif prompt(self,"파츠 삭제",self.part.name+" 파츠를 삭제할까요? Ctrl+Z로 되돌릴 수 있어요.",accept="삭제"):
            self.record()
            self.parts.pop(self.idx)
            self.idx = min(self.idx,len(self.parts)-1)
            self.dirty = True
            self.refresh()

    def rename(self):
        if self.locked():
            return
        name = prompt(self,"이름 변경","파츠 이름",self.part.name)
        if name and name[:120]!=self.part.name:
            self.record()
            self.part.name = name[:120]
            self.dirty = True
            self.refresh()

    def discard(self):
        return not self.dirty or bool(prompt(self,"저장하지 않은 변경 사항","변경 사항을 저장하지 않고 계속할까요?",accept="계속"))

    def shutdown(self):
        self.quitting=True
        self.stop_previews()
        live.close(self)
        self.activity.hide()
        self.play=False
        if self.timer:
            self.timer.stop()
        self.close()

    def closeEvent(self,event):
        if self.quitting:
            event.accept()
            return
        event.ignore()
        self.after(0,self.leave)

    def leave(self):
        while (page:=mb.active(self)) is not None:
            done,page.done=page.done,None
            page.back()
            # A busy or unsaved page may stay open.
            if mb.active(self) is page:
                page.done=done
                return
        if self.saving:
            self.note("저장이 끝나면 창을 닫을 수 있어요.")
            return
        if self.discard() and (not self.job or self.release()):
            self.shutdown()

    def release(self):
        """Ask what becomes of the work that still runs. False when the window stays open."""
        if self.job is not self.separating:
            return bool(prompt(self,"작업 진행 중","설치는 창을 닫아도 계속됩니다. 앱을 다시 열고 설치를 누르면 이어서 볼 수 있어요. 닫을까요?"
                               if self.installing or self.activity.title=="PSD2Live 설치" else
                               "진행 중인 프로세스는 계속되지만 이후 자동 작업은 중단됩니다. 닫을까요?",accept="닫기"))
        choice=mb.ask("작업 진행 중","AI 파츠 분리는 창을 닫아도 계속되고, 끝나면 최근 작업에서 열 수 있어요. 중단하면 지금까지 분리한 내용은 사라집니다.",
                      [("계속 분리하고 닫기","keep"),("중단하고 닫기","stop"),("취소",None)],self)
        job=self.job  # The next step may have begun while the question was open.
        if choice=="stop" and job:
            stop_job(self,job,self.note)
            return job.stop_requested
        return bool(choice)

    def restart(self):
        """Open a fresh window so module paths pick up a new install location."""
        if self.job or self.saving:
            self.note("작업이 끝난 뒤 앱을 다시 시작하면 새 설치 위치가 적용돼요.")
            return
        import subprocess
        script=Path(__file__).resolve()
        subprocess.Popen([sys.executable,"-X","utf8",str(script)],cwd=script.parents[1])
        self.shutdown()

    def load(self,add=False,path=None):
        if add and self.locked():
            return
        path = path or mb.open_file(self,"추가할 파츠 선택" if add else "파일 열기",self.folder,
                                    [("작업 파일","*.lms *.psd "+mb.IMAGES)])
        if not path or (not add and not self.discard()):
            return
        try:
            size,parts = layers.read(path)
        except (ValueError,OSError) as exc:
            mb.showerror("파일을 열 수 없어요",f"{Path(path).name}\n{exc}",parent=self)
            return
        path=Path(path)
        saved=motion.engine.BASE.parent/"results" in path.parents
        if not saved:  # People keep nothing of their own in there.
            self.folder = path.parent
        if add:
            self.record()
            self.parts.extend(parts)
            self.idx = len(self.parts)-1
            self.dirty = True
            self.refresh()
        else:
            try:
                plate,damaged = layers.read_plate(path,size),False
            except Exception:  # Damaged pictures raise all kinds of errors. The parts are fine.
                plate,damaged = None,True
            self.reset(size,parts,path.name,plate)
            self.origin = path
            self.made = path.parent
            self.source = saved and motion.called(path.parent) or path
            if self.origin.suffix.lower()==".lms":
                self.project=self.origin
            if damaged:
                mb.showwarning("배경을 읽지 못했어요","저장된 배경 그림이 손상되어 파츠만 열었어요. 배경 합성에서 다시 넣을 수 있어요.",parent=self)
        if not add and not self.job and Path(path).suffix.lower() in (".lms",".psd"):
            found=motion.recover(Path(path),size,parts)
            if found:
                fixed=restore_hood(found,self.size,self.parts)
                if fixed is not self.parts:
                    self.record()
                    self.parts=fixed
                    self.idx=len(fixed)-1
                    self.dirty=True
                    self.refresh()
                    self.note("후드와 목의 겹침을 보정했습니다. 원본을 유지하고 새 모션을 만듭니다.")
                    self.rig()
                    return
                self.connect_result(found)
                return
        self.note("배경 직접 보정 또는 상단 배경 제거 / 모자에서 수동으로 지울 수 있어요." if len(self.parts)==1 else "PSD는 픽셀 레이어 중심으로 읽습니다. 그룹 · 효과 · 마스크는 원본과 다를 수 있어요. 별도 파일로 저장하세요.")

    def export(self,kind):
        if self.saving:
            self.note("저장이 진행 중입니다.")
            return
        moving=kind in ("gif","webp")
        if (moving or kind=="frame") and not self.frames:
            self.note("먼저 모션을 만들어 재생하세요.")
            return
        frame=None
        if kind=="frame":
            if self.play:
                self.preview()
            index=self.inspector.position()
            frame=self.frames[index]
            kind="png"
        if moving and self.clip!="parts" and self.rig_version!=self.version and not prompt(
                self,"이전 리깅 결과 저장","최근 파츠 수정은 이 모션에 반영되지 않아요. 이전 모션을 저장할까요?",accept="저장"):
            return
        if moving and not self.gallery.timing():
            return
        if kind=="lms" and max(w*h for w,h in (self.size,*(p.image.size for p in self.parts)))>layers.LIMIT:
            mb.showwarning("프로젝트 저장","그림이 너무 커서 LMS로 저장하면 다시 열 수 없어요. PSD로 저장하세요.",parent=self)
            return
        known=self.project or self.source
        stem=Path(known).stem if known else "character"
        if frame:
            stem+=f"-{self.clip}-{index+1:04d}"
        elif kind!="lms" and self.source and self.source.suffix.lower()=="."+kind and stem==self.source.stem:
            stem+="-edit"
        folder=self.project.parent if kind=="lms" and self.project else self.folder
        path = mb.save_file(self,"프로젝트 저장" if kind=="lms" else kind.upper()+" 저장",
                            Path(folder)/(stem+"."+kind),kind.upper(),"."+kind)
        if not path:
            return
        dest = Path(path)
        if dest.suffix.lower() != "."+kind or (kind!="lms" and dest in (self.origin,self.source)) or (frame and dest in self.frames):
            mb.showwarning("저장 위치 확인",f".{kind} 확장자를 쓰고 원본과 다른 파일명을 선택하세요.",parent=self)
            return
        if moving:
            if self.play:
                self.preview()
            from concurrent.futures import ThreadPoolExecutor
            pool=ThreadPoolExecutor(1)
            self.saving=pool.submit(write_clip,dest,tuple(self.frames),self.duration,self.repeat,self.plate)
            self.workflow()
            if not self.job:
                self.activity.show(kind.upper()+" 저장","프레임 저장 중")
            pool.shutdown(wait=False)
            self.note("프레임 저장 중")
            self.after(100,self.check_export,dest)
            return
        size,parts,plate,version=self.size,self.parts,self.plate,self.version
        def write():
            if frame:
                with Image.open(frame) as im:
                    full=im.convert("RGBA")
                if plate is not None:
                    full=Image.alpha_composite(plate.convert("RGBA").resize(full.size,Image.Resampling.LANCZOS),full)
                self.write_file(dest,full.size,[layers.Part("frame",full)])
                return
            rows=self.sealed() if kind=="png" else parts
            if plate is not None and kind in ("png","psd"):
                rows=[layers.Part("background",plate),*rows]
            self.write_file(dest,size,rows,plate if kind=="lms" else None)
        try:
            self.hold("파일 저장","큰 그림은 몇 초 걸릴 수 있어요",write)
        except OSError as exc:
            mb.showerror("저장하지 못했어요",f"{dest}\n{exc}",parent=self)
            return
        self.folder = dest.parent
        if kind=="lms" and self.version==version:
            self.dirty = False
            self.project = dest
            self.show_title(dest.name)
        self.note("저장 완료   ·   "+str(dest))

    def hold(self,title,text,work):
        """Do work in a thread and wait for it. Returns its result.

        The window keeps drawing but takes no input, so nothing is edited meanwhile."""
        from concurrent.futures import ThreadPoolExecutor
        from PySide6.QtCore import QEventLoop
        pool=ThreadPoolExecutor(1)
        self.saving=task=pool.submit(work)
        pool.shutdown(wait=False)
        since=time.monotonic()
        loop=QEventLoop()
        def check():
            if task.done():
                loop.quit()
                return
            # Quick work would only make the effect flicker.
            if not self.job and not self.activity.active and time.monotonic()-since>.3:
                self.activity.show(title,text)
            self.after(10,check)
        self.after(0,check)
        loop.exec(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
        self.saving=None
        if not self.job:
            self.activity.hide()
        self.workflow()
        return task.result()

    @staticmethod
    def write_file(dest,size,parts,plate=None):
        with tempfile.TemporaryDirectory(dir=dest.parent,ignore_cleanup_errors=True) as tmp:
            result = Path(tmp)/dest.name
            layers.save(result,size,parts,plate)
            result.replace(dest)

    def check_export(self,dest):
        if not self.saving.done():
            self.after(100,self.check_export,dest)
            return
        job,self.saving=self.saving,None
        if not self.job:
            self.activity.hide()
        self.workflow()
        try:
            job.result()
        except (OSError,ValueError) as exc:
            mb.showerror("저장하지 못했어요",f"{dest}\n{exc}",parent=self)
            return
        self.folder=dest.parent
        done=dest.suffix[1:].upper()+" 저장 완료"
        self.note(done+"   ·   "+str(dest))
        self.activity.celebrate(done)

    def save_scene(self):
        """Copy the finished Live2D package of a part motion."""
        import shutil
        path=mb.save_file(self,"파츠 모션 Live2D 모델 저장",Path(self.folder)/"Scene.zip","Live2D 모델",".zip")
        if path:
            try:
                shutil.copyfile(self.part_motion["root"]/"Scene.live2d.zip",path)
            except OSError as exc:
                mb.showerror("저장하지 못했어요",f"{path}\n{exc}",parent=self)
                return
            self.note("저장 완료   ·   "+path)

    def open_result(self):
        if self.motion_ready() and (self.clip=="parts" or not self.completed):
            folder=self.part_motion["root"]
        elif self.completed:
            folder=self.custom_folder if self.clip=="custom" else self.completed
        else:
            return
        try:
            os.startfile(folder)
        except OSError:
            self.note("결과 폴더를 열 수 없어요. 지웠거나 옮겼는지 확인하세요.   ·   "+str(folder))

    def launch(self):
        if not self.configs.get("editor") and not self.rigger(self.launch):
            return
        exe=self.configs.get("editor") or rigging.EDITOR
        model=None
        if self.completed:
            if self.clip=="custom":
                from motion_lab import project
                model=project(self)[0]
            else:
                model=self.completed/"Cubism/character.cmo3"
        try:
            external.launch_editor(exe,model if model and model.is_file() else None)
        except (ValueError,OSError) as exc:  # The chosen program was moved or removed.
            mb.showerror("PSD2Live 편집기",str(exc),parent=self)

    def set_opacity(self,percent):
        value=round(percent*255/100)
        if value!=self.part.opacity:
            self.record()
            self.part.opacity=value
            self.dirty=True
            self.refresh()

    def effect_menu(self):
        if self.locked():
            return
        value=prompt(self,"파츠 불투명도",self.part.name+"  ·  0~100%",
                     round(self.part.opacity*100/255),(0,100))
        if value is not None and value!=round(self.part.opacity*100/255):
            self.set_opacity(value)


def main():
    qt=application()
    app=Studio()
    app.show()
    sys.excepthook=app.report_error
    if not app.managed and not app.custom:
        import engine
        welcome=engine.BASE.parent/"setup-shown-v1"
        if not welcome.exists():
            def first_setup():
                if not app.reachable():
                    app.setup("AI 설치")
                    return
                app.setup("AI 설치")
                welcome.parent.mkdir(parents=True,exist_ok=True)
                welcome.touch()
            app.after(180,first_setup)
    return qt.exec()


if __name__ == "__main__":
    sys.exit(main())
