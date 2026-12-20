# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Interactive foreground and accessory review before See-through inference."""
import subprocess
import tempfile
import tkinter as tk
from tkinter import filedialog as fd
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageTk

import engine
import background_ai as ai
from tkinter import messagebox
import layers
import themes as T
from workspace import label, button, row


def align(image,size):
    # Match See-through's center_square_pad_resize, including odd dimensions.
    w,h=image.size
    side=max(w,h)
    if size[0]!=size[1]:
        return image.resize(size,Image.Resampling.LANCZOS)
    square=Image.new(image.mode,(side,side))
    square.paste(image,((side-w)//2,(side-h)//2))
    return square.resize(size,Image.Resampling.LANCZOS)


def protect(folder,size,parts):
    guard=folder/"accessory.png"
    if not guard.exists():
        return parts
    with Image.open(folder/"input.png") as raw:
        source=align(raw.convert("RGBA"),size)
    with Image.open(guard) as raw:
        painted=align(raw.convert("L"),size)
    hat=next((p for p in reversed(parts) if p.name.strip().lower()=="headwear"),None)
    # Limit automatic colour restoration to the visible portion of the predicted hat.
    if hat is not None:
        alpha=Image.new("L",size)
        alpha.paste(hat.image.getchannel("A"),(hat.x,hat.y))
        for other in parts[parts.index(hat)+1:]:
            if other.visible:
                cover=Image.new("L",size)
                cover.paste(other.image.getchannel("A"),(other.x,other.y))
                alpha=ImageChops.subtract(alpha,cover)
        mask=ImageChops.multiply(source.getchannel("A"),alpha)
        mask=mask.crop((hat.x,hat.y,hat.x+hat.image.width,hat.y+hat.image.height))
        fresh=source.crop((hat.x,hat.y,hat.x+hat.image.width,hat.y+hat.image.height))
        original_alpha=hat.image.getchannel("A")
        hat.image=Image.composite(fresh,hat.image,mask)
        hat.image.putalpha(original_alpha)
    if painted.getbbox():
        source.putalpha(ImageChops.multiply(source.getchannel("A"),painted))
        box=source.getbbox()
        if box:
            parts.append(layers.Part("headwear detail",source.crop(box),*box[:2]))
    return parts


class Review:
    def __init__(self,app,auto=False,refine=False):
        self.app=app
        self.original=layers.render(app.size,app.parts)
        self.alpha=self.original.getchannel("A")
        self.mask=Image.new("L",app.size,255)
        self.marks=Image.new("L",app.size)
        self.history=[]
        self.future=[]
        self.zoom=1.
        self.pan=(0,0)
        self.tool=1
        self.busy=False
        self.auto=False
        self.path_points=[]
        self.plate=app.plate
        self.scene_source=None
        self.generated=False
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)
        win=self.win=tk.Toplevel(app,bg=T.BG)
        app.review=win
        win.title("제작 준비   /   배경과 소품")
        win.transient(app)
        win.protocol("WM_DELETE_WINDOW",self.close)
        win.geometry(f"{min(1040,win.winfo_screenwidth()-40)}x{min(760,win.winfo_screenheight()-85)}")
        win.minsize(810,610)
        win.grab_set()
        right=tk.Frame(win,bg=T.PANEL,width=314,padx=16,pady=12)
        right.pack(side="right",fill="y")
        right.pack_propagate(False)
        self.note=label(win,"",T.DIM)
        self.note.config(wraplength=450,justify="left")
        self.note.pack(side="bottom",fill="x",padx=16,pady=12)
        bar=tk.Frame(win,bg=T.BG)
        bar.pack(fill="x",padx=12,pady=(10,0))
        self.overlay=tk.BooleanVar(win,False)
        tk.Checkbutton(bar,text="제거 영역 표시",variable=self.overlay,command=self.draw,
            bg=T.BG,fg=T.FG,activebackground=T.BG,activeforeground=T.ACC,selectcolor=T.PANEL,
            font=("맑은 고딕",-13)).pack(side="left")
        for text,fn in [("맞춤",self.fit),("＋",lambda:self.magnify(1.4)),("−",lambda:self.magnify(1/1.4))]:
            b=button(bar,text,fn)
            b.config(pady=3)
            b.pack(side="right",padx=2)
        self.zoom_text=label(bar,"",T.DIM)
        self.zoom_text.pack(side="right",padx=6)
        edges=tk.Frame(win,bg=T.BG)
        edges.pack(fill="x",padx=14,pady=(5,0))
        self.threshold=tk.IntVar(win,50)
        self.edge_label=label(edges,"경계 기준 50%",T.FG)
        self.edge_label.pack(side="left",padx=(0,8))
        self.edge_label.config(width=14)
        self.soft=button(edges,"원래 경계",lambda:self.edge_scale.set(0))
        self.soft.config(pady=2,padx=6)
        self.soft.pack(side="right")
        self.edge_scale=tk.Scale(edges,from_=0,to=99,showvalue=False,variable=self.threshold,
            orient="horizontal",command=self.edge_changed,bg=T.BG,highlightthickness=0,
            troughcolor=T.SOFT,activebackground=T.ACC,sliderlength=16)
        self.edge_scale.pack(side="left",fill="x",expand=True,padx=(0,8))
        self.locked_controls=[self.edge_scale,self.soft]
        self.plate_bar=tk.Frame(win,bg=T.BG)
        self.fast=tk.BooleanVar(win,False)
        self.alone=tk.BooleanVar(win,False)
        for name,var,fn in [("간편 채우기",self.fast,self.change_fill),("배경만 보기",self.alone,self.draw)]:
            box=tk.Checkbutton(self.plate_bar,text=name,variable=var,command=fn,
                bg=T.BG,fg=T.FG,activebackground=T.BG,activeforeground=T.ACC,selectcolor=T.PANEL,
                font=("맑은 고딕",-13))
            box.pack(side="left")
            if var is self.fast:
                self.fast_box=box
            else:
                self.alone_box=box
            self.locked_controls.append(box)
        self.scene_save=button(self.plate_bar,"배경 PNG 저장",self.save_scene)
        self.scene_save.config(pady=3)
        self.scene_save.pack(side="right")
        self.view=tk.Canvas(win,bg=T.STAGE,highlightthickness=0,cursor="crosshair")
        self.view.pack(fill="both",expand=True,padx=12,pady=12)
        self.view.bind("<Configure>",self.draw)
        self.view.bind("<Button-1>",self.begin)
        self.view.bind("<B1-Motion>",self.paint)
        self.view.bind("<ButtonRelease-1>",self.release)
        self.view.bind("<MouseWheel>",lambda e:self.magnify(1.3 if e.delta>0 else 1/1.3,e))
        self.view.bind("<Button-2>",self.pan_begin)
        self.view.bind("<B2-Motion>",self.pan_drag)
        self.view.bind("<Motion>",self.cursor)
        self.view.bind("<Leave>",lambda e:self.view.delete("cursor"))
        win.bind("<Control-z>",self.undo)
        win.bind("<Control-y>",self.redo)
        win.bind("<Control-Shift-Z>",self.redo)
        win.bind("<Escape>",lambda e:self.close())
        label(right,"01    배경",T.FG,True).pack(fill="x")

        self.mode=tk.StringVar(win,"file" if app.plate is not None else "remove")
        for key,text in [("remove","투명하게 제거"),("keep","원래 배경 유지 · AI로 빈자리 채우기"),("file","다른 배경 이미지 선택")]:
            radio=tk.Radiobutton(right,text=text,value=key,variable=self.mode,command=self.mode_changed,
                anchor="w",bg=T.PANEL,fg=T.FG,activebackground=T.PANEL,activeforeground=T.ACC,
                selectcolor=T.BG,font=("맑은 고딕",-13))
            radio.pack(fill="x")
            self.locked_controls.append(radio)
        self.backend=ai.selected()
        self.models={}
        bar=row(right,3)
        for key in ("anime","biref","mask"):
            b=button(bar,"",lambda k=key:self.pick_model(k))
            b.config(padx=3,pady=4)
            b.pack(side="left",expand=True,fill="x",padx=1)
            self.models[key]=b
        self.show_models()
        r=row(right,3)
        self.direct=button(right,"자동 제거 후 바로 제작",self.immediate,True)
        self.direct.config(pady=4)
        self.direct.pack(before=r,fill="x",pady=(4,0))
        button(r,"자동 분리 미리보기",lambda:self.run("mask")).pack(side="left",fill="x",expand=True)
        button(r,"원본으로",self.reset).pack(side="right",padx=(5,0))
        label(right,"02    경계와 소품",T.FG,True).pack(fill="x",pady=(9,4))
        tools=row(right)
        self.buttons=[]
        for k,text in [(1,"복원"),(2,"지우기"),(3,"모자 보호"),(4,"올가미")]:
            b=button(tools,text,lambda n=k:self.choose(n))
            b.config(padx=4)
            b.pack(side="left",fill="x",expand=True,padx=2)
            self.buttons.append(b)
        self.width=tk.Scale(right,from_=2,to=110,orient="horizontal",label="브러시 크기",bg=T.PANEL,
            fg=T.FG,highlightthickness=0,troughcolor=T.SOFT,activebackground=T.ACC)
        self.width.set(24)
        self.width.pack(fill="x")
        actions=row(right,5)
        for title,fn in [("↶ 취소  Ctrl+Z",self.undo),("↷ 다시  Ctrl+Y",self.redo)]:
            b=button(actions,title,fn)
            b.config(pady=2,padx=4)
            b.pack(side="left",expand=True,fill="x",padx=1)
        self.headwear=tk.BooleanVar(win,False)
        self.guard=tk.BooleanVar(win,False)
        self.check=tk.BooleanVar(win,False)
        for var,text in [(self.headwear,"모자 착용 · 머리 분석 범위 확대"),(self.guard,"모자 · 머리 장식 원본 색 유지"),(self.check,"분리 후 파츠 확인하고 리깅")]:
            tk.Checkbutton(right,variable=var,text=text,bg=T.PANEL,fg=T.FG,anchor="w",selectcolor=T.BG,
                activebackground=T.PANEL,activeforeground=T.ACC,font=("맑은 고딕",-13)).pack(fill="x")
        self.hint=label(right,"",T.DIM)
        self.hint.config(wraplength=275,justify="left")
        def fit_controls(event):
            compact=event.height<690
            if compact and self.hint.winfo_manager():
                self.hint.pack_forget()
            elif not compact and not self.hint.winfo_manager():
                self.hint.pack(fill="x",pady=2)
            for child in right.winfo_children():
                if isinstance(child,tk.Button) and child is not self.direct:
                    child.config(pady=2 if compact else 5)
        right.bind("<Configure>",fit_controls)
        self.choose(2)
        self.accept_btn=button(right,"이대로 AI 제작",self.accept,True)
        self.accept_btn.config(pady=5)
        self.accept_btn.pack(side="bottom",fill="x",pady=4)
        if len(app.parts)>1:
            button(right,"기존 파츠에 배경만 적용",self.apply_only).pack(side="bottom",fill="x",pady=3)
        button(right,"캐릭터만 PNG 저장",self.export).pack(side="bottom",fill="x")
        self.transparent=self.alpha.histogram()[0]>.01*app.size[0]*app.size[1]
        self.say("기존 투명 영역을 유지합니다. 필요하면 경계를 다듬으세요." if self.transparent else
                 "원본에서 직접 지우거나 올가미로 둘러 그리세요. 자동 제거는 버튼을 눌렀을 때만 실행합니다.")
        self.refresh_scene()
        if refine:
            win.after_idle(lambda:self.run("mask"))
        elif auto:
            win.after_idle(self.immediate)

    def show_models(self):
        for key,name in (("anime","Anime"),("biref","BiRefNet"),("mask","기본")):
            active=key==self.backend
            self.models[key].config(text=("✓ " if active else "")+name+("" if ai.ready(key) else " ↓"),
                                    bg=T.SELECT if active else T.SOFT,fg=T.ACC if active else T.FG)

    def pick_model(self,key):
        if self.busy:
            return
        if not ai.ready(key):
            if not engine.PY.is_file() or not engine.UV.is_file():
                self.say("설정 → AI 설치에서 기본 환경을 먼저 설치하세요.")
                return
            name="Anime Segmentation (204 MB)" if key=="anime" else "BiRefNet HR-Matting (444 MB) 및 timm"
            if not messagebox.askyesno("배경 제거 모델 설치",name+"을 설치할까요? 모델과 실행 코드를 내려받고 이후에는 오프라인으로 처리합니다.",parent=self.win):
                return
            self.say(name+" 설치 중…")
            self.busy=True
            try:
                proc=subprocess.Popen([engine.PY,ai.__file__,key],creationflags=subprocess.CREATE_NO_WINDOW)
            except OSError:
                self.busy=False
                self.say("AI 환경의 Python 실행 경로를 확인하세요.")
                return
            def check():
                if proc.poll() is None:
                    self.win.after(250,check)
                    return
                self.busy=False
                if proc.returncode or not ai.ready(key):
                    self.say("모델 설치 실패 · 인터넷 연결과 저장 공간을 확인하고 다시 선택하세요.")
                    return
                self.pick_model(key)
            check()
            return
        self.backend=key
        self.show_models()
        self.say({"anime":"Anime · 애니 캐릭터 전용","biref":"BiRefNet · 고정밀 경계","mask":"기본 · OpenCV"}[key]+"  |  자동 분리 미리보기를 눌러 결과를 확인하세요.")
        try:
            ai.ROOT.mkdir(exist_ok=True,parents=True)
            ai.PREF.write_text(key,"ascii")
        except OSError:
            self.say("이번 창에서만 선택한 모델을 사용합니다.")

    def immediate(self):
        if self.busy or not self.win.winfo_exists():
            return
        if not self.app.managed and not self.app.custom:
            self.say("설정 → AI 설치에서 엔진을 설치한 후 이용하세요.")
            return
        if self.mode.get()=="keep" or self.current_plate() is not None:
            if len(self.app.parts)>1:
                self.apply_only()
            elif self.mode.get()=="file" and not self.transparent and self.mask.getextrema()==(255,255):
                self.run("mask",auto=True)
            else:
                self.accept()
            return
        self.mode.set("remove")
        self.refresh_scene()
        if self.transparent:
            self.accept()
            return
        self.run("mask",auto=True)

    def say(self,text):
        self.note.config(text=text)

    def close(self):
        if not self.busy:
            self.win.destroy()
            self.temp.cleanup()

    def choose(self,k):
        if self.busy:
            return
        self.tool=k
        for i,b in enumerate(self.buttons,1):
            b.config(bg=T.SELECT if i==k else T.SOFT,fg=T.ACC if i==k else T.FG)
        self.hint.config(text={1:"빠진 머리카락이나 옷을 칠해 복원하세요.",
            2:"지우려는 곳만 칠하세요. 실수한 부분은 복원 브러시로 되돌릴 수 있어요.",
            4:"지울 영역을 둘러 그린 뒤 놓으세요. 시작점과 끝점을 연결해 안쪽만 지웁니다.",
            3:"모자나 소품의 보이는 면을 칠하세요. 표시한 부분은 맨 위에 별도 파츠로 추가됩니다."}[k])

    def apply_only(self):
        if self.busy:
            return
        if self.mode.get()=="keep" and not self.generated:
            self.accept()
            return
        if not (self.generated and self.mode.get()=="keep") and (self.mask.getextrema()!=(255,255) or self.marks.getbbox()):
            self.say("배경만 적용할 때는 브러시 편집이 반영되지 않습니다. 원본으로 돌아간 뒤 적용하세요.")
            return
        app=self.app
        app.plate=self.current_plate()
        app.plate_cache=None
        app.dirty=True
        self.close()
        app.draw()
        app.note("고정 배경을 변경했어요. Ctrl+S로 프로젝트에 저장하세요.")

    def current_plate(self):
        if self.mode.get()=="file" or (self.mode.get()=="keep" and self.generated):
            return self.plate
        return None

    def refresh_scene(self):
        keep=self.mode.get()=="keep"
        if keep or self.current_plate() is not None:
            self.plate_bar.pack(before=self.view,fill="x",padx=14,pady=(4,0))
        else:
            self.plate_bar.pack_forget()
        if self.current_plate() is None:
            self.alone.set(False)
        self.scene_save.config(state="normal" if self.current_plate() is not None else "disabled")
        self.fast_box.config(state="normal" if keep else "disabled")
        self.alone_box.config(state="normal" if self.current_plate() is not None else "disabled")
        pending=keep and not self.generated
        self.accept_btn.config(text="배경 채우기 미리보기" if pending else "이대로 AI 제작")
        title="배경 포함 제작" if self.current_plate() is not None else "자동 제거 후 바로 제작"
        if self.current_plate() is not None and len(self.app.parts)>1:
            title="기존 파츠에 배경만 적용"
        self.direct.config(text="원래 배경 채우기" if pending else title)

    def save_scene(self):
        plate=self.current_plate()
        if self.busy or plate is None:
            return
        dest=fd.asksaveasfilename(parent=self.win,defaultextension=".png",initialfile="background.png",
                                  filetypes=[("PNG","*.png")])
        if dest:
            if any(path and Path(path).resolve()==Path(dest).resolve()
                   for path in (self.app.origin,getattr(self,"scene_path",None))):
                self.say("원본을 보존하려면 다른 이름을 선택하세요.")
                return
            plate.save(dest)
            self.say("캐릭터가 없는 배경을 PNG로 저장했어요.")

    def change_fill(self):
        self.invalidate_plate()
        self.draw()
        self.say("간편 채우기는 주변 색을 사용합니다." if self.fast.get() else "Big-LaMa로 배경 무늬를 추정합니다.")

    def invalidate_plate(self):
        if self.generated:
            self.generated=False
            self.plate=None
            self.refresh_scene()

    def mode_changed(self):
        if self.busy:
            return
        self.alone.set(False)
        if self.mode.get()=="file":
            path=fd.askopenfilename(parent=self.win,title="고정 배경",filetypes=[("이미지","*.png *.jpg *.jpeg *.webp")])
            if path:
                with Image.open(path) as im:
                    self.plate=ImageOps.fit(im.convert("RGBA"),self.original.size)
                    self.generated=False
            elif self.plate is None:
                self.mode.set("remove")
            elif self.generated:
                self.mode.set("keep")
        self.refresh_scene()
        self.say("배경 채우기 미리보기를 누르세요. 이미 분리된 그림은 배경이 있는 원본을 선택하세요." if self.mode.get()=="keep" else "체크 무늬는 투명 영역입니다.")
        self.draw()

    def fill_background(self):
        if self.transparent and self.scene_source is None:
            path=fd.askopenfilename(parent=self.win,title="분리 전 원본 그림 선택 · 같은 구도와 크기",filetypes=[("이미지","*.png *.jpg *.jpeg *.webp")])
            if not path:
                self.say("원래 배경을 채우려면 배경이 있는 같은 구도의 원본 그림이 필요합니다.")
                return
            try:
                with Image.open(path) as f:
                    scene=ImageOps.exif_transpose(f).convert("RGBA")
            except OSError:
                self.say("원본을 열지 못했어요. PNG, JPG 또는 WEBP 파일을 확인하세요.")
                return
            if scene.getchannel("A").histogram()[0]>.01*scene.width*scene.height:
                self.say("투명 배경입니다. 분리 전 배경이 포함된 원본을 선택하세요.")
                return
            self.scene_source=align(scene,self.original.size)
            self.scene_path=path
        if not self.transparent and self.mask.getextrema()==(255,255):
            self.run("mask",fill=True)
            return
        if self.foreground().getchannel("A").getextrema()[0]>8:
            self.say("배경 영역이 없어요. 지우기로 캐릭터 주변 배경을 먼저 분리하세요.")
            return
        task="plate" if self.fast.get() else "lama"
        if task=="lama" and not (ai.LAMA.is_file() and ai.LAMA.stat().st_size==ai.LAMA_SIZE):
            if not messagebox.askyesno("AI 배경 채우기","Big-LaMa 모델(206 MB)을 설치할까요? 설치 후 오프라인에서 실행합니다. 간편 채우기는 별도 모델이 필요 없습니다.",parent=self.win):
                return
        (self.scene_source or self.original).save(self.path/"scene-source.png")
        self.run(task)

    def edge_changed(self,value):
        level=int(value)
        self.edge_label.config(text=f"경계 기준 {level}%" if level else "부드러운 경계")
        self.invalidate_plate()
        self.say("오른쪽으로 갈수록 배경을 더 지워요. 머리카락이 잘리면 왼쪽으로 옮기세요.")
        self.draw()

    def effective_mask(self):
        level=self.threshold.get()
        if not level:
            return self.mask
        cutoff=(level*255+99)//100
        return self.mask.point([0]*cutoff+[255]*(256-cutoff))

    def foreground(self):
        fg=self.original.copy()
        fg.putalpha(ImageChops.multiply(self.alpha,self.effective_mask()))
        return fg

    def cursor(self,e):
        self.view.delete("cursor")
        if self.tool==4 or self.busy or hasattr(self,"last"):
            return
        r=self.width.get()/2
        for pad,color in [(1,"#161620"),(0,"white")]:
            self.view.create_oval(e.x-r-pad,e.y-r-pad,e.x+r+pad,e.y+r+pad,outline=color,tags="cursor")

    def fit(self):
        self.zoom=1.
        self.pan=(0,0)
        self.draw()

    def magnify(self,factor,event=None):
        if not hasattr(self,"scale") or hasattr(self,"last"):
            return
        w,h=self.view.winfo_width(),self.view.winfo_height()
        x,y=(event.x,event.y) if event else (w/2,h/2)
        zoom=min(16.,max(1.,self.zoom*factor))
        ratio=zoom/self.zoom
        self.pan=tuple((v-center)*(1-ratio)+offset*ratio for v,center,offset in
                       [(x,w/2,self.pan[0]),(y,h/2,self.pan[1])])
        self.zoom=zoom
        self.draw()

    def pan_begin(self,e):
        self.anchor=(e.x,e.y)

    def pan_drag(self,e):
        if hasattr(self,"last") or not hasattr(self,"anchor"):
            return
        self.pan=(self.pan[0]+e.x-self.anchor[0],self.pan[1]+e.y-self.anchor[1])
        self.pan_begin(e)
        self.draw()

    def draw(self,event=None):
        w,h=self.view.winfo_width(),self.view.winfo_height()
        if min(w,h)<5:
            return
        self.scale=min(w/self.original.width,h/self.original.height)*self.zoom
        self.zoom_text.config(text=f"{self.zoom:.1f}×")
        full=tuple(max(1,round(v*self.scale)) for v in self.original.size)
        limits=[max(0,(v-c)/2) for v,c in zip(full,(w,h))]
        self.pan=tuple(max(-limit,min(limit,d)) for limit,d in zip(limits,self.pan))
        self.x,self.y=[round((c-v)/2+d) for v,c,d in zip(full,(w,h),self.pan)]
        dx,dy=max(0,self.x),max(0,self.y)
        size=min(w,full[0]),min(h,full[1])
        # Sample only the visible rectangle, even at maximum zoom.
        left,top=max(0,-self.x)/self.scale,max(0,-self.y)/self.scale
        box=(left,top,min(self.original.width,left+size[0]/self.scale),
             min(self.original.height,top+size[1]/self.scale))
        def tile(image,method=Image.Resampling.BILINEAR):
            return image.resize(size,method,box=box)
        im=tile(self.original)
        method=Image.Resampling.NEAREST if self.threshold.get() and self.scale>=1 else Image.Resampling.BILINEAR
        mask=tile(self.effective_mask(),method)
        if self.overlay.get():
            im=Image.composite(im,Image.blend(im,Image.new("RGBA",size,"#ff4068"),.47),mask)
            im.putalpha(tile(self.alpha))
        else:
            im.putalpha(ImageChops.multiply(im.getchannel("A"),mask))
        back=Image.new("RGBA",size,T.SOFT)
        brush=ImageDraw.Draw(back)
        for y in range(0,size[1],18):
            for x in range(18*((y//18)%2),size[0],36):
                brush.rectangle((x,y,x+17,y+17),fill=T.HOVER)
        if self.current_plate() is not None:
            back.alpha_composite(tile(self.plate))
        if not self.alone.get():
            back.alpha_composite(im)
            tint=tile(self.marks,Image.Resampling.NEAREST).point(lambda x:100 if x==3 else 0)
            back.paste(T.ACC,(0,0,*size),tint)
        self.photo=ImageTk.PhotoImage(back)
        self.view.delete("all")
        self.view.create_image(dx,dy,anchor="nw",image=self.photo)

    def remember(self):
        self.invalidate_plate()
        self.future.clear()
        self.history.append((self.mask.copy(),self.marks.copy()))
        self.history=self.history[-max(1,min(14,48000000//(self.mask.width*self.mask.height))):]

    def undo(self,event=None):
        if self.history and not self.busy and not hasattr(self,"last"):
            self.invalidate_plate()
            self.future.append((self.mask,self.marks))
            self.mask,self.marks=self.history.pop()
            self.draw()

    def redo(self,event=None):
        if self.future and not self.busy and not hasattr(self,"last"):
            self.invalidate_plate()
            self.history.append((self.mask,self.marks))
            self.mask,self.marks=self.future.pop()
            self.draw()

    def reset(self):
        if self.busy:
            return
        self.remember()
        self.overlay.set(False)
        self.mask.paste(255,(0,0,*self.mask.size))
        self.marks.paste(0,(0,0,*self.mask.size))
        self.draw()

    def begin(self,e):
        if self.busy or self.alone.get():
            return
        self.view.delete("cursor")
        self.last=(e.x,e.y)
        if self.tool==4:
            self.path_points=[self.last]
        else:
            self.remember()
            self.paint(e)

    def release(self,e):
        if self.busy or not hasattr(self,"last"):
            return
        if self.tool==4:
            pts=[(round((x-self.x)/self.scale),round((y-self.y)/self.scale))
                 for x,y in self.path_points+[(e.x,e.y)]]
            if len(set(pts))>=3:
                self.remember()
                ImageDraw.Draw(self.mask).polygon(pts,fill=0)
                ImageDraw.Draw(self.marks).polygon(pts,fill=2)
                self.say("선택한 영역을 지웠어요. 더 지우거나 ‘이대로 AI 제작’을 누르세요.")
            self.path_points=[]
        del self.last
        self.draw()

    def paint(self,e):
        if self.busy or not hasattr(self,"last"):
            return
        if self.tool==4:
            self.path_points.append((e.x,e.y))
            self.view.create_line(*self.last,e.x,e.y,fill="#ff7799",width=2)
            self.view.delete("closing")
            self.view.create_line(e.x,e.y,*self.path_points[0],fill=T.FG,dash=(4,3),tags="closing")
            self.last=e.x,e.y
            return
        width=self.width.get()
        points=[(round((x-self.x)/self.scale),round((y-self.y)/self.scale)) for x,y in (self.last,(e.x,e.y))]
        for image,value in [(self.mask,0 if self.tool==2 else 255),(self.marks,self.tool)]:
            b=ImageDraw.Draw(image)
            radius=width/self.scale/2
            b.line(points,fill=value,width=max(1,round(radius*2)))
            for x,y in points:
                b.ellipse((x-radius,y-radius,x+radius,y+radius),fill=value)
        color={1:T.MINT,2:"#ff7799",3:T.ACC}[self.tool]
        self.view.create_line(*self.last,e.x,e.y,fill=color,width=width,capstyle="round")
        self.last=e.x,e.y

    def cancel_auto(self):
        self.auto=False
        self.direct.config(text="자동 제거 후 바로 제작",command=self.immediate)
        self.say("자동 시작을 취소했어요. 분리된 경계를 확인한 뒤 직접 제작하세요.")

    def run(self,task,auto=False,fill=False):
        if self.busy:
            return
        exe=engine.PY if engine.PY.is_file() else Path(self.app.configs.get("python",""))
        if not exe.is_file():
            self.say("자동 분리에는 설정 → AI 설치가 필요합니다. 브러시로 직접 지울 수도 있어요.")
            return
        if task=="mask":
            task=self.backend
        if not (self.path/"source.png").exists():
            self.original.save(self.path/"source.png")
        self.marks.save(self.path/"marks.png")
        self.foreground().getchannel("A").save(self.path/"mask.png")
        self.busy=True
        for control in self.locked_controls:
            control.config(state="disabled")
        self.auto=auto
        self.direct.config(text="바로 제작 취소" if auto else "자동 제거 후 바로 제작",
                           command=self.cancel_auto if auto else self.immediate)
        self.say("자동 분리 중 · 끝나면 바로 제작합니다." if auto else "캐릭터 영역을 분리한 뒤 배경을 채웁니다." if fill else
                 "Big-LaMa · 배경을 복원하고 있어요…" if task=="lama" else "배경을 계산하고 있어요…")
        try:
            with (self.path/"matte.log").open("wb") as log:
                proc=subprocess.Popen([exe,Path(__file__).with_name("matte.py"),self.path,task],
                    stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            self.cancel_auto()
            self.busy=False
            for control in self.locked_controls:
                control.config(state="normal")
            self.refresh_scene()
            self.say("AI 환경의 Python 실행 경로를 확인해 주세요.")
            return
        def wait():
            if proc.poll() is None:
                self.win.after(100,wait)
                return
            self.busy=False
            proceed=self.auto
            self.auto=False
            self.direct.config(text="자동 제거 후 바로 제작",command=self.immediate)
            for control in self.locked_controls:
                control.config(state="normal")
            self.refresh_scene()
            if proc.returncode and task in ("lama","plate"):
                self.say("배경 채우기 실패 · 주변 배경을 충분히 남기거나 간편 채우기를 선택하세요.")
                return
            if proc.returncode and task in ai.FILES:
                err=(self.path/"matte.log").read_text("utf8",errors="replace").lower()
                self.say("GPU 메모리가 부족합니다. 다른 GPU 작업을 종료하거나 기본 모드를 선택하세요." if "out of memory" in err else
                         "AI 배경 제거 실패 · 다른 모델이나 기본 모드로 다시 시도하세요.")
                return
            if proc.returncode:
                self.say("분리 실패 · 캐릭터와 배경을 각각 표시하거나 AI 환경의 OpenCV 설치를 확인하세요.")
                return
            if task in ("plate","lama"):
                with Image.open(self.path/"plate.png") as im:
                    self.plate=im.convert("RGBA")
                if self.scene_source is not None:
                    self.plate.putalpha(self.scene_source.getchannel("A"))
                self.generated=True
                self.overlay.set(False)
                self.refresh_scene()
                self.draw()
                self.say("배경만 보기로 확인한 뒤 ‘이대로 AI 제작’을 누르세요. 배경은 모션과 GIF에서 고정됩니다." if len(self.app.parts)==1 else "배경만 보기로 확인한 뒤 ‘기존 파츠에 배경만 적용’을 누르세요.")
                return
            self.remember()
            with Image.open(self.path/"auto.png") as im:
                self.mask=im.convert("L")
            self.mask.paste(255,mask=self.marks.point(lambda x:255 if x in (1,3) else 0))
            self.mask.paste(0,mask=self.marks.point(lambda x:255 if x==2 else 0))
            self.overlay.set(False)
            self.draw()
            if fill:
                if self.mask.getextrema()==(255,255):
                    self.say("배경을 찾지 못했어요. 지우기 브러시로 배경을 표시하세요.")
                    return
                self.accept()
                return
            if proceed:
                hist=self.foreground().getchannel("A").histogram()
                ratio=sum(hist[64:])/sum(hist)
                if .02<=ratio<=.99:
                    self.accept()
                else:
                    self.say("자동 분리 범위가 불확실해 제작을 멈췄어요. 원본으로 돌아가 직접 선택하세요.")
                return
            self.choose(1)
            if task in ai.FILES:
                device="GPU" if " cuda" in (self.path/"matte.log").read_text("utf8",errors="replace") else "CPU"
                self.say(("Anime" if task=="anime" else "BiRefNet")+" · "+device+"  |  빠진 부분은 복원으로, 남은 배경은 지우기로 다듬으세요. 휠로 확대 · 휠 버튼으로 이동")
                return
            self.say("체크무늬는 투명 영역입니다. 복원과 지우기로 고치세요. 휠로 확대 · 휠 버튼으로 이동")
        wait()

    def export(self):
        if self.busy:
            return
        dest=fd.asksaveasfilename(parent=self.win,defaultextension=".png",initialfile="foreground.png",filetypes=[("PNG","*.png")])
        if dest:
            if self.app.origin and Path(dest).resolve()==Path(self.app.origin).resolve():
                self.say("원본을 보존하려면 다른 이름을 선택하세요.")
                return
            self.foreground().save(dest)
            self.say("투명 PNG를 저장했어요.")

    def accept(self):
        if self.busy:
            return
        fg=self.foreground()
        if not fg.getbbox():
            self.say("남은 캐릭터가 없어요. 복원하거나 원본으로 돌아가세요.")
            return
        if self.mode.get()=="keep" and not self.generated:
            self.fill_background()
            return
        if not self.app.managed and not self.app.custom:
            self.say("왼쪽 아래 설정 → AI 설치에서 먼저 엔진을 설치하세요. 현재 결과는 PNG로 저장할 수 있습니다.")
            return
        import rigging
        if not rigging.ready() and not (self.headwear.get() or self.guard.get() or self.check.get() or self.marks.histogram()[3]):
            from tkinter import messagebox
            if not messagebox.askokcancel("PSD2Live 설치","자동 리깅을 위해 PSD2Live 포터블판을 다운로드합니다.",parent=self.win):
                return
        if len(self.app.parts)>1:
            from workspace import prompt
            if not prompt(self.win,"새로 분리하기","현재 파츠를 한 장으로 합쳐 다시 분리합니다. 저장하지 않은 편집은 대체됩니다.",accept="새로 분리"):
                self.win.grab_set()
                return
        hat=self.marks.point(lambda x:255 if x==3 else 0)
        if not self.guard.get() and not hat.getbbox():
            hat=None
        plate=self.current_plate()
        headwear=self.headwear.get() or bool(self.marks.histogram()[3])
        pause=headwear or self.check.get() or hat is not None
        self.close()
        self.app.start_separation(fg,plate,hat,pause,headwear)
