# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
import os
import sys
from pathlib import Path


if __name__ == "__main__":
    def startup_error(kind, error, tb):
        import ctypes
        import traceback

        log = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "LayerMotionStudio" / "startup.log"
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text("".join(traceback.format_exception(kind, error, tb)), encoding="utf8")
            detail = f"오류 기록: {log}"
        except OSError:
            detail = "오류 기록을 저장할 수 없습니다."
        if sys.stderr is not None:
            traceback.print_exception(kind, error, tb)
        if os.name == "nt":
            ctypes.windll.user32.MessageBoxW(0, f"{error}\n\n{detail}", "Layer Motion Studio 실행 오류", 16)

    sys.excepthook = startup_error

import tempfile
import time
import themes as T
import tkinter as tk
from tkinter import filedialog as fd, messagebox as mb
from PIL import ImageTk, Image
import external
import rigging
import layers
import motion

from copy import copy
from workspace import prompt, layout, button, label, row, FONT


from creation import Creation, restore_hood


from playback import Playback,write_clip
from activity import Activity
from director import direct


class Studio(Playback,Creation,tk.Tk):
    direct=direct
    def __init__(self):
        super().__init__()
        if os.name=="nt":
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Image2Live.Live2D.Studio")
            self.iconbitmap(default=str(Path(__file__).with_name("image2live.ico")))
        self.title("Image2Live for Live2D   /   0.5")
        self.configs = external.settings()
        self.folder = Path.home()
        self.dirty = self.play = self.installing = False
        import joints
        self.joint_settings=joints.DEFAULT.copy()
        self.profile="Balanced"
        self.motion_percent=75
        self.version=0
        self.job = self.origin = self.phase = self.saving = None
        self.backdrop = self.configs.get("backdrop",0)
        self.past, self.future = [], []
        self.protocol("WM_DELETE_WINDOW", self.close)
        layout(self)
        self.activity=Activity(self)
        self.update_tools()
        self.reset(*layers.demo(),"쿠마   /   기본 일러스트")
        self.note("파일을 열고 자동 제작 또는 직접 배경 제거를 선택하세요. PSD는 현재 파츠로 리깅할 수 있어요.")
        self.bind("<Control-comma>",lambda event:self.setup())
        for key, fn in [("Control-o",self.load),("Control-s",lambda:self.export("lms")),
                        ("Control-z",self.undo),("Control-y",self.redo),("Control-e",self.exports),
                        ("space",self.preview)]:
            self.bind("<"+key+">",lambda e,f=fn:f() if e.widget.winfo_toplevel()==self and not isinstance(e.widget,(tk.Entry,tk.Spinbox)) else None)


    def snapshot(self):
        return [copy(p) for p in self.parts],self.idx,self.dirty

    def record(self,visual=True):
        if visual:
            self.version+=1
        self.past.append(self.snapshot())
        self.past=self.past[-30:]
        self.future.clear()

    def restore(self,src,dest):
        if src:
            dest.append(self.snapshot())
            self.version+=1
            self.parts,self.idx,self.dirty=src.pop()
            self.dirty=True
            self.refresh()

    def undo(self):
        self.restore(self.past,self.future)

    def redo(self):
        self.restore(self.future,self.past)

    def exports(self):
        d=tk.Toplevel(self,bg=T.PANEL,padx=20,pady=20)
        d.title("내보내기")
        d.transient(self)
        d.grab_set()
        import motion_lab
        label(d,"현재 작업 저장",T.FG,True).pack(fill="x",pady=(0,8))
        for k,t in [("gif","GIF   ·   배경과 반복 포함"),("png","PNG   ·   기본 자세"),("psd","PSD   ·   파츠 레이어")]:
            b=button(d,t,lambda kind=k:(d.destroy(),self.export(kind)),k=="gif")
            b.pack(fill="x",pady=3)
            if k=="gif" and not self.frames:
                b.config(state="disabled")
        label(d,"PSD2Live",T.FG,True).pack(fill="x",pady=(16,6))
        button(d,"모델 만들기   ·   CMO3 + MOC3",lambda:(d.destroy(),self.rig())).pack(fill="x",pady=3)
        b=button(d,"모델 / 동영상 / 이미지 변환…",lambda:(d.destroy(),motion_lab.native_export(self)),True)
        b.pack(fill="x",pady=3)
        if not self.completed or self.rig_version!=self.version or self.job:
            b.config(state="disabled")
            label(d,"리깅을 마치면 형식을 선택할 수 있어요.",T.DIM).pack(fill="x")

    def reset(self,size,parts,title,plate=None):
        self.seam_base=None
        self.joint_reference=None
        self.plate=plate
        self.plate_cache=None
        self.version+=1
        self.completed=self.rig_version=None
        self.available={}
        self.frames=()
        self.clip=None
        self.duration=1
        if self.play:
            self.preview()
        self.phase=None
        self.scaled={}
        self.past.clear()
        self.future.clear()
        self.size,self.parts,self.idx = size,parts,len(parts)-1
        self.dirty = False
        self.info.config(text=f"  {title[:20]}     /     {size[0]} × {size[1]}")
        self.refresh()

    @property
    def part(self):
        return self.parts[self.idx]

    def update_selection(self):
        self.list.rebuild()
        self.name.config(text=self.part.name[:15])
        self.effects.config(text=f"불투명도   {round(self.part.opacity*100/255)}%")

    def refresh(self):
        self.scaled={id(p.image):self.scaled[id(p.image)] for p in self.parts if id(p.image) in self.scaled}
        self.update_selection()
        self.count.config(text=f"{len(self.parts)}개")
        if self.frames and self.version!=self.preview_version:
            self.edit_view()
        self.workflow()
        self.draw()

    def adjust(self,k,val,widget):
        widget.config(text=str(round(val*100/255) if k=="opacity" else val)+"%")
        if getattr(self.part,k)!=val:
            if k=="opacity":
                self.version+=1
            setattr(self.part,k,val)
            self.dirty=True
            if self.frames:
                self.edit_view()
            self.workflow()
            self.draw()

    def cycle(self):
        self.backdrop=(self.backdrop+1)%3
        self.draw()
        self.note("캔버스 색상은 미리보기 전용입니다. 제작 시 선택한 고정 배경은 GIF와 PNG에 포함됩니다.")

    def timeline(self):
        bar=self.progress
        w=bar.winfo_width()
        bar.delete("all")
        x=5+(w-10)*(self.phase or 0)
        bar.create_line(5,15,w-5,15,fill=T.SOFT,width=4)
        bar.create_line(5,15,x,15,fill=T.ACC,width=4)
        bar.create_oval(x-5,10,x+5,20,fill=T.ACC,outline="")
        self.clock.config(text=f"{(self.phase or 0)*self.duration:.2f} / {self.duration:.2f} s")

    def seek(self,e):
        if self.play:
            self.preview()
        self.phase=min(1,max(0,(e.x-5)/max(1,self.progress.winfo_width()-10)))
        self.draw()

    def preview(self):
        if not self.play and not self.frames:
            if self.completed and self.available:
                self.show_clip("idle" if "idle" in self.available else next(iter(self.available)))
            else:
                self.note("한 장은 AI 제작, 여러 파츠는 Live2D 만들기를 먼저 실행하세요.")
            return
        self.play=not self.play
        self.player.config(text="Ⅱ   일시 정지" if self.play else "▶   미리보기")
        if self.play:
            self.started=time.monotonic()-(self.phase if self.phase and self.phase<1 else 0)*self.duration
            self.tick()
        else:
            self.after_cancel(self.timer)
            self.draw()

    def tick(self):
        elapsed=(time.monotonic()-self.started)/self.duration
        if elapsed>=self.repeat:
            self.phase=1
            self.play=False
            self.player.config(text="▶   다시 재생")
            self.draw()
            return
        self.phase=elapsed%1
        before=time.monotonic()
        self.draw()
        self.timer=self.after(max(5,(round(1000/self.clip_fps) if self.frames else 33)-round((time.monotonic()-before)*1000)),self.tick)

    def draw(self):
        c=self.canvas
        w,h=c.winfo_width(),c.winfo_height()
        if min(w,h)<40:
            return
        self.scale=min((w-38)/self.size[0],(h-38)/self.size[1])
        im=self.clip_image(w,h) if self.frames else layers.render(self.size,self.parts,self.scale,self.scaled)
        if self.plate is not None:
            if self.plate_cache is None or self.plate_cache.size!=im.size:
                self.plate_cache=self.plate.resize(im.size,Image.Resampling.LANCZOS)
            im=Image.alpha_composite(self.plate_cache,im)
        self.photo=ImageTk.PhotoImage(im)
        x,y=(w-im.width)//2,(h-im.height)//2
        key=(w,h,self.backdrop,im.size,T.STAGE)
        if getattr(self,"stage",None)!=key:
            self.stage=key
            c.delete("all")
            bg,dot,halo=[(T.STAGE,T.DOT,T.HALO),("#f3eeff","#d7ceed","#e5dafa"),("#181a20","#32353f","#232630")][self.backdrop]
            c.config(bg=bg)
            r=min(w,h)*.415
            c.create_oval(w/2-r,h/2-r,w/2+r,h/2+r,fill=halo,outline=dot)
            for i in range(12,w,24):
                for j in range(12,h,24):
                    c.create_line(i,j,i+2,j,fill=dot,width=2)
            c.create_rectangle(x,y,x+im.width,y+im.height,outline=dot,dash=(3,7))
            self.sprite=c.create_image(x,y,anchor="nw")
        c.itemconfigure(self.sprite,image=self.photo)
        c.delete("selection")
        p=self.part
        self.pos.config(text=f"X  {p.x}     Y  {p.y}     ·     {p.image.width} × {p.image.height}")
        if not self.play and not self.frames and p.visible:
            a,b=x+p.x*self.scale,y+p.y*self.scale
            c.create_rectangle(a,b,a+p.image.width*self.scale,b+p.image.height*self.scale,outline=T.MINT,dash=(4,3),tags="selection")
        self.timeline()

    def start_drag(self,e):
        self.drag_at=None
        if self.frames or self.activity.timer is not None:
            return
        if self.play:
            self.preview()
        self.phase=None
        u=(e.x-self.canvas.winfo_width()/2)/self.scale+self.size[0]/2
        v=(e.y-self.canvas.winfo_height()/2)/self.scale+self.size[1]/2
        self.drag_at=None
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
        if not self.drag_at:
            return
        x,y,a,b,active=self.drag_at
        if not active:
            if round((e.x-x)/self.scale)==round((e.y-y)/self.scale)==0:
                return
            self.record()
            self.drag_at=x,y,a,b,True
        self.workflow()
        self.part.x,self.part.y=a+round((e.x-x)/self.scale),b+round((e.y-y)/self.scale)
        self.version+=1
        self.dirty=True
        self.draw()

    def note(self, text):
        self.status.config(text=text)

    def report_callback_exception(self, typ, exc, tb):
        import traceback
        log=Path(os.environ.get("LOCALAPPDATA") or Path.home())/"LayerMotionStudio"/"last-error.log"
        try:
            log.parent.mkdir(parents=True,exist_ok=True)
            log.write_text("".join(traceback.format_exception(typ,exc,tb)),encoding="utf8")
            detail=f"\n\n오류 기록  {log}"
        except OSError:
            detail=""
        mb.showerror("작업 중 오류",f"{typ.__name__}  {exc}"+detail,parent=self)

    def move(self,d):
        j = self.idx+d
        if 0 <= j < len(self.parts):
            self.record()
            self.parts.insert(j,self.parts.pop(self.idx))
            self.idx = j
            self.dirty = True
            self.refresh()

    def toggle(self):
        self.record()
        self.part.visible = not self.part.visible
        self.dirty = True
        self.refresh()

    def remove(self):
        if len(self.parts)>1 and prompt(self,"파츠 삭제",self.part.name+" 파츠를 삭제할까요?",accept="삭제"):
            self.record()
            self.parts.pop(self.idx)
            self.idx = min(self.idx,len(self.parts)-1)
            self.dirty = True
            self.refresh()

    def rename(self):
        name = prompt(self,"이름 변경","파츠 이름",self.part.name)
        if name and name[:120]!=self.part.name:
            self.record()
            self.part.name = name.strip()[:120]
            self.dirty = True
            self.refresh()

    def discard(self):
        return not self.dirty or prompt(self,"저장하지 않은 변경 사항","변경 사항을 저장하지 않고 계속할까요?",accept="계속")

    def destroy(self):
        self.canvas.unbind('<Configure>')
        self.progress.unbind('<Configure>')
        self.activity.hide()
        if self.play:
            self.after_cancel(self.timer)
            self.play=False
        super().destroy()

    def close(self):
        if self.saving:
            self.note("GIF 저장이 끝나면 창을 닫을 수 있어요.")
            return
        if self.discard() and (not self.job or prompt(self,"AI 작업 진행 중","진행 중인 프로세스는 계속되지만 이후 자동 작업은 중단됩니다. 닫을까요?")):
            self.destroy()

    def load(self,add=False,path=None):
        path = path or fd.askopenfilename(initialdir=self.folder,filetypes=[("작업 파일","*.lms *.psd *.png *.jpg *.jpeg *.webp")])
        if not path or (not add and not self.discard()):
            return
        size,parts = layers.read(path)
        self.folder = Path(path).parent
        if add:
            self.record()
            self.parts.extend(parts)
            self.idx = len(self.parts)-1
            self.dirty = True
            self.refresh()
        else:
            self.reset(size,parts,Path(path).name,layers.read_plate(path,size))
            self.origin = Path(path)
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
            self.note("GIF 저장이 진행 중입니다.")
            return
        if kind=="gif" and not self.frames:
            self.note("먼저 PSD2Live에서 만든 모션을 재생하세요.")
            return
        if kind=="gif" and self.rig_version!=self.version and not prompt(
                self,"이전 리깅 결과 저장","최근 파츠 수정은 이 GIF에 반영되지 않아요. 이전 모션을 저장할까요?",accept="저장"):
            return
        if kind=="gif" and not self.gallery.timing():
            return
        path = fd.asksaveasfilename(initialdir=self.folder,defaultextension="."+kind,filetypes=[(kind.upper(),"*."+kind)])
        if not path:
            return
        dest = Path(path)
        if dest.suffix.lower() != "."+kind or (kind!="lms" and dest==self.origin):
            raise ValueError("올바른 확장자로 원본과 다른 파일명을 선택하세요.")
        if kind=="gif":
            if self.play:
                self.preview()
            from concurrent.futures import ThreadPoolExecutor
            pool=ThreadPoolExecutor(1)
            self.saving=pool.submit(write_clip,dest,tuple(self.frames),self.duration,self.repeat,self.plate)
            self.workflow()
            if not self.job:
                self.activity.show("GIF 저장","PSD2Live 프레임 저장 중")
            pool.shutdown(wait=False)
            self.note("GIF 만드는 중…")
            self.after(100,self.check_export,dest)
            return
        parts=self.parts
        if self.plate is not None and kind in ("png","psd"):
            parts=[layers.Part("background",self.plate),*parts]
        self.write_file(dest,self.size,parts,self.plate if kind=="lms" else None)
        self.folder = dest.parent
        if kind=="lms":
            self.dirty = False
        self.note("저장 완료   ·   "+str(dest))

    @staticmethod
    def write_file(dest,size,parts,plate=None):
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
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
        job.result()
        self.folder=dest.parent
        self.note("GIF 저장 완료   ·   "+str(dest))

    def open_result(self):
        if self.completed:
            os.startfile(self.custom_folder if self.clip=="custom" else self.completed)

    def launch(self):
        exe=self.configs.get("editor") or rigging.EDITOR
        if self.completed:
            if self.clip=="custom":
                from motion_lab import project
                model=project(self)[0]
            else:
                model=self.completed/"Cubism/character.cmo3"
            if model.is_file():
                external.launch_editor(exe,model)
                return
        external.launch_editor(exe)

    def effect_menu(self):
        value=prompt(self,"파츠 불투명도",self.part.name+"  ·  0~100%",
                     round(self.part.opacity*100/255),(0,100))
        if value is not None and value!=round(self.part.opacity*100/255):
            self.record()
            self.part.opacity=round(value*255/100)
            self.dirty=True
            self.refresh()

if __name__ == "__main__":
    app=Studio()
    if not app.managed and not app.custom:
        import engine
        welcome=engine.BASE.parent/"setup-shown-v1"
        if not welcome.exists():
            def first_setup():
                app.setup("AI 설치")
                welcome.parent.mkdir(parents=True,exist_ok=True)
                welcome.touch()
            app.after(180,first_setup)
    app.mainloop()
