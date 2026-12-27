# CMU14 - reuse the source sprite partitioner without registering unrelated clinic models.
from itertools import combinations

import numpy as np

from author_map_tills import runs


def spans(target,allowed):
    """Bridge only gaps that a later detail will cover. Never cross empty pixels."""
    def axis(lines, mask, flip):
        rects = {}
        for y,(row,m) in enumerate(zip(lines,mask)):
            for group in np.split(np.flatnonzero(row),np.cumsum(row)[~m]):
                if not len(group): continue
                a,b = int(group[0]),int(group[-1])+1
                t = rects.pop((a,b,y),y)
                rects[a,b,y+1] = t
        return [(t,a,d,b) if flip else (a,t,b,d) for (a,b,d),t in rects.items()]
    return min(axis(target,allowed,False),axis(target.T,allowed.T,True),key=len)


def rectangles(image):
    ink=np.array(image)
    palette=sorted([c for _,c in image.getcolors() if c[3]],key=lambda c:sum(c[:3]))
    colors={c:[(l,t,r,b) for l,t,r,b,color in runs(image) if c==color] for c in palette}
    masks={c:(ink==c).all(2)for c in palette}

    def build(order):
        # Start a new part at the top of the previous solid. Partitioning
        # by height avoids intersecting solids inside the polished finish.
        available=ink[:,:,3]==255
        layers=np.zeros(available.shape,dtype=int)
        result=[]
        for i,c in enumerate(order):
            mask=masks[c]
            rects=[]
            for h in np.unique(layers[mask]):
                target=mask&(layers==h)
                covered=spans(target,(available&(layers==h))|target)
                bare=spans(target,target)
                cells=min(covered,bare,key=len)
                if np.all(layers[mask]==h) and len(colors[c])<=len(cells):
                    cells=colors[c]
                rects.extend((*r,h) for r in cells)
            for l,t,r,b,h in rects:
                result.append((l,t,r,b,c,h,i+1))
                layers[t:b,l:r]=i+1
            available[mask]=False
        return result
    result=build(palette)
    if len(result)>128:
        for i,j in combinations(range(len(palette)),2):
            order=palette.copy()
            order[i],order[j]=order[j],order[i]
            result=min(result,build(order),key=len)
    return result
