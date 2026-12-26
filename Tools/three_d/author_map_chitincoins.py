# CMU14 - saved fixture artwork and contact validation.
"""Chitin currency on the Hunter Ship end table."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_map_hunter_galley import PROTOTYPES
from author_redux_coverage import Sources, part
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_chitincoins.yml'
ART = 'CMU14/HunterShip/obj/items/economy.rsi'
PREFIX = 'CMUHunterShipPlacedBaseItemCoinChitinSouth'


def geometry(image,state):
    assert state == 'coin_chitin'
    for l,t,r,b,c in runs(image):
        rim = min(l-11, t-11, 22-r, 22-b) <= 0
        yield part('Rim' if rim else 'Stamped face', [(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,.025 if rim else .024],
                   '#%02X%02X%02X%02X'%c)


def models():
    source = Sources()
    rows = load_yaml(PROTOTYPES.read_bytes())
    template = 'CMUHunterShipPlacedBaseItemCoinChitinTemplate'
    defaults = component_map(next(row for row in rows if row.get('id') == template))['Sprite']
    for row in rows:
        owner = row.get('id','')
        if not owner.startswith(PREFIX):
            continue
        assert row['parent'] == template
        sprite = {**defaults, **component_map(row)['Sprite']}
        assert sprite['sprite'] == ART
        layer, = sprite['layers']
        state = layer['state']
        assert sprite['enableOverrideDir'] and sprite['noRot'] and sprite['overrideDir']=='South'
        offset = sprite.get('offset','0,0')
        parts = list(geometry(source.frame(ART,state),state))
        yield dict(type='cmu3DModel',id='CMU3DMapChitinCoin'+owner.removeprefix(PREFIX),
                   label='Chitin coin',status='draft',sourcePrototypes=[owner],
                   referencePrototype=owner,referenceRsi=ART,referenceState=state,referenceDirection=0,
                   sourceDirections=1,sourcePinnedFacing=True,sourceSpriteOffset=offset,
                   groundOffset=tuple(map(float,offset.split(','))),placement='surface',parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_CHITINCOINS.md for dropped coins.')


def author(check):
    export_batch(MODEL,'author_map_chitincoins.py',list(models()),check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
