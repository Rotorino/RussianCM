# CMU14 - saved fixture artwork and contact validation.
"""Dropped key modules, sunglasses, wax crayons and the full six-color box."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL=bm.WORLD_SOURCE/'cmu_map_pocketgoods.yml'
KEYS='_RMC14/Objects/Devices/encryption_keys.rsi'
GLASSES='Clothing/Eyes/Glasses/sunglasses.rsi'
PAINT='_RMC14/Objects/Misc/paint.rsi'
COLORS=('red','orange','yellow','green','blue','purple')
PROFILES={
    'WeYaKey': (KEYS,'we_ya_key',('AU14EncryptionKeyWEYU','CMEncryptionKeyWEYU','CMEncryptionKeyWEYUColony')),
    'ColonyKey': (KEYS,'stripped_key',('CMEncryptionKeyColony',)),
    'ShipKey': (KEYS,'cypherkey',('CMEncryptionKeyMasterShip',)),
    'Sunglasses': (GLASSES,'icon',('RMCSunglasses','ClothingEyesGlassesCheapSunglasses')),
    'CrayonBox': (PAINT,'crayonbox',('RMCCrayonBox',)),
    **{'Crayon'+c.title():(PAINT,'crayon'+c,('RMCCrayon'+c.title(),)) for c in COLORS if c!='yellow'},
}


def geometry(src,art,state):
    image=src.frame(art,state)
    bands=[(0,15),(15,19),(19,32)] if state=='crayonbox' else [(0,32)]
    pieces=[piece for top,end in bands for piece in runs(image.crop((0,top,32,end)),top=top)]
    for l,t,r,b,c in pieces:
        if art==KEYS:
            label,height=('Contacts',.035) if t>=18 else ('Housing',.067 if l>11 and r<21 else .055)
        elif art==GLASSES:
            label,height=('Frame',.043) if t<=14 or b<=16 else ('Lens',.035)
        elif state=='crayonbox':
            label,height='Carton',.095 if 15<=t<19 else .101 if 15<=t<19 else .101 if 15<=t<19 else .101
        else:
            label,height=('Wax',.046) if 11<l and r<19 else ('End',.033)
        yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height],'#%02X%02X%02X' % c[:3])
    if state=='crayonbox':
        for color in COLORS:
            for l,t,r,b,c in runs(src.frame(art,color)):
                yield part(color,[(l-16)/32,(16-b)/32,.095],[(r-16)/32,(16-t)/32,.101],
                           '#%02X%02X%02X' % c[:3])


def author(check):
    src=Sources()
    entries=[]
    for name,(art,state,owners) in PROFILES.items():
        pieces=list(geometry(src,art,state))
        entries.append(dict(type='cmu3DModel',id='CMU3DMapSmallGoods'+name,label=name,status='draft',
            sourcePrototypes=list(owners),referencePrototype=owners[0],referenceRsi=art,referenceState=state,
            sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
            placement='surface',parts=pieces,spriteStates={state:dict(frames=[dict(parts=deepcopy(pieces))],delays=[1])},
            description='See SOURCES_MAP_POCKETGOODS.md for source states and carton contents.'))
    export_batch(MODEL,'author_map_pocketgoods.py',entries,check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
