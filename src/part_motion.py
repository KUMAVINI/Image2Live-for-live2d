# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Looping motion from fixed and moving parts. The window previews it, a worker saves it."""
from itertools import groupby
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageFilter

import layers

FPS=20
GROUPS=4
KINDS={"sway":"살랑살랑","turn":"회전","bob":"위아래 이동","side":"좌우 이동","breathe":"숨쉬기","shake":"떨림"}
HAIR={"front hair","back hair","headwear detail","earwear"}
HEAD={"face","ears","eyewhite","irides","eyelash","eyebrow","nose","mouth","eyewear","headwear","hood back",
      "얼굴","입","코","눈썹","속눈썹"}
BODY={"topwear","handwear","neckwear","neck"}
LIMITS=dict(strength=(0,100),cycles=(1,8),delay=(0,95),soft=(0,100))


def settings(count):
    """Every part starts fixed. Group 0 is fixed, 1 to GROUPS are motions."""
    return dict(seconds=3.,assign=[0]*count,
                groups=[dict(kind="sway",strength=40,cycles=1,delay=0,soft=50,pivot=None,follow=0) for _ in range(GROUPS)])


def recommend(names):
    cfg=settings(len(names))
    keys=[n.strip().lower() for n in names]
    # A See-through result may number its parts or name the side.
    def find(key):
        return next((i for i,known in ((2,HAIR),(1,HEAD),(3,BODY)) if any(key==k or key.startswith(k+" ") for k in known)),0)
    cfg["assign"]=[find(k) for k in keys]
    head,hair,body,_=cfg["groups"]
    head.update(kind="turn",strength=22,soft=60,follow=3)
    hair.update(kind="sway",strength=35,delay=85,follow=1)
    body.update(kind="breathe",strength=30,delay=10)
    return cfg


def check(cfg,count):
    """Return a clean copy. Raises ValueError for a damaged or foreign file."""
    def number(value,low,high):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not low<=value<=high:
            raise ValueError("모션 설정 값이 올바르지 않습니다.")
        return value
    try:
        result=dict(seconds=float(number(cfg["seconds"],.5,20)),assign=[int(number(v,0,GROUPS)) for v in cfg["assign"]],groups=[])
        for g in cfg["groups"]:
            pivot=g["pivot"]
            if g["kind"] not in KINDS:
                raise ValueError("알 수 없는 움직임입니다.")
            result["groups"].append(dict({k:int(number(g[k],*v)) for k,v in LIMITS.items()},kind=g["kind"],
                follow=int(number(g["follow"],0,GROUPS)),pivot=None if pivot is None else [float(number(v,-1e5,1e5)) for v in pivot]))
            if pivot is not None and len(pivot)!=2:
                raise ValueError("중심 위치가 올바르지 않습니다.")
    except (KeyError,TypeError) as exc:
        raise ValueError("파츠 모션 설정 파일이 아닙니다.") from exc
    if len(result["assign"])!=count or len(result["groups"])!=GROUPS:
        raise ValueError("파츠 구성이 다른 모션 설정입니다.")
    for i in range(1,GROUPS+1):
        chain(result,i)
    return result


def match(saved,names):
    """Carry the choices over to the current part list. New parts stay fixed."""
    left={}
    for name,value in zip(saved["names"],saved["cfg"]["assign"]):
        left.setdefault(name,[]).append(value)
    assign=[left[n].pop(0) if left.get(n) else 0 for n in names]
    return check(dict(saved["cfg"],assign=assign),len(names))


def chain(cfg,index):
    """A group and the groups it rides on."""
    result=[]
    while index:
        if index in result:
            raise ValueError("따라갈 움직임이 서로 맞물려 있습니다.")
        result.append(index)
        index=cfg["groups"][index-1]["follow"]
    return result


def smooth(v):
    v=np.clip(v,0.,1.)
    return v*v*(3-2*v)


def auto_pivot(mask,others,names):
    """The joint, in mask pixels. Hair hangs, a head sits on its neck, the rest turns where it touches."""
    ys,xs=np.nonzero(mask)
    if not len(xs):
        return mask.shape[1]/2,mask.shape[0]/2
    top,bottom=ys.min(),ys.max()+1
    middle=(xs.min()+xs.max()+1)/2
    keys={n.strip().lower() for n in names}
    if keys & {"face","얼굴"}:
        return middle,float(bottom)
    if not keys & HAIR:
        near=np.asarray(Image.fromarray(others).convert("L").filter(ImageFilter.MaxFilter(3)))>0
        touch=mask & near
        if 0<touch.sum()<.35*len(xs):
            v,u=np.nonzero(touch)
            return float(u.mean()+.5),float(v.mean()+.5)
    return middle,float(top+(bottom-top)*.1)


class Scene:
    """Runs of neighbouring parts that share one motion, and the mesh that moves them.

    Every motion is a field over the whole canvas, so parts of one group never slide
    against each other. A field is linear in its sine and cosine. The Live2D model
    stores the same two values as parameters and repeats the preview exactly."""
    def __init__(self,size,parts,cfg,scale=1.,cache=None):
        self.cfg=cfg
        self.full=size
        self.scale=scale
        self.size=w,h=tuple(max(1,round(v*scale)) for v in size)
        step=max(4,math.ceil(max(w,h)/44))
        self.xs=np.linspace(0,w,math.ceil(w/step)+1).round().astype(int)
        self.ys=np.linspace(0,h,math.ceil(h/step)+1).round().astype(int)
        self.grid=np.stack(np.meshgrid(self.xs,self.ys),axis=-1).astype(float)
        used={}
        self.runs=[]
        shown=[(a,p) for a,p in zip(cfg["assign"],parts) if p.visible and p.opacity and p.image.getbbox()]
        for group,items in groupby(shown,key=lambda v:v[0]):
            run=[p for _,p in items]
            key=self.size,*((id(p.image),p.x,p.y,p.opacity) for p in run)
            image=(cache or {}).get(key)
            if image is None:
                image=layers.render(size,run)
                if image.size!=self.size:
                    image=image.resize(self.size,Image.Resampling.LANCZOS if cache is None else Image.Resampling.BILINEAR)
            used[key]=image
            if image.getbbox():
                self.runs.append((group,image,image.getbbox()))
        if cache is not None:
            cache.clear()
            cache.update(used)
        self.joints={}
        self.fields={}
        self.measure(shown)
        self.still=Image.new("RGBA",self.size)
        for _,image,_ in self.runs:
            self.still.alpha_composite(image)

    def measure(self,shown):
        small=min(1.,160/max(self.size))
        shape=tuple(max(1,round(v*small)) for v in self.size)
        masks={}
        for group,image,_ in self.runs:
            alpha=np.asarray(image.getchannel("A").resize(shape,Image.Resampling.BOX))>48
            masks[group]=masks.get(group,False)|alpha
        ratio=np.array(self.size)/shape
        x,y=self.grid[...,0],self.grid[...,1]
        for group,mask in masks.items():
            if not group:
                continue
            g=self.cfg["groups"][group-1]
            if g["pivot"]:
                px,py=(v*self.scale for v in g["pivot"])
            else:
                others=np.zeros_like(mask)
                for other,area in masks.items():
                    if other!=group:
                        others|=area
                px,py=np.array(auto_pivot(mask,others,[p.name for a,p in shown if a==group]))*ratio
            self.joints[group]=px/self.scale,py/self.scale
            vs,us=np.nonzero(mask)
            length=np.percentile(np.hypot((us+.5)*ratio[0]-px,(vs+.5)*ratio[1]-py),95) if len(us) else 1.
            length=max(float(length),4.)
            dx,dy=x-px,y-py
            far=np.hypot(dx,dy)/length
            # Motion fades in from the joint, so the part stays attached there.
            hold=smooth(far*100/g["soft"]) if g["soft"] else np.ones_like(far)
            amount=g["strength"]/100
            lag=np.zeros_like(far)
            if g["kind"]=="sway":
                bend=.34*amount*np.clip(far,0,1.3)
                field=np.stack((-dy*bend,dx*bend),-1)
                lag=1.1*np.clip(far,0,1.3)
            elif g["kind"]=="turn":
                field=np.stack((-dy,dx),-1)*(.3*amount*hold)[...,None]
            elif g["kind"]=="breathe":
                field=np.stack((dx*.35,dy),-1)*(.09*amount*hold)[...,None]
            else:
                far_out=length*amount*(.04 if g["kind"]=="shake" else .16)
                field=np.zeros_like(self.grid)
                field[...,1 if g["kind"]=="bob" else 0]=-far_out*hold
            self.fields[group]=field*np.cos(lag)[...,None],-field*np.sin(lag)[...,None]

    def wave(self,group,t):
        g=self.cfg["groups"][group-1]
        angle=2*math.pi*(g["cycles"]*(4 if g["kind"]=="shake" else 1)*t+g["delay"]/100)
        return math.sin(angle),math.cos(angle)

    def drivers(self,group):
        """(group, 0 for sine or 1 for cosine, field) for everything that moves this group."""
        return [(g,i,field) for g in chain(self.cfg,group) if g in self.fields
                for i,field in enumerate(self.fields[g]) if np.abs(field).max()>1e-6]

    def displacement(self,group,t):
        total=np.zeros_like(self.grid)
        for g,i,field in self.drivers(group):
            total+=field*self.wave(g,t)[i]
        return total

    def cells(self,box,pad=0):
        """Index range of the grid cells that cover a rectangle."""
        l,t,r,b=box
        def span(lines,low,high):
            first=max(0,int(np.searchsorted(lines,low-pad,"right"))-1)
            last=min(len(lines)-1,int(np.searchsorted(lines,high+pad,"left")))
            return min(first,len(lines)-2),max(last,first+1)
        return (*span(self.xs,l,r),*span(self.ys,t,b))

    def deform(self,image,box,delta,quality):
        """Model vertices move forward. Invert the same field to sample the picture."""
        grid,xs,ys=self.grid,self.xs,self.ys
        src=grid-delta
        for _ in range(4):
            x,y=src[...,0],src[...,1]
            i=np.clip(np.searchsorted(xs,x,"right")-1,0,len(xs)-2)
            j=np.clip(np.searchsorted(ys,y,"right")-1,0,len(ys)-2)
            u=np.clip((x-xs[i])/(xs[i+1]-xs[i]),0,1)[...,None]
            v=np.clip((y-ys[j])/(ys[j+1]-ys[j]),0,1)[...,None]
            src=grid-((delta[j,i]*(1-u)+delta[j,i+1]*u)*(1-v)+(delta[j+1,i]*(1-u)+delta[j+1,i+1]*u)*v)
        a,b,c,d=self.cells(box,math.ceil(np.abs(delta).max())+2)
        ox,oy=int(xs[a]),int(ys[c])
        # A border keeps the filter away from the picture edge.
        l,t,r,bottom=box[0]-2,box[1]-2,box[2]+2,box[3]+2
        source=image.crop((l,t,r,bottom))
        local=src-(l,t)
        tiles=[((int(xs[i])-ox,int(ys[j])-oy,int(xs[i+1])-ox,int(ys[j+1])-oy),
                local[[j,j+1,j+1,j],[i,i,i+1,i+1]].ravel().tolist()) for j in range(c,d) for i in range(a,b)]
        return source.transform((int(xs[b])-ox,int(ys[d])-oy),Image.Transform.MESH,tiles,quality),(ox,oy)

    def frame(self,t,quality=Image.Resampling.BILINEAR):
        result=Image.new("RGBA",self.size)
        moves={}
        for group,image,box in self.runs:
            if group and group not in moves:
                moves[group]=self.displacement(group,t)
            if group and np.abs(moves[group]).max()>.01:
                tile,at=self.deform(image,box,moves[group],quality)
                result.alpha_composite(tile,at)
            else:
                result.alpha_composite(image.crop(box),box[:2])
        return result


def prepare(size,parts):
    """Carry hidden colour far enough under the neighbours that a moving part does not open a gap."""
    import seams
    return trim_hidden(size,seams.pad_hidden(size,parts,32,every=True))


def trim_hidden(size,parts):
    """Drop invented pixels that lie behind other parts, far from what the part shows.

    Near the outline a small motion would push them out as a stray patch."""
    from seams import FEATURES
    from tidy import grow,regions
    small=min(1.,1024/max(size))
    shape=tuple(max(1,round(v*small)) for v in size)
    unit=max(shape)/1024
    def alpha(part):
        plane=Image.new("L",size)
        plane.paste(part.image.getchannel("A"),(part.x,part.y))
        return np.asarray(plane.resize(shape,Image.Resampling.BOX))
    planes=[alpha(p)*(p.opacity/255) if p.visible else np.zeros(shape[::-1]) for p in parts]
    solid=np.maximum.reduce(planes)>8
    rim=grow(np.pad(~solid,1,constant_values=True),max(1,round(120*unit)))[1:-1,1:-1]
    above=np.zeros(shape[::-1])
    result=[]
    for p,plane in zip(reversed(parts),reversed(planes)):
        if p.visible and p.opacity==255 and p.name.strip().lower() not in FEATURES:
            # Soft edges above and loose specks do not count as a visible part.
            labels,sizes=regions((plane>128)&(above<128))
            shown=(sizes>=150*unit*unit)[labels]
            junk=(plane>0)&(above>=250)&~grow(shown,max(1,round(20*unit)))&rim
            if shown.any() and junk.any():
                mask=Image.fromarray(junk).convert("L").resize(size,Image.Resampling.NEAREST)
                image=p.image.copy()
                image.paste((0,0,0,0),mask=mask.crop((p.x,p.y,p.x+image.width,p.y+image.height)))
                p=layers.Part(p.name,image,p.x,p.y,p.visible,p.opacity)
        above=np.maximum(above,plane)
        result.append(p)
    return result[::-1]


def status(root,text):
    (root/"stage.txt").write_text(text,"utf8")
    print(text,flush=True)


def run(root):
    from concurrent.futures import ThreadPoolExecutor
    import traceback
    import joints
    cfg=json.loads((root/"scene.json").read_text("utf8"))["cfg"]
    size,parts=layers.read(root/"parts.lms")
    cfg=check(cfg,len(parts))
    status(root,"1/3  파츠 경계 보정 중")
    parts=prepare(size,parts)
    scene=Scene(size,parts,cfg,min(1.,1024/max(size)))
    count=round(cfg["seconds"]*FPS)
    radius=max(1,round(joints.DEFAULT["width"]*max(scene.size)/1024))
    inner=np.asarray(joints.inside(scene.still.getchannel("A"),radius+2))==255
    dest=root/"frames"
    dest.mkdir()
    def make(i):
        picture=scene.frame(i/count,Image.Resampling.BICUBIC)
        picture,_=joints.bridge(picture,inner,radius,joints.DEFAULT["amount"])
        picture.save(dest/f"{i:04d}.png",compress_level=2)
    with ThreadPoolExecutor(4) as pool:
        for i,_ in enumerate(pool.map(make,range(count)),1):
            if not i%5:
                status(root,f"2/3  움직임 만들기  ·  {i}/{count}")
    status(root,"3/3  Live2D 모델과 반복 모션 저장 중")
    try:
        import rigging
        import scene_model
        if not rigging.ready():
            raise RuntimeError("환경 설정 → AI 설치에서 PSD2Live를 설치하면 모델도 저장합니다.")
        plate=None
        big=Scene(size,parts,cfg,min(1.,2000/max(size)))
        if (root/"plate.png").is_file():
            with Image.open(root/"plate.png") as im:
                plate=im.convert("RGBA").resize(big.size,Image.Resampling.LANCZOS)
        scene_model.export(root,big,plate,count,FPS)
    except Exception as exc:
        traceback.print_exc()
        (root/"model-error.txt").write_text(str(exc)[:500],"utf8")
    (root/"complete").touch()


if __name__=="__main__":
    run(Path(sys.argv[1]))
