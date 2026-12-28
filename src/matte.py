# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Offline foreground masks and fixed background plates using the installed OpenCV."""
import sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image


def process(folder,task):
    if task in ("plate","lama"):
        source=Image.open(folder/"scene-source.png").convert("RGBA")
        if task=="lama":
            from background_ai import fill_scene,install,LAMA,LAMA_SIZE
            if not LAMA.is_file() or LAMA.stat().st_size!=LAMA_SIZE:
                install("lama")
            fill_scene(source,Image.open(folder/"mask.png").convert("L")).save(folder/"plate.png")
            return
    else:
        source=Image.open(folder/"source.png").convert("RGBA")
    if task in ("anime","biref"):
        from background_ai import predict
        predict(task,source).save(folder/"auto.png")
        return
    w,h=source.size
    ratio=min(1,900/max(w,h))
    size=(max(1,round(w*ratio)),max(1,round(h*ratio)))
    if min(size)<12:
        raise ValueError("Image too narrow")
    rgb=np.array(source.convert("RGB").resize(size,Image.Resampling.LANCZOS))
    alpha=np.array(source.getchannel("A").resize(size))
    if task=="plate":
        active=np.array(Image.open(folder/"mask.png").convert("L").resize(size))
        holes=cv2.dilate((active>8).astype("uint8"),np.ones((5,5),np.uint8))
        if not np.any(holes==0):
            raise ValueError("No background around subject")
        filled=cv2.inpaint(rgb,holes,4,cv2.INPAINT_TELEA)
        result=Image.fromarray(filled).resize((w,h),Image.Resampling.BICUBIC)
        area=Image.fromarray(holes*255).resize((w,h),Image.Resampling.BILINEAR)
        Image.composite(result,source.convert("RGB"),area).save(folder/"plate.png")
        return

    # Use the outer edge as a prior, not a hard crop. User strokes take priority.
    marks=np.array(Image.open(folder/"marks.png").resize(size,Image.Resampling.NEAREST))
    y,x=np.ogrid[-1:1:complex(size[1]),-1:1:complex(size[0])]
    labels=np.where((x/.79)**2+((y-.13)/1.29)**2<1,cv2.GC_PR_FGD,cv2.GC_PR_BGD).astype("uint8")
    labels[(abs(x)>.987)|(y<-.987)]=cv2.GC_BGD
    labels[(abs(x)<.085)&(y>-.36)&(y<.17)]=cv2.GC_FGD
    if np.isin(marks,(1,3,5)).any():
        labels[labels==cv2.GC_FGD]=cv2.GC_PR_FGD
    labels[(marks==1)|(marks==3)|(marks==5)]=cv2.GC_FGD
    labels[(marks==2)|(alpha<8)]=cv2.GC_BGD
    if len(np.unique(labels%2))<2:
        raise ValueError("Need foreground and background")
    cv2.grabCut(rgb,labels,None,None,None,4,cv2.GC_INIT_WITH_MASK)
    mask=(labels%2)*255
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    mask=cv2.GaussianBlur(mask,(3,3),.65)
    Image.fromarray(mask).resize((w,h),Image.Resampling.BILINEAR).save(folder/"auto.png")


if __name__=="__main__":
    process(Path(sys.argv[1]),sys.argv[2])
