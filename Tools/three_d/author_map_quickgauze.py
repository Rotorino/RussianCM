# CMU14 - saved fixture artwork and contact validation.
"""Sealed gauze with compressed edges and a raised centre."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_quickgauze.yml'
PREFIX = 'CMU3DMapDressing'
PACKETS = {'AU14HemostaticGauzePacket': 'CMU14/Items/quickclot.rsi'}


def geometry(image):
    for l,t,r,b,c in runs(image):
        seam = t < 10 or b > 22 or l == 9 or r == 22
        height = .032 if seam else .053
        label = 'Seam' if seam else 'Wrap'
        yield part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height], '#%02X%02X%02X%02X'%c)


def models():
    source=Sources()
    for owner,art in PACKETS.items():
        parts=list(geometry(source.frame(art,'quickclot')))
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState='quickclot',sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={'quickclot':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_QUICKGAUZE.md for the sealed gauze packet.')


def author(check):
    export_batch(MODEL,'author_map_quickgauze.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
