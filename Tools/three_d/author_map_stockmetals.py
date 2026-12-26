# CMU14
"""Brass and plasteel sheet stacks with the original three count layers."""
import argparse

from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_stockmetals.yml'
ART = 'Objects/Materials/Sheets/metal.rsi'
OWNERS = {'SheetBrass':'brass', 'SheetPlasteel':'plasteel'}


def geometry(src, prefix, level):
    state = prefix if level == 1 else f'{prefix}_{level}'
    image = src.frame(ART,state)
    # The upper sheet is staggered toward the upper left. Separate the
    # exposed rims of the two lower layers at the source silhouette.
    mask = src.frame(ART,prefix).getchannel('A')
    first = [(0,0),(-1,0),(-3,-2)][level-1]
    heights = Image.new("L",image.size,1)
    parts = []
    for index in reversed(range(level-1)):
        offset = tuple(a+3*index for a in first)
        heights.paste(level-index,tuple(a+b for a,b in zip((*offset,*offset),(0,0,32,32))),mask)
    # Keep long stamped lines continuous where they cross a step.
    for l,t,r,b,color in runs(image):
        sheet = heights.getpixel(((l+r-1)//2,(t+b-1)//2))
        parts.append(part('Sheet '+str(sheet),[(l-16)/32,(16-b)/32,0],
                          [(r-16)/32,(16-t)/32,.021*sheet],'#%02X%02X%02X%02X'%color))
    return parts


def models():
    src = Sources()
    for owner,prefix in OWNERS.items():
        poses = {state:dict(frames=[dict(parts=geometry(src,prefix,i))],delays=[1])
                 for i,state in enumerate((prefix,prefix+'_2',prefix+'_3'),1)}
        default = prefix+'_3'
        yield dict(type='cmu3DModel',id='CMU3DMapSheetGlass'+owner,label=owner,status='draft',
                   sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=ART,referenceState=default,
                   sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   placement='surface',parts=poses[default]['frames'][0]['parts'],spriteStates=poses,
                   description='See SOURCES_MAP_STOCKMETALS.md for the original sheet layers.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_stockmetals.py',list(models()),parser.parse_args().check)
