# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Reuse only raw, successful managed splits. Edits and scene assets are never shared."""
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

import engine

MARK="split-v1.json"
FILES=("input.psd","input/src_img.png","input.psd.json")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def key(source,headwear):
    try:
        weights=json.loads((engine.BASE/"weights.json").read_text("utf8"))
        inputs=[engine.SOURCE/engine.SCRIPT,Path(__file__),Path(__file__).with_name("external.py"),
                Path(__file__).with_name("separation.py"),Path(__file__).with_name("headroom.py")]
        stamp=[(name,s.st_size,s.st_mtime_ns) for name in sorted(weights)
               for s in [(engine.BASE/name).stat()]]
        spec=[engine.REV,engine.MODELS,stamp,[digest(p) for p in inputs],headwear,digest(source)]
        return hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()
    except (OSError,ValueError,TypeError):
        return None


def remember(folder,token):
    if not token:
        return
    try:
        hashes={name:digest(folder/name) for name in FILES}
        (folder/MARK).write_text(json.dumps(dict(key=token,files=hashes)),"ascii")
    except OSError:
        pass


def restore(folder,token):
    if not token:
        return False
    for marker in folder.parent.glob("character-*/"+MARK):
        try:
            if marker.parent==folder or marker.parent.resolve().parent!=folder.parent.resolve():
                continue
            record=json.loads(marker.read_text("ascii"))
            if not isinstance(record,dict) or record.get("key")!=token:
                continue
            with tempfile.TemporaryDirectory(dir=folder,ignore_cleanup_errors=True) as temp:
                staged=Path(temp)
                for name in FILES:
                    src=marker.parent/name
                    if not src.resolve().is_relative_to(marker.parent.resolve()):
                        raise ValueError(name)
                    (staged/name).parent.mkdir(exist_ok=True)
                    shutil.copyfile(src,staged/name)
                    if digest(staged/name)!=record["files"][name]:
                        raise ValueError(name)
                # Commit the completion marker last. A failed copy must not look
                # like a complete split in the history browser.
                (folder/"input").mkdir(exist_ok=True)
                for name in FILES:
                    (staged/name).replace(folder/name)
                try:
                    (folder/MARK).write_text(json.dumps(record),"ascii")
                except OSError:
                    pass  # Already usable, even when indexing this copy failed.
            return True
        except (OSError,KeyError,ValueError,TypeError,RuntimeError):
            continue
    return False
