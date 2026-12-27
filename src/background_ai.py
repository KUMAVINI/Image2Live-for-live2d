# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Optional, revision-pinned background extraction backends."""
import os
from pathlib import Path
import sys
import engine

ROOT=engine.BASE/"background"
BIRE="https://huggingface.co/ZhengPeng7/BiRefNet_HR-matting/resolve/235c7cfcaf922db398d9ef61365f7709dea159f0/"
FILES={
    "anime":[
        ("model.safetensors",203982056,"3351563ba8b61a01a66bacb79cf36aabce2da62d88b7606a719f573f23fe5d3e",
         "https://huggingface.co/skytnt/anime-seg/resolve/493cb60893f47441b26ec4fb9a306bce9e342982/model.safetensors"),
        ("isnet.py",18242,"7aac0d67ab7fa8cd6ce2412163e98b704b3e1ff5525ffef4475db739c2da1d45",
         "https://raw.githubusercontent.com/SkyTNT/anime-segmentation/55d874013a2811cdf59c365059174c7823acf5b4/model/isnet.py")],
    "biref":[
        ("model.safetensors",444473596,"a5a4de698739ea5e0e8bbab28e1b293dde95092b87a442d566cbc585c53cef55",BIRE+"model.safetensors"),
        ("birefnet.py",92134,"2a45b4e0ece72d7c4212bca1a988e7d7e52bfe9f98ec59c58b8809c8a8b7a831",BIRE+"birefnet.py"),
        ("BiRefNet_config.py",298,"e7b8c2a74f6cea6a59553d517f71d47f2c1d90e670a13416af17c25fe2f3dc52",BIRE+"BiRefNet_config.py")]
}
PREF=ROOT/"selected.txt"

def ready(key):
    if key=="mask":
        return True
    base=ROOT/key
    return (base/"installed-v1").exists() and all((base/n).is_file() and (base/n).stat().st_size==size
                                                 for n,size,_,_ in FILES[key])

def saved():
    """The way chosen by hand, or "" before the first choice."""
    try:
        return PREF.read_text("ascii").strip()
    except OSError:
        return ""

def selected():
    key=saved()
    return key if key in (*FILES,"mask") and ready(key) else next((k for k in FILES if ready(k)),"mask")

def install(key):
    if key=="lama":
        engine.get("https://github.com/Sanster/models/releases/download/add_big_lama/big-lama.pt",
                   LAMA,LAMA_HASH,LAMA_SIZE)
        return
    base=ROOT/key
    for name,size,digest,url in FILES[key]:
        engine.get(url,base/name,digest,size)
    if key=="biref":
        engine.run(engine.UV,"pip","install","--python",engine.PY,"--no-deps","timm==1.0.22")
    (base/"installed-v1").touch()


def predict(key,source):
    import hashlib
    import types
    os.environ["HF_HUB_OFFLINE"]="1"
    import torch
    from safetensors.torch import load_file
    from PIL import Image, ImageOps
    from torchvision.transforms.functional import to_tensor, normalize

    # Execute only the exact reviewed sources, without using cached bytecode.
    package=types.ModuleType("_background_net")
    package.__path__=[]
    sys.modules[package.__name__]=package
    for name,_,digest,_ in reversed(FILES[key]):
        if name.endswith(".py"):
            path=ROOT/key/name
            code=path.read_bytes()
            if hashlib.sha256(code).hexdigest()!=digest:
                raise ValueError("Invalid model source")
            mod=types.ModuleType(package.__name__+"."+path.stem)
            mod.__package__=package.__name__
            mod.__file__=str(path)
            sys.modules[mod.__name__]=mod
            exec(compile(code,str(path),"exec"),mod.__dict__)
    weights=load_file(str(ROOT/key/"model.safetensors"))
    rgb=Image.new("RGB",source.size,(128,128,128))
    rgb.paste(source,mask=source.getchannel("A"))
    if key=="anime":
        model=mod.ISNetDIS()
        weights={k[4:]:v for k,v in weights.items() if k.startswith("net.")}
        tile=ImageOps.contain(rgb,(1024,1024))
        x,y=(1024-tile.width)//2,(1024-tile.height)//2
        frame=Image.new("RGB",(1024,1024))
        frame.paste(tile,(x,y))
        pixels=to_tensor(frame)
    else:
        model=mod.BiRefNet()
        pixels=normalize(to_tensor(rgb.resize((2048,2048),Image.Resampling.BICUBIC)),
                         [.485,.456,.406],[.229,.224,.225])
    model.load_state_dict(weights)
    del weights
    device="cuda" if torch.cuda.is_available() else "cpu"
    dtype=torch.float16 if device=="cuda" and key=="biref" else torch.float32
    with torch.inference_mode():
        outputs=model.eval().to(device,dtype)(pixels[None].to(device,dtype))
        logits=outputs[0][0] if key=="anime" else outputs[-1]
        mask=logits[0,0].float().sigmoid().cpu()
        if not torch.isfinite(mask).all():
            raise ValueError("Invalid model output")
        image=Image.fromarray((mask*255).round().byte().numpy())
        if key=="anime":
            image=image.crop((x,y,x+tile.width,y+tile.height))
        print(key,device,flush=True)
        return image.resize(source.size,Image.Resampling.BILINEAR)


LAMA=ROOT/"big-lama.pt"
LAMA_SIZE=205669692
LAMA_HASH="344c77bbcb158f17dd143070d1e789f38a66c04202311ae3a258ef66667a9ea9"


def fill_scene(source,mask):
    import hashlib
    import numpy as np
    from PIL import Image,ImageFilter,ImageChops
    import cv2
    import torch
    with LAMA.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=LAMA_HASH:
            raise ValueError("Invalid Big-LaMa checkpoint")
    device="cuda" if torch.cuda.is_available() else "cpu"
    rgb=source.convert("RGB")
    width,height=rgb.size
    ratio=min(1,(1280 if device=="cuda" else 768)/max(width,height))
    w,h=max(1,round(width*ratio)),max(1,round(height*ratio))
    tile=rgb.resize((w,h),Image.Resampling.LANCZOS)
    holes=np.array(mask.resize((w,h),Image.Resampling.BILINEAR))>8
    holes=cv2.dilate(holes.astype(np.uint8),np.ones((9,9),np.uint8))
    if not holes.any() or holes.all():
        raise ValueError("No background around subject")
    # LaMa expects a binary mask and dimensions divisible by 8.
    pad=(0,(-w)%8,0,(-h)%8)
    image=torch.from_numpy(np.array(tile)).permute(2,0,1)[None].float()/255
    region=torch.from_numpy(holes)[None,None].float()
    # PyTorch cannot open this kind of file by name in a non-English folder.
    with LAMA.open("rb") as f:
        model=torch.jit.load(f,map_location=device).eval()
    with torch.inference_mode():
        inputs=[torch.nn.functional.pad(t,pad,mode="replicate").to(device) for t in (image,region)]
        result=model(*inputs)[0,:,:h,:w].clamp(0,1)
        pixels=(result*255).round().byte().permute(1,2,0).cpu().numpy()
    proposal=Image.fromarray(pixels).resize(rgb.size,Image.Resampling.BICUBIC)
    # Blend only the border of the expanded hole. Preserve known pixels elsewhere.
    soft=Image.fromarray(holes*255).filter(ImageFilter.GaussianBlur(1.2)).resize(rgb.size,Image.Resampling.BILINEAR)
    area=ImageChops.lighter(soft,mask.point(lambda a:255 if a>8 else 0))
    print("Big-LaMa",device,flush=True)
    return Image.composite(proposal,rgb,area)



if __name__=="__main__":
    install(sys.argv[1])
