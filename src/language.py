# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Interface language. Source and worker messages stay Korean and are translated only when shown."""
from functools import lru_cache
from pathlib import Path
import re

NAMES={"ko":"한국어","en":"English","ja":"日本語"}
HANGUL=re.compile("[ㄱ-ㅎ가-힣]")
# Messages are often joined from parts. Wide separators split first.
SPLIT=[re.compile(p) for p in (r"(\n+)",r"(\s{2,}[·|/•×]\s{2,})",r"(\s{2,})",r"( · )",
                               r"(^[✓▶Ⅱ]\s+|\s+[↓✓▶]$)",r"((?<=[.!?])\s+)",r"(, )")]
current=None


class Raw(str):
    """Text from the user, such as a part name. Never translated."""


def system():
    """The Windows display language when it is supported, otherwise English."""
    try:
        import ctypes
        code=ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff
    except (AttributeError,OSError):
        return "en"
    return {0x12:"ko",0x11:"ja"}.get(code,"en")


def use(code=None):
    global current
    if code not in NAMES:
        import external
        saved=external.settings()
        code=saved.get("language") if isinstance(saved,dict) else None
    current=code if code in NAMES else system()
    return current


@lru_cache(1)
def tables():
    exact={}
    patterns={}
    rows=Path(__file__).with_name("texts.txt").read_text("utf8").splitlines()
    for line in rows:
        if not line or line.startswith("#"):
            continue
        key,*texts=(part.replace("\\n","\n") for part in line.split("¦"))
        forms=[(key,texts)]
        # The same words also appear without their step number or outer separator.
        for cut in (r"^\d/\d\s+",r"^[\s·|/]+|[\s·|/]+$"):
            short=re.sub(cut,"",key)
            if short!=key:
                forms.append((short,[re.sub(cut,"",t) for t in texts]))
        for name,values in forms:
            (patterns if "{" in name else exact).setdefault(name,values)
    def compiled(name):
        parts=re.split(r"(\{[#=]?\})",name)
        return re.compile("".join({"{}":r"((?:(?!\s{2}|\n).)+?)","{=}":r"([^\n]+?)","{#}":r"(-?\d[\d.,]*)"}.get(p) or re.escape(p)
                                  for p in parts)),[p for p in parts if p in ("{}","{=}","{#}")]
    ordered=sorted(patterns,key=lambda n:-len(re.sub(r"\{.?\}","",n)))
    return exact,[(*compiled(n),patterns[n]) for n in ordered]


@lru_cache(4096)
def convert(text,column):
    if not HANGUL.search(text):
        return text
    exact,patterns=tables()
    if text in exact:
        return exact[text][column]
    bare=text.strip(" \n·|")
    if bare and bare!=text:
        at=text.index(bare)
        return text[:at]+convert(bare,column)+text[at+len(bare):]
    if re.match(r"[A-Za-z]:[\\/]",text) and "\n" not in text:
        return text
    for pattern,kinds,values in patterns:
        found=pattern.fullmatch(text)
        if found:
            words=[v if kind=="{=}" else convert(v,column) for kind,v in zip(kinds,found.groups())]
            pieces=re.split(r"\{\}",values[column])
            return "".join(p+(words[i] if i<len(words) else "") for i,p in enumerate(pieces))
    for separator in SPLIT:
        parts=separator.split(text)
        if len(parts)>1:
            return "".join(p if i%2 else convert(p,column) for i,p in enumerate(parts))
    return text


def tr(text):
    if isinstance(text,Raw):
        return text
    text=str(text)
    if current is None:
        use()
    return text if current=="ko" else convert(text,0 if current=="en" else 1)