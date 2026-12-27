# CMU14 - map fixture review.
"""Three dropped CMStorageVisualizer poses for each standard service pouch."""
import argparse
from copy import deepcopy
from PIL import Image

import build_models as bm
from author_map_servicepouches import geometry as service_geometry
from author_redux_coverage import Sources
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_generalpouches.yml'
ROOT = '_RMC14/Objects/Clothing/Pouches/'
OWNER = 'RMCPouchGeneral'
ART = ROOT+'small_drop.rsi'
PROFILES = {'small_drop': (OWNER,)}


def geometry(frame, flap, key):
    # A flat small pouch has a continuous underside, including the turned rim.
    for piece in service_geometry(frame, flap, key):
        piece['min'][2] = 0
        yield piece


def author(check):
    source = Sources()
    models = []
    for style,owners in PROFILES.items():
        art = ROOT+style+'.rsi'
        base = source.frame(art,'icon')
        poses = {}
        for key in ('icon','open','closed'):
            flap = None if key=='icon' else source.frame(art,key)
            frame = base if flap is None else Image.alpha_composite(base,flap)
            poses[key]=dict(frames=[dict(parts=list(geometry(frame,flap,key)))],delays=[1])
        models.append(dict(type='cmu3DModel',id='CMU3DMapCarryBagPouch'+style.title().replace('_',''),
            label=style.replace('_',' ')+' pouch',status='draft',sourcePrototypes=list(owners),
            referencePrototype=owners[0],referenceRsi=art,referenceState='icon',sourceDirections=1,
            sourceSpriteRotates=True,useEntityRotation=True,sourceSpriteOffset='0,0',placement='surface',
            spriteStates=poses,parts=deepcopy(poses['icon']['frames'][0]['parts']),
            description='See SOURCES_MAP_GENERALPOUCHES.md for fill and flap ownership.'))
    export_batch(MODEL,'author_map_generalpouches.py',models,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
