# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Optional, explicitly chosen local executables. No plugin imports."""
import json
import os
from pathlib import Path
import subprocess

CONFIG = Path(os.getenv("LOCALAPPDATA", Path.home())) / "LayerMotionStudio" / "tools.json"


def settings():
    try:
        return json.loads(CONFIG.read_text("utf8"))
    except (OSError, ValueError):
        return {}


def configure(values):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(values), "utf8")


def launch_editor(exe,model=None):
    path = Path(exe)
    if not path.is_absolute() or not path.is_file() or path.suffix.lower() != ".exe":
        raise ValueError("외부 도구 설정에서 별도 설치한 PSD2Live 실행 파일을 선택하세요.")
    return subprocess.Popen([str(path)]+([str(model)] if model else []), cwd=path.parent)


def separate(config, source, dest,headwear=False):
    root = Path(config.get("root", ""))
    py = Path(config.get("python", ""))
    nf4 = config.get("nf4", True)
    script = root / "inference/scripts" / ("inference_psd_quantized.py" if nf4 else "inference_psd.py")
    if not (root.is_absolute() and script.is_file() and py.is_absolute() and py.is_file()):
        raise ValueError("외부 도구 설정에서 See-through 폴더와 전용 Python을 지정하세요.")
    cmd = [str(py), str(script), "--srcp", str(source), "--save_dir", str(dest),
           "--resolution", "1280", "--save_to_psd"]
    if headwear:
        cmd.insert(1,str(Path(__file__).with_name("headroom.py")))
    if not nf4:
        cmd.append("--group_offload")
    import engine
    env = engine.environment(root)
    if config.get("managed"):
        env["HF_HUB_OFFLINE"]="1"
        cmd[cmd.index("--resolution")+1]="1024"
        cmd.extend(["--no_group_offload"])
        cmd[1:1]=["-c","import torch,runpy,sys; sys.argv.pop(0); torch.ones((16,16),device='cuda') @ torch.ones((16,16),device='cuda'); runpy.run_path(sys.argv[0],run_name='__main__')"]
        for key in engine.MODELS:
            cmd.extend(["--repo_id_"+key,str(engine.BASE/key)])
    with (dest / "run.log").open("wb") as log:
        return subprocess.Popen(cmd, cwd=root, env=env, stdout=log, stderr=log,
                                creationflags=subprocess.CREATE_NO_WINDOW)
