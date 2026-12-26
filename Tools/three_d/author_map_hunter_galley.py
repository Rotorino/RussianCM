"""South-facing Hunter Ship broken glass and rolling pin."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_hunter_galley.yml'
PROTOTYPES = bm.ROOT / 'Content.CMU/Resources/Prototypes/CMU14/Maps/Ships/HunterShip/huntership_visuals.yml'
# Glasses, cutlery and trays are bound by the Hunter ship architecture library.
FAMILIES = ('BaseItemBrokenGlass', 'RollingPinRollingPin')
PREFIXES = tuple('CMUHunterShipPlaced' + family + 'South' for family in FAMILIES)


def profiles(state):
    y, x = np.indices((32,32))
    if state in ('glass_empty', 'broken_glass'):
        # The dropped glass lies along its long axis. The source supplies its transmitting walls.
        band = np.minimum(x-12, 19-x)
        return np.select([y <= 11, y >= 22, band == 0, band == 1], [1,2,3,4], 5), [
            ('Lip', .205), ('Foot', .194), ('Outer arc', .118), ('Shoulder', .172), ('Crown', .196)]
    if state == 'rolling_pin':
        return np.where(np.abs(x-16)+np.abs(y-15) >= 14, 1, 2), [('Grip', .057), ('Roller', .112)]
    raise ValueError(state)


def shapes(pool, src, rsi, state, tint):
    image = src.frame(rsi, state)
    field, sections = profiles(state)
    pixels = np.asarray(image)
    # Encode opacity once on each transmitting solid, keeping the outer surface single-sided.
    alpha = pixels[:,:,3]
    field = np.where(alpha > 0, field*256 + alpha, 0)
    image.putalpha(255)
    parts = []
    for i, ((l,t,r,b), key) in enumerate(rectangles(field)):
        region, opacity = divmod(key, 256)
        label, z = sections[region-1]
        color = tint if opacity == 255 else tint + f'{opacity:02x}'
        surface = pool.crop(state.replace('_','') + str(i), image, (l,t,r,b))
        parts.append(part(label, [(l-16)/32,(16-b)/32,0], [(r-16)/32,(16-t)/32,z], color,
                          surface=surface, surfaceAxis='XY', **({'singleSided':True} if opacity < 255 else {})))
    return parts


def models(pool):
    src = Sources()
    rows = {e['id']:e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type') == 'entity'}
    for owner in sorted(k for k in rows if k.startswith(PREFIXES)):
        row = rows[owner]
        base = rows.get(row.get('parent'), {})
        sprite = {**component_map(base).get('Sprite',{}), **component_map(row)['Sprite']}
        assert sprite['enableOverrideDir'] and sprite['noRot'] and sprite['overrideDir'] == 'South'
        layer = sprite['layers'][0]
        state, tint, rsi = layer['state'], layer.get('color','#FFFFFF'), sprite['sprite']
        assert all(not layer.get('visible', True) for layer in sprite['layers'][1:])
        offset = sprite.get('offset','0,0')
        saved = tuple(map(float, offset.split(',')))
        aligned = tuple(round(n*32)/32 for n in saved)
        assert max(abs(a-b) for a,b in zip(saved,aligned)) < .00006
        parts = shapes(pool, src, rsi, state, tint)
        yield dict(type='cmu3DModel', id='CMU3DMapGalley'+owner.removeprefix('CMUHunterShipPlaced'),
                   label='Galley '+state.replace('_',' '), status='draft', sourcePrototypes=[owner],
                   referencePrototype=owner, referenceRsi=rsi, referenceState=state, referenceDirection=0,
                   sourceDirections=1, sourcePinnedFacing=True, referenceTint=tint, sourceSpriteOffset=offset,
                   groundOffset=aligned, placement='surface', parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                   description='See SOURCES_MAP_HUNTER_GALLEY.md.')


def author(check):
    pool = FixtureSurfaces('HunterGalley', 49798, 53247, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_hunter_galley.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
