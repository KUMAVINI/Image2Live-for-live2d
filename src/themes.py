# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Colour palettes. Kept free of Qt so worker processes can import it."""
import os
from pathlib import Path


FILE = Path(os.getenv("LOCALAPPDATA") or Path.home())/"LayerMotionStudio"/"theme.txt"
KEYS = "BG PANEL SOFT FG DIM ACC MINT HOVER SELECT STAGE DOT HALO".split()
PALETTES = {
    "모노크롬 누아르": "0b0b0c 131314 222225 f5f5f6 a6a6ad ffffff d4d4d8 343438 2c2c30 101011 303034 1c1c1f",
    "모노크롬 페이퍼": "f2f2f3 ffffff e6e6e9 17171a 5c5c66 18181b 44444d d8d8dd dcdce1 f7f7f8 c9c9d0 ececef",
    "딥 에메랄드": "0a1214 0f1a1d 1c2c30 eef8f4 9db5ae 34d399 8ce8c3 28413f 17392f 0d1719 2a4142 142826",
    "미드나잇 오션": "08111f 0d1a2e 1a2c47 eef6ff 9fb5d0 38bdf8 7dd3fc 27416a 16385a 0b1628 28415f 13284a",
    "옵시디언 앰버": "100e0c 191613 2b2621 f8f3ea b9ad9c f59e0b fcd34d 40372d 40300f 151210 40382d 28221a",
    "네뷸라 오로라": "0e0b1a 161127 281f42 f5f1ff b3a8cf a78bfa 67e8d4 3b2f60 34265f 130f22 3b3159 231a3d",
}
ABOUT = {
    "모노크롬 누아르": "다크 · 순수한 흑백 미니멀",
    "모노크롬 페이퍼": "라이트 · 미니멀 흑백 종이 질감",
    "딥 에메랄드": "어두운 테마 · 클래식 에메랄드 그린",
    "미드나잇 오션": "어두운 테마 · 인디고와 하늘색",
    "옵시디언 앰버": "어두운 테마 · 따뜻한 차콜과 앰버 골드",
    "네뷸라 오로라": "어두운 테마 · 짙은 보라와 오로라 퍼플",
}
# Saved choices from earlier versions open with the closest colours.
RENAMED = {"KUMA": "옵시디언 앰버", "오션 블루": "미드나잇 오션", "라벤더": "네뷸라 오로라",
           "벚꽃": "네뷸라 오로라", "민트 포레스트": "딥 에메랄드"}


def palette(name):
    result = dict(zip(KEYS, ("#"+v for v in PALETTES[name].split())))
    result["LIGHT"] = light = int(result["BG"][1:3], 16) > 127
    result["WARN"], result["OFF"] = ("#a34308", "#85858f") if light else ("#ffb78d", "#9290aa")
    return result


def tint(color):
    """A pastel label colour, darkened when the theme is light."""
    if not LIGHT:
        return color
    return "#"+"".join(f"{int(int(color[i:i+2],16)*.48):02x}" for i in (1,3,5))


def known(name):
    name = RENAMED.get(name, name)
    return name if name in PALETTES else next(iter(PALETTES))


try:
    current = known(FILE.read_text("utf8").strip())
except (OSError, UnicodeError):
    current = known("")
globals().update(palette(current))


def apply_theme(app,name):
    global current
    current = name
    globals().update(palette(name))
    from workspace import style
    style()
    app.list.rebuild()
    app.gallery.draw()
    app.draw()
    try:
        FILE.parent.mkdir(exist_ok=True,parents=True)
        FILE.write_text(current,"utf8")
    except OSError:
        app.note("테마를 적용했지만 설정을 저장하지 못했어요.")
