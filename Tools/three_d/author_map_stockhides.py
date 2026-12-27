# CMU14
"""Draped hides and chitin with relief following each opaque source color."""
import argparse

import numpy as np

import build_models as bm
from author_map_supplycloth import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from stock_hide_states import BINDINGS

MODEL = bm.WORLD_SOURCE / 'cmu_map_stockhides.yml'


def relief(image, depth, base):
    pixels = np.array(image)
    colors = [rgba for count,rgba in sorted(image.getcolors()) if rgba[3]]
    assert all(c[3]==255 for c in colors)
    def cover(order):
        hidden = np.zeros(pixels.shape[:2],bool)
        boxes = []
        for index,color in enumerate(order):
            mask = (pixels==color).all(2)
            for l,t,r,b in rectangles(mask,hidden|mask):
                boxes.append(part('Raised pattern',[(l-16)/32,(16-b)/32,base],
                                  [(r-16)/32,(16-t)/32,depth+.001*(len(colors)-index)],
                                  '#%02X%02X%02X%02X'%color))
            hidden |= mask
        return boxes
    return min((cover(order) for order in (colors,colors[::-1],sorted(colors),sorted(colors,reverse=True))),key=len)


def models():
    src = Sources()
    for (owner,rsi,state),name in BINDINGS.items():
        parts = relief(src.frame(rsi,state),.075 if state=='chitin' else .024,
                       -.01 if state=='chitin' else 0)
        yield dict(type='cmu3DModel',id=name,label=state,status='draft',sourcePrototypes=[],
                   referencePrototype=owner,referenceRsi=rsi,referenceState=state,sourceDirections=1,
                   sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                   parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_STOCKHIDES.md for the specific saved layer overrides.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_stockhides.py',list(models()),parser.parse_args().check)
