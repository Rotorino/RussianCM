"""Pinned Hunter Ship material displays with count-invariant artwork."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

from author_map_hunter_galley import PROTOTYPES

MODEL = bm.WORLD_SOURCE / 'cmu_map_hunter_materials.yml'
RSI = 'CMU14/HunterShip/obj/items/stacks.rsi'
FAMILIES = ('SheetSteel10SheetMetal', 'SheetPlasteelSheetPlasteel', 'BaseItemSheetCopper',
            'MaterialDiamondSheetDiamond', 'SheetUraniumSheetUranium', 'BaseItemSheetPhoronrglass',
            'SheetPlasmaSheetPhoron', 'MaterialWoodPlank10SheetWood', 'BaseItemSheetMythril',
            'BaseItemSheetSilver', 'SheetGlassSheetGlass', 'SheetRGlassSheetRglass',
            'BaseItemSheetPhoronglass', 'SheetPlasticSheetPlastic')
PREFIXES = tuple('CMUHunterShipPlaced' + name + 'South' for name in FAMILIES)


def profiles(state, bounds):
    y,x = np.indices((32,32))
    l,t,r,b = bounds
    if state == 'sheet-wood':
        return np.where((y-t)%3==2,1,2), [('Board edge',.041), ('Plank',.073)]
    if state in ('sheet-diamond','sheet-uranium','sheet-phoron'):
        return np.select([(x-l)%5==0, y >= b-3],[1,2],3), [
            ('Beveled end',.042), ('Lower facet',.058), ('Upper facet',.096)]
    if state in ('sheet-copper','sheet-silver','sheet-mythril'):
        return np.select([y >= b-2,(y-t)%4==0],[1,2],3), [
            ('Lower bar',.052), ('Bar edge',.078), ('Upper bar',.109)]
    if 'glass' in state:
        return np.where((x == l) | (x == r-1) | (y == t) | (y == b-1),1,2), [
            ('Glass edge',.044), ('Pane',.038)]
    return np.select([y >= b-2,(x == l) | (x == r-1)],[1,2],3), [
        ('Lower sheet',.035), ('Edge',.046), ('Top sheet',.057)]


def shapes(pool, src, rsi, state, tint):
    image = src.frame(rsi, state)
    field, sections = profiles(state, image.getbbox())
    pixels = np.asarray(image)
    alpha = pixels[:,:,3]
    field = np.where(alpha > 0, field*256 + alpha, 0)
    image.putalpha(255)
    parts = []
    for i, ((l,t,r,b), key) in enumerate(rectangles(field)):
        region, opacity = divmod(key, 256)
        label, z = sections[region-1]
        color = tint if opacity == 255 else tint + f'{opacity:02x}'
        surface = pool.crop(state.replace('-','') + str(i), image, (l,t,r,b))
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
        assert rsi == RSI and len(sprite['layers']) == 1
        offset = sprite.get('offset','0,0')
        saved = tuple(map(float, offset.split(',')))
        aligned = tuple(round(n*32)/32 for n in saved)
        assert max(abs(a-b) for a,b in zip(saved,aligned)) < .00006
        parts = shapes(pool, src, rsi, state, tint)
        yield dict(type='cmu3DModel', id='CMU3DMapHunterMaterial'+owner.removeprefix('CMUHunterShipPlaced'),
                   label='Stock '+state.replace('_',' '), status='draft', sourcePrototypes=[owner],
                   referencePrototype=owner, referenceRsi=rsi, referenceState=state, referenceDirection=0,
                   sourceDirections=1, sourcePinnedFacing=True, referenceTint=tint, sourceSpriteOffset=offset,
                   groundOffset=aligned, placement='surface', parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                   description='See SOURCES_MAP_HUNTER_MATERIALS.md.')


def author(check):
    pool = FixtureSurfaces('HunterMaterials', 49798, 53247, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_hunter_materials.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
