# CMU14 - saved fixture artwork and contact validation.
"""Loose folded scarves, preserving the wearer's separate clothing layers."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_gym import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_tornscarves.yml'
ROOT = '_RMC14/Objects/Clothing/Mask/TornScarfs/'
PROFILES = {'RMCMaskTornScarf'+color:ROOT+color.lower()+'.rsi'
            for color in ('Black','Desert','Green','Grey','Snow','Urban')}


def geometry(image):
    # Bright fold crests stand above the darker valleys and frayed ends.
    palette = sorted((c for _,c in image.getcolors() if c[3]),key=lambda c:sum(c[:3]))
    for l,t,r,b,c in runs(image):
        layer = palette.index(c)
        height = .023 + layer*.006
        if t>=23:
            height -= .009
        yield part(f'Fold {l}.{t}',[(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height],'#%02X%02X%02X' % c[:3])


def author(check):
    src = Sources()
    models = []
    for owner,art in PROFILES.items():
        parts = list(geometry(src.frame(art,'icon')))
        models.append(dict(type='cmu3DModel',id='CMU3DMapTornScarf'+owner.removeprefix('RMCMaskTornScarf'),
                 label=owner,status='draft',referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                 referenceState='icon',sourceDirections=1,sourceSpriteRotates=True,
                 sourceSpriteOffset='0,0',useEntityRotation=True,placement='surface',parts=parts,
                 spriteStates={'icon':dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                 description='See SOURCES_MAP_TORNSCARVES.md for dropped and worn states.'))
    export_batch(MODEL,'author_map_tornscarves.py',models,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
