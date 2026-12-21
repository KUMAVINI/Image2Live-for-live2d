# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Read PSD2Live clip metadata. No animation curves are synthesized here."""
import hashlib
import json
import math
from pathlib import Path
import re

import engine
import layers

CLIPS={
    "idle":("대기","편안하게 숨 쉬며 대기","대기|숨|호흡|가만|쉬는|편안|차분|기본|idle|breath|\\brest|calm|待機|呼吸|息"),
    "blink":("눈 깜빡임","두 눈을 감았다 뜨기","눈|깜[빡박]|blink|\\beyes?\\b|まばた|瞬き|目"),
    "nod":("끄덕임","고개를 위아래로","끄덕|인사|긍정|위아래|동의|nod|\\byes\\b|\\bagree|うなず|頷|お辞儀|はい"),
    "shake":("도리도리","고개를 좌우로 흔들기","도리|흔들|아니|싫|거절|부정|좌우|shake|no\\b|disagree|首を(?:横に)?振|首振|いいえ"),
    "talk":("말하기","입을 움직이며 대화","말하|말해|대화|말한|입을|이야기|수다|talk|speak|話|喋|しゃべ|口を")
}


def catalog(folder):
    model=folder/"Cubism"/"character.model3.json"
    result={}
    try:
        refs=json.loads(model.read_text("utf-8-sig"))["FileReferences"]["Motions"]
        for name,entries in refs.items():
            key=name.lower()
            if key not in CLIPS:
                continue
            for entry in entries:
                path=(model.parent/entry["File"]).resolve()
                if not path.is_relative_to(model.parent.resolve()) or not path.is_file():
                    continue
                try:
                    content=json.loads(path.read_text("utf-8-sig"))
                    length=float(content["Meta"]["Duration"])
                    if content.get("Curves") and math.isfinite(length) and length>0:
                        result[key]=length
                        break
                except (OSError,ValueError,KeyError,TypeError):
                    continue
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return {}
    return result


def choose(text,available,forced=None):
    words=text.strip().lower()
    if not words:
        raise ValueError("예시처럼 원하는 동작을 적어 주세요.")
    if re.search(r"하지 마|말고|않[고게]|말아|제외|하지마|don.?t\b|\bnot\b|without|except|ないで|せずに|以外",words):
        raise ValueError("원하는 동작만 짧게 적어 주세요.")
    matches=[forced] if forced in available else [k for k in available if re.search(CLIPS[k][2],words)]
    if not matches:
        raise ValueError("일치하는 원본 모션이 없어요. 목록을 확인하세요.")
    if len(matches)>1:
        raise ValueError("한 번에 모션 하나만 선택해 주세요.")
    secs=re.search(r"(\d+(?:\.\d+)?)\s*(?:초|sec|s\b|秒)",words)
    reps=re.search(r"(\d+)\s*(?:번|회|times|x\b|×|回)",words)
    n=int(reps[1]) if reps else 2 if re.search(r"두\s*번|twice|two times|二回",words) else 3 if re.search(r"세\s*번|three times|三回",words) else 1
    key=matches[0]
    length=float(secs[1]) if secs else available[key]*(1.5 if re.search("천천|slow|ゆっくり",words) else .75 if re.search("빠르|빨리|fast|quick|速く|早く",words) else 1)
    if not .2<=length<=60 or not 1<=n<=20:
        raise ValueError("한 번에 0.2~60초, 반복은 1~20회로 지정하세요.")
    return key,round(length,2),n


def signature(size,parts):
    h=hashlib.sha256(str(size).encode())
    for p in parts:
        h.update(repr((p.name,p.image.size,p.x,p.y,p.opacity,p.visible)).encode())
        h.update(p.image.tobytes())
    return h.digest()


def recent():
    root=engine.BASE.parent/"results"
    if not root.is_dir():
        return []
    return sorted((d for d in root.iterdir() if d.is_dir() and (d/"character.psd").is_file()
                   and (d/"Cubism/character.model3.json").is_file()),
                  key=lambda d:(d/"Cubism/character.model3.json").stat().st_mtime,reverse=True)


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


def recover(path,size,parts):
    path=Path(path)
    wanted=signature(size,parts)
    for folder in dict.fromkeys([path.parent,*recent()]):
        psd=folder/"character.psd"
        if not psd.is_file() or not catalog(folder):
            continue
        try:
            if path.resolve()==psd.resolve():
                return folder
            # The PSD for the rig has closed seams. The project beside it keeps the edited parts.
            for source in (psd,folder/"character.lms"):
                if source.is_file() and wanted==signature(*layers.read(source)):
                    return folder
        except Exception:
            continue
    return None


def local_choice(text,available,port):
    """Ask a local OpenAI-compatible model for ONE existing clip identifier only."""
    from http.client import HTTPConnection
    options={k:CLIPS[k][:2] for k in available}
    request=HTTPConnection("127.0.0.1",int(port),timeout=25)
    def query(method,path,data=None):
        request.request(method,path,None if data is None else json.dumps(data).encode(),
                        {"Content-Type":"application/json"})
        response=request.getresponse()
        if response.status!=200:
            raise ValueError("모델 서버 응답을 확인하세요.")
        return json.loads(response.read(262144))
    try:
        model=query("GET","/v1/models")["data"][0]["id"]
        prompt=("Select only one matching motion from these identifiers. If unsupported reply NONE. "
                "Output only the ID, no explanation or code. "+json.dumps(options,ensure_ascii=False))
        answer=query("POST","/v1/chat/completions",dict(model=model,temperature=0,max_tokens=64,
            messages=[dict(role="system",content=prompt),dict(role="user",content=text[:500])]))
        key=answer["choices"][0]["message"]["content"].strip().strip('"').lower()
        if key not in available:
            raise ValueError("모델에서 일치하는 동작을 찾지 못했어요.")
        return choose(text,available,forced=key)
    finally:
        request.close()
