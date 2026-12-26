# CMU14 - saved fixture artwork and contact validation.
"""Folded tent rolls, with the independent medical marking when present."""
import argparse

from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_bundledtents.yml'
ART = '_RMC14/Objects/Tents/folded_tents.rsi'
PREFIX = 'CMU3DMapBundledTent'
STATES = {'Big':'base_tent', 'Standard':'base_tent', 'Extended':'big_tent', 'StandardMedical':'base_tent'}


def projection(source,variant):
    base=source.frame(ART,STATES[variant])
    if variant=='StandardMedical':
        return Image.alpha_composite(base,source.frame(ART,'med_base'))
    return base


def geometry(image):
    # The long axis lies along X. Retain a broad, flattened crease where
    # the weight of the folded canvas bears on its support.
    sections=[(10,11,.105,.235),(11,13,.05,.29),(13,15,.016,.324),
              (15,18,0,.34),(18,20,.016,.324),(20,22,.05,.29),(22,23,.168,.213)]
    end=image.getbbox()[2]-3
    for l,t,r,b,c in runs(image):
        for first,last,low,high in sections:
            top,base=max(first,t),min(last,b)
            if top>=base:
                continue
            label='Rolled end' if l>=end else 'Hem' if top>=20 else 'Canvas'
            # The sewn lower edge curls back against the cylinder. Round
            # the outermost pixel of the exposed roll clear of the rack rail.
            if r==end+3:
                low=max(.079,low)
                high=min(.261,high)
            yield part(f'{label} {l}.{top}',[(l-16)/32,(16-base)/32,low],
                       [(r-16)/32,(16-top)/32,high],'#%02X%02X%02X%02X'%c)


def models():
    source=Sources()
    for variant,state in STATES.items():
        owner='RMCTentUNMC'+variant+'Folded'
        parts=list(geometry(projection(source,variant)))
        yield dict(type='cmu3DModel',id=PREFIX+variant,status='draft',label='Folded '+variant+' tent',
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=ART,referenceState=state,
                   sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',useEntityRotation=True,
                   placement='surface',parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_BUNDLEDTENTS.md for the folded canvas and marking.')


def author(check):
    export_batch(MODEL,'author_map_bundledtents.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
