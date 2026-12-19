# SPDX-License-Identifier: GPL-3.0-only
import io
import json
import math
import zipfile
from dataclasses import dataclass
from pathlib import Path
from PIL import Image
from psd_tools import PSDImage


@dataclass
class Part:
    name: str
    image: Image.Image
    x: int = 0
    y: int = 0
    visible: bool = True
    opacity: int = 255


def demo():
    size,parts=read(Path(__file__).with_name("kuma.png"))
    parts[0].name="쿠마"
    return size,parts


def read(path):
    path = Path(path)
    if path.suffix.lower() == ".lms":
        with zipfile.ZipFile(path) as z:
            data = json.loads(z.read("scene.json"))
            size = tuple(data["size"])
            if len(size) != 2 or not all(type(x) is int and x > 0 for x in size) or math.prod(size) > 64000000:
                raise ValueError("캔버스 크기를 확인하세요.")
            parts = [Part(image=Image.open(io.BytesIO(z.read(f"{i}.png"))).convert("RGBA"), **{k:v for k,v in spec.items() if k in ("name","x","y","visible","opacity")})
                     for i, spec in enumerate(data["parts"])]
    elif path.suffix.lower() == ".psd":
        doc = PSDImage.open(path)
        size = doc.size
        parts = []
        for layer in doc.descendants():
            if layer.is_group() or not layer.width or not layer.height:
                continue
            im = layer.topil()
            if im:
                parts.append(Part(layer.name, im.convert("RGBA"), layer.left, layer.top,
                                  layer.is_visible(), layer.opacity))
    else:
        with Image.open(path) as im:
            size = im.size
            parts = [Part(path.stem, im.convert("RGBA"))]
    if not parts:
        raise ValueError("읽을 수 있는 이미지 레이어가 없습니다.")
    return size, parts


def render(size, parts, scale=1, cache=None):
    out = Image.new("RGBA", tuple(max(1, round(x*scale)) for x in size))
    for p in parts:
        if not p.visible:
            continue
        im=p.image
        x,y=round(p.x*scale),round(p.y*scale)
        target=max(1,round(im.width*scale)),max(1,round(im.height*scale))
        if target!=im.size:
            key=id(im)
            if cache is None:
                im=im.resize(target,Image.Resampling.BILINEAR)
            else:
                if key not in cache or cache[key].size!=target:
                    cache[key]=im.resize(target,Image.Resampling.BILINEAR)
                im=cache[key]
        if p.opacity != 255:
            im = im.copy()
            im.putalpha(im.getchannel("A").point(lambda v: v*p.opacity//255))
        out.alpha_composite(im, (round(x), round(y)))
    return out


def save(path, size, parts):
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".lms":
        with zipfile.ZipFile(path, "w") as z:
            data = {"size": size, "parts": []}
            for i, p in enumerate(parts):
                data["parts"].append({k:v for k,v in vars(p).items() if k != "image"})
                with z.open(f"{i}.png", "w") as f:
                    p.image.save(f, "PNG")
            z.writestr("scene.json", json.dumps(data))
    elif ext == ".psd":
        doc = PSDImage.new("RGBA", size, (0, 0, 0, 0))
        for p in parts:
            layer = doc.create_pixel_layer(p.image, name="Layer", left=p.x, top=p.y, opacity=p.opacity)
            layer.name = p.name
            layer.visible = p.visible
        doc.save(path)
    elif ext == ".png":
        render(size, parts).save(path)
    else:
        raise ValueError("지원하지 않는 형식입니다.")
