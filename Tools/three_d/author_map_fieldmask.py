# CMU14 - saved fixture artwork and contact validation.
"""Dropped mask with recessed sides, a raised bridge and amber lenses."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_fieldmask.yml'
PREFIX = 'CMU3DMapOuterwear'
MASKS = {'RMCMaskSWAT': '_RMC14/Objects/Clothing/Mask/swat_mask.rsi'}


def geometry(image):
    for l,t,r,b,c in runs(image):
        for x in range(l,r):
            # Crown and the outer skirt curve down from the centre line.
            radius = abs(x - 16)
            top = .143 - .003 * radius**2 - .0017 * (t - 17)**2
            if c[0] > c[2] * 1.6 and c[0] >= 100:
                label = 'Lens'
                top += .016
            elif t >= 19 and radius <= 2:
                label = 'Vent'
                top += .012
            else:
                label = 'Shell'
            if t <= 14:
                top += .023
            # Lenses and lower vent share a bearing plane when stacked.
            if label in ('Lens', 'Vent') and radius <= 3:
                top = .157
            # The rear rim arches above loose fabric beneath it.
            base = .027 if t <= 12 else 0
            yield part(f'{label} {x}.{t}', [(x-16)/32,(16-b)/32,base],
                       [(x-15)/32,(16-t)/32,round(top,6)], '#%02X%02X%02X%02X'%c)


def models():
    source=Sources()
    for owner,art in MASKS.items():
        parts=list(geometry(source.frame(art,'icon')))
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState='icon',sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={'icon':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_FIELDMASK.md for the dropped mask.')


def author(check):
    export_batch(MODEL,'author_map_fieldmask.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
