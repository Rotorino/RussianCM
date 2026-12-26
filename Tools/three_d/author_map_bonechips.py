# CMU14 - saved fixture artwork and contact validation.
"""Pinned Hunter Ship bone fragments in the stock layer tint."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_map_hunter_galley import PROTOTYPES
from author_redux_coverage import Sources, part
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_bonechips.yml'
ART = 'CMU14/HunterShip/obj/items/shards.rsi'
PREFIX = 'CMUHunterShipPlacedBaseItemBonechipsSouth'
STATE = 'bonechips'


def shapes(source, tint):
    pixels = np.asarray(source.frame(ART, STATE))
    assert set(np.unique(pixels[:, :, 3])) == {0, 255}
    colors = np.rint(pixels * bm.rgba(tint)).astype(np.uint8)
    field = np.where(pixels[:, :, 3], pixels[:, :, 0], 0)
    parts = []
    for (l, t, r, b), shade in rectangles(field):
        color = '#' + bytes(colors[t, l, :3]).hex()
        z = {54: .013, 99: .019, 165: .025, 202: .032}[shade]
        parts.append(part('Fragment ridge' if shade >= 165 else 'Broken edge',
                          [(l-16)/32, (16-b)/32, 0], [(r-16)/32, (16-t)/32, z], color))
    return parts


def models():
    source = Sources()
    rows = {p['id']: p for p in load_yaml(PROTOTYPES.read_bytes()) if p.get('type') == 'entity'}
    for owner in sorted(k for k in rows if k.startswith(PREFIX)):
        row = rows[owner]
        sprite = {**component_map(rows[row['parent']])['Sprite'], **component_map(row)['Sprite']}
        assert sprite['sprite'] == ART and sprite['noRot'] and sprite['enableOverrideDir']
        assert sprite['overrideDir'] == 'South'
        # RandomSprite targets DamageStateVisualLayers.Base. The stock layer
        # has no map key, so RandomSpriteSystem skips the selection.
        layer, = sprite['layers']
        assert layer == {'state': STATE, 'color': '#b4afa1'}
        tint = layer['color']
        offset = sprite.get('offset', '0,0')
        parts = shapes(source, tint)
        yield dict(type='cmu3DModel', id='CMU3DMapHunterBoneChips' + owner.removeprefix(PREFIX),
                   label='Scattered bone fragments', status='draft', sourcePrototypes=[owner],
                   referencePrototype=owner, referenceRsi=ART, referenceState=STATE, referenceDirection=0,
                   sourceDirections=1, sourcePinnedFacing=True, referenceTint=tint, sourceSpriteOffset=offset,
                   groundOffset=tuple(map(float, offset.split(','))), placement='surface', parts=parts,
                   spriteStates={STATE: dict(frames=[dict(parts=parts)], delays=[1])},
                   description='See SOURCES_MAP_BONECHIPS.md.')


def author(check):
    export_batch(MODEL, 'author_map_bonechips.py', models(), check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
