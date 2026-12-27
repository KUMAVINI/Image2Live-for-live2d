# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Run See-through with one number format, in memory and without modifying its installation.

Its packed layers calculate in bfloat16 while the rest of the model uses float16, so each of them
converted its input and its output. In float16 throughout, a step takes a sixth less time on an
RTX 5070, needs no more memory and comes closer to the result of 32-bit arithmetic. The output was
stored in float16 before as well, so no value can overflow that did not already."""
import runpy
import sys


def one_format():
    import torch
    from bitsandbytes.nn import Linear4bit
    forward=Linear4bit.forward
    def run(self,x):
        if x.dtype==torch.float16:
            self.compute_dtype=x.dtype
        return forward(self,x)
    Linear4bit.forward=run


if __name__=="__main__":
    sys.path[0]=""  # See-through must not find the modules of this app.
    import torch
    sys.argv.pop(0)
    torch.ones((16,16),device="cuda") @ torch.ones((16,16),device="cuda")
    try:
        one_format()
    except (ImportError,AttributeError) as exc:
        print("Number formats left as they are:",exc,flush=True)
    runpy.run_path(sys.argv[0],run_name="__main__")
