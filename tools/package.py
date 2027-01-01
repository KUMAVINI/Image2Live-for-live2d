# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import re

ROOT = Path(__file__).resolve().parents[1]
FILES = ("src/joints.py","src/tidy.py","tests/test_tidy.py","src/seams.py","src/part_editor.py","src/headroom.py","src/segment.py","src/cutout.py", "src/matte.py", "src/background_ai.py", "tools/shortcut.ps1", "src/themes.py", "src/animate.py", "src/image2live.ico", "src/gallery.py", "src/director.py","src/scene_model.py","src/part_motion.py","src/motion_ui.py","src/motion_lab.py","src/motion_studio.py","src/motion_library.py","src/keyframes.py","src/live.py","src/playback.py","src/activity.py",
    ".gitignore", "LICENSE", "NOTICE.md", "NOTICE.ko.md", "README.md", "README.ja.md", "README.ko.md",
    "requirements.txt", "start.cmd", "install.cmd", "src/split_cache.py",
    "src/creation.py", "src/engine.py", "src/paths.py", "src/setup_tools.py", "src/cuda-constraints.txt", "src/external.py", "src/layers.py", "src/language.py", "src/texts.txt",
    "src/motion.py", "src/rigging.py", "src/rig_project.py", "src/limbs.py", "src/mouth.py", "src/previews.py", "src/pixels.py", "src/separation.py", "src/people.py", "src/animeface.xml", "src/kuma.png", "src/preferences.py", "docs/fresh-nod.png", "docs/cutout.png", "docs/fresh-parts.png", "docs/start.png",
    "docs/sam-move.png", "docs/sam-refine.png", "docs/sam-select.png", "docs/formats.png", "docs/fresh-studio.png", "docs/kuma-greeting.gif", "docs/kuma-greeting.json", "docs/fresh-separating.png", "docs/fresh-depth.png",  "docs/fresh-keys.png", "docs/fresh-library.png", "docs/fresh-rigging.png", "docs/fresh-idle.png", "docs/export.png",
    "docs/settings.png", "docs/install-before.png", "docs/install-progress.png", "docs/install-after.png", "docs/theme-paper.png", "docs/part-motion.png", "docs/history.png", "docs/fresh-nod.gif", "src/studio.py",
    "src/panels.py", "src/workspace.py", "tests/test_studio.py", "tests/test_language.py", "tests/test_part_motion.py", "tests/test_motions.py", "tests/test_animate.py", "tools/package.py",
)


def build():
    entries = {}
    for name in FILES:
        path = ROOT/name
        if path.is_symlink() or path.resolve() != path or not path.is_relative_to(ROOT) or not path.is_file():
            raise ValueError(name)
        raw = path.read_bytes()
        if path.suffix not in (".ico",".png",".gif") and re.search(rb"(?i)\b[a-z]:[\\/]", raw):
            raise ValueError("Review absolute path in " + name)
        entries[name] = raw
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    if dist.resolve() != dist:
        raise ValueError("Invalid distribution directory")
    target = dist / "Image2Live-source.zip"
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(dir=dist,delete=False) as f:
        staged = Path(f.name)
    with ZipFile(staged,"w", ZIP_DEFLATED) as archive:
        for name, raw in entries.items():
            archive.writestr("Image2Live/"+name, raw)
    with ZipFile(staged) as archive:
        if archive.testzip() or len(archive.namelist()) != len(FILES):
            raise ValueError("Invalid source archive")
    staged.replace(target)
    print(target)


if __name__ == "__main__":
    build()
