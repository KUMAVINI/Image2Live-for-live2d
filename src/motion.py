# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Read PSD2Live clip metadata. No animation curves are synthesized here."""
import hashlib
import json
import math
from pathlib import Path

import engine
import layers

CLIPS={
    "idle":("대기","편안하게 숨 쉬며 대기"),
    "blink":("눈 깜빡임","두 눈을 감았다 뜨기"),
    "nod":("끄덕임","고개를 위아래로"),
    "shake":("도리도리","고개를 좌우로 흔들기"),
    "talk":("말하기","입을 움직이며 대화"),
    "headtilt":("갸웃","고개를 옆으로 기울이기"),
    "sway":("살랑살랑","몸을 좌우로 흔들기"),
    "idlecute":("귀여운 대기","몸을 가볍게 흔들며 대기"),
    "shy":("수줍음","수줍게 고개 숙이기"),
    "listen":("귀 기울이기","시선을 맞추고 두 번 작게 끄덕이기"),
    "wink":("윙크","한쪽 눈을 감고 미소로 인사"),
    "startle":("깜짝 반응","움찔한 뒤 천천히 긴장 풀기"),
    "giggle":("웃음 터지기","눈웃음과 함께 두 번 들썩이기"),
    "ponder":("생각에 잠기기","위를 보다 문득 고개 들기"),
    "drowse":("잠과 싸우기","눈이 감기고 고개가 떨어지다 깨기"),
    "search":("두리번거리기","눈으로 먼저 찾고 고개 돌리기"),
    "thanks":("정중한 인사","미소 짓고 허리와 고개를 숙이기"),
    "wave":("손 흔들기","한 손을 들어 인사"),
    "cheer":("환호","두 손을 들고 기뻐하기"),
    "crouch":("웅크리기","무릎을 굽혔다 펴기"),
    "weightshift":("중심 이동","한쪽 다리에 기대기"),
    "legkick":("다리 차기","발끝으로 가볍게 차기"),
}
# New models no longer get these. Models made earlier keep and play them.
RETIRED=("blink","sway","idlecute","crouch","weightshift","legkick")


def catalog(folder,name="Cubism"):
    model=folder/name/"character.model3.json"
    result={}
    try:
        refs=json.loads(model.read_text("utf-8-sig"))["FileReferences"]["Motions"]
        for name,entries in refs.items():
            for entry in entries:
                # PSD2Live lists both idle motions in one group.
                key="idlecute" if ".idlecute" in entry["File"].lower() else name.lower()
                if key not in CLIPS or key in result:
                    continue
                path=(model.parent/entry["File"]).resolve()
                if not path.is_relative_to(model.parent.resolve()) or not path.is_file():
                    continue
                try:
                    content=json.loads(path.read_text("utf-8-sig"))
                    length=float(content["Meta"]["Duration"])
                    if content.get("Curves") and math.isfinite(length) and length>0:
                        result[key]=length
                except (OSError,ValueError,KeyError,TypeError):
                    continue
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return {}
    return {k:result[k] for k in CLIPS if k in result}


def drop_blink(folder):
    """Take PSD2Live's blink motion out of written model files.

    The project keeps it: without it PSD2Live leaves out the EyeBlink group, by which
    other programs let the eyes blink on their own."""
    for path in Path(folder).rglob("*.model3.json"):
        model=json.loads(path.read_text("utf-8-sig"))
        gone={e["File"] for e in model["FileReferences"].get("Motions",{}).pop("Blink",[])}
        if not gone:
            continue
        path.write_text(json.dumps(model,ensure_ascii=False,indent=2),"utf8")
        for settings in path.parent.glob("*.vtube.json"):
            data=json.loads(settings.read_text("utf-8-sig"))
            data["Hotkeys"]=[k for k in data.get("Hotkeys") or [] if k.get("File") not in gone]
            settings.write_text(json.dumps(data,ensure_ascii=False,indent=2),"utf8")
        for name in gone:
            file=(path.parent/name).resolve()
            if file.is_relative_to(path.parent.resolve()):
                file.unlink(missing_ok=True)


def signature(size,parts):
    h=hashlib.sha256(str(size).encode())
    for p in parts:
        h.update(repr((p.name,p.image.size,p.x,p.y,p.opacity,p.visible)).encode())
        h.update(p.image.tobytes())
    return h.digest()


def title(folder):
    """The name of a motion that was made for a model."""
    def read(file,key):
        try:
            return str(json.loads((folder/file).read_text("utf8"))[key])
        except (OSError,ValueError,KeyError,TypeError):
            return ""
    name=read("selected.json","name")
    # PSD2Live gives every motion from a voice the same name.
    return name if name not in ("","Audio Lip Sync") else Path(read("sequence.json","wav")).stem or name


def own(folder):
    """The motions made for a model, newest first."""
    result=[]
    for meta in folder.glob("motion-*/sequence.json") if folder else ():
        place=meta.parent
        try:
            spec=json.loads(meta.read_text("utf8"))
            frames=sum(1 for _ in (place/"frames").glob("*.png"))
            # Stopped while it was drawn. Older ones have no mark, only fewer frames than planned.
            if (place/"unfinished").exists() or not frames or frames<.9*spec.get("frame_count",0):
                continue
            name,sound=title(place),spec.get("wav")
            if not name:
                continue
            result.append(dict(folder=place,name=name,seconds=float(spec.get("seconds") or max(1,frames-1)/spec["fps"]),
                               voice=bool(sound),loop=spec.get("loop",False),
                               editable=any((place/n).is_file() for n in ("keys.json","take.json")),made=meta.stat().st_mtime))
        except (KeyError,ValueError,TypeError,ZeroDivisionError,OSError):
            continue
    return sorted(result,key=lambda m:m["made"],reverse=True)


def drafts(folder):
    """New motions that were left unfinished, the last one first."""
    return sorted(folder.glob("draft-motion*.json"),key=lambda p:p.stat().st_mtime,reverse=True) if folder else []


def new_draft(folder):
    """A file for the next unfinished motion."""
    names=(f"draft-motion{end}.json" for end in ("",*(f"-{i}" for i in range(2,10000))))
    return next(folder/n for n in names if not (folder/n).exists())


def others(folder,most=12):
    """Motions that can be edited from the other works, newest first, with the name of their character."""
    found=[m|dict(work=called(place)) for place in recent() if place!=folder for m in own(place) if m["editable"]]
    return sorted(found,key=lambda m:m["made"],reverse=True)[:most]


def rename(folder,name):
    for file in ("selected.json","keys.json"):
        path=folder/file
        if path.is_file():
            path.write_text(json.dumps(json.loads(path.read_text("utf8"))|dict(name=name),ensure_ascii=False),"utf8")


def recycle_motion(parent,folder):
    """Move one motion of a model, or an unfinished one, to the Recycle Bin."""
    folder=Path(folder).resolve()
    if folder.parent==Path(parent).resolve() and (folder.name.startswith("motion-") and folder.is_dir()
            or folder.name.startswith("draft-motion") and folder.is_file()):
        _recycle(folder)


def recent():
    root=engine.BASE.parent/"results"
    if not root.is_dir():
        return []
    return sorted((d for d in root.iterdir() if d.is_dir() and (d/"character.psd").is_file()
                   and (d/"Cubism/character.model3.json").is_file()),
                  key=lambda d:(d/"Cubism/character.model3.json").stat().st_mtime,reverse=True)


def separations():
    """Works in which the AI has finished the parts and no model was made. The list of parts is written last."""
    root=engine.BASE.parent/"results"
    if not root.is_dir():
        return []
    return [d for d in root.iterdir() if all((d/name).is_file() for name in ("input.psd","input.psd.json","input/src_img.png"))
            and not (d/"Cubism/character.model3.json").is_file()]


def called(folder):
    """The file that a saved work was made from. Only its name is known. None for works of earlier versions."""
    try:
        name=Path((folder/"name.txt").read_text("utf8").strip()).name
    except (OSError,ValueError):
        return None
    return Path(name) if name else None


def _recycle(folder):
    """Send one folder to the Windows Recycle Bin."""
    import ctypes
    from ctypes import wintypes as w
    class Operation(ctypes.Structure):
        _fields_=[("hwnd",w.HWND),("func",w.UINT),("source",w.LPCWSTR),("target",w.LPCWSTR),
                  ("flags",w.WORD),("aborted",w.BOOL),("mappings",ctypes.c_void_p),("title",w.LPCWSTR)]
    names=ctypes.create_unicode_buffer(str(folder)+"\0")  # The list ends with two nulls.
    # ALLOWUNDO, NOCONFIRMATION, SILENT, NOERRORUI. WANTNUKEWARNING still asks
    # before a permanent delete on drives without a Recycle Bin.
    request=Operation(None,3,ctypes.cast(names,w.LPCWSTR),None,0x40|0x10|0x4|0x400|0x4000)
    ctypes.windll.shell32.SHFileOperationW(ctypes.byref(request))


def trash(folders):
    """Recycle result folders. Returns those still on disk."""
    root=(engine.BASE.parent/"results").resolve()
    for folder in folders:
        # Never follow a link out of the results folder.
        if folder.resolve().parent==root and folder.is_dir():
            _recycle(folder.resolve())
    return [f for f in folders if f.exists()]


def holds(path,size,parts):
    """Whether a file has exactly these parts. Names and places rule out most files before any pixel is read."""
    rows=[(p.name,p.x,p.y,p.image.size,p.visible,p.opacity) for p in parts]
    return layers.outline(path)==(tuple(size),rows) and signature(*layers.read(path))==signature(size,parts)


def recover(path,size,parts):
    path=Path(path)
    for folder in dict.fromkeys([path.parent,*recent()]):
        psd=folder/"character.psd"
        if not psd.is_file():
            continue
        try:
            # The PSD for the rig has closed seams. The project beside it keeps the edited parts.
            if (path.resolve()==psd.resolve() or any(source.is_file() and holds(source,size,parts)
                    for source in (psd,folder/"character.lms"))) and catalog(folder):
                return folder
        except Exception:
            continue
    return None
