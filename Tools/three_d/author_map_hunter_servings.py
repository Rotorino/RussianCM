"""South-facing Hunter Ship plated food and empty dishes."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

from author_map_hunter_galley import PROTOTYPES

MODEL = bm.WORLD_SOURCE / 'cmu_map_hunter_servings.yml'
FAMILIES = ('FoodMeatMeat', 'FoodMeatHumanMeat', 'FoodMeatXenoXenomeat',
            'FoodKebabSkewerKabob', 'BaseItemSnackBowl', 'BaseItemPlate', 'BaseItemTray')
PREFIXES = tuple('CMUHunterShipPlaced' + name + 'South' for name in FAMILIES)


def profiles(state):
    y,x = np.indices((32,32))
    if state in ('meat','xenomeat'):
        return np.select([y >= 19, y == 18, (x+y)%5 == 0], [1,2,3], 4), [
            ('Lower cut',.052), ('Bevel',.079), ('Marbling',.093), ('Upper cut',.102)]
    if state == 'kabob':
        line = abs(2*x+3*y-78) <= 3
        gaps = line & (((x-3)%6 <= 1) | (x < 5))
        return np.select([gaps, y*3+x*2 > 86, y*3+x*2 < 71], [1,2,3], 4), [
            ('Skewer',.034), ('Lower edge',.061), ('Upper edge',.079), ('Grilled pieces',.104)]
    if state == 'tray':
        return np.select([y >= 26, (x < 8) | (x > 21) | (y < 17)], [1,2], 3), [
            ('Front rim',.063), ('Raised edge',.056), ('Tray',.031)]
    if state == 'snack_bowl':
        return np.select([y >= 23, (x < 10) | (x > 20) | (y < 16), y >= 19], [1,2,3], 4), [
            ('Foot',.078), ('Lip',.116), ('Curved wall',.11), ('Bowl floor',.041)]
    assert state == 'plate'
    return np.where((x < 11) | (x > 19) | (y < 18) | (y >= 20),1,2), [
        ('Upturned rim',.038), ('Plate well',.019)]


def shapes(pool, src, rsi, state, tint):
    image = src.frame(rsi, state)
    field, sections = profiles(state)
    pixels = np.asarray(image)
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
    shelf = bm.WORLD_SOURCE / 'colony_architecture_hunter_shelf_equipment.yml'
    mounted = {p for m in load_yaml(shelf.read_bytes()) for p in m.get('sourcePrototypes', [])}
    for owner in sorted(k for k in rows if k.startswith(PREFIXES) and k not in mounted):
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
        yield dict(type='cmu3DModel', id='CMU3DMapGalleyServing'+owner.removeprefix('CMUHunterShipPlaced'),
                   label='Galley '+state.replace('_',' '), status='draft', sourcePrototypes=[owner],
                   referencePrototype=owner, referenceRsi=rsi, referenceState=state, referenceDirection=0,
                   sourceDirections=1, sourcePinnedFacing=True, referenceTint=tint, sourceSpriteOffset=offset,
                   groundOffset=aligned, placement='surface', parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                   description='See SOURCES_MAP_HUNTER_SERVINGS.md.')


def author(check):
    pool = FixtureSurfaces('HunterServings', 49798, 53247, check, reuse_crops=True)
    # Preserve the crop IDs shared by plates and bowls in the source art.
    # The kitchen and table-setting sets already own several placed variants.
    bound = {p for name in ('settings', 'kitchen')
             for m in load_yaml(MODEL.with_name(f'colony_architecture_hunter_{name}.yml').read_bytes())
             for p in m.get('sourcePrototypes', [])}
    entries = [m for m in models(pool) if m['referencePrototype'] not in bound]
    pool.finish()
    export_batch(MODEL, 'author_map_hunter_servings.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
