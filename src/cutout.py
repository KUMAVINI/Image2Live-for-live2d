# SPDX-License-Identifier: GPL-3.0-only
"""Interactive foreground and accessory review before See-through inference."""
import subprocess
import tempfile
import tkinter as tk
from tkinter import filedialog as fd
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageTk

import engine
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
    def __init__(self,app):
        self.app=app
        self.original=layers.render(app.size,app.parts)
        self.alpha=self.original.getchannel("A")
        self.mask=Image.new("L",app.size,255)
        self.marks=Image.new("L",app.size)
        self.history=[]
        self.tool=1
        self.busy=False
        self.plate=app.plate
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
        self.view=tk.Canvas(win,bg=T.STAGE,highlightthickness=0,cursor="crosshair")
        self.view.pack(fill="both",expand=True,padx=12,pady=12)
        self.view.bind("<Configure>",self.draw)
        self.view.bind("<Button-1>",self.begin)
        self.view.bind("<B1-Motion>",self.paint)
        self.view.bind("<ButtonRelease-1>",self.draw)
        win.bind("<Control-z>",self.undo)
        win.bind("<Escape>",lambda e:self.close())
        label(right,"01    배경",T.FG,True).pack(fill="x")
        self.radios=[]
        self.mode=tk.StringVar(win,"file" if app.plate is not None else "remove")
        for key,text in [("remove","투명하게 제거"),("keep","원래 배경 고정 · 가린 곳 채우기"),("file","다른 배경 이미지 선택")]:
            radio=tk.Radiobutton(right,text=text,value=key,variable=self.mode,command=self.mode_changed,
                anchor="w",bg=T.PANEL,fg=T.FG,activebackground=T.PANEL,activeforeground=T.ACC,
                selectcolor=T.BG,font=("맑은 고딕",-13))
            radio.pack(fill="x")
            self.radios.append(radio)
        r=row(right,5)
        button(r,"자동 분리",lambda:self.run("mask"),True).pack(side="left",fill="x",expand=True)
        button(r,"원본으로",self.reset).pack(side="right",padx=(5,0))
        label(right,"02    경계와 소품",T.FG,True).pack(fill="x",pady=(9,4))
        tools=row(right)
        self.buttons=[]
        for k,text in [(1,"복원"),(2,"지우기"),(3,"모자 보호")]:
            b=button(tools,text,lambda n=k:self.choose(n))
            b.config(padx=6)
            b.pack(side="left",fill="x",expand=True,padx=2)
            self.buttons.append(b)
        self.width=tk.Scale(right,from_=2,to=110,orient="horizontal",label="브러시 크기",bg=T.PANEL,
            fg=T.FG,highlightthickness=0,troughcolor=T.SOFT,activebackground=T.ACC)
        self.width.set(24)
        self.width.pack(fill="x")
        button(right,"↶   한 단계 취소    Ctrl+Z",self.undo).pack(fill="x",pady=5)
        self.guard=tk.BooleanVar(win,False)
        self.check=tk.BooleanVar(win,False)
        for var,text in [(self.guard,"모자 · 머리 장식 원본 색 유지"),(self.check,"분리 후 파츠 확인하고 리깅")]:
            tk.Checkbutton(right,variable=var,text=text,bg=T.PANEL,fg=T.FG,anchor="w",selectcolor=T.BG,
                activebackground=T.PANEL,activeforeground=T.ACC,font=("맑은 고딕",-13)).pack(fill="x")
        self.hint=label(right,"",T.DIM)
        self.hint.config(wraplength=275,justify="left")
        self.hint.pack(fill="x",pady=5)
        self.choose(1)
        self.accept_btn=button(right,"이대로 AI 제작",self.accept,True)
        self.accept_btn.pack(side="bottom",fill="x",pady=4)
        if len(app.parts)>1:
            button(right,"기존 파츠에 배경만 적용",self.apply_only).pack(side="bottom",fill="x",pady=3)
        button(right,"캐릭터만 PNG 저장",self.export).pack(side="bottom",fill="x")
        transparent=self.alpha.histogram()[0]>.01*app.size[0]*app.size[1]
        self.say("기존 투명 영역을 유지합니다. 필요하면 경계를 다듬으세요." if transparent else
                 "자동 분리 후 잘못 잘린 부분을 칠하세요. 다시 자동 분리를 누르면 표시한 부분을 기준으로 계산합니다.")
        if not transparent and len(app.parts)==1:
            win.after(170,lambda:self.run("mask") if win.winfo_exists() and not self.history else None)

    def say(self,text):
        self.note.config(text=text)

    def close(self):
        if not self.busy:
            self.win.destroy()
            self.temp.cleanup()

    def choose(self,k):
        self.tool=k
        for i,b in enumerate(self.buttons,1):
            b.config(bg=T.SELECT if i==k else T.SOFT,fg=T.ACC if i==k else T.FG)
        self.hint.config(text={1:"빠진 머리카락이나 옷을 칠해 복원하세요.",
            2:"캐릭터에 붙어 있는 배경을 지우세요.",
            3:"모자나 소품의 보이는 면을 칠하세요. 표시한 부분은 맨 위에 별도 파츠로 추가됩니다."}[k])

    def apply_only(self):
        if self.busy:
            return
        if self.mode.get()=="keep":
            self.say("분리된 파츠에는 별도 배경 이미지를 선택하세요. 원래 배경 복원은 원본 그림에서 진행하세요.")
            return
        if self.mask.getextrema()!=(255,255) or self.marks.getbbox():
            self.say("배경만 적용할 때는 브러시 편집이 반영되지 않습니다. 원본으로 돌아간 뒤 적용하세요.")
            return
        app=self.app
        app.plate=self.plate if self.mode.get()=="file" else None
        app.plate_cache=None
        app.dirty=True
        self.close()
        app.draw()
        app.note("고정 배경을 변경했어요. Ctrl+S로 프로젝트에 저장하세요.")

    def invalidate_plate(self):
        if self.generated:
            self.generated=False
            self.plate=None
            if self.mode.get()=="file":
                self.mode.set("keep")
                self.accept_btn.config(text="배경 채우기 미리보기")

    def mode_changed(self):
        if self.busy:
            return
        if self.mode.get()=="file":
            path=fd.askopenfilename(parent=self.win,title="고정 배경",filetypes=[("이미지","*.png *.jpg *.jpeg *.webp")])
            if path:
                with Image.open(path) as im:
                    self.plate=ImageOps.fit(im.convert("RGBA"),self.original.size)
                    self.generated=False
            if self.plate is None:
                self.mode.set("remove")
        self.accept_btn.config(text="배경 채우기 미리보기" if self.mode.get()=="keep" else "이대로 AI 제작")
        self.say("가려진 곳은 주변 색으로 채웁니다. 복잡한 그림은 별도 배경을 권장합니다." if self.mode.get()=="keep" else "체크 무늬는 투명 영역입니다.")
        self.draw()

    def foreground(self):
        fg=self.original.copy()
        fg.putalpha(ImageChops.multiply(self.alpha,self.mask))
        return fg

    def draw(self,event=None):
        w,h=self.view.winfo_width(),self.view.winfo_height()
        if min(w,h)<5:
            return
        self.scale=min(w/self.original.width,h/self.original.height)
        size=tuple(max(1,round(v*self.scale)) for v in self.original.size)
        self.x,self.y=(w-size[0])//2,(h-size[1])//2
        im=self.foreground().resize(size,Image.Resampling.BILINEAR)
        back=Image.new("RGBA",size,T.SOFT)
        brush=ImageDraw.Draw(back)
        for y in range(0,size[1],18):
            for x in range(18*((y//18)%2),size[0],36):
                brush.rectangle((x,y,x+17,y+17),fill=T.HOVER)
        if self.mode.get()=="file" and self.plate is not None:
            back.alpha_composite(self.plate.resize(size))
        back.alpha_composite(im)
        tint=self.marks.point(lambda x:100 if x==3 else 0).resize(size)
        back.paste(T.ACC,(0,0,*size),tint)
        self.photo=ImageTk.PhotoImage(back)
        self.view.delete("all")
        self.view.create_image(self.x,self.y,anchor="nw",image=self.photo)

    def remember(self):
        self.invalidate_plate()
        self.history.append((self.mask.copy(),self.marks.copy()))
        self.history=self.history[-max(1,min(14,48000000//(self.mask.width*self.mask.height))):]

    def undo(self,event=None):
        if self.history and not self.busy:
            self.invalidate_plate()
            self.mask,self.marks=self.history.pop()
            self.draw()

    def reset(self):
        if self.busy:
            return
        self.remember()
        self.mask.paste(255,(0,0,*self.mask.size))
        self.marks.paste(0,(0,0,*self.mask.size))
        self.draw()

    def begin(self,e):
        if self.busy:
            return
        self.remember()
        self.last=(e.x,e.y)
        self.paint(e)

    def paint(self,e):
        if self.busy or not hasattr(self,"last"):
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

    def run(self,task):
        if self.busy:
            return
        exe=engine.PY if engine.PY.is_file() else Path(self.app.configs.get("python",""))
        if not exe.is_file():
            self.say("자동 분리에는 설정 → AI 설치가 필요합니다. 브러시로 직접 지울 수도 있어요.")
            return
        if not (self.path/"source.png").exists():
            self.original.save(self.path/"source.png")
        self.marks.save(self.path/"marks.png")
        self.foreground().getchannel("A").save(self.path/"mask.png")
        self.busy=True
        for radio in self.radios:
            radio.config(state="disabled")
        self.say("배경을 계산하고 있어요…")
        try:
            proc=subprocess.Popen([exe,Path(__file__).with_name("matte.py"),self.path,task],creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            self.busy=False
            for radio in self.radios:
                radio.config(state="normal")
            self.say("AI 환경의 Python 실행 경로를 확인해 주세요.")
            return
        def wait():
            if proc.poll() is None:
                self.win.after(100,wait)
                return
            self.busy=False
            for radio in self.radios:
                radio.config(state="normal")
            if proc.returncode:
                self.say("분리 실패 · 캐릭터와 배경을 각각 표시하거나 AI 환경의 OpenCV 설치를 확인하세요.")
                return
            if task=="plate":
                with Image.open(self.path/"plate.png") as im:
                    self.plate=im.convert("RGBA")
                self.generated=True
                self.mode.set("file")
                self.accept_btn.config(text="이대로 AI 제작")
                self.draw()
                self.say("고정 배경을 합성했습니다. 확인 후 ‘이대로 AI 제작’을 다시 누르세요.")
                return
            self.remember()
            with Image.open(self.path/"auto.png") as im:
                self.mask=im.convert("L")
            self.mask.paste(255,mask=self.marks.point(lambda x:255 if x in (1,3) else 0))
            self.mask.paste(0,mask=self.marks.point(lambda x:255 if x==2 else 0))
            self.draw()
            self.say("경계를 확인하세요. 복원과 지우기로 직접 고치거나, 표시 후 자동 분리를 다시 누르세요.")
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
        if self.mode.get()=="keep":
            if self.alpha.histogram()[0]>.01*self.alpha.width*self.alpha.height:
                self.say("투명한 원본에는 복구할 배경이 없어요. 다른 배경 이미지를 선택하세요.")
                return
            self.run("plate")
            return
        if not self.app.managed and not self.app.custom:
            self.say("왼쪽 아래 설정 → AI 설치에서 먼저 엔진을 설치하세요. 현재 결과는 PNG로 저장할 수 있습니다.")
            return
        import rigging
        if not rigging.ready() and not (self.guard.get() or self.check.get() or self.marks.histogram()[3]):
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
        plate=self.plate if self.mode.get()=="file" else None
        pause=self.check.get() or hat is not None
        self.close()
        self.app.start_separation(fg,plate,hat,pause)
