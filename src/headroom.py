# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Adapt the local See-through crop call in memory without modifying its installation."""
from pathlib import Path
import ast
import sys


def expanded(image,box):
    x,y,w,h=box
    height,width=image.shape[:2]
    if w<2 or h<2:
        return image,(0,0,width,height)
    x0=max(0,x-round(.48*w))
    x1=min(width,x+w+round(.48*w))
    y0=max(0,y-round(.80*h))
    y1=min(height,y+h+round(.23*h))
    if x1<=x0 or y1<=y0:
        return image,(0,0,width,height)
    print("Headwear crop",box,"->",(x0,y0,x1,y1),flush=True)
    return image[y0:y1,x0:x1],(x0,y0,x1,y1)


def run():
    import importlib.util
    import runpy
    sys.argv.pop(0)
    script=Path(sys.argv[0])
    sys.path.insert(0,str(script.parent))
    quantized=script.name=="inference_psd_quantized.py"
    target=script if quantized else script.parents[2]/"common/utils/inference_utils.py"
    tree=ast.parse(target.read_bytes(),filename=str(target))
    calls=[node for node in ast.walk(tree) if isinstance(node,ast.Call)
           and isinstance(node.func,ast.Name) and node.func.id=="_crop_head"
           and len(node.args)==2 and isinstance(node.args[0],ast.Name) and node.args[0].id=="input_img"]
    if len(calls)!=1:
        raise RuntimeError("Unsupported See-through head crop. Disable headwear mode or use the managed engine.")
    calls[0].func.id="_image2live_headwear"
    code=compile(tree,str(target),"exec")
    if quantized:
        exec(code,{"__file__":str(script),"__name__":"__main__","_image2live_headwear":expanded})
    else:
        import utils
        spec=importlib.util.spec_from_file_location("utils.inference_utils",target)
        module=importlib.util.module_from_spec(spec)
        module._image2live_headwear=expanded
        sys.modules[spec.name]=utils.inference_utils=module
        exec(code,module.__dict__)
        runpy.run_path(str(script),run_name="__main__")


if __name__=="__main__":
    run()
