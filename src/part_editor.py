# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Non-destructive selection until Apply. Masks use source layer pixel coordinates."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import tkinter as tk
from PIL import Image, ImageChops, ImageDraw, ImageTk

import engine
import layers
import segment
import themes as T
from workspace import button, label, row, FONT


def trim(part,im):
    box=im.getchannel("A").getbbox()
    if box is None:
        return None
    return layers.Part(part.name,im.crop(box),part.x+box[0],part.y+box[1],part.visible,part.opacity)


def transfer(parts,index,mask,target,name):
    src=parts[index]
    if target==index:
        raise ValueError("현재 파츠와 다른 대상을 선택하세요.")
    mask=mask.point(lambda a:255 if a>=128 else 0)
    empty=Image.new("RGBA",src.image.size)
    cut=trim(src,Image.composite(src.image,empty,mask))
    if cut is None:
        raise ValueError("선택 영역에 보이는 픽셀이 없습니다.")
    remain=trim(src,Image.composite(empty,src.image,mask))
    result=list(parts)
    if target is None:
        if not name.strip():
            raise ValueError("새 파츠 이름을 입력하세요.")
        cut.name=name.strip()[:120]
        target=len(result)
        result.append(cut)
    else:
        dest=parts[target]
        # Retain stacking order and bake each part's own opacity once.
        if not src.visible or not dest.visible or not src.opacity or not dest.opacity:
            raise ValueError("이동할 파츠와 대상 파츠를 모두 표시하세요.")
        pair=[cut,dest] if index<target else [dest,cut]
        merged,_=merge_parts(pair,int(index<target),[0,1])
        result[target]=merged[0]
    if remain is None:
        result.pop(index)
        target-=int(target>index)
    else:
        result[index]=remain
    return result,target


class Editor:
    def __init__(self,app):
        self.app=app
        self.part=app.part
        self.image=self.part.image
        self.version=app.version
        self.mask=Image.new("L",self.image.size)
        self.alpha=self.image.getchannel("A").point(lambda v:255 if v else 0)
        self.points=[]
        self.options=[]
        self.stack=[]
        self.proc=None
        self.pending=False
        self.temp=tempfile.TemporaryDirectory()
        self.folder=Path(self.temp.name)
        win=self.win=tk.Toplevel(app,bg=T.BG)
        win.title("영역 재분리 · 파츠 이동")
        win.geometry(f"{min(1080,win.winfo_screenwidth()-40)}x{min(760,win.winfo_screenheight()-75)}")
        win.minsize(810,610)
        win.transient(app)
        win.protocol("WM_DELETE_WINDOW",self.close)
        win.bind("<Escape>",lambda e:self.close())
        win.bind("<Control-z>",lambda e:self.undo())
        win.grab_set()
        side=tk.Frame(win,bg=T.PANEL,width=315,padx=15,pady=12)
        side.pack(side="right",fill="y")
        side.pack_propagate(False)
        self.status=label(win,"",T.DIM)
        self.status.config(wraplength=455,justify="left")
        self.status.pack(side="bottom",fill="x",padx=14,pady=10)
        self.canvas=c=tk.Canvas(win,bg=T.STAGE,highlightthickness=0,cursor="crosshair")
        c.pack(fill="both",expand=True,padx=10,pady=10)
        c.bind("<Configure>",self.draw)
        c.bind("<Button-1>",self.begin)
        c.bind("<B1-Motion>",self.drag)
        c.bind("<ButtonRelease-1>",self.end)
        c.bind("<Button-3>",lambda e:self.click(e,0))
        label(side,"01    "+self.part.name[:21],T.FG,True).pack(fill="x")
        label(side,"선택한 파츠만 확대해서 표시합니다.",T.DIM).pack(fill="x",pady=(3,8))
        bar=row(side)
        self.modes=[]
        for k,title in enumerate(["SAM 클릭","올가미","추가","빼기"]):
            b=button(bar,title,lambda i=k:self.mode(i))
            b.config(padx=4,pady=5)
            b.pack(side="left",expand=True,fill="x",padx=1)
            self.modes.append(b)
        self.width=tk.Scale(side,from_=2,to=90,orient="horizontal",label="브러시 크기",bg=T.PANEL,
            fg=T.FG,highlightthickness=0,troughcolor=T.SOFT,activebackground=T.ACC)
        self.width.set(18)
        self.width.pack(fill="x")
        self.action=button(side,"선택 영역만 SAM 재분리",self.refine)
        self.action.pack(fill="x",pady=5)
        self.candidates=row(side)
        alt=row(side,4)
        for title,fn in [("↶ 취소",self.undo),("초기화",self.clear)]:
            button(alt,title,fn).pack(side="left",expand=True,fill="x",padx=1)
        label(side,"02    선택 영역 보내기",T.FG,True).pack(fill="x",pady=(9,5))
        self.targets={"＋ 새 파츠":None}
        for i,p in reversed(list(enumerate(app.parts))):
            if i!=app.idx:
                self.targets[f"{i+1}   {p.name[:23]}"]=i
        self.dest=tk.StringVar(win,next((k for k,v in self.targets.items() if v is not None and app.parts[v].name.lower()=="headwear"),"＋ 새 파츠"))
        menu=tk.Menubutton(side,textvariable=self.dest,bg=T.SOFT,fg=T.FG,anchor="w",relief="flat",
                           indicatoron=True,font=FONT,padx=10,pady=6,cursor="hand2")
        opts=tk.Menu(menu,tearoff=False,bg=T.PANEL,fg=T.FG,activebackground=T.ACC,activeforeground=T.BG)
        for name in self.targets:
            opts.add_radiobutton(label=name,value=name,variable=self.dest,command=self.destination)
        menu.config(menu=opts)
        menu.pack(fill="x")
        self.name=tk.StringVar(win,"headwear" if self.part.name.lower()=="topwear" else "detail")
        self.entry=tk.Entry(side,textvariable=self.name,bg=T.BG,fg=T.FG,insertbackground=T.ACC,
                            font=FONT,relief="flat",bd=6,disabledbackground=T.SOFT,disabledforeground=T.DIM)
        self.entry.pack(fill="x",pady=4)
        self.description=label(side,"",T.DIM)
        self.description.config(wraplength=274,justify="left")
        self.description.pack(fill="x")
        self.destination()
        self.apply_btn=button(side,"선택한 픽셀 이동",self.apply,True)
        self.apply_btn.pack(side="bottom",fill="x",pady=5)
        button(side,"닫기",self.close).pack(side="bottom",fill="x")
        self.mode(0 if segment.ready() and engine.PY.is_file() else 1)
        self.update_action()

    def destination(self):
        new=self.targets[self.dest.get()] is None
        self.entry.config(state="normal" if new else "disabled")
        self.description.config(text="이름을 입력하세요. 새 파츠는 맨 위에 놓입니다." if new else
            "대상 위에 합치며 대상의 불투명도와 표시 상태를 따릅니다.")

    def say(self,text):
        self.status.config(text=text)

    def mode(self,k):
        if self.pending:
            return
        self.tool=k
        for i,b in enumerate(self.modes):
            b.config(bg=T.SELECT if i==k else T.SOFT,fg=T.ACC if i==k else T.FG)
        self.say(["왼쪽 클릭은 포함, 오른쪽 클릭은 제외합니다. 여러 점으로 범위를 좁히세요.",
                  "영역을 둘러 그리면 선택에 추가됩니다. 선택 영역만 SAM으로 다시 나눌 수 있습니다.",
                  "선택할 부분을 칠하세요.","선택에서 빼고 싶은 부분을 칠하세요."][k])

    def update_action(self):
        self.action.config(text="선택 영역만 SAM 재분리" if segment.ready() else "SAM 2.1 Tiny 설치 · 156 MB")

    def draw(self,event=None):
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        if min(w,h)<5:
            return
        self.scale=min(w/self.image.width,h/self.image.height)
        size=tuple(max(1,round(v*self.scale)) for v in self.image.size)
        self.x,self.y=(w-size[0])//2,(h-size[1])//2
        im=self.image.resize(size,Image.Resampling.BILINEAR)
        overlay=Image.new("RGBA",size,T.ACC)
        overlay.putalpha(self.mask.resize(size).point(lambda v:v*0.55))
        im.alpha_composite(overlay)
        self.photo=ImageTk.PhotoImage(im)
        self.canvas.delete("all")
        self.canvas.create_image(self.x,self.y,anchor="nw",image=self.photo)
        for x,y,kind in self.points:
            a,b=self.x+x*self.scale,self.y+y*self.scale
            self.canvas.create_oval(a-5,b-5,a+5,b+5,fill=T.MINT if kind else "#ff6680",outline=T.BG,width=2)

    def point(self,e):
        return int((e.x-self.x)/self.scale),int((e.y-self.y)/self.scale)

    def remember(self):
        self.stack.append((self.mask.copy(),self.points.copy()))
        self.stack=self.stack[-max(1,min(16,48000000//(self.image.width*self.image.height))):]

    def undo(self):
        if self.stack and not self.pending:
            self.mask,self.points=self.stack.pop()
            self.reset_options()
            self.draw()

    def clear(self):
        if not self.pending:
            self.remember()
            self.mask=Image.new("L",self.image.size)
            self.points=[]
            self.reset_options()
            self.draw()

    def reset_options(self):
        self.options=[]
        for child in self.candidates.winfo_children():
            child.destroy()

    def begin(self,e):
        if self.pending:
            return
        if self.tool==0:
            self.click(e,1)
            return
        self.remember()
        self.points=[]
        self.reset_options()
        self.stroke=[self.point(e)]
        self.drag(e)

    def drag(self,e):
        if self.pending or not getattr(self,"stroke",None):
            return
        p=self.point(e)
        prev=self.stroke[-1]
        self.stroke.append(p)
        w=self.width.get()
        if self.tool!=1:
            draw=ImageDraw.Draw(self.mask)
            radius=w/self.scale/2
            value=255 if self.tool==2 else 0
            draw.line([prev,p],fill=value,width=max(1,round(radius*2)))
            for x,y in (prev,p):
                draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=value)
        self.canvas.create_line(self.x+prev[0]*self.scale,self.y+prev[1]*self.scale,e.x,e.y,
            fill=T.ACC if self.tool!=3 else "#ff6680",width=2 if self.tool==1 else w,capstyle="round")

    def end(self,e):
        if not getattr(self,"stroke",None):
            return
        if self.tool==1 and len(self.stroke)>=3:
            ImageDraw.Draw(self.mask).polygon(self.stroke,fill=255)
        self.stroke=[]
        self.mask=ImageChops.darker(self.mask,self.alpha)
        self.draw()

    def click(self,e,kind):
        if self.pending or self.tool!=0:
            return
        x,y=self.point(e)
        if not (0<=x<self.image.width and 0<=y<self.image.height):
            return
        if not self.points and not kind:
            self.say("먼저 포함할 부분을 왼쪽으로 클릭하세요.")
            return
        if self.ensure():
            self.remember()
            self.points.append((x,y,kind))
            self.request(None)

    def ensure(self):
        if not engine.PY.is_file():
            self.say("설정 → AI 설치에서 전용 Python을 준비하세요. 올가미와 브러시는 바로 사용 가능합니다.")
            return False
        if not segment.ready():
            self.say("SAM 설치 버튼을 누르세요. 최초 다운로드에만 인터넷이 필요합니다.")
            return False
        return True

    def refine(self):
        if self.pending:
            return
        if not segment.ready():
            self.pending=True
            self.say("SAM 2.1 Tiny를 다운로드하고 파일을 확인합니다…")
            from concurrent.futures import ThreadPoolExecutor
            pool=ThreadPoolExecutor(1)
            task=pool.submit(segment.install)
            pool.shutdown(wait=False)
            def done():
                if not task.done():
                    self.win.after(150,done)
                    return
                self.pending=False
                self.update_action()
                self.say("SAM 설치 실패 · 인터넷 연결을 확인하세요." if task.exception() else "설치 완료 · SAM 클릭을 선택하세요.")
            done()
            return
        box=self.mask.getbbox()
        if box is None:
            self.say("먼저 올가미나 브러시로 재분리할 범위를 선택하세요.")
        elif self.ensure():
            self.remember()
            self.points=[]
            self.request(box)

    def request(self,box):
        self.pending=True
        self.reset_options()
        self.say("SAM이 영역을 찾고 있어요. 첫 선택은 모델을 불러오는 시간이 필요합니다.")
        marker=self.folder/"done"
        marker.unlink(missing_ok=True)
        try:
            if self.proc is None or self.proc.poll() is not None:
                self.image.save(self.folder/"source.png")
                log=segment.MODEL/"last-run.log"
                with log.open("wb") as stream:
                    self.proc=subprocess.Popen([engine.PY,"-X","utf8",segment.__file__,self.folder],
                        stdin=subprocess.PIPE,stdout=stream,stderr=stream,creationflags=subprocess.CREATE_NO_WINDOW)
            bounds=(0,0,*self.image.size)
            if box:
                l,t,r,b=box
                pad=max(10,max(r-l,b-t)//6)
                bounds=(max(0,l-pad),max(0,t-pad),min(r+pad,self.image.width),min(b+pad,self.image.height))
            self.proc.stdin.write((json.dumps(dict(points=self.points,box=box,bounds=bounds))+"\n").encode())
            self.proc.stdin.flush()
        except OSError:
            self.pending=False
            self.say("SAM을 실행할 수 없습니다. AI 설치 상태를 확인하세요.")
            return
        def poll():
            if not marker.exists() and self.proc.poll() is None:
                self.win.after(100,poll)
                return
            self.pending=False
            if not marker.exists():
                self.say("SAM 실행 실패 · sam2.1-tiny/last-run.log를 확인하세요. 올가미도 사용할 수 있습니다.")
                return
            limit=self.mask if box else self.alpha
            for i in range(3):
                path=self.folder/f"mask-{i}.png"
                if path.exists():
                    with Image.open(path) as im:
                        candidate=ImageChops.darker(im.convert("L"),limit)
                    if candidate.getbbox():
                        self.options.append(candidate)
            if not self.options:
                self.say("분리된 영역이 없습니다. 다른 위치를 선택하세요.")
                return
            for i in range(len(self.options)):
                button(self.candidates,f"후보 {i+1}",lambda n=i:self.select(n)).pack(side="left",expand=True,fill="x",padx=1)
            self.select(0)
            self.say("후보를 고른 뒤 추가·빼기로 경계를 다듬거나 대상 파츠로 옮기세요.")
        poll()

    def select(self,index):
        self.mask=self.options[index].copy()
        for i,b in enumerate(self.candidates.winfo_children()):
            b.config(bg=T.SELECT if i==index else T.SOFT,fg=T.ACC if i==index else T.FG)
        self.draw()

    def apply(self):
        if self.pending or self.app.version!=self.version:
            return
        if not self.mask.getbbox():
            self.say("먼저 옮길 영역을 선택하세요.")
            return
        try:
            parts,index=transfer(self.app.parts,self.app.idx,self.mask,self.targets[self.dest.get()],self.name.get())
        except ValueError as err:
            self.say(str(err))
            return
        self.app.record()
        self.app.parts,self.app.idx=parts,index
        self.app.dirty=True
        self.close()
        self.app.refresh()
        self.app.note("픽셀 이동 완료 · Ctrl+Z로 되돌리거나 모션을 선택해 다시 리깅하세요.")

    def close(self):
        if self.proc is not None:
            if self.proc.poll() is None:
                self.proc.terminate()
                self.proc.wait()
            try:
                self.proc.stdin.close()
            except OSError:
                pass
        self.win.destroy()
        self.temp.cleanup()


def merge_parts(parts,base,indices,reference=None):
    """Composite in stack order in local coordinates, including off-canvas pixels."""
    chosen=set(indices)|{base}
    group=[part for i,part in enumerate(parts) if i in chosen]
    if len(group)<2:
        raise ValueError("합칠 파츠를 한 개 이상 선택하세요.")
    if any(not p.visible or not p.opacity for p in group):
        raise ValueError("숨겨진 파츠는 먼저 표시한 뒤 합치세요.")
    x=min(p.x for p in group)
    y=min(p.y for p in group)
    w=max(p.x+p.image.width for p in group)-x
    h=max(p.y+p.image.height for p in group)-y
    if w*h>64000000:
        raise ValueError("선택 영역이 너무 큽니다. 파츠 위치를 확인하세요.")
    local=[layers.Part(p.name,p.image,p.x-x,p.y-y,True,p.opacity) for p in group]
    merged=layers.render((w,h),local)
    if reference is not None:
        # Restore only visible opaque pixels. Keep underpainting for motion.
        box=(x,y,x+w,y+h)
        source=reference.crop(box)
        alpha=merged.getchannel("A")
        mask=ImageChops.darker(alpha,source.getchannel("A"))
        for i,p in enumerate(parts):
            if i>base and i not in chosen and p.visible and p.opacity:
                cover=Image.new("L",(w,h))
                cover.paste(p.image.getchannel("A"),(p.x-x,p.y-y))
                mask=ImageChops.subtract(mask,cover)
        merged=Image.composite(source,merged,mask.point(lambda a:255 if a>=240 else 0))
        merged.putalpha(alpha)
    result=trim(layers.Part(parts[base].name,merged,x,y),merged)
    if result is None:
        raise ValueError("합칠 픽셀이 없습니다.")
    result.opacity=255
    kept=[p for i,p in enumerate(parts) if i not in chosen]
    pos=base-sum(i<base for i in chosen)
    kept.insert(pos,result)
    return kept,pos


def merge_reference(app):
    import motion
    for folder in dict.fromkeys((getattr(app,"completed",None),app.folder)):
        if not folder:
            continue
        folder=Path(folder)
        src=folder/"input/src_img.png"
        if not src.is_file():
            continue
        for path in (folder/"character.lms",folder/"character.psd"):
            if not path.is_file():
                continue
            try:
                if motion.signature(*layers.read(path))!=motion.signature(app.size,app.parts):
                    continue
                with Image.open(src) as im:
                    if im.size==app.size:
                        return im.convert("RGBA")
            except (OSError,ValueError):
                continue
    return None


def open_merge(app):
    if app.job or app.saving:
        app.note("작업이 끝난 뒤 합칠 수 있어요.")
        return
    if len(app.parts)<2 or not app.part.visible or not app.part.opacity:
        app.note("보이는 파츠가 두 개 이상 필요해요. 기준 파츠의 눈 아이콘과 불투명도를 확인하세요.")
        return
    base=app.idx
    win=tk.Toplevel(app,bg=T.BG,padx=16,pady=14)
    win.title("파츠 합치기")
    win.transient(app)
    win.geometry("730x520")
    win.minsize(660,460)
    win.grab_set()
    win.bind("<Escape>",lambda e:win.destroy())
    label(win,"파츠 합치기   /   "+app.part.name[:40],T.FG,True).pack(fill="x")
    label(win,"기준 파츠의 이름과 순서를 유지합니다. 합친 파츠는 함께 움직입니다.",T.DIM).pack(fill="x",pady=(2,10))
    actions=row(win)
    actions.pack_configure(side="bottom",pady=(10,0))
    note=label(win,"",T.DIM)
    note.pack(side="bottom",fill="x",pady=(7,0))
    side=tk.Frame(win,bg=T.PANEL,width=240)
    side.pack(side="left",fill="y",padx=(0,12))
    side.pack_propagate(False)
    scroll=tk.Scrollbar(side)
    scroll.pack(side="right",fill="y")
    choices=tk.Canvas(side,bg=T.PANEL,highlightthickness=0,yscrollcommand=scroll.set,yscrollincrement=34)
    choices.pack(fill="both",expand=True)
    scroll.config(command=choices.yview)
    view=tk.Canvas(win,bg=T.STAGE,highlightthickness=0)
    view.pack(fill="both",expand=True)
    selected={base}
    reference=merge_reference(app)
    restore=tk.BooleanVar(win,False)
    solo=tk.BooleanVar(win,True)
    pending=None
    def refresh(event=None):
        nonlocal pending
        pending=None
        apply.config(state="disabled")
        try:
            pending=merge_parts(app.parts,base,selected,reference if restore.get() else None)
        except ValueError as exc:
            note.config(text=str(exc))
        parts,index=pending or (app.parts,base)
        if pending:
            apply.config(state="normal",text=f"{len(selected)}개 합치기")
            intervening=max(selected)-min(selected)+1>len(selected)
            msg="중간에 다른 파츠가 있어 겹치는 순서가 달라질 수 있어요. 전체 모습도 확인하세요." if intervening else "현재 불투명도를 반영합니다. 합친 뒤 Ctrl+Z로 되돌릴 수 있어요."
            if len(parts)==1:
                msg="한 장으로 합치면 리깅 전에 파츠를 다시 분리해야 합니다."
            note.config(text=msg)
        w,h=max(1,view.winfo_width()-20),max(1,view.winfo_height()-20)
        if solo.get():
            part=parts[index]
            im=part.image.copy()
            if part.opacity!=255:
                im.putalpha(im.getchannel("A").point(lambda a:a*part.opacity//255))
        else:
            im=layers.render(app.size,parts)
        factor=min(w/im.width,h/im.height,4)
        im=im.resize((max(1,round(im.width*factor)),max(1,round(im.height*factor))),Image.Resampling.LANCZOS)
        view.photo=ImageTk.PhotoImage(im)
        view.delete("all")
        view.create_image(w//2+10,h//2+10,image=view.photo)
        choices.delete("all")
        for n,i in enumerate(reversed(range(len(app.parts)))):
            p=app.parts[i]
            enabled=p.visible and p.opacity
            y=n*34
            if i in selected:
                choices.create_rectangle(0,y,260,y+33,fill=T.SELECT,outline="")
            mark="기준" if i==base else "✓" if i in selected else "□" if enabled else "숨김"
            choices.create_text(20,y+17,text=mark,fill=T.ACC if i in selected else T.DIM)
            choices.create_text(44,y+17,text=p.name[:21],anchor="w",fill=T.FG if enabled else T.DIM,font=FONT)

    def toggle(e):
        i=len(app.parts)-1-int(choices.canvasy(e.y)//34)
        if i in range(len(app.parts)) and i!=base and app.parts[i].visible and app.parts[i].opacity:
            selected.symmetric_difference_update({i})
            refresh()

    def commit():
        if not pending:
            return
        app.record()
        app.parts,app.idx=pending
        app.dirty=True
        win.destroy()
        app.refresh()
        app.note("파츠 합치기 완료 · Ctrl+Z로 되돌릴 수 있어요. 모션 사용 시 다시 리깅하세요.")

    choices.config(scrollregion=(0,0,220,34*len(app.parts)))
    choices.bind("<Button-1>",toggle)
    choices.bind("<MouseWheel>",lambda e:choices.yview_scroll(-1 if e.delta>0 else 1,"units"))
    choices.yview_moveto(max(0,len(app.parts)-base-4)/len(app.parts))
    for name,var in [("선택만 보기",solo),("원본 색 복원",restore)]:
        if var is restore and reference is None:
            continue
        tk.Checkbutton(actions,text=name,variable=var,command=refresh,bg=T.BG,fg=T.FG,
            activebackground=T.BG,activeforeground=T.ACC,selectcolor=T.PANEL,font=FONT).pack(side="left")
    apply=button(actions,"합치기",commit,True)
    apply.pack(side="right")
    button(actions,"취소",win.destroy).pack(side="right",padx=8)
    view.bind("<Configure>",refresh)
    refresh()



def open_editor(app):
    if app.job:
        app.note("진행 중인 작업이 끝나면 파츠를 선택하세요.")
        return
    if app.frames:
        app.edit_view()
    Editor(app)
