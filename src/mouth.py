# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""A mouth drawn closed gets an open one for speaking.

PSD2Live takes a single mouth layer for a wide open mouth and presses it flat at rest, so
a drawn smile is lost. With two layers the drawn line stays as it is while the mouth is shut."""
import numpy as np
from PIL import Image, ImageDraw

import layers

NAMES=("mouth","입")
SHUT="mouth_close"
OPEN="mouth_open"


def line(part):
    """Left and right end, height of each column, thickness and colour of a closed mouth.

    None when more than a line is drawn, as teeth or an open mouth."""
    data=np.asarray(part.image.convert("RGBA")).astype(float)
    alpha=data[...,3]/255
    box=part.image.getchannel("A").point(lambda v:255 if v>64 else 0).getbbox()
    if not box or box[2]-box[0]<8:
        return None
    left,right=box[0],box[2]
    width=right-left
    ink=alpha[:,left:right]
    thick=ink.sum(0)
    if np.median(thick)>max(3.5,.16*width) or (ink.max(0)>.25).mean()<.85:
        return None
    rows=ink>.25
    tall=len(ink)-rows[::-1].argmax(0)-rows.argmax(0)
    if np.median(tall)>1.6*np.median(thick)+2:
        return None  # Several lines above each other.
    height=(ink*np.arange(len(data))[:,None]).sum(0)/np.maximum(thick,1e-6)
    x=np.linspace(-1,1,width)
    smooth=np.polyval(np.polyfit(x,height,4),x)
    if np.abs(height-smooth).max()>max(2.5,.1*width):
        return None
    solid=alpha>.5
    if not solid.any():
        return None
    light=data[...,:3].mean(2)
    dark=solid&(light<=np.percentile(light[solid],35))
    return left,right,smooth,float(np.median(thick)),data[...,:3][dark].mean(0)


def opened(part):
    """An open mouth in the place, width and colour of the drawn line. None for other mouths."""
    found=line(part)
    if found is None:
        return None
    left,right,height,thick,ink=found
    width=.72*(right-left)
    depth=.42*(right-left)
    x=np.linspace(-1,1,len(height))
    lip=.55*(height-height.mean())
    lip-=lip.min()
    edge=round(thick+3)
    size=round(width)+2*edge,round(depth+lip.max())+2*edge
    # Drawn large and reduced, for smooth outlines.
    k=8
    across=(edge+(x+1)/2*width)*k
    top=(edge+lip)*k
    bottom=top+depth*np.sqrt(np.clip(1-np.abs(x)**2.4,0,1))*k
    shape=[*zip(across,top),*zip(across[::-1],bottom[::-1])]
    inside=ink*.35+np.array([150,52,62])*.65
    tongue=inside*.35+np.array([240,140,140])*.65
    def colour(v):
        return tuple(int(c) for c in np.clip(v,0,255))+(255,)
    image=Image.new("RGBA",(size[0]*k,size[1]*k))
    hole=Image.new("L",image.size)
    ImageDraw.Draw(hole).polygon(shape,fill=255)
    fill=Image.new("RGBA",image.size,colour(inside))
    middle,low=image.width/2,bottom.max()
    ImageDraw.Draw(fill).ellipse((middle-.27*width*k,low-.24*width*k,middle+.27*width*k,low+.3*width*k),fill=colour(tongue))
    image.paste(fill,(0,0),hole)
    ImageDraw.Draw(image).line([*shape,*shape[:2]],fill=colour(ink),width=max(1,round(max(1.,.8*thick)*k)),joint="curve")
    image=image.convert("RGBa").resize(size,Image.Resampling.BOX).convert("RGBA")
    y=part.y+height.mean()+.55*(height.min()-height.mean())-edge-.1*depth
    return layers.Part(OPEN,image,round(part.x+(left+right)/2-size[0]/2),round(y))


def isolate(part):
    """Recover a thin smile surrounded by an almost uniform patch of cheek."""
    data=np.array(part.image.convert("RGBA"))
    solid=data[...,3]>192
    if solid.sum()<64:
        return None
    tone=data[...,:3].mean(2)
    low,base,high=np.percentile(tone[solid],[12,50,88])
    if high-low>10 or base<100:
        return None
    # Accept only a central, narrow stroke with substantial clear space above
    # and below. A shaded, open or multi-line mouth uses the old path.
    data[...,3]=np.minimum(data[...,3],np.clip((base-9-tone)*30,0,255))
    ink=Image.fromarray(data)
    box=ink.getbbox()
    if not box:
        return None
    l,t,r,b=box
    if t<.12*ink.height or b>.88*ink.height or r-l<.42*ink.width or b-t>.5*(r-l):
        return None
    stroke=layers.Part(part.name,ink.crop(box),part.x+l,part.y+t)
    return stroke if line(stroke) is not None else None


def smile_pair(part,hand):
    """Keep the illustrated resting smile when the chin touches a hand."""
    data=np.array(part.image)
    solid=data[...,3]>192
    if solid.sum()<64 or not part.y<hand.y<part.y+part.image.height:
        return None
    tone=data[...,:3].mean(2)
    base=np.median(tone[solid])
    if base<110:
        return None
    ink=solid & (tone<base-36)
    ink[hand.y-part.y:]=False
    rows=np.flatnonzero(ink.sum(1)>=max(2,.04*part.image.width))
    for group in reversed(np.split(rows,np.flatnonzero(np.diff(rows)>3)+1)):
        if len(group)<4:
            continue
        y,b=int(group[0]),int(group[-1])+1
        xs=np.flatnonzero(ink[y:b].any(0))
        width=int(xs[-1]-xs[0]+1)
        if width<.55*part.image.width or not .10*width<b-y<.65*width:
            continue
        pad=max(2,round(.04*width))
        y=max(0,y-pad)
        b=min(hand.y-part.y,b+pad)
        patch=part.image.crop((0,y,part.image.width,b))
        extra=max(1,round(.18*patch.height))
        more=patch.resize((patch.width,patch.height+extra),Image.Resampling.LANCZOS)
        return [layers.Part(OPEN,more,part.x,part.y+y-extra),
                layers.Part(SHUT,patch,part.x,part.y+y)]
    return None


def pair(parts):
    """The parts with an open and a closed mouth, when one closed mouth is drawn."""
    own=[i for i,p in enumerate(parts) if p.name.strip().lower() in NAMES]
    if len(own)!=1 or any("mouth" in p.name.lower() for i,p in enumerate(parts) if i!=own[0]):
        return parts
    i=own[0]
    mouth=parts[i]
    if mouth.visible and mouth.opacity==255 and i+1<len(parts):
        hand=parts[i+1]
        if hand.name=="handwear" and hand.visible and hand.x<mouth.x+mouth.image.width and mouth.x<hand.x+hand.image.width:
            pair_layers=smile_pair(mouth,hand)
            if pair_layers:
                return [*parts[:i],*pair_layers,*parts[i+1:]]
    if mouth.visible and mouth.opacity==255 and line(mouth) is None:
        stroke=isolate(mouth)
        if stroke is not None:
            # Do not expose transparency if the face has a hole under the mouth.
            for face in parts[:i]:
                if face.name.strip().lower() in ("face","얼굴") and face.visible and face.opacity==255:
                    x,y=mouth.x-face.x,mouth.y-face.y
                    below=face.image.getchannel("A").crop((x,y,x+mouth.image.width,y+mouth.image.height))
                    if below.getextrema()[0]>=248:
                        mouth=stroke
                        break
    other=opened(mouth) if mouth.visible and mouth.opacity==255 else None
    if other is None:
        return parts
    return [*parts[:i],other,layers.Part(SHUT,mouth.image,mouth.x,mouth.y),*parts[i+1:]]
