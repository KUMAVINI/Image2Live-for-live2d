# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
import os
from pathlib import Path


FILE = Path(os.getenv("LOCALAPPDATA") or Path.home())/"LayerMotionStudio"/"theme.txt"
KEYS = "BG PANEL SOFT FG DIM ACC MINT HOVER SELECT STAGE DOT HALO".split()
PALETTES = {
    "KUMA": "17191f 121419 23262f f2f5fc a8b3c6 ffb56f 73ddbf 353a46 40342a 1c1f27 313640 242834",
    "오션 블루": "091423 112239 203956 f0f8ff acc6e0 77caff 70ebde 305478 25486b 142c46 304d69 1c3857",
    "라벤더": "11111d 1b1b2c 2b2b42 faf8ff b6b4ce c6abff 73e8d5 464062 393053 222036 393551 2d2949",
    "벚꽃": "20121e 311f30 492d43 fff3f7 e3baca ffaccd ffd492 69445e 5d3852 392337 613b51 482e43",
    "민트 포레스트": "091c1a 122d29 20443e f1fff9 afd4c8 74ecc3 d2eb93 306155 28554b 163732 31584d 1e443b",
}

def palette(name):
    return dict(zip(KEYS, ("#"+v for v in PALETTES[name].split())))

try:
    current = FILE.read_text("utf8").strip()
except (OSError, UnicodeError):
    current = ""
if current not in PALETTES:
    current = next(iter(PALETTES))
globals().update(palette(current))


def recolor(widget, mapping):
    keys = widget.keys()
    for key in ("background","foreground","activebackground","activeforeground",
                "disabledbackground","disabledforeground","insertbackground",
                "highlightbackground","highlightcolor","selectbackground","selectforeground","troughcolor"):
        if key in keys:
            old = str(widget.cget(key))
            if old in mapping:
                widget.configure(**{key:mapping[old]})
    if hasattr(widget,"normal_color"):
        widget.normal_color = mapping.get(widget.normal_color, widget.normal_color)
    for child in widget.winfo_children():
        recolor(child,mapping)


def apply_theme(app,name):
    global current
    old = palette(current)
    current = name
    new = palette(current)
    globals().update(new)
    recolor(app,{old[k]:new[k] for k in KEYS})
    app.list.rebuild()
    app.gallery.draw()
    app.draw()
    try:
        FILE.parent.mkdir(exist_ok=True,parents=True)
        FILE.write_text(current,"utf8")
    except OSError:
        app.note("테마를 적용했지만 설정을 저장하지 못했어요.")

