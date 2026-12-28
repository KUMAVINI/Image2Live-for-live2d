# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Tell the people in a cut-out picture apart. See-through separates one character only.

As a program it runs in the AI environment and finds them. Faces come from a small OpenCV
cascade, outlines from SAM 2.1. The app uses the functions up to `outward`."""
import json
from pathlib import Path
import sys

import numpy as np

import pixels

NAME="other person"  # The part that limbs.still() keeps in place.
FACES=Path(__file__).with_name("animeface.xml")
SMALL=.015  # Less than this share of the figure is an ornament or a leftover, not a person.


def in_front(main,other):
    """Whether the other person covers the main one.

    Where both meet the background, the outline of whoever is in front runs on and
    fills half of the surroundings. The one behind ends there with a corner."""
    r=max(3,round(.03*max(main.shape)))
    rows,cols=np.nonzero(pixels.wider(main,2)&pixels.wider(other,2)&pixels.wider(~(main|other),2))
    y,x=np.ogrid[-r:r+1,-r:r+1]
    disc=y*y+x*x<=r*r
    votes=[]
    while len(rows):
        near=(abs(rows-rows[0])<=r)&(abs(cols-cols[0])<=r)
        y,x=int(rows[near].mean()),int(cols[near].mean())
        rows,cols=rows[~near],cols[~near]
        if min(y,x)>=r and y+r<main.shape[0] and x+r<main.shape[1]:
            a,b=((m[y-r:y+r+1,x-r:x+r+1]&disc).sum() for m in (main,other))
            votes.append((b-a)/(a+b))
    if votes:
        return bool(np.mean(votes)>0)
    # A hand may lie on the body without reaching the background.
    return bool((pixels.wider(main,2)&other).any())


def part(figure,area,front,keep=True):
    """The character and the other people as two pictures. `area` marks the others.

    Whoever is behind goes on a little below the one in front, so no gap opens when they move."""
    from PIL import Image
    alpha=np.asarray(figure)[:,:,3]
    size=max(alpha.shape)
    other=np.asarray(area)>0
    main=(alpha>128)&~other
    faint=(alpha>0)&~main&~other
    # The soft outline belongs to whoever is next to it.
    for _ in range(max(4,round(.01*size))):
        other|=pixels.wider(other)&faint&~main
        main|=pixels.wider(main)&faint&~other
    # The border is never exact. A rim in the colours of the one in front would show behind them.
    rim=max(2,round((.004 if front else .002)*size))
    def behind(area,cover):
        area=area&~pixels.wider(cover,rim)
        whole=pixels.wider(pixels.narrower(area,rim,True),rim)
        return area&(whole|~pixels.wider(cover,4*rim))  # Without the slivers beside the border.
    if front:
        other|=main&~behind(main,other)
    elif keep:
        other=behind(other,main)
    two=[]
    for gone in (other,~other):
        data=np.array(figure)
        data[gone]=0
        two.append(data)
    if keep:
        below,above=two if front else two[::-1]
        hidden=(above[:,:,3]>=250)&(below[:,:,3]==0)
        # Colours at the border may still be mixed. What is hidden starts from those further in.
        clean=np.where(pixels.wider(above[:,:,3]>0,3*rim),0,below[:,:,3])
        grown=below.copy()
        painted=pixels.grow(grown,clean,hidden|(below[:,:,3]>0)&(clean==0),3*rim+round(.02*size))&hidden
        below[painted]=grown[painted]
        below[painted,3]=255
    return Image.fromarray(two[0]),Image.fromarray(two[1]) if keep else None


def closeup(figure):
    """The part of the picture with the character. See-through works at a fixed size, so empty space costs detail."""
    limits=figure.size
    box=figure.getchannel("A").point(lambda a:255 if a>32 else 0).getbbox()
    reach=max(b-a for a,b in zip(box[:2],box[2:]))
    # As much room as headroom() leaves a single character. With more, a hood was left out of every layer.
    # The whole picture grows with the character. It stays below twice the size that See-through returns.
    side=round(max(1.06*reach,.51*max(limits)))
    spans=[min(side,limit) for limit in limits]
    low=[min(max(0,(a+b-span)//2),limit-span) for a,b,span,limit in zip(box[:2],box[2:],spans,limits)]
    return *low,*(a+span for a,span in zip(low,spans))


def outward(size,whole,box):
    """From a result of the given size for `box` back to the whole picture.

    Returns the new canvas, the way the parts move, and the area of the picture that fills the canvas."""
    from math import floor
    spans=[b-a for a,b in zip(box[:2],box[2:])]
    square=size[0]==size[1]  # See cutout.align.
    scale=size[0]/(max(spans) if square else spans[0])
    start=[a-(max(spans)-s)//2 if square else a for a,s in zip(box[:2],spans)]
    move=[floor(v*scale) for v in start]
    # Whole pixels for the parts. The picture gives way by less than one.
    corner=[v-m/scale for v,m in zip(start,move)]
    canvas=tuple(floor((w-c)*scale) for w,c in zip(whole,corner))
    return canvas,tuple(move),(*corner,*(c+n/scale for c,n in zip(corner,canvas)))


def faces(rgb,solid):
    """Boxes (x, y, side) of the faces, the largest first."""
    import cv2
    # OpenCV cannot open a file by name in a non-English folder.
    store=cv2.FileStorage(FACES.read_text("utf8"),cv2.FILE_STORAGE_READ|cv2.FILE_STORAGE_MEMORY)
    net=cv2.CascadeClassifier()
    if not net.read(store.getFirstTopLevelNode()):
        raise ValueError("Invalid face cascade")
    h,w=solid.shape
    scale=min(1,1024/max(w,h))
    grey=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    grey=cv2.equalizeHist(cv2.resize(grey,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA))
    least=max(24,round(.03*max(grey.shape)))
    found=[tuple(int(v/scale) for v in box[:3]) for box in net.detectMultiScale(grey,1.1,5,minSize=(least,least))]
    found=[f for f in found if solid[min(h-1,f[1]+f[2]//2),min(w-1,f[0]+f[2]//2)]]
    found.sort(key=lambda f:-f[2])
    # A print on the clothes or a plush toy is far smaller than the head.
    return [f for f in found if f[2]>=.35*found[0][2]]


def frame(face,others,bounds):
    """Where the whole person with this face may be. Ends at the faces beside it."""
    x,y,side=face
    l,r=x-1.7*side,x+2.7*side
    for ox,oy,o in others:
        if abs(ox+o/2-x-side/2)>.5*side:
            l,r=(l,min(r,ox+.15*o)) if ox>x else (max(l,ox+.85*o),r)
    return [int(v) for v in (max(bounds[0],l),max(bounds[1],y-1.3*side),min(bounds[2],r),bounds[3])]


class Outline:
    """SAM on one picture. Returns the scores of every pixel."""
    def __init__(self,image):
        import torch
        import segment
        self.torch=torch
        self.device,self.processor,self.model=segment.load()
        self.size=image.size
        with torch.inference_mode():
            pixels=self.processor(images=image,return_tensors="pt").pixel_values.to(self.device)
            self.features=self.model.get_image_embeddings(pixels)

    def __call__(self,points,away=(),box=None):
        torch=self.torch
        asked=dict(input_points=[[[list(map(int,p)) for p in (*points,*away)]]],input_labels=[[[1]*len(points)+[0]*len(away)]])
        if box:
            asked["input_boxes"]=[[box]]
        w,h=self.size
        inputs=self.processor(original_sizes=[[h,w]],return_tensors="pt",**asked)
        with torch.inference_mode():
            out=self.model(image_embeddings=list(self.features),multimask_output=not box,
                           **{k:v.to(self.device) for k,v in inputs.items() if k.startswith("input_")})
            return torch.nn.functional.interpolate(out.pred_masks[0].float(),size=(h,w),mode="bilinear")[0].cpu().numpy()


def divide(rgb,solid,found,outline):
    """Give every pixel of the figure to one of the people. 1 is the first face."""
    import cv2
    rows,cols=np.nonzero(solid)
    bounds=cols.min(),rows.min(),cols.max(),rows.max()
    scores=np.stack([outline([(f[0]+f[2]//2,f[1]+f[2]//2)],box=frame(f,[o for o in found if o is not f],bounds))[0] for f in found])
    best=scores.argmax(0)
    # Where only one mask is sure, the pixel is settled. Colours decide the rest.
    seeds=np.zeros(solid.shape,np.int32)
    seeds[~solid]=len(found)+1
    sure=(scores>0).sum(0)==1
    for i in range(len(found)):
        core=cv2.erode((sure&solid&(best==i)).astype(np.uint8),np.ones((7,7),np.uint8))
        seeds[core>0]=i+1
    label=cv2.watershed(cv2.bilateralFilter(rgb,7,40,7),seeds)
    unsettled=(label<1)|(label>len(found))
    label[unsettled]=best[unsettled]+1
    return np.where(solid,label,0).astype(np.uint8)


def blobs(area,least):
    """Connected areas with at least this many pixels, the largest first."""
    import cv2
    _,label,stats,_=cv2.connectedComponentsWithStats(area.astype(np.uint8),connectivity=8)
    order=np.argsort(-stats[1:,cv2.CC_STAT_AREA])+1
    return [label==i for i in order if stats[i,cv2.CC_STAT_AREA]>=least]


def cropped(area):
    """Whether the picture cuts this off at the left, the right or the top."""
    least=.01*max(area.shape)
    return max(area[:,:2].any(1).sum(),area[:,-2:].any(1).sum(),area[:2].any(0).sum())>=least


def pieces(solid,found,outline):
    """Label what reaches into the picture from outside and is not part of the character. That is 1."""
    import cv2
    label=solid.astype(np.uint8)
    figure=blobs(solid,SMALL*solid.sum())
    apart=[b for b in figure[1:] if cropped(b)]
    joined=[]
    if found and outline and cropped(figure[0]):
        rows,cols=np.nonzero(figure[0])
        x,y,side=found[0]
        middle=x+side//2,y+side//2
        # A wider box would take the neighbour in.
        own=outline([middle],box=[int(v) for v in (max(cols.min(),middle[0]-1.3*side),max(rows.min(),y-1.3*side),
                                                   min(cols.max(),middle[0]+1.3*side),rows.max())])[0]>0
        k=np.ones((max(3,round(.006*max(solid.shape))),)*2,np.uint8)
        rest=cv2.morphologyEx((figure[0]&~own).astype(np.uint8),cv2.MORPH_OPEN,k)>0
        for area in blobs(rest,SMALL*solid.sum()):
            if not cropped(area):
                continue
            # A person is an outline of its own, not only what the first one left over.
            depth=cv2.distanceTransform(area.astype(np.uint8),cv2.DIST_L2,5)
            points=[]
            for _ in range(3):
                py,px=np.unravel_index(depth.argmax(),depth.shape)
                points.append((px,py))
                cv2.circle(depth,(int(px),int(py)),max(4,int(1.5*depth[py,px])),0,-1)
            masks=(outline(points,[middle])>0)&figure[0]
            match=[(m&area).sum()/(m|area).sum() for m in masks]
            if max(match)>.6:
                joined.append(masks[int(np.argmax(match))]|(area&~own))
    for i,area in enumerate((*apart,*joined),2):
        label[area]=i
    return label


def find(image,sam):
    """The people in the picture: a label per pixel, how they were told apart, and how many."""
    from PIL import Image
    solid=np.asarray(image.getchannel("A"))>128
    if not solid.any():
        return solid.astype(np.uint8),"",0
    grey=Image.new("RGB",image.size,(125,125,125))
    grey.paste(image,mask=image.getchannel("A"))
    rgb=np.array(grey)
    found=faces(rgb,solid)
    if len(found)>1:
        if not sam:
            return solid.astype(np.uint8),"model",len(found)
        label=divide(rgb,solid,found,Outline(grey))
        return label,"people",len(found)
    # The larger model is only loaded when something may reach in from outside.
    # In a close-up the picture cuts the character itself.
    look=sam and found and found[0][2]<.45*solid.shape[1] and cropped(solid)
    label=pieces(solid,found,Outline(grey) if look else None)
    return label,"piece" if label.max()>1 else "",int(label.max())


def main(folder):
    from PIL import Image
    import segment
    with Image.open(folder/"source.png") as im:
        image=im.convert("RGBA")
    with Image.open(folder/"mask.png") as im:
        image.putalpha(im.convert("L"))
    label,kind,count=find(image,segment.ready())
    Image.fromarray(label).save(folder/"people.png")
    (folder/"people.json").write_text(json.dumps(dict(kind=kind,count=count)),"ascii")


if __name__=="__main__":
    main(Path(sys.argv[1]))
