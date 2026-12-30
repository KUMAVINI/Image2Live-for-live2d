# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Clean the AI layers: rejoin cut fingers, remove specks and match border colours."""
import numpy as np
from PIL import Image, ImageFilter
import layers
from joints import SURFACES
from pixels import narrower, wider as grow

BODY=("handwear","topwear")


def regions(mask):
    """Label 4-connected areas. Returns labels from 1 and their pixel counts."""
    labels=np.zeros(mask.shape,np.int32)
    parent=[0]
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    above=[]
    for y in np.nonzero(mask.any(1))[0]:
        line=np.flatnonzero(np.diff(np.concatenate(([0],mask[y].astype(np.int8),[0]))))
        runs=[]
        k=0
        previous=above if above and above[0][3]==y-1 else []
        for a,b in zip(line[::2].tolist(),line[1::2].tolist()):
            while k<len(previous) and previous[k][1]<=a:
                k+=1
            found=0
            j=k
            while j<len(previous) and previous[j][0]<b:
                other=root(previous[j][2])
                if found and other!=found:
                    parent[max(other,found)]=min(other,found)
                    found=min(other,found)
                else:
                    found=other
                j+=1
            if not found:
                found=len(parent)
                parent.append(found)
            labels[y,a:b]=found
            runs.append((a,b,found,y))
        above=runs
    table=np.array([root(i) for i in range(len(parent))],np.int32)
    ids,table=np.unique(table,return_inverse=True)
    labels=table.astype(np.int32)[labels]
    sizes=np.bincount(labels.ravel(),minlength=len(ids))
    sizes[0]=0
    return labels,sizes


def canvas(part,size):
    image=Image.new("RGBA",size)
    image.paste(part.image,(part.x,part.y))
    return np.array(image)


def crop(part,data,name=None):
    image=Image.fromarray(data)
    box=image.getchannel("A").getbbox()
    return layers.Part(name or part.name,image.crop(box),box[0],box[1],part.visible,part.opacity) if box else None


def usable(part):
    return part.visible and part.opacity==255


def rejoin_hands(original,parts):
    """A finger over the chin ends in the mouth layer, cut where the face crop ends.

    Such a piece would move with the lips. It becomes a hand layer in front of
    the face and overlaps the rest of the hand below the cut."""
    size=original.size
    scale=max(size)/1024
    parts=list(parts)
    face=next((p for p in parts if p.name.strip().lower()=="face" and usable(p)),None)
    if face is None:
        return parts
    solid=canvas(face,size)[:,:,3]>128
    if not solid.any():
        return parts
    bottom=np.flatnonzero(solid.any(1))[-1]
    if bottom>=size[1]-4:
        return parts
    color=np.asarray(original.convert("RGB")).astype(int)
    for p in [p for p in parts if p.name.strip().lower() in ("mouth","nose") and usable(p)]:
        data=canvas(p,size)
        mask=data[:,:,3]>128
        rows=np.flatnonzero(mask.any(1))
        if not len(rows) or abs(rows[-1]-bottom)>2:
            continue
        last=rows[-1]
        xs=np.flatnonzero(mask[last])
        if len(xs)<10*scale:
            continue
        under=None
        for q in sorted((q for q in parts if q.name.strip().lower() in BODY and usable(q)),
                        key=lambda q:BODY.index(q.name.strip().lower())):
            body=canvas(q,size)
            if (body[last+2,xs,3]>128).mean()>.6:
                under=q,body
                break
        if under is None or (np.abs(color[last-1,xs]-color[last+2,xs]).max(1)<40).mean()<.5:
            continue
        # Separate the real mouth, also when a thin outline still connects both.
        piece=None
        for r in range(round(6*scale)+1):
            labels,sizes=regions(narrower(mask,r))
            low=np.unique(labels[max(0,last-r-1):last+1])
            low=low[low>0]
            rest=[i for i in np.flatnonzero(sizes>=60*scale*scale) if i not in low]
            if len(low) and rest:
                piece=np.isin(labels,low)
                keep=np.isin(labels,rest)
                break
        q,body=under
        if piece is None:
            # Sometimes the separator paints one solid cheek patch, but
            # also leaves the fingertip intact on the hand underneath.
            if q.name.strip().lower()!="handwear" or parts.index(q)>=parts.index(face):
                continue
            labels,_=regions((body[:,:,3]>128)&mask)
            ids,counts=np.unique(labels[last,xs],return_counts=True)
            chosen=ids[counts.argmax()]
            if not chosen or counts.max()<.65*len(xs):
                continue
            common=labels==chosen
            top=np.flatnonzero(common.any(1))[0]
            if top<rows[0]+.4*(last-rows[0]) or last-top<6*scale:
                continue
            match=np.abs(body[common,:3].astype(int)-color[common]).max(1)<40
            if match.mean()<.7 or not (solid & common).any():
                continue
            piece=grow(common,max(1,round(scale))) & (data[:,:,3]>0)
            keep=(data[:,:,3]>0)&~piece
        covered=data[:,:,3]>0
        while True:
            a=grow(piece) & covered & ~keep & ~piece
            b=grow(keep) & covered & ~piece & ~keep & ~a
            if not a.any() and not b.any():
                break
            piece|=a
            keep|=b
        exposed=body[:,:,3]>=250
        for other in parts[parts.index(q)+1:]:
            if other.visible and other.opacity:
                exposed&=canvas(other,size)[:,:,3]==0
        depth=round(48*scale)
        band=np.zeros(mask.shape,bool)
        band[last-1:last+1+depth,max(0,xs[0]-depth):xs[-1]+1+depth]=True
        labels,_=regions((band & exposed)|piece)
        chosen=np.unique(labels[piece])
        extra=np.isin(labels,chosen[chosen>0]) & exposed & ~piece
        front=np.zeros_like(data)
        front[piece]=data[piece]
        front[extra]=body[extra]
        index=parts.index(p)
        data[piece]=0
        rest=crop(p,data)
        parts[index:index+1]=([rest] if rest else [])+[crop(q,front)]
    return parts


def clean_borders(original,parts):
    """Give stray pixels to the layer they belong to and paint borders like the picture."""
    from seams import pad_hidden
    size=original.size
    scale=max(size)/1024
    parts=pad_hidden(size,parts,0)
    picture=np.asarray(original)
    color=picture[:,:,:3].astype(np.float32)
    opaque=picture[:,:,3]>=250
    chosen=[i for i,p in enumerate(parts) if usable(p) and p.name.strip().lower() in SURFACES]
    if len(chosen)<2 or len(parts)>250:
        return parts
    owner=np.full(opaque.shape,-1,np.int32)
    guard=np.zeros(opaque.shape,bool)
    for i,p in enumerate(parts):
        if not p.visible or not p.opacity:
            continue
        alpha=canvas(p,size)[:,:,3]
        # A moving detail protects the surface beneath it. Counting it as
        # a surface boundary also paints a copy of its contour into the face.
        if i in chosen:
            owner[alpha>128]=i
        else:
            guard|=alpha>8
    guard=grow(guard,max(2,round(2*scale)))
    first=owner.copy()
    free=opaque & ~guard & np.isin(owner,chosen)

    def border(width):
        edge=np.zeros(opaque.shape,bool)
        for a,b in ((np.s_[1:,:],np.s_[:-1,:]),(np.s_[:,1:],np.s_[:,:-1])):
            change=(owner[a]!=owner[b])&(owner[a]>=0)&(owner[b]>=0)
            edge[a]|=change
            edge[b]|=change
        return grow(edge,width)

    # A border pixel with the colour of the layer next to it was cut on the wrong side.
    blur=ImageFilter.BoxBlur(max(3,round(5*scale)))
    for _ in range(2):
        band=border(max(2,round(3*scale))) & free
        ys,xs=np.nonzero(band)
        if not len(ys):
            break
        own=np.full(len(ys),255.,np.float32)
        best=np.full(len(ys),255.,np.float32)
        target=owner[ys,xs].copy()
        for i in chosen:
            mask=owner==i
            if not mask.any():
                continue
            weight=np.asarray(Image.fromarray(mask).convert("L").filter(blur)).astype(np.float32)[ys,xs]/255
            mean=np.stack([np.asarray(Image.fromarray(np.where(mask,picture[:,:,c],0).astype(np.uint8)).filter(blur))
                           [ys,xs] for c in range(3)],1).astype(np.float32)
            valid=weight>.12
            distance=np.full(len(ys),255.,np.float32)
            distance[valid]=np.abs(mean[valid]/weight[valid,None]-color[ys,xs][valid]).max(1)
            mine=owner[ys,xs]==i
            own[mine]=distance[mine]
            better=~mine & (distance<best)
            best[better]=distance[better]
            target[better]=i
        move=(own>36)&(best<own*.45)
        owner[ys[move],xs[move]]=target[move]
    # Tiny isolated pieces join the layer that surrounds them.
    limit=150*scale*scale
    for i in chosen:
        labels,sizes=regions(owner==i)
        small=np.flatnonzero((sizes>0)&(sizes<limit))
        if not len(small) or len(small)==np.count_nonzero(sizes):
            continue
        speck=np.isin(labels,small)
        pairs=[]
        for a,b in ((np.s_[1:,:],np.s_[:-1,:]),(np.s_[:-1,:],np.s_[1:,:]),(np.s_[:,1:],np.s_[:,:-1]),(np.s_[:,:-1],np.s_[:,1:])):
            hit=speck[a]&(owner[b]!=i)&np.isin(owner[b],chosen)
            pairs.append(np.stack((labels[a][hit],owner[b][hit]),1))
        pairs=np.concatenate(pairs)
        if not len(pairs):
            continue
        votes=np.zeros((len(sizes),len(parts)),np.int32)
        np.add.at(votes,(pairs[:,0],pairs[:,1]),1)
        change=speck & free & (votes.sum(1)>0)[labels]
        owner[change]=votes.argmax(1)[labels][change]
    moved=(owner!=first)&free

    # Bottom to top: exposed border pixels reproduce the picture, whatever their alpha.
    radius=max(2,round(6*scale))
    edge=border(0)
    band=grow(edge,radius) & free
    # Match the seam itself exactly, then fade back to the layer's own
    # shading. A hard cutoff leaves a second outline on smooth gradients.
    core=max(1,round(2*scale))
    blend=np.zeros(edge.shape,np.float32)
    for distance in range(core,radius+1):
        blend+=grow(edge,distance)
    blend/=radius-core+1
    blend=blend*blend*(3-2*blend)
    blend[moved]=1
    under=np.zeros(color.shape,np.float32)
    result=[]
    for i,p in enumerate(parts):
        if i not in chosen:
            result.append(p)
            if p.visible and p.opacity:
                data=canvas(p,size)
                a=data[:,:,3:].astype(np.float32)*p.opacity/65025
                under=under*(1-a)+data[:,:,:3]*a
            continue
        data=canvas(p,size)
        here=moved & (owner==i)
        data[here,:3]=picture[here,:3]
        data[here,3]=255
        # Below half opacity the edge only tints the layer under it.
        data[(moved|band) & (owner<i),3]=0
        a=data[:,:,3].astype(np.float32)/255
        top=band & (owner==i) & (a>.45)
        if top.any():
            w=a[top][:,None]
            target=np.clip((color[top]-under[top]*(1-w))/w,0,255)
            before=data[top,:3]
            data[top,:3]=np.rint(before+(target-before)*blend[top,None]).astype(np.uint8)
        a=a[:,:,None]
        under=under*(1-a)+data[:,:,:3]*a
        part=crop(p,data)
        if part:
            result.append(part)
    return result


def tidy(original,parts):
    return clean_borders(original,rejoin_hands(original,parts))
