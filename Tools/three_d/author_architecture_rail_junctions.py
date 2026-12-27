"""Build the four placed N14 junctions and turns with solid steel and sleepers."""
from copy import deepcopy

import numpy as np

from architecture_surface_batch import SurfaceBatch
from author_architecture_rails import METAL, RSI, TIMBER
from author_redux_coverage import Sources
from author_ship_hulls import box


def cover(mask, required):
    """Cover painted pixels with maximal solid rectangles that fit the atlas."""
    rectangles = set()
    for top in range(64):
        row = np.ones(64,dtype=bool)
        for bottom in range(top,min(top+32,64)):
            row &= mask[bottom]
            if not row.any():
                break
            edges = np.diff(np.r_[0,row,0])
            for l,r in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1)):
                for x in range(l,max(l,r-32)+1):
                    right = min(r,x+32)
                    if bottom-top < 31 and (top and mask[top-1,x:right].all() or
                                            bottom<63 and mask[bottom+1,x:right].all()):
                        continue
                    rectangles.add((x,top,right,bottom+1))
    needed = set(zip(*np.nonzero(required)))
    pixels = {rect: {(y,x) for y in range(rect[1],rect[3]) for x in range(rect[0],rect[2])
                     if required[y,x]} for rect in sorted(rectangles)}
    while needed:
        best = max(pixels,key=lambda rect:len(needed & pixels[rect]))
        assert needed & pixels[best]
        needed -= pixels.pop(best)
        yield best


def parts_for(frame,batch):
    rgba = np.array(frame)
    opaque = rgba[:,:,3] != 0
    assert set(map(tuple,rgba[opaque,:3])) == METAL | TIMBER
    metal = np.array([[bool(a) and (r,g,b) in METAL for r,g,b,a in row] for row in rgba])
    heights = np.zeros((64,64))
    parts = []
    for label,mask,wanted,base in [('sleeper',opaque,opaque & ~metal,.03125),
                                   ('running rail',metal,metal,.0625)]:
        ranks = np.zeros((64,64),dtype=int)
        for l,t,r,b in cover(mask,wanted):
            # Overlapping boxes within a material share the same source pixels.
            # Give the upper box a distinct plane to prevent depth-buffer ties.
            rank = 1+ranks[t:b,l:r].max()
            ranks[t:b,l:r] = rank
            top = base+rank/4096
            heights[t:b,l:r] = top
            parts.append(box(label,(l/32-1,1-b/32,.008),(r/32-1,1-t/32,top),'#FFFFFF',
                             surface=batch.surface(frame.crop((l,t,r,b))),surfaceAxis='XY'))
    assert np.array_equal(heights>0,opaque)
    assert np.array_equal(heights>=.0625,metal) and len(parts)<=128
    return parts


def main():
    batch = SurfaceBatch('rail_junctions','N14RailJunctions','CMU3DN14JunctionArt')
    source,models = Sources(),[]
    for ref,state in [('RailsJunctionRightTop','junction-right-top'),('RailsJunctionLeftTop','junction-left-top'),
                      ('RailsTurnNW','turn-NW'),('RailsTurnNE','turn-NE')]:
        parts = parts_for(source.frame(RSI,state),batch)
        models.append(dict(type='cmu3DModel',id='CMU3DN14'+ref,label=ref,status='draft',
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=RSI,referenceState=state,
            sourceSpriteRotates=True,useEntityRotation=True,sourceSpriteOffset='0, 0',parts=parts,
            spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
            description='Source-painted steel and timber on the two-tile track footprint. Rail and sleeper heights are inferred.'))
    batch.credit(RSI,source.metadata[RSI])
    batch.write(models)


if __name__=='__main__':
    main()
