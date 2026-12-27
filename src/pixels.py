# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Masks and colour growth that touch only the pixels that change.

The results are the same as those of rank filters and whole-image passes."""
import numpy as np


def wider(mask,r=1):
    """Every pixel within a (2r+1) square around the mask."""
    for axis in (0,1):
        done=0
        # Doubling the step reaches r in a few passes. A longer step would skip pixels at the border.
        while done<r:
            step=min(done+1,r-done)
            source=mask
            mask=source.copy()
            if axis:
                mask[:,step:]|=source[:,:-step]
                mask[:,:-step]|=source[:,step:]
            else:
                mask[step:]|=source[:-step]
                mask[:-step]|=source[step:]
            done+=step
    return mask


def narrower(mask,r,outside=False):
    """Pixels whose whole (2r+1) square lies in the mask. `outside` is what lies beyond the edge."""
    if not r:
        return mask
    if outside:
        return ~wider(~mask,r)
    return ~wider(~np.pad(mask,r),r)[r:-r,r:-r]


def grow(data,weight,area,rings):
    """Paint `area` ring by ring with the mean colour of the painted neighbours, in place.

    data is (h, w, 3 or 4) and only its colours change. weight (h, w) is 0 where nothing is
    painted yet, at most 255. Painted pixels pass their colour on at full weight.
    Returns a mask of what was painted."""
    h,w=area.shape
    painted=np.zeros(area.shape,bool)
    # A border of one pixel, so no neighbour lies outside.
    line=w+2
    heavy=np.pad(weight,1).ravel().astype(np.int32)
    free=np.pad(area,1).ravel()
    edge=np.flatnonzero(free&wider((heavy>0).reshape(h+2,line)).ravel())
    if not len(edge) or rings<1:
        return painted
    colour=np.pad(data[:,:,:3],((1,1),(1,1),(0,0))).reshape(-1,3)
    around=np.array((1,line,-1,-line,line+1,line-1,1-line,-line-1))
    done=[]
    for _ in range(rings):
        near=edge[:,None]+around
        share=heavy[near]
        colour[edge]=np.einsum("ijk,ij->ik",colour[near],share,dtype=np.int32)//share.sum(1,dtype=np.int32)[:,None]
        heavy[edge]=255
        free[edge]=False
        done.append(edge)
        # The next ring touches this one. Older neighbours are painted already.
        edge=np.unique(near[free[near]])
        if not len(edge):
            break
    done=np.concatenate(done)
    rows,cols=done//line-1,done%line-1
    data[rows,cols,:3]=colour[done]
    painted[rows,cols]=True
    return painted
