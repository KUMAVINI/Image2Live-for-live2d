# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Optional local segmentation using Transformers in the isolated See-through environment."""
import sys
import os
import json
from pathlib import Path

import paths
MODEL=paths.ROOT/"sam2.1-tiny"
REV="de431c4043854a71d8101e17995dfe596bf101a5"
FILES={"model.safetensors":155908064,"config.json":5695,"preprocessor_config.json":683,"processor_config.json":95}


def ready():
    return all((MODEL/name).is_file() and (MODEL/name).stat().st_size==size for name,size in FILES.items())


def install():
    from engine import get
    for name,size in FILES.items():
        digest="48c14467e5cf9e51870511feb72c89688e82dd74523142c0538b663e193ac2a7" if name=="model.safetensors" else None
        get(f"https://huggingface.co/facebook/sam2.1-hiera-tiny/resolve/{REV}/{name}",MODEL/name,digest,size)


def load():
    os.environ.update(HF_HUB_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    import torch
    from transformers import Sam2Model, Sam2Processor
    device="cuda" if torch.cuda.is_available() else "cpu"
    processor=Sam2Processor.from_pretrained(str(MODEL),local_files_only=True)
    return device,processor,Sam2Model.from_pretrained(str(MODEL),local_files_only=True).to(device).eval()


def serve(folder):
    import torch
    from PIL import Image
    device,processor,model=load()
    with Image.open(folder/"source.png") as f:
        source=f.convert("RGBA")
    last=None
    with torch.inference_mode():
        for request in sys.stdin:
            spec=json.loads(request)
            bounds=tuple(spec["bounds"])
            x,y,x2,y2=bounds
            if last!=bounds:
                part=source.crop(bounds)
                image=Image.new("RGB",part.size,(125,125,125))
                image.paste(part,mask=part.getchannel("A"))
                pixels=processor(images=image,return_tensors="pt").pixel_values.to(device)
                features=model.get_image_embeddings(pixels)
                last=bounds
            args={}
            if spec["points"]:
                args["input_points"]=[[[[a-x,b-y] for a,b,k in spec["points"]]]]
                args["input_labels"]=[[[k for a,b,k in spec["points"]]]]
            if spec["box"]:
                a,b,c,d=spec["box"]
                args["input_boxes"]=[[[a-x,b-y,c-x,d-y]]]
            inputs=processor(original_sizes=[[image.height,image.width]],return_tensors="pt",**args)
            prompts={k:v.to(device) for k,v in inputs.items() if k.startswith("input_")}
            pred=model(image_embeddings=list(features),multimask_output=True,**prompts)
            masks=processor.post_process_masks(pred.pred_masks.cpu(),inputs["original_sizes"])[0][0]
            prefix=spec.get("actor")
            prefix=prefix if prefix in ("A","B") else "mask"
            for old in folder.glob(prefix+"-*.png"):
                old.unlink()
            for index,j in enumerate(pred.iou_scores[0,0].argsort(descending=True).tolist()):
                tile=Image.fromarray(masks[j].numpy().astype("uint8")*255)
                mask=Image.new("L",source.size)
                mask.paste(tile,(x,y))
                mask.save(folder/f"{prefix}-{index}.png")
            (folder/"done").touch()


if __name__=="__main__":
    if sys.argv[1]=="install":
        install()
    else:
        serve(Path(sys.argv[1]))
