# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
import io
import json
import math
import zipfile
from dataclasses import dataclass
from pathlib import Path
from PIL import Image, ImageOps
from psd_tools import PSDImage
from psd_tools.constants import Compression, Tag
from psd_tools.psd.header import FileHeader
from psd_tools.psd.layer_and_mask import LayerRecords

from language import tr


@dataclass
class Part:
    name: str
    image: Image.Image
    x: int = 0
    y: int = 0
    visible: bool = True
    opacity: int = 255


def kind(name):
    """The name without its side: `handwear left` is handwear."""
    name=name.strip().lower()
    for side in (" left"," right"):
        if name.startswith(("handwear","legwear","footwear")) and name.endswith(side):
            return name[:-len(side)]
    return name


# Pillow opens no larger picture. An LMS file above it could be saved but not opened again.
LIMIT=2*Image.MAX_IMAGE_PIXELS


def picture(path):
    """A picture file as RGBA, turned upright. OSError when it cannot be opened."""
    try:
        with Image.open(path) as im:
            # Photos are often stored sideways with a note on how to turn them.
            im=ImageOps.exif_transpose(im)
            if im.mode.startswith("I;16"):
                # Pillow would cut 16-bit grey off at 255 instead of scaling it.
                import numpy as np
                im=Image.fromarray((np.asarray(im)>>8).astype(np.uint8))
            return im.convert("RGBA")
    except Image.DecompressionBombError as exc:
        raise OSError("그림이 너무 커서 열 수 없어요. 약 1억 7,800만 픽셀(예: 13,300 × 13,300)까지 열 수 있어요.") from exc
    except (OSError, MemoryError):
        raise
    except Exception as exc:
        # Damaged pictures raise all kinds of errors.
        raise OSError("파일이 손상됐거나 읽을 수 없는 형식입니다.") from exc


def demo():
    size,parts=read(Path(__file__).with_name("kuma.png"))
    parts[0].name=tr("쿠마")
    return size,parts


def read(path):
    """Canvas size and parts of a file. ValueError or OSError when it cannot be read."""
    try:
        return load(path)
    except (ValueError, OSError, MemoryError):
        raise
    except Exception as exc:
        # Damaged archives and layers raise all kinds of errors.
        raise ValueError("파일이 손상됐거나 읽을 수 없는 형식입니다.") from exc


def settings(spec):
    return {k:v for k,v in spec.items() if k in ("name","x","y","visible","opacity")}


def load(path):
    path = Path(path)
    if path.suffix.lower() == ".lms":
        with zipfile.ZipFile(path) as z:
            data = json.loads(z.read("scene.json"))
            size = tuple(data["size"])
            if len(size) != 2 or not all(type(x) is int and x > 0 for x in size) or math.prod(size) > LIMIT:
                raise ValueError("캔버스 크기를 확인하세요.")
            parts = [Part(image=Image.open(io.BytesIO(z.read(f"{i}.png"))).convert("RGBA"), **settings(spec))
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
        image = picture(path)
        size = image.size
        parts = [Part(path.stem, image)]
    if not parts:
        raise ValueError("읽을 수 있는 이미지 레이어가 없습니다.")
    return size, parts


def outline(path):
    """Canvas size and (name, x, y, image size, visible, opacity) of each part in a PSD or LMS file, without its pixels.

    For files of this app, whose PSDs have no groups."""
    path = Path(path)
    if path.suffix.lower() == ".lms":
        with zipfile.ZipFile(path) as z:
            data = json.loads(z.read("scene.json"))
            rows = []
            for i, spec in enumerate(data["parts"]):
                with z.open(f"{i}.png") as f, Image.open(f) as im:
                    p = Part(image=im, **settings(spec))
                    rows.append((p.name, p.x, p.y, im.size, p.visible, p.opacity))
            return tuple(data["size"]), rows
    # PSDImage would read the whole file, which takes seconds for a folder full of results.
    with path.open("rb") as f:
        head = FileHeader.read(f)
        for _ in range(2):  # The colour table and the resources, each after its length.
            f.seek(int.from_bytes(f.read(4)), 1)
        f.seek(8*head.version, 1)  # The lengths of all layer data and of the layers.
        records = LayerRecords.read(f, int.from_bytes(f.read(2), signed=True), version=head.version)
    return (head.width, head.height), [
        (p.tagged_blocks.get_data(Tag.UNICODE_LAYER_NAME, p.name), p.left, p.top, (p.width, p.height), p.flags.visible, p.opacity)
        for p in records if p.width and p.height]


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


def bleed(image, rings=16):
    """Give fully transparent pixels the colour of the nearest painted edge.

    Visible pixels are unchanged. Texture filtering and mipmaps in Cubism and
    PSD2Live sample neighbours across the edge. Black RGB under alpha 0 would
    otherwise print a dark line where two parts meet."""
    import numpy as np
    import pixels
    data = np.array(image.convert("RGBA"))
    alpha = data[:, :, 3]
    clear = alpha == 0
    if clear.all() or not clear.any():
        return image
    painted = pixels.grow(data, alpha, clear, rings)
    far = clear & ~painted
    if far.any():
        weight = alpha[~clear].astype(np.int64)
        data[far, :3] = weight @ data[~clear][:, :3].astype(np.int64) // weight.sum()
    return Image.fromarray(data)


def trim_feature(part):
    """Exclude distant, isolated faint pixels from facial rig bounds, preserving fine lines."""
    if part.name.strip().lower() not in {
        "mouth","nose","eyebrow","eyelash","irides","eyewhite","입","코","눈썹","속눈썹"
    }:
        return part
    from PIL import ImageChops, ImageFilter, ImageOps
    alpha=part.image.getchannel("A")
    mask=alpha.point(lambda a:255 if a>32 else 0)
    bounds=mask.getbbox()
    if not bounds:
        return part
    # Pad first so the kernel also checks isolated pixels on the last row/column.
    w,h=alpha.size
    neighbors=ImageOps.expand(mask,1).filter(
        ImageFilter.Kernel((3,3),(1,1,1,1,0,1,1,1,1),scale=1)
    ).crop((1,1,w+1,h+1))
    strong=alpha.point(lambda a:255 if a>=96 else 0)
    core=ImageChops.darker(mask,ImageChops.lighter(neighbors,strong)).getbbox()
    if not core or max(abs(a-b) for a,b in zip(bounds,core))<12:
        return part
    x,y,r,b=core
    x,y=max(0,x-3),max(0,y-3)
    cropped=part.image.crop((x,y,min(w,r+3),min(h,b+3)))
    return Part(part.name,cropped,part.x+x,part.y+y,part.visible,part.opacity)


def split_eye_pairs(parts):
    """Preserve pixel coordinates while separating paired eye islands on tilted faces."""
    result=[]
    for p in parts:
        if p.name.strip().lower() not in ("eyewhite","irides","eyelash","eyebrow"):
            result.append(p)
            continue
        alpha=p.image.getchannel("A").point(lambda a:255 if a>32 else 0)
        cols=alpha.getprojection()[0]
        w,h=p.image.size
        gaps=[i for i in range(w//3,2*w//3) if not cols[i]]
        if not gaps:
            result.append(p)
            continue
        mid=min(gaps,key=lambda x:abs(x-w/2))
        halves=[]
        for start,end,side in ((0,mid,"left"),(mid,w,"right")):
            tile=p.image.crop((start,0,end,h))
            # A faint bridge across the nose can double gaze travel after
            # splitting. Fit each eye to its own opaque outline plus a small halo.
            box=alpha.crop((start,0,end,h)).getbbox()
            if box:
                l,t,r,b=box
                box=max(0,l-2),max(0,t-2),min(tile.width,r+2),min(tile.height,b+2)
                halves.append(Part(p.name+" "+side,tile.crop(box),p.x+start+box[0],
                                   p.y+box[1],p.visible,p.opacity))
        result.extend(halves if len(halves)==2 else [p])
    return result


def preview_eyes(parts):
    """Bind large irises to their whites in the raster copy only. Keep eyelids separate."""
    names=[p.name.strip().lower() for p in parts]
    if names.count("eyewhite")!=1 or names.count("irides")!=1:
        return parts
    i=names.index("eyewhite")
    if names.index("irides")!=i+1:
        return parts
    white,iris=parts[i:i+2]
    if not all(p.visible and p.opacity==255 for p in (white,iris)):
        return parts
    halves=split_eye_pairs([white,iris])
    if len(halves)!=4:
        return parts
    # Large iris meshes are prone to raster clipping during the second blink.
    if not all(a.image.height>=.8*b.image.height for a,b in zip(halves[2:],halves[:2])):
        return parts
    from part_editor import merge_parts
    merged,_=merge_parts(parts,i,[i,i+1])
    return merged


def hooded(parts):
    return any(p.name.strip().lower() in ("hood back","headwear hood") for p in parts)


def occluded(parts):
    """Respect opaque bangs covering an iris, just like a hood."""
    if hooded(parts):
        return True
    parts=split_eye_pairs(parts)  # One covered eye counts, whether or not the two are apart already.
    for i,p in enumerate(parts):
        if "irides" not in p.name.lower() or not p.visible:
            continue
        eye=p.image.getchannel("A")
        for hair in parts[i+1:]:
            if hair.name.lower().strip()!="front hair" or not hair.visible or hair.opacity<230:
                continue
            x,y=p.x-hair.x,p.y-hair.y
            alpha=hair.image.getchannel("A").crop((x,y,x+eye.width,y+eye.height))
            from PIL import ImageChops
            mass=sum(eye.tobytes())
            if mass and sum(ImageChops.multiply(eye,alpha).tobytes())>.70*mass:
                return True
    return False


def rig_parts(parts):
    """Translate the editable layers to PSD2Live's semantic names without moving pixels."""
    from dataclasses import replace
    from mouth import pair
    parts=pair(parts)
    names=[p.name.lower().strip() for p in parts]
    out=[replace(p,name="headwear hood") if p.name.strip().lower()=="hood back" else p for p in parts]
    required=("eyewhite","irides","eyelash")
    if not all(names.count(name)==1 for name in required):
        return out
    split=split_eye_pairs(out)
    keys=[p.name.lower().strip() for p in split]
    if not all(name+" "+side in keys for name in required for side in ("left","right")):
        return out
    # Keep the sides distinct after PSD2Live normalizes the directional tokens.
    for i,p in enumerate(split):
        name,_,side=p.name.lower().rpartition(" ")
        if name in (*required,"eyebrow") and side in ("left","right"):
            split[i]=replace(p,name=side+" "+name+(" A" if side=="left" else " B"))
    return split


def resting_face(parts):
    """Merge one visible mouth into a copy of its face for non-speaking previews."""
    faces=[i for i,p in enumerate(parts) if p.name.strip().lower() in ("face","얼굴")]
    mouths=[i for i,p in enumerate(parts) if p.name.strip().lower() in ("mouth","입")]
    if len(faces)!=1 or len(mouths)!=1 or faces[0]>=mouths[0]:
        return None
    face,mouth=parts[faces[0]],parts[mouths[0]]
    if not (face.visible and face.opacity==255 and mouth.visible and mouth.opacity):
        return None
    x,y=mouth.x-face.x,mouth.y-face.y
    if x<0 or y<0 or x+mouth.image.width>face.image.width or y+mouth.image.height>face.image.height:
        return None
    # Respect stacking when another layer overlaps the mouth.
    for other in parts[faces[0]+1:mouths[0]]:
        if other.visible and other.opacity:
            a,b=mouth.x-other.x,mouth.y-other.y
            from PIL import ImageChops
            above=other.image.getchannel("A").crop((a,b,a+mouth.image.width,b+mouth.image.height))
            if ImageChops.darker(above,mouth.image.getchannel("A")).getbbox():
                return None
    merged=face.image.copy()
    lip=mouth.image.copy()
    if mouth.opacity!=255:
        lip.putalpha(lip.getchannel("A").point(lambda v:v*mouth.opacity//255))
    merged.alpha_composite(lip,(x,y))
    result=list(parts)
    result[faces[0]]=Part(face.name,merged,face.x,face.y)
    result.pop(mouths[0])
    return result


def read_plate(path,size):
    path=Path(path)
    if path.suffix.lower()==".lms":
        with zipfile.ZipFile(path) as z:
            if "background.png" not in z.namelist():
                return None
            with z.open("background.png") as f, Image.open(f) as im:
                if im.size==tuple(size):
                    return im.convert("RGBA")
    elif path.name=="character.psd" and (path.parent/"background.png").is_file():
        with Image.open(path.parent/"background.png") as im:
            if im.size==tuple(size):
                return im.convert("RGBA")
    return None


def save(path, size, parts,plate=None):
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".lms":
        with zipfile.ZipFile(path, "w") as z:
            if plate is not None:
                with z.open("background.png","w") as f:
                    plate.save(f,"PNG")
            data = {"size": size, "parts": []}
            for i, p in enumerate(parts):
                data["parts"].append({k:v for k,v in vars(p).items() if k != "image"})
                with z.open(f"{i}.png", "w") as f:
                    p.image.save(f, "PNG")
            z.writestr("scene.json", json.dumps(data))
    elif ext == ".psd":
        # psd-tools would blend all layers again for the merged picture, which takes seconds.
        merged = Image.new("RGBA", size, "black")
        merged.alpha_composite(render(size, parts))
        doc = PSDImage.frompil(merged, Compression.RAW)
        for p in parts:
            layer = doc.create_pixel_layer(bleed(p.image), name="Layer", left=p.x, top=p.y, opacity=p.opacity)
            layer.name = p.name
            layer.visible = p.visible
        doc._updated = False
        doc.save(path)
    elif ext == ".png":
        render(size, parts).save(path)
    else:
        raise ValueError("지원하지 않는 형식입니다.")
