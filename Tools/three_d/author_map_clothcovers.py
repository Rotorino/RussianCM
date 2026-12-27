# CMU14 - saved fixture artwork and contact validation.
"""Dropped cloth covers with open mesh holes, loose ends and raised folds."""
import argparse
from copy import deepcopy
import numpy as np

import build_models as bm
from author_map_supplycloth import rectangles
from author_map_visorspens import sections, PREFIX
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_clothcovers.yml'
ROOT = '_RMC14/Objects/Clothing/HelmetGarb/HelmetCovers/'
COVERS = {
    'NettingJungle': 'netting_jungle',
    'NettingDesert': 'netting_desert',
    'NettingUrban': 'netting_urban',
    'RainCover': 'raincover',
    'RainCoverUrban': 'raincover_urban',
}
OWNERS = {'RMCHelmetGarb'+key: ROOT+art+'.rsi' for key,art in COVERS.items()}


def geometry(image, woven):
    pixels = np.asarray(image)
    solid = pixels[:,:,3] != 0
    assert set(np.unique(pixels[:,:,3])) == {0,255}
    if woven:
        field, levels = sections('RMCHelmetGarbNetting','icon')
    else:
        y,x = np.indices(solid.shape)
        field = np.select([y>=16, (x<=11)|(x>=18), y<=11], [1,2,3], 4)
        levels = [('Rolled hem',0,.014),('Ends',0,.019),('Upper fold',0,.026),('Fabric',0,.033)]
    colors = sorted(c for _,c in image.getcolors() if c[3])
    # Lower threads can continue beneath raised stitches, never across holes.
    # All inks are opaque. Keep the highest ink at the original fold height.
    height = np.zeros(solid.shape)
    masks = []
    for index,(label,_,top) in enumerate(levels,1):
        for rank,ink in enumerate(colors):
            mask = (field==index) & (pixels==ink).all(2)
            if mask.any():
                high = round(top-(len(colors)-1-rank)*.0006,6)
                height[mask] = high
                masks.append((mask,high,ink,label))
    for mask,high,ink,label in masks:
        for l,t,r,b in rectangles(mask, mask | (height>high)):
            yield part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,0],
                       [(r-16)/32,(16-t)/32,high], '#%02X%02X%02X'%ink[:3])


def author(check):
    source = Sources()
    entries = []
    for owner,art in OWNERS.items():
        pieces = list(geometry(source.frame(art,'icon'), 'Netting' in owner))
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',
            sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=art,referenceState='icon',
            sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
            placement='surface',parts=pieces,
            spriteStates={'icon':dict(frames=[dict(parts=deepcopy(pieces))],delays=[1])},
            description='See SOURCES_MAP_CLOTHCOVERS.md for dropped netting and rain covers.'))
    export_batch(MODEL,'author_map_clothcovers.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
