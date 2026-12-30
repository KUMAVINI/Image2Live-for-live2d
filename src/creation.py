# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Single-image workflow and optional installation UI."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from PIL import Image
import panels as mb
from workspace import mark


import engine
import external
import layers
import cutout
import people
import rigging
import setup_tools
import split_cache
from language import tr



def remove_hidden_pin(original,parts):
    """Clean a second copy of a small hair ornament baked into the hood lining."""
    import numpy as np
    from PIL import Image,ImageFilter
    names=[p.name.strip().lower() for p in parts]
    if any(names.count(k)!=1 for k in ("hood back","front hair","headwear")):
        return parts
    idx=names.index("hood back")
    hood,front,pin=(parts[names.index(k)] for k in ("hood back","front hair","headwear"))
    if not idx<names.index("front hair")<names.index("headwear"):
        return parts
    if max(pin.image.size)>.24*min(hood.image.size):
        return parts
    rect=pin.x,pin.y,pin.x+pin.image.width,pin.y+pin.image.height
    def region(p):
        return np.asarray(p.image.crop(tuple(v-(p.x if n%2==0 else p.y) for n,v in enumerate(rect))),dtype=np.int16)
    h,f=region(hood),region(front)
    a=np.asarray(pin.image.getchannel("A"))>128
    ref=np.asarray(original.crop(rect),dtype=np.int16)
    dup=(np.abs(h[:,:,:3]-ref[:,:,:3]).mean(axis=2)<35)&(h[:,:,3]>128)
    if a.sum()<10 or (a&dup&(f[:,:,3]>220)).sum()<.45*a.sum():
        return parts
    mask=Image.new("L",hood.image.size)
    mask.paste(pin.image.getchannel("A"),(pin.x-hood.x,pin.y-hood.y))
    mask=mask.point(lambda v:255 if v>20 else 0).filter(ImageFilter.MaxFilter(9))
    # Sample unobstructed lining toward the centre, rather than copying the
    # bright trim next to the ornament. Feather only beneath opaque hair.
    l,t,r,b=mask.getbbox()
    pad=max(8,pin.image.width//2)
    side=l if l+r>hood.image.width else r
    # Nothing is there when the inside of the hood is empty. Then the other side has the lining.
    for side in (side,r if side==l else l):
        band=(max(0,l-pad),t,l,b) if side==l else (r,t,min(hood.image.width,r+pad),b)
        pixels=np.asarray(hood.image.crop(band))
        usable=pixels[pixels[:,:,3]>200,:3]
        if len(usable)>=16:
            break
    if len(usable)<16:
        return parts
    base=tuple(map(int,np.median(usable,axis=0)))+(255,)
    cover=Image.new("L",hood.image.size)
    cover.paste(front.image.getchannel("A"),(front.x-hood.x,front.y-hood.y))
    from PIL import ImageChops
    fill=ImageChops.darker(mask.filter(ImageFilter.GaussianBlur(1.5)),cover.point(lambda v:255 if v>220 else 0))
    image=hood.image.copy()
    image.paste(base,(0,0,*image.size),fill)
    image.putalpha(hood.image.getchannel("A"))
    result=list(parts)
    result[idx]=layers.Part(hood.name,image,hood.x,hood.y,hood.visible,hood.opacity)
    return result


def follow_collar(seam,valid,ref,face_height,garment):
    """Replace flat extrapolated tails with nearby high-contrast fabric edges."""
    import numpy as np
    left,right=np.flatnonzero(valid)[[0,-1]]
    window=max(6,int(face_height*.13))
    # Trace the dark outline between the hood and the brighter collar.
    # Reject hair strands by comparing to the unsplit fabric texture.
    gray=ref[:,:,:3].mean(axis=2)
    valley=np.zeros_like(gray)
    valley[3:-3]=np.minimum(gray[:-6],gray[6:])-gray[3:-3]
    valley[(ref[:,:,3]<245)|(np.abs(garment[:,:,:3]-ref[:,:,:3]).mean(axis=2)>30)]=0
    path=seam.copy()
    for edge,stop,direction in ((left,-1,-1),(right,len(seam),1)):
        prev=seam[edge]
        for x in range(edge+direction,stop,direction):
            low=max(1,int(seam[x]-window*.12),int(prev-4))
            high=min(len(gray),int(seam[x]+window),int(prev+6))
            if low>=high:
                continue
            y=np.arange(low,high)
            scores=valley[y,x]-np.abs(y-prev)*3
            hit=prev if scores.max()<12 else y[scores.argmax()]
            path[x]=hit
            prev=hit
    # Past the hair, follow the shoulder outline outwards to the transparent
    # notch. Otherwise the search jumps back onto the hood's own fur trim.
    for start,stop,step in ((left,-1,-1),(right,len(path),1)):
        anchor=int(start+step*face_height*.16)
        if not 0<=anchor<len(path):
            continue
        prev=path[anchor]
        slope=0.
        for x in range(anchor+step,stop,step):
            low=max(3,int(prev-2))
            high=min(len(gray)-3,int(prev+5))
            if low>=high:
                break
            expected=prev+slope
            band=np.arange(low,high)
            gap=band[garment[band,x,3]<32]
            if len(gap):
                # Carry the cut through empty space, between hood and sleeve.
                hit=gap[len(gap)//2]
            else:
                score=valley[band,x]-6*np.abs(band-expected)
                hit=band[score.argmax()] if score.max()>5 else expected
            slope=np.clip(.8*slope+.2*(hit-prev),0,1.6)
            # Beyond the collar crest the hood narrows faster than the
            # sleeve. Keep the last lip of fabric attached to the hood.
            distance=abs(x-anchor)-face_height*.13
            if distance>0:
                hit=max(hit,min(prev+2,path[anchor]+distance*1.28))
            prev=path[x]=min(hit,path[anchor]+face_height*.18)
    # Isolated depth spikes would leave a rectangular notch under a moving lock.
    span=max(4,min(16,face_height//36))
    median=np.median(np.lib.stride_tricks.sliding_window_view(np.pad(path,span,mode="edge"),2*span+1),axis=1)
    path=np.clip(path,median-span*.5,median+span*.5)
    for i in range(1,len(path)):
        path[i]=max(path[i-1]-3,min(path[i-1]+3,path[i]))
    return np.convolve(np.pad(path,2,mode="edge"),[.1,.2,.4,.2,.1],mode="valid")



def over_crown(garment,face):
    """True when clothing covers the head above the middle of the face, as a hood does."""
    import numpy as np
    width=face.image.width
    left=face.x+width//3-garment.x
    above=face.y-garment.y
    if left<0 or above<face.image.height*.08:
        return False
    alpha=np.asarray(garment.image.getchannel("A"))[:above,left:left+max(1,width//3)]
    return bool(alpha.shape[1]) and (alpha>128).any(axis=0).mean()>.8


def open_hood(original,parts,cloth,face):
    """The garment with an empty hood. See-through may fill the opening with one plain colour,
    and that would show beside the hair as soon as the head moves."""
    import numpy as np
    from PIL import Image,ImageFilter
    import pixels
    from tidy import regions
    garment=parts[cloth]
    x,y=parts[face].x-garment.x,parts[face].y-garment.y
    w,h=parts[face].image.size
    if x<0 or x+w>garment.image.width or not over_crown(garment,parts[face]):
        return garment
    data=np.array(garment.image)
    middle=data[y+h//4:y+3*h//4,x+w//4:x+3*w//4].astype(int)
    if not middle.size or (middle[:,:,3]<200).mean()>.05:
        return garment
    plain=np.median(middle[:,:,:3],axis=(0,1))
    if np.abs(middle[:,:,:3]-plain).max(axis=2).mean()>10:
        return garment
    labels=regions((data[:,:,3]>8)&(np.abs(data[:,:,:3]-plain).max(axis=2)<=36))[0]
    label=labels[y+h//2,x+w//2]
    hole=labels==label
    if not label:
        return garment
    # A colour that the picture shows between the locks is the real lining.
    box=(garment.x,garment.y,garment.x+garment.image.width,garment.y+garment.image.height)
    above=np.asarray(layers.render(original.size,[p for i,p in enumerate(parts) if i!=cloth]).crop(box).getchannel("A"))
    ref=np.asarray(original.crop(box)).astype(int)
    seen=hole&(above<8)&(ref[:,:,3]>240)&(np.abs(ref[:,:,:3]-data[:,:,:3]).max(axis=2)<24)
    if seen.sum()>.01*hole.sum():
        return garment
    # The filling may hold a copy of a small hair ornament.
    for p in parts:
        if p.name.strip().lower()=="headwear" and max(p.image.size)<=.24*min(garment.image.size):
            pin=np.asarray(layers.render(original.size,[p]).crop(box)).astype(int)
            copy=(pin[:,:,3]>128)&(np.abs(pin[:,:,:3]-data[:,:,:3]).max(axis=2)<80)
            hole|=pixels.wider(copy,3)&pixels.wider(pin[:,:,3]>8,3)
    soft=Image.fromarray(hole.astype("uint8")*255).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1))
    data[:,:,3]=np.minimum(data[:,:,3],255-np.asarray(soft))
    return layers.Part(garment.name,Image.fromarray(data),garment.x,garment.y,garment.visible,garment.opacity)


def split_hood(original,parts):
    """A hood can be behind hair while the collar must cover the neck."""
    import numpy as np
    from PIL import Image
    names=[p.name.strip().lower() for p in parts]
    if any(names.count(name)!=1 for name in ("topwear","neck","back hair","face")):
        return parts
    cloth,neck,hair,face=(names.index(k) for k in ("topwear","neck","back hair","face"))
    if hair>=cloth or face<=cloth:
        return parts
    garment=parts[cloth]
    chin=parts[face].y+parts[face].image.height
    if garment.y>=parts[neck].y or chin>=garment.y+garment.image.height:
        return parts
    given=parts
    garment=open_hood(original,parts,cloth,face)
    opened=garment is not parts[cloth]
    if neck>cloth and not opened:
        return given
    parts=[*parts[:cloth],garment,*parts[cloth+1:]]
    # Compare the two possible draw orders only where they visibly differ.
    behind=[p for i,p in enumerate(parts) if i!=cloth]
    behind.insert(min(neck,hair),garment)
    x,y=garment.x,garment.y
    w,h=garment.image.size
    box=(x,y,x+w,y+h)
    ref=np.asarray(original.crop(box),dtype=np.int16)
    def error(order):
        rgba=np.asarray(layers.render(original.size,order).crop(box),dtype=np.int16)
        return np.abs(rgba[:,:,:3]-ref[:,:,:3]).mean(axis=2,dtype=np.float32)
    gain=error(parts)-error(behind)
    gain[(ref[:,:,3]<160)|(np.abs(gain)<8)]=0
    # Find one transition per column from hood (back) to collar (front).
    # Smooth evidence horizontally to ignore individual strands and texture noise.
    radius=max(2,w//180)
    padded=np.pad(gain,((0,0),(radius+1,radius)))
    acc=np.cumsum(padded,axis=1)
    scores=np.cumsum(acc[:,2*radius+1:]-acc[:,:-2*radius-1],axis=0)
    best=scores.max(axis=0)
    valid=(best>100*radius)&(best-scores[-1]>50*radius)
    start=scores.argmax(axis=0)+1
    needed=max(6,w//30)
    clean=opened or valid.sum()<needed
    if clean:
        # The separation already left the inside of the hood empty, so the order shows
        # nothing above the collar. Its shape shows the hood, and the collar begins below the opening.
        if not over_crown(garment,parts[face]):
            return given
        middle=int(parts[face].y+parts[face].image.height*.6-y)
        solid=np.asarray(garment.image.getchannel("A"))[max(0,middle):]>128
        # Towards the sides the opening ends at the hood's own rim.
        aside=np.abs(np.arange(w)+x-parts[face].x-parts[face].image.width/2)
        valid=~solid[0]&solid.any(axis=0)&(aside<parts[face].image.width*.46)
        if middle<0 or valid.sum()<needed:
            return given
        start=middle+solid.argmax(axis=0)
    col=np.arange(w)
    seam=np.interp(col,col[valid],start[valid])
    seam=np.median(np.lib.stride_tricks.sliding_window_view(
        np.pad(seam,radius,mode="edge"),radius*2+1),axis=1)
    seam=follow_collar(seam,valid,ref,parts[face].image.height,np.asarray(garment.image,dtype=np.int16))
    front=np.arange(h)[:,None]>=seam
    if not clean and gain[~front].sum()<max(5000,w*h*.03):
        return given
    def piece(name,keep):
        image=garment.image.copy()
        image.putalpha(Image.fromarray(np.where(keep,np.asarray(image.getchannel("A")),0).astype("uint8")))
        bounds=image.getbbox()
        if bounds is None:
            return None
        return layers.Part(name,image.crop(bounds),x+bounds[0],y+bounds[1],garment.visible,garment.opacity)
    # Give the moving head and torso overlapping fabric instead of a butt joint.
    # Taper the extension before it reaches the outer contour.
    from PIL import ImageFilter
    margin=max(4,parts[face].image.height//10)
    extension=np.clip(1-(np.arange(h)[:,None]-seam)/margin,0,1)
    # Do not pick up a second island (the shoulder) across transparent air.
    # Shorten the hidden overlap near the silhouette to avoid a ghost outline.
    opaque=garment.image.getchannel("A").point(lambda v:255 if v>80 else 0)
    inner=np.asarray(opaque.filter(ImageFilter.GaussianBlur(margin*.35)),dtype=float)
    depth=np.arange(h)[:,None]-seam
    extension=np.minimum(extension,np.clip(1-depth/np.maximum(1,margin*np.clip((inner-155)/100,0,1)),0,1))
    extension[np.maximum.accumulate(front & (np.asarray(opaque)==0),axis=0)]=0
    hood=piece("hood back",extension>0)
    collar=piece(garment.name,front)
    if not hood or not collar:
        return given
    # Keep the fine neck/collar edge from the reference where neither face nor
    # front hair is visible. Do not print a second copy of the face on the hood.
    a=np.asarray(garment.image.getchannel("A"))
    offset=hood.y-y
    height=hood.image.height
    left=hood.x-x
    region=np.s_[offset:offset+height,left:left+hood.image.width]
    alpha=Image.fromarray((extension[region]*a[region]).astype("uint8"))
    hood.image.putalpha(alpha)
    upper=layers.render(original.size,parts[cloth+1:]).getchannel("A").crop(box)
    clear=np.asarray(upper.filter(ImageFilter.MaxFilter(7)))<8
    edge=np.abs(np.arange(h)[:,None]-seam)<max(4,margin//2)
    safe=clear & edge & (ref[:,:,3]>240) & (a>230)
    for p in (hood,collar):
        xx,yy=p.x-x,p.y-y
        patch=(xx,yy,xx+p.image.width,yy+p.image.height)
        source=original.crop(box).crop(patch)
        mask=Image.fromarray(safe.astype("uint8")*255).crop(patch)
        # Only repair exposed lining and the clothing side of the seam.
        if p is hood:
            under=layers.render(original.size,parts[min(neck,hair):cloth]).getchannel("A").crop(box).crop(patch)
            mask.paste(0,mask=under.point(lambda n:255 if n>16 else 0))
        opacity=p.image.getchannel("A")
        p.image=Image.composite(source,p.image,mask)
        p.image.putalpha(opacity)
    # The overlap belongs to the moving hood. Continue its own lining into
    # the hidden edge so a second pale collar does not emerge on head tilt.
    source_row=np.clip(np.floor(seam).astype(int)-max(3,margin//7),0,h-1)
    fabric=np.asarray(garment.image)
    sides=(col<col[valid][0]) | (col>col[valid][-1])
    fill=front & sides & (extension>0) & (a[source_row,col]>235)
    rgb=np.asarray(hood.image).copy()
    rgb[:,:,:3]=np.where(fill[region][:,:,None],fabric[source_row,col,:3][None,left:left+hood.image.width],rgb[:,:,:3])
    hood.image=Image.fromarray(rgb)
    result=parts.copy()
    # At the crown the rim may cover hair. Restrict the correction to pixels
    # where the reference favours the garment, not the exposed hair below.
    crown=np.arange(h)[:,None] < parts[face].y-y+parts[face].image.height*.45
    rim=Image.fromarray(np.where(crown & (gain < -5),255,0).astype("uint8"))
    if rim.getbbox():
        rim=rim.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.2))
        back=parts[hair]
        u,v=back.x-x,back.y-y
        blocked=rim.crop((u,v,u+back.image.width,v+back.image.height))
        image=back.image.copy()
        image.paste((0,0,0,0),mask=blocked)
        result[hair]=layers.Part(back.name,image,back.x,back.y,back.visible,back.opacity)
    result[cloth]=collar
    result.insert(min(neck,hair),hood)
    return result


def restore_hood(folder,size,parts):
    """Recover the reference only for a matching, uncorrected local rig."""
    names=[p.name.strip().lower() for p in parts]
    if "hood back" in names or not {"back hair","neck","face","topwear"}.issubset(names):
        return parts
    if names.index("topwear")<max(names.index("back hair"),names.index("neck")):
        return parts
    from PIL import Image
    import motion
    for item in dict.fromkeys([folder,*motion.recent()]):
        source=item/"input/src_img.png"
        if not source.is_file():
            continue
        try:
            if not motion.holds(item/"character.psd",size,parts):
                continue
            with Image.open(source) as img:
                if img.size==size:
                    return split_hood(img.convert("RGBA"),parts)
        except (ValueError,OSError):
            continue
    return parts


def clear_false_headwear(original,parts):
    """Trim only misplaced headwear connected to a confirmed eye obstruction."""
    from PIL import Image,ImageChops,ImageDraw,ImageFilter
    hats=[i for i,p in enumerate(parts) if p.visible and p.name.lower()=="headwear"]
    if len(hats)!=1:
        return parts
    i=hats[0]
    hat=parts[i]
    eyes=[p for p in parts[:i] if p.visible and p.name.lower() in ("eyewhite","irides","eyelash")]
    if not eyes:
        return parts
    box=(hat.x,hat.y,hat.x+hat.image.width,hat.y+hat.image.height)
    def render(group):
        return layers.render(original.size,group).crop(box)
    eye=render(eyes).getchannel("A")
    overlap=ImageChops.multiply(eye,hat.image.getchannel("A"))
    if not overlap.getbbox():
        return parts
    source=original.crop(box)
    under=render(parts[:i]+parts[i+1:])
    def distance(image):
        r,g,b=ImageChops.difference(source.convert("RGB"),image.convert("RGB")).split()
        return ImageChops.lighter(r,ImageChops.lighter(g,b))
    # Compare the illustration with both composites. A real brim or veil
    # should match the original better with the layer present.
    gain=ImageChops.subtract(distance(render(parts)),distance(under))
    valid=ImageChops.darker(source.getchannel("A"),under.getchannel("A")).point(lambda v:255 if v>220 else 0)
    seeds=ImageChops.darker(valid,ImageChops.darker(gain,overlap)).point(lambda v:255 if v>48 else 0)
    if seeds.histogram()[255]<max(8,eye.histogram()[255]//50):
        return parts
    candidate=ImageChops.darker(valid,gain).point(lambda v:255 if v>14 else 0)
    candidate=candidate.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    bounds=seeds.getbbox()
    for y in range(bounds[1],bounds[3]):
        for x in range(bounds[0],bounds[2]):
            if seeds.getpixel((x,y)) and candidate.getpixel((x,y))==255:
                ImageDraw.floodfill(candidate,(x,y),128)
    remove=candidate.point(lambda v:255 if v==128 else 0).filter(ImageFilter.MaxFilter(5))
    remove=ImageChops.darker(remove,valid)
    image=hat.image.copy()
    image.putalpha(ImageChops.subtract(image.getchannel("A"),remove))
    result=list(parts)
    result[i]=layers.Part(hat.name,image,hat.x,hat.y,hat.visible,hat.opacity)
    return result




def match_eye_order(original,parts):
    """Only promote lashes across adjacent eye layers when the source supports it."""
    import numpy as np
    names=[p.name.strip().lower() for p in parts]
    if names.count("eyelash")!=1:
        return parts
    first=names.index("eyelash")
    last=first
    while last+1<len(parts) and names[last+1] in {"eyewhite","irides"}:
        last+=1
    if last==first:
        return parts
    lash=parts[first]
    box=(lash.x,lash.y,lash.x+lash.image.width,lash.y+lash.image.height)
    candidate=list(parts)
    candidate.insert(last,candidate.pop(first))
    def pixels(group):
        return np.asarray(layers.render(original.size,group).crop(box),dtype=np.int16)
    before,after=pixels(parts),pixels(candidate)
    ref=np.asarray(original.crop(box),dtype=np.int16)
    mask=(ref[:,:,3]>224)&(np.abs(after-before).max(axis=2)>12)
    if mask.sum()<8:
        return parts
    old=np.abs(before[mask,:3]-ref[mask,:3]).sum()
    new=np.abs(after[mask,:3]-ref[mask,:3]).sum()
    return candidate if new<old*.95 else parts



def refine_hood_rim(original,parts):
    """Locate the lining from the original fabric, before restoring layer colours."""
    from PIL import Image,ImageFilter,ImageChops
    import numpy as np
    keys=[p.name.strip().lower() for p in parts]
    if any(keys.count(k)!=1 for k in ("hood back","front hair","face")):
        return parts
    hood,bangs,face=[parts[keys.index(k)] for k in ("hood back","front hair","face")]
    xmin=max(0,hood.x,bangs.x)
    xmax=min(original.width,hood.x+hood.image.width,bangs.x+bangs.image.width)
    ymax=min(original.height,face.y+int(.55*face.image.height))
    if xmax-xmin<32 or ymax<24:
        return parts
    box=(xmin,0,xmax,ymax)
    ref=np.asarray(original.crop(box),dtype=np.int16)
    fabric=np.asarray(layers.render(original.size,[hood]).crop(box),dtype=np.int16)
    hair=np.asarray(layers.render(original.size,[bangs]).crop(box),dtype=np.int16)
    # The end of the first continuous run of matching fabric defines the inner rim.
    # Use runs rather than a colour threshold so dark and pale fabrics both work.
    delta=np.abs(ref[:,:,:3]-fabric[:,:,:3]).max(axis=2)
    same=(delta<30)&(fabric[:,:,3]>200)&(ref[:,:,3]>210)
    votes=np.cumsum(np.where(same,1.,np.where(fabric[:,:,3]>30,-1.8,0)),axis=0)
    votes-=np.minimum.accumulate(votes,axis=0)
    line=votes.argmax(axis=0)+1
    first=(hair[:,:,3]>128).argmax(axis=0)
    usable=(votes.max(axis=0)>max(10,face.image.height*.04))&(line<ymax-4)
    hit=usable&(first>0)&(line>first+2)&(line-first<face.image.height*.25)
    if hit.sum()<max(12,face.image.width*.12):
        return parts
    x=np.arange(xmax-xmin)
    line=np.interp(x,x[usable],line[usable])
    line=np.median(np.lib.stride_tricks.sliding_window_view(np.pad(line,3,mode="edge"),7),axis=1)
    y=np.arange(ymax)[:,None]
    near=(y<line)&(fabric[:,:,3]>200)&(ref[:,:,3]>210)&(delta<42)
    overlap=near&(hair[:,:,3]>80)
    if overlap.sum()<face.image.width or np.abs(hair[:,:,:3]-ref[:,:,:3])[overlap].mean()<15:
        return parts
    # Only trim the crown-connected region, never isolated clips or the cheeks.
    cut=(y<line)&(fabric[:,:,3]>160)&(ref[:,:,3]>180)
    cut[:,:int(x[usable].min())]=False
    cut[:,int(x[usable].max())+1:]=False
    full=Image.new("L",original.size)
    full.paste(Image.fromarray(cut.astype("uint8")*255),(xmin,0))
    full=full.filter(ImageFilter.GaussianBlur(.55))
    result=list(parts)
    # Continue the colour of the hair under the lining. If the head moves
    # down, the neutral grey inferred behind it must not form a second edge.
    depth=max(5,min(32,face.image.height//18))
    below=y-line
    strip=(below>=0)&(below<depth)&(hair[:,:,3]>225)&(fabric[:,:,3]>200)
    strip&=usable[None,:]&(ref[:,:,3]>225)
    for i,p in enumerate(parts):
        if keys[i] in ("headwear","earwear","headwear detail"):
            strip&=np.asarray(layers.render(original.size,[p]).crop(box).getchannel("A"))<4
    mask=Image.new("L",original.size)
    mask.paste(Image.fromarray((np.clip(1-below/depth,0,1)*strip*255).astype("uint8")),(xmin,0))
    bounds=hood.x,hood.y,hood.x+hood.image.width,hood.y+hood.image.height
    lining=Image.composite(original.crop(bounds),hood.image,mask.crop(bounds))
    lining.putalpha(hood.image.getchannel("A"))
    result[keys.index("hood back")]=layers.Part(hood.name,lining,hood.x,hood.y,hood.visible,hood.opacity)
    for i,p in enumerate(parts):
        if keys[i] not in ("back hair","front hair","face"):
            continue
        bounds=(p.x,p.y,p.x+p.image.width,p.y+p.image.height)
        image=p.image.copy()
        image.putalpha(ImageChops.subtract(image.getchannel("A"),full.crop(bounds)))
        if keys[i]=="front hair":
            # Place the moving texture seam in the fleece instead of the dark
            # hairline. The hairline travels with the bangs during a downward nod.
            width=max(3,min(16,face.image.height//25))
            span=(below<0)&(below>=-width)&near&usable[None,:]
            span&=np.asarray(Image.fromarray((hair[:,:,3]>195).astype("uint8")*255)
                              .filter(ImageFilter.MaxFilter(2*width+1)))>0
            transition=Image.new("L",original.size)
            transition.paste(Image.fromarray((span*np.clip(1+below/width,0,1)*255).astype("uint8")),(xmin,0))
            # Expand just the top edge, preserving the hand-drawn outline.
            bounds=(p.x,max(0,p.y-width),p.x+p.image.width,p.y+p.image.height)
            padded=Image.new("RGBA",(bounds[2]-bounds[0],bounds[3]-bounds[1]))
            padded.paste(image,(0,p.y-bounds[1]))
            overlap=original.crop(bounds)
            overlap.putalpha(transition.crop(bounds))
            overlap.alpha_composite(padded)
            result[i]=layers.Part(p.name,overlap,bounds[0],bounds[1],p.visible,p.opacity)
            continue
        if image.getbbox():
            result[i]=layers.Part(p.name,image,p.x,p.y,p.visible,p.opacity)
    return result



def preserve_visible_surfaces(original,parts):
    """Match exposed opaque surfaces without painting over hidden motion data."""
    from PIL import Image,ImageChops
    alpha=original.getchannel("A")
    if not alpha.histogram()[0]:
        return parts
    covered=Image.new("L",original.size)
    face=Image.new("L",original.size)
    features={"face","eyebrow","eyelash","irides","eyewhite","nose","mouth"}
    for p in parts:
        if p.visible and p.name.strip().lower() in features:
            region=(p.x,p.y,p.x+p.image.width,p.y+p.image.height)
            guard=p.image.getchannel("A").point(lambda a:255 if a>8 else 0)
            face.paste(ImageChops.lighter(face.crop(region),guard),(p.x,p.y))
    corrected=[]
    for p in reversed(parts):
        if not p.visible or not p.opacity:
            corrected.append(p)
            continue
        box=(p.x,p.y,p.x+p.image.width,p.y+p.image.height)
        ref=original.crop(box)
        target=ref.getchannel("A")
        # Keep underpainting where the illustration has any coverage.
        a=ImageChops.multiply(p.image.getchannel("A"),target.point(lambda v:255 if v else 0))
        if not a.getbbox():
            continue
        above=covered.crop(box)
        image=p.image.copy()
        if p.opacity==255 and p.name.strip().lower() in {"irides","eyelash","eyewhite","eyebrow"}:
            # Preserve highlights on visible eye surfaces, not overlapping bangs.
            visible=ImageChops.subtract(ImageChops.darker(a,target),above)
            detail=visible.point(lambda v:0 if v<190 else min(255,(v-190)*4))
            # A large contrast reversal means a different feature is showing.
            # Never replace an ink stroke with skin or a bright background.
            delta=ImageChops.difference(ref.convert("RGB"),image.convert("RGB")).convert("L")
            detail=ImageChops.darker(detail,delta.point(lambda v:max(0,min(255,(128-v)*6))))
            image=Image.composite(ref,image,detail)
        if p.opacity==255 and p.name.strip().lower() not in features:
            exposed=ImageChops.subtract(ImageChops.darker(a,target),above)
            mask=ImageChops.subtract(exposed,face.crop(box)).point(lambda v:255 if v>=235 else 0)
            image=Image.composite(ref,image,mask)
        image.putalpha(a)
        effective=a if p.opacity==255 else a.point(lambda v:v*p.opacity//255)
        covered.paste(ImageChops.screen(above,effective),(p.x,p.y))
        corrected.append(layers.Part(p.name,image,p.x,p.y,p.visible,p.opacity))
    return list(reversed(corrected))




def limit_outline(original,parts):
    """Limit accumulated opacity at soft edges, retaining hidden interior pixels."""
    import numpy as np
    from PIL import Image
    target=np.asarray(original.getchannel("A"),dtype=np.int32)
    if not np.any(target==0):
        return parts
    above=np.zeros_like(target)
    fixed=[]
    for p in reversed(parts):
        if not p.visible or not p.opacity:
            fixed.append(p)
            continue
        x,y=max(0,p.x),max(0,p.y)
        r,b=min(original.width,p.x+p.image.width),min(original.height,p.y+p.image.height)
        if x>=r or y>=b:
            fixed.append(p)
            continue
        top=above[y:b,x:r]
        goal=target[y:b,x:r]
        alpha=np.array(p.image.getchannel("A"))
        local=alpha[y-p.y:b-p.y,x-p.x:r-p.x]
        current=(local.astype(np.int32)*p.opacity+127)//255
        # A + (1-A)B = target. Never punch holes under opaque moving pieces.
        over=(goal<240)&(current>0)&(top*255+(255-top)*current>goal*255)
        if over.any():
            room=255-top[over]
            allowed=(np.maximum(goal[over]-top[over],0)*255+room//2)//np.maximum(room,1)
            local[over]=np.minimum(local[over],(allowed*255+p.opacity//2)//p.opacity)
            current[over]=(local[over].astype(np.int32)*p.opacity+127)//255
            image=p.image.copy()
            image.putalpha(Image.fromarray(alpha))
            p=layers.Part(p.name,image,p.x,p.y,p.visible,p.opacity)
        top[:]=top+((255-top)*current+127)//255
        if p.image.getbbox():
            fixed.append(p)
    return list(reversed(fixed))



def attach_outline(original,parts):
    """Bind missing contours to their neighbours so they follow the same mesh."""
    import numpy as np
    from PIL import Image
    size=original.size
    coverage=np.asarray(layers.render(size,parts).getchannel("A"),dtype=np.int32)
    target=np.asarray(original.getchannel("A"),dtype=np.int32)
    need=target-coverage>8
    if not need.any():
        return parts
    owner=np.zeros(coverage.shape,dtype=np.int32)
    for i,p in enumerate(parts,1):
        if not p.visible or p.opacity!=255:
            continue
        x,y=max(0,p.x),max(0,p.y)
        r,b=min(size[0],p.x+p.image.width),min(size[1],p.y+p.image.height)
        if r>x and b>y:
            a=np.asarray(p.image.getchannel("A"))[y-p.y:b-p.y,x-p.x:r-p.x]
            owner[y:b,x:r][a>96]=i
    # Expand simultaneously through missing pixels, never across a transparent gap.
    for step in range(max(8,min(32,max(size)//64))):
        ys,xs=np.nonzero(need & (owner==0))
        if not len(xs):
            break
        border=np.pad(owner,1)
        adjacent=np.maximum.reduce([border[ys+1+j,xs+1+k] for j,k in
                                    ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))])
        if not adjacent.any():
            break
        owner[ys,xs]=adjacent
    result=list(parts)
    pixels=np.asarray(original)
    for index in np.unique(owner[need]):
        y,x=np.nonzero(need & (owner==index))
        l,t,r,b=int(x.min()),int(y.min()),int(x.max())+1,int(y.max())+1
        if index:
            part=parts[index-1]
            l,t=min(l,part.x),min(t,part.y)
            r,b=max(r,part.x+part.image.width),max(b,part.y+part.image.height)
        patch=np.zeros((b-t,r-l,4),dtype=np.uint8)
        patch[y-t,x-l]=pixels[y,x]
        room=255-coverage[y,x]
        patch[y-t,x-l,3]=((target[y,x]-coverage[y,x])*255+room//2)//room
        image=Image.fromarray(patch)
        if index:
            image.alpha_composite(part.image,(part.x-l,part.y-t))
            result[index-1]=layers.Part(part.name,image,l,t)
        else:
            detached=layers.Part(tr("원본 윤곽 보완"),image,l,t)
    if (need & (owner==0)).any():
        result.insert(0,detached)
    return result



def refine(folder,size,parts,garment=True):
    from PIL import Image
    # The depth pass can leave low-alpha pixels far away from the actual eyes.
    clean=[]
    for p in parts:
        p=layers.trim_feature(p)
        alpha=p.image.getchannel("A")
        box=alpha.point(lambda v:255 if v>32 else 0).getbbox()
        if not box:
            continue
        l,t,r,b=box
        l,t=max(0,l-3),max(0,t-3)
        p.image=p.image.crop((l,t,min(p.image.width,r+3),min(p.image.height,b+3)))
        p.x+=l
        p.y+=t
        clean.append(p)
    # Restore missing silhouette details only for illustrations with transparent backgrounds.
    src=folder/"input/src_img.png"
    if src.is_file() and clean:
        with Image.open(src) as im:
            original=im.convert("RGBA")
        if original.size==size:
            clean=clear_false_headwear(original,clean)
            clean=match_eye_order(original,clean)
            if garment:
                clean=split_hood(original,clean)
                clean=refine_hood_rim(original,clean)
            clean=remove_hidden_pin(original,clean)
            clean=preserve_visible_surfaces(original,clean)
            if original.getchannel("A").histogram()[0]:
                clean=attach_outline(original,clean)
            from tidy import tidy
            clean=tidy(original,clean)
    return clean


def headroom(image):
    """Empty rows to add above a character that touches the top. Its head would leave the picture when it moves.

    None for a head or hat the picture already cuts off. The straight cut would float in the open."""
    alpha=image.getchannel("A")
    box=alpha.point(lambda v:255 if v>16 else 0).getbbox()
    if not box or alpha.getextrema()[0] or box[1]>=.03*image.height:
        return 0
    if box[1]<=2:
        # A rounded top is still narrow here. The first row may be soft from the background removal.
        row=alpha.crop((0,box[1]+1,image.width,box[1]+2))
        if sum(v>128 for v in row.tobytes())>=.1*image.width:
            return 0
    return round(.06*image.height)


def separated(folder):
    """The PSD written by See-through."""
    candidates=[p for p in folder.rglob("*.psd") if not p.stem.lower().endswith(("_depth","_wdepth"))]
    if not candidates:
        raise ValueError("파츠 PSD가 생성되지 않았습니다.")
    return min(candidates,key=lambda p:(p.name.lower()!="input.psd",len(p.parts),p.name))


def output(folder,garment=True):
    path=separated(folder)
    size,parts=layers.read(path)
    if (path.with_suffix(".psd.json")).exists():
        parts=refine(folder,size,parts,garment)
    if len(parts)<2:
        raise ValueError("분리한 파츠가 부족합니다. 정면 캐릭터 그림으로 다시 시도하세요.")
    parts=cutout.protect(folder,size,parts)
    source=folder/"input/src_img.png"
    if source.is_file() and path.with_suffix(".psd.json").exists():
        from PIL import Image
        with Image.open(source) as im:
            if im.size==size:
                parts=limit_outline(im.convert("RGBA"),parts)
    if len(parts)<2:
        raise ValueError("원본과 겹치는 파츠가 부족합니다. 원본 크기를 확인하세요.")
    return size,parts


def around(folder,size,parts):
    """Put a character that was sent alone back into its picture, together with the people beside it.

    Returns the canvas, the parts, the picture at rest and how other pictures fit on the canvas."""
    from dataclasses import replace
    try:
        info=json.loads((folder/"other.json").read_text("ascii"))
    except OSError:
        return size,parts,None,lambda image:cutout.align(image,size)
    canvas,(dx,dy),area=people.outward(size,info["size"],info["box"])
    def fit(image):
        return image.resize(canvas,Image.Resampling.LANCZOS,box=area)
    def moved(p):
        x,y=p.x+dx,p.y+dy
        box=max(0,-x),max(0,-y),min(p.image.width,canvas[0]-x),min(p.image.height,canvas[1]-y)
        return replace(p,image=p.image.crop(box),x=x+box[0],y=y+box[1]) if box[0]<box[2] and box[1]<box[3] else None
    parts=[p for p in map(moved,parts) if p]
    rest=[]
    if (folder/"input/src_img.png").is_file():
        with Image.open(folder/"input/src_img.png") as im:
            if im.size==size:
                rest=[moved(layers.Part("",im.convert("RGBA")))]
    if (folder/"other.png").is_file():
        with Image.open(folder/"other.png") as im:
            image=fit(im.convert("RGBA"))
        box=image.getbbox()
        if box:
            other=layers.Part(people.NAME,image.crop(box),*box[:2])
            parts=[*parts,other] if info["front"] else [other,*parts]
            rest=rest and ([*rest,other] if info["front"] else [other,*rest])
    return canvas,parts,layers.render(canvas,rest) if rest else None,fit


def progress(folder):
    try:
        with (folder/"run.log").open("rb") as log:
            info=log.read().decode("utf8","replace")
    except OSError:
        return "AI 시작 중"
    for name,text in [("Running PSD assembly","3/3  PSD 조립"),("Building Marigold","2/3  깊이와 순서 계산"),
                      ("Running LayerDiff3D","1/3  몸과 얼굴 파츠 분리")]:
        if name in info:
            tail=info.split(name)[-1]
            if name=="Running LayerDiff3D":
                text="1/3  얼굴 파츠 분리" if (folder/"input"/"head.png").exists() else "1/3  몸 파츠 분리"
            steps=re.findall(r"(\d+)%\|[^\r\n]*?\s(\d+)/(\d+)\s",tail)
            if steps:
                pct,i,n=steps[-1]
                return f"{text}    {i}/{n}  ·  {pct}%"
            return text
    return "모델을 GPU에 불러오는 중"


class Creation:
    def aside(self,title,text,work):
        """Do slow work in a thread while the window stays alive.

        Returns its result, or None after a stop or when the window was closed."""
        from PySide6.QtCore import QEventLoop
        from activity import Task,cancelled
        self.job=task=Task(work)
        self.activity.show(title,text)
        self.update_tools()
        loop=QEventLoop()
        def check():
            if task.poll() is None:
                self.after(30,check)
            else:
                loop.quit()
        self.after(0,check)
        loop.exec()
        if self.quitting or cancelled(self):
            return None
        self.job=None
        self.update_tools()
        return task.result.result()

    def update_tools(self):
        self.managed=engine.ready()
        script=engine.SCRIPT if self.configs.get("nf4",True) else "inference/scripts/inference_psd.py"
        self.custom=bool(self.configs.get("root") and self.configs.get("python")
                         and Path(self.configs["python"]).is_file() and (Path(self.configs["root"])/script).is_file())
        self.split.set(text="설치 중…" if self.installing else "작업 중…" if self.job else
                       "다른 그림으로 시작" if self.managed or self.custom else "AI 엔진 설치",enabled=not self.job)
        self.state_ai.setText("See-through NF4   •   준비 완료" if self.managed and not self.custom else
                              "직접 지정한 See-through" if self.custom else "See-through   •   설치 필요")
        mark(self.state_ai,role="mint" if self.managed or self.custom else "accent")
        self.workflow()
        if not self.job and not self.saving:
            self.activity.hide()

    def setup(self,page="일반"):
        from preferences import open_settings
        self.update_tools()
        open_settings(self,page)

    def reachable(self):
        """False after a message when the drive with the install folder is not connected."""
        if Path(engine.BASE.anchor).exists():
            return True
        mb.showerror("설치 위치","설치 폴더가 있는 드라이브를 찾을 수 없습니다. 드라이브를 연결하거나 환경 설정 → AI 설치에서 폴더를 변경하세요.\n"+str(engine.BASE.parent),parent=self)
        return False

    def start_install(self,mode="full",done=None):
        if self.job or not self.reachable():
            return
        engine.BASE.mkdir(parents=True,exist_ok=True)
        exe=Path(sys.executable).with_name("python.exe")
        self.install_title={"ai":"파츠 분리 AI 설치","ffmpeg":"FFmpeg 설치","basic":"기본 도구 설치","repair":"설치 복구","full":"필수 구성 요소 설치"}[mode]
        log=engine.BASE/"install.log"
        try:
            log.unlink(missing_ok=True)
        except OSError:  # The installer of an earlier window still writes to it.
            log=log.with_name("install-next.log")
        with log.open("wb") as log:
            self.job=subprocess.Popen([str(exe),"-X","utf8",setup_tools.__file__,mode],cwd=engine.BASE,
                                      stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        self.installing=mode
        self.after_install=done
        self.activity.show(self.install_title,"설치 상태 확인 중")
        self.update_tools()
        self.note(self.install_title+"   ·   설치 상태를 확인합니다.")
        self.after(800,self.poll)

    def rigger(self,then,approved=False):
        """True when PSD2Live is ready. Otherwise offer to install it and continue with then."""
        if rigging.ready():
            return True
        if self.job or not self.reachable():
            return False
        if not approved and not mb.ask("PSD2Live 설치","이 작업에는 PSD2Live가 필요합니다. 지금 내려받아 설치할까요?",
                                                  [("설치",True),("취소",False)],self,False):
            return False
        version=self.version
        # Another picture may be opened during the download.
        self.install_rig(lambda:then() if self.version==version else None)
        return False

    def install_rig(self,done=None):
        if self.job or not self.reachable():
            return
        self.rig_folder=rigging.BASE
        self.activity.show("PSD2Live 설치","포터블판 다운로드 및 검증")
        self.job=rigging.start(self.rig_folder)
        self.update_tools()
        self.note("PSD2Live 3.15.0 다운로드 및 설치 중…")
        self.after(500,self.poll_rig,True,done)

    def rig(self,folder=None,*,clip=None,approved=False):
        if self.job:
            return
        if folder is None:
            if len(self.parts)<2:
                self.note("파츠가 한 개입니다. 먼저 자동 제작 또는 직접 배경 제거를 선택하세요.")
                return
        if not self.rigger(lambda:self.rig(folder,clip=clip),approved):
            return
        version=self.version
        timing=self.gallery.prompted if clip else None
        def prepare():
            target=self.write_model(folder)
            return target, bool(target and rigging.reuse_rig(target))
        prepared=self.aside("PSD2Live 자동 리깅","모델 준비 중",prepare)
        if not prepared:
            return
        folder,reused=prepared
        if not folder or self.version!=version:
            return
        self.stop_previews()
        self.requested_clip,self.requested_timing=clip,timing
        self.pending_version,self.rig_folder=version,folder
        if reused:
            self.connect_result(folder,"동일한 PSD와 강도의 검증된 모델을 불러왔습니다.",clip,timing)
            return
        self.job=rigging.start(folder,folder/"character.psd")
        self.activity.show("PSD2Live 자동 리깅","모델 준비 중",log=folder/"rigging.log")
        self.update_tools()
        self.note("PSD2Live   ·   메시, 움직임, 물리 효과와 Cubism 모델 생성 중…")
        self.after(500,self.poll_rig,False)

    def write_model(self,folder):
        """Write what the model is made from, into a new folder unless the parts have one. Returns the folder."""
        parts=[layers.trim_feature(p) for p in self.rigged()]
        if folder is None:
            parent=engine.BASE.parent/"results"
            parent.mkdir(parents=True,exist_ok=True)
            folder=Path(tempfile.mkdtemp(prefix="rig-",dir=parent))
            self.write_file(folder/"character.lms",self.size,self.parts,self.plate)
        self.keep_name(folder)
        if self.plate is not None:
            self.plate.save(folder/"background.png")
        self.write_file(folder/"character.psd",self.size,parts)
        if self.seam_base and self.seam_base[0]==self.version:
            _,base,profile=self.seam_base
            (folder/"profile.txt").write_text(profile,"ascii")
            if profile!="Advanced":
                (folder/"joints.json").write_text(json.dumps(self.joint_settings),"utf8")
            if self.joint_reference is not None:
                self.joint_reference.save(folder/"seam-reference.png")
            if profile!="Advanced" and not (folder/"unmerged.lms").exists():
                self.write_file(folder/"unmerged.lms",self.size,base,self.plate)
        (folder/"strength.txt").write_text(str(self.motion_percent),"ascii")
        return folder

    def keep_name(self,folder):
        if self.source:
            (folder/"name.txt").write_text(self.source.name,"utf8")

    def poll_rig(self,install_only,done=None):
        code=self.job.poll()
        if code is None:
            if not install_only:
                self.preview_ahead()
            self.after(500,self.poll_rig,install_only,done)
            return
        from activity import cancelled
        if cancelled(self):
            self.stop_previews()
            return
        self.job=None
        self.update_tools()
        folder=self.rig_folder
        if code:
            self.stop_previews()
            self.note("PSD2Live 작업 실패   ·   "+str(folder/"rigging.log"))
            report=(folder/"rigging.log").read_text("utf8",errors="replace")
            reason=next((s.strip()[:160] for s in report.splitlines()
                         if "Exception in thread" in s or "Error:" in s),"rigging.log 확인")
            if install_only:
                reason="인터넷 연결과 저장 공간을 확인한 뒤 다시 시도하세요."
            if "FittedEyeMotion" in report:
                reason="눈꺼풀 움직임 계산 오류 · 눈 파츠의 위치와 분리 상태를 확인하세요."
            message="설치에 실패했습니다." if install_only else "리깅에 실패했습니다. PSD와 LMS는 보존했습니다.\n파츠 조정 후 다시 리깅할 수 있어요."
            if mb.askyesno("PSD2Live",message+"\n"+reason+"\n\n결과 폴더를 열까요?",parent=self):
                os.startfile(folder)
        elif install_only:
            self.note("PSD2Live 설치 완료   ·   자동 리깅을 사용할 수 있어요.")
            if done:
                done()
        else:
            # Remarks of PSD2Live on a finished model stay in rigging.log.
            self.note("모델 완성   ·   "+str(folder))
            if self.version==self.pending_version:
                self.connect_result(folder,"모델 저장 완료",
                                    self.requested_clip,self.requested_timing)
            else:
                self.stop_previews()
                os.startfile(folder)

    def ai(self,current=False,auto=False):
        if self.job:
            return
        self.update_tools()
        if not self.managed and not self.custom:
            self.setup("AI 설치")
            return
        if not current:
            path=mb.open_file(self,"캐릭터 그림을 선택하세요",self.folder)
            if not path or not self.discard():
                return
            try:
                size,parts=layers.read(path)
            except (ValueError,OSError) as exc:
                mb.showerror("파일을 열 수 없어요",f"{Path(path).name}\n{exc}",parent=self)
                return
            self.origin=self.source=Path(path)
            self.folder=self.origin.parent
            self.reset(size,parts,self.origin.name)
        self.review_input(auto)

    def review_input(self,auto=False,refine=False,parts_only=False):
        if self.job:
            self.note("진행 중인 작업이 끝나면 배경을 편집할 수 있어요.")
            return
        if getattr(self,"review",None) and not self.review.closed:
            self.review.raise_()
            return
        if parts_only and not (self.managed or self.custom):
            self.setup("AI 설치")
            return
        cutout.Review(self,auto=auto,refine=refine,parts_only=parts_only)

    def start_separation(self,fg,plate,hat,pause,headwear=False,other=None,*,reuse=True):
        """`other` holds the people who stay as they are, None when they were taken out, and whether they are in front."""
        if self.job:
            return
        if not self.managed and not self.custom:
            self.setup("AI 설치")
            return
        root=engine.BASE.parent/"results"
        root.mkdir(parents=True,exist_ok=True)
        version=self.version
        folder=Path(tempfile.mkdtemp(prefix="character-",dir=root))
        source=folder/"input.png"
        config=self.configs if self.custom else engine.config()
        def write():
            """Write what the AI step reads. Returns the character."""
            # The window may be closed before the parts are ready. See Playback.history.
            self.keep_name(folder)
            (folder/"profile.txt").write_text(self.profile,"ascii")
            (folder/"strength.txt").write_text(str(self.motion_percent),"ascii")
            cut=fg.copy()
            cut.paste((0,0,0,0),mask=cut.getchannel("A").point(lambda a:255 if not a else 0))
            # With a background the picture keeps its size.
            above=headroom(cut) if plate is None else 0
            if other and other[0] and (other[0].getbbox() or (0,0))[1]<=2:
                above=0  # The picture cuts this person off. The cut would float in the open.
            def raised(image):
                canvas=Image.new(image.mode,(image.width,image.height+above))
                canvas.paste(image,(0,above))
                return canvas
            sent=raised(cut)
            box=people.closeup(sent) if other else (0,0,*sent.size)
            sent.crop(box).save(source)
            if plate is not None:
                plate.save(folder/"scene.png")
            if hat is not None:
                raised(hat).crop(box).save(folder/"accessory.png")
            if other and (other[0] or plate is not None):
                (folder/"other.json").write_text(json.dumps(dict(size=sent.size,box=box,front=other[1])),"ascii")
                if other[0]:
                    raised(other[0]).save(folder/"other.png")
            token=split_cache.key(source,headwear) if config.get("managed") else None
            return cut,token,reuse and split_cache.restore(folder,token)
        ready=self.aside("AI 파츠 분리","그림을 준비하는 중",write)
        if ready is None or self.version!=version:
            return
        cut,self.split_token,hit=ready
        self.result=folder
        self.pending_profile=self.profile
        self.pending_strength=self.motion_percent
        self.review_parts=pause
        if hit:
            self.note("이전 분리 결과를 사용합니다. 배경과 파츠 보정은 다시 적용합니다.")
            self.load_separation(folder,self.pending_profile)
            return
        self.job=self.separating=external.separate(config,source,self.result,headwear=headwear)
        self.submitted=self.version
        # Show what the AI works on, so it is plain that the background is gone.
        self.sending=(self.version,cut) if plate is None else None
        self.draw()
        self.activity.show("AI 파츠 분리","모델을 불러오는 중")
        self.update_tools()
        self.note("AI 제작 시작   ·   로컬에서 파츠를 분리합니다.")
        self.after(1000,self.poll)

    def poll(self):
        # A queued timer can outlive a cancelled or completed job.
        if self.job is None:
            return
        code=self.job.poll()
        if code is None:
            if self.installing:
                try:
                    message=(engine.BASE/"status.txt").read_text("utf8")
                    self.activity.show(self.install_title,message)
                    self.note(self.install_title+"   ·   "+message)
                except OSError:
                    pass
            else:
                message=progress(self.result)
                self.activity.show("AI 파츠 분리",message)
                self.note(message+"   ·   다른 그림을 열면 결과는 별도 폴더에 저장합니다.")
            self.after(1000,self.poll)
            return
        from activity import cancelled
        if cancelled(self):
            return
        self.job=None
        installing=self.installing
        self.installing=False
        self.update_tools()
        if installing:
            done,self.after_install=self.after_install,None
            if code:
                try:
                    tip=setup_tools.ERROR.read_text("utf8")
                except OSError:
                    tip="설치 로그를 확인하세요."
                self.note(self.install_title+" 실패   ·   환경 설정 → AI 설치에서 다시 시도하세요.")
                retry=mb.ask(self.install_title+" 실패",tip,[("다시 시도",True),("로그 폴더 열기",False),("닫기",None)],self)
                if retry:
                    self.start_install(installing,done)
                elif retry is False:
                    os.startfile(engine.BASE)
            elif done:
                done()
            elif installing=="ai":
                self.note("분리 AI 설치 완료 · 그림을 열고 파츠 분리만 버튼을 누르세요.")
            elif installing=="basic":
                self.note("PSD2Live와 FFmpeg 설치 완료   ·   파츠가 나뉜 PSD를 열어 모델을 만들 수 있어요.")
            else:
                self.note("설치 완료   ·   그림을 열고 자동 배경 제거 후 제작을 누르세요.")
            return
        if code:
            self.sending=None
            self.draw()
            self.note("작업 실패   ·   "+str(self.result/"run.log"))
            try:
                memory="out of memory" in (self.result/"run.log").read_text("utf8",errors="replace").lower()
            except OSError:
                memory=False
            if mb.askyesno("AI 작업 실패","GPU 메모리가 부족합니다. GPU를 쓰는 다른 프로그램을 닫고 다시 시도하세요.\n로그가 있는 폴더를 열까요?" if memory else
                           "GPU 메모리와 모델 설치 상태를 확인하세요.\n로그가 있는 폴더를 열까요?",parent=self):
                os.startfile(self.result)
            return
        split_cache.remember(self.result,getattr(self,"split_token",None))
        if self.submitted!=self.version:
            self.note("편집 중인 그림을 유지했어요. 결과 폴더에서 input.psd를 열 수 있어요.")
            os.startfile(self.result)
            return
        self.load_separation(self.result,getattr(self,"pending_profile","Advanced"))

    def load_separation(self,folder,profile,reuse=False):
        import joints
        import limbs
        import motion
        import seams
        version,settings=self.version,self.joint_settings
        def read():
            size,original=output(folder)
            if profile!="Advanced":
                original=limbs.restore(size,original,layers.read(separated(folder))[1])
            size,original,rest,fit=around(folder,size,original)
            reference=joints.reference(folder,size) or rest
            parts,used=seams.prepare(size,original,profile,settings,reference),profile
            if len(parts)<2:
                parts,used=original,"Advanced"
            plate=None
            if (folder/"scene.png").is_file():
                with Image.open(folder/"scene.png") as im:
                    plate=fit(im.convert("RGBA"))
            if not reuse:
                if used!="Advanced":
                    self.write_file(folder/"unmerged.lms",size,original,plate)
                self.write_file(folder/"character.lms",size,parts,plate)
            return size,original,parts,used,reference,plate
        try:
            found=self.aside("AI 파츠 분리","파츠를 정리하는 중",read)
        except Exception as exc:
            self.sending=None
            self.draw()
            self.note("결과 읽기 실패   ·   "+str(folder))
            mb.showerror("AI 결과 확인",str(exc)+"\n"+str(folder),parent=self)
            return
        if not found:
            return
        if self.version!=version:
            self.note("편집 중인 그림을 유지했어요. 결과 폴더에서 input.psd를 열 수 있어요.")
            os.startfile(folder)
            return
        size,original,parts,profile,reference,plate=found
        self.reset(size,parts,"AI 캐릭터",plate)
        self.seam_base=(self.version,original,profile)
        self.joint_reference=reference
        self.made=folder
        if reuse:
            self.origin=None
            self.source=motion.called(folder)
            self.dirty=True
            self.motion_percent=seams.strength(folder)
            self.note("분리 원본으로 다시 보정했습니다. 파츠를 확인하고 모델 만들기를 누르세요.")
            return
        self.motion_percent=getattr(self,"pending_strength",100)
        self.origin=None
        self.dirty=True
        if getattr(self,"review_parts",False):
            self.note("파츠 분리 완료 · 내보내기에서 PSD로 저장하거나 모델 만들기로 리깅하세요.")
            return
        self.rig(self.result,approved=True)  # The install was agreed to before the separation.
