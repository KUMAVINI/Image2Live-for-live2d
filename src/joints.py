# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Local seam correction for the editable stack and PSD2Live preview frames."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import numpy as np
from PIL import Image,ImageFilter,ImageChops,ImageOps
import layers
from pixels import narrower

DEFAULT={"amount":70,"width":4,"protect":True,"lock":True,"gaps":True}
SURFACES={"face","back hair","front hair","ears","neck","headwear","headwear detail",
          "handwear","topwear","bottomwear","legwear","footwear","neckwear","hood back"}


def read(folder):
    try:
        raw=json.loads((Path(folder)/"joints.json").read_text("utf8"))
        if all(type(raw[k]) is type(v) for k,v in DEFAULT.items()) and 0<=raw["width"]<=12 and 0<=raw["amount"]<=100:
            return {k:raw[k] for k in DEFAULT}
    except (OSError,ValueError,KeyError,TypeError):
        pass
    return None


def reference(folder,size):
    if folder:
        for path in (Path(folder)/"seam-reference.png",Path(folder)/"input/src_img.png"):
            if path.is_file():
                with Image.open(path) as im:
                    if im.size==size:
                        return im.convert("RGBA")
    return None


def bind(parts):
    """Keep touching collar and shoulder layers on one deformer, without reordering."""
    from part_editor import merge_parts
    parts=list(parts)
    names={"topwear","neck","neckwear","handwear"}
    i=0
    while i+1<len(parts):
        a,b=parts[i:i+2]
        keys=[p.name.strip().lower() for p in (a,b)]
        if ("topwear" in keys and all(k in names for k in keys) and
                all(p.visible and p.opacity==255 and p.image.getbbox() for p in (a,b)) and
                max(a.x,b.x)<=min(a.x+a.image.width,b.x+b.image.width)+2 and
                max(a.y,b.y)<=min(a.y+a.image.height,b.y+b.image.height)+2 and len(parts)>2):
            parts,_=merge_parts(parts,i+keys.index("topwear"),[i,i+1])
            i=max(0,i-1)
        else:
            i+=1
    return parts


def inside(alpha,r):
    return ImageOps.expand(alpha,r).filter(ImageFilter.MinFilter(2*r+1)).crop(
        (r,r,r+alpha.width,r+alpha.height))


def soften(size,parts,config,source=None):
    """Match only internal seams. Never feather the character's outside alpha."""
    if not config["amount"] or not config["width"]:
        return list(parts)
    width=max(1,min(24,round(config["width"]*max(size)/1024)))
    composite=layers.render(size,parts)
    interior=Image.fromarray(narrower(np.asarray(composite.getchannel("A"))==255,2).astype(np.uint8)*255)
    rgb=composite.convert("RGB")
    guide=source if source is not None else composite
    luminance=guide.convert("L")
    contrast=ImageChops.subtract(luminance.filter(ImageFilter.MaxFilter(3)),
                                 luminance.filter(ImageFilter.MinFilter(3)))
    smooth=rgb.filter(ImageFilter.GaussianBlur(max(.6,width*.45)))
    if source is None:
        target=smooth
    else:
        target=source.convert("RGB")
        interior=ImageChops.darker(interior,source.getchannel("A"))
    # Avoid copying eyes, lips or jewelry into the mesh beneath them.
    above=Image.new("L",size)
    result=[]
    for p in reversed(parts):
        result.append(p)
        if not p.visible or not p.opacity:
            continue
        a=p.image.getchannel("A")
        rect=(p.x,p.y,p.x+a.width,p.y+a.height)
        if p.opacity==255 and layers.kind(p.name) in SURFACES:
            # Soft inward falloff, including boundaries at cropped layer edges.
            opaque=np.asarray(a)>208
            edge=np.zeros((a.height,a.width),dtype=np.float32)
            core=opaque
            for _ in range(width):
                core=narrower(core,1)
                edge+=~core
            weight=edge*(config["amount"]/(100*width))
            weight*=opaque
            weight*=np.asarray(above.crop(rect))<5
            weight*=np.asarray(interior.crop(rect))>=245
            if config["protect"]:
                weight*=np.asarray(contrast.crop(rect))<45
            if source is None:
                # With no source, smooth small colour changes only.
                delta=ImageChops.difference(rgb.crop(rect),smooth.crop(rect))
                weight*=np.max(np.asarray(delta),axis=2)<24
            if weight.any():
                image=Image.composite(target.crop(rect),p.image.convert("RGB"),
                                      Image.fromarray(np.rint(weight*255).astype("uint8")))
                image.putalpha(a)
                result[-1]=layers.Part(p.name,image,p.x,p.y,p.visible,p.opacity)
        effective=a if p.opacity==255 else a.point(lambda v:v*p.opacity//255)
        above.paste(ImageChops.screen(above.crop(rect),effective),(p.x,p.y))
    return result[::-1]


def bridge(frame,interior,radius,amount):
    """Fill narrow cracks only when bounded on both sides inside the rest silhouette."""
    if not radius or not amount:
        return frame,0
    pixels=np.asarray(frame)
    alpha=pixels[:,:,3]
    safe=(alpha<245)&interior
    safe[:radius,:]=safe[-radius:,:]=False
    safe[:,:radius]=safe[:,-radius:]=False
    ys,xs=np.nonzero(safe)
    if not len(xs):
        return frame,0
    result=pixels.copy()
    # Nearest opaque samples on each side of a horizontal or vertical gap.
    for dy,dx in ((0,1),(1,0)):
        if not len(xs):
            break
        distances=[]
        for sign in (-1,1):
            found=np.zeros(len(xs),dtype=int)
            for k in range(1,radius+1):
                good=alpha[ys+dy*k*sign,xs+dx*k*sign]>=250
                found[(found==0)&good]=k
            distances.append(found)
        a,b=distances
        ok=(a>0)&(b>0)&(a+b<=radius+1)
        y,x=ys[ok],xs[ok]
        left,right=a[ok],b[ok]
        if len(x):
            l=pixels[y-dy*left,x-dx*left,:3]
            r=pixels[y+dy*right,x+dx*right,:3]
            fill=(l*right[:,None]+r*left[:,None])/(left+right)[:,None]
            old=alpha[y,x].astype(float)
            # Correct alpha fully for confirmed cracks at the default strength.
            # Leaving a partially transparent bridge still leaks the scene colour.
            new=old+(255-old)*min(1.,amount/70)
            result[y,x,:3]=np.rint((pixels[y,x,:3]*old[:,None]+fill*(new-old)[:,None])/new[:,None])
            result[y,x,3]=np.rint(new)
        ys,xs=ys[~ok],xs[~ok]
    count=int(np.count_nonzero(result[:,:,3]!=alpha))
    return (Image.fromarray(result) if count else frame),count


def repair_frames(dest,folder,config,pattern="character_*.png",rest=None):
    if not config["gaps"] or not config["width"] or not config["amount"]:
        return
    frames=sorted(dest.glob(pattern))
    if not frames:
        return
    size,parts=rest or layers.read(folder/"character.lms")
    with Image.open(frames[0]) as im:
        shape=im.size
    radius=max(1,round(config["width"]*max(shape)/1024))
    rest=layers.render(size,parts).getchannel("A").resize(shape,Image.Resampling.BILINEAR)
    interior=narrower(np.asarray(rest)==255,radius+2)
    def repair(path):
        with Image.open(path) as im:
            frame=im.convert("RGBA")
        fixed,count=bridge(frame,interior,radius,config["amount"])
        if count:
            fixed.save(path,compress_level=2)  # Half the time of the default, for a few percent more space.
        return count
    # Pillow reads and writes PNG files outside Python's lock.
    with ThreadPoolExecutor(min(4,os.cpu_count() or 1)) as pool:
        print("Interior gap pixels corrected:",sum(pool.map(repair,frames)),flush=True)
