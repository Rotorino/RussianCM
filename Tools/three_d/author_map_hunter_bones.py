"""Pinned Hunter Ship display props cut from the original skeleton sheet."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_map_hunter_galley import PROTOTYPES
from author_redux_coverage import Sources, part
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_hunter_bones.yml'
RSI = 'CMU14/HunterShip/obj/items/skeleton.rsi'
PREFIX = 'CMUHunterShipPlacedCMUYautjaHuman'


def shapes(pool, source, state, tint):
    image = source.frame(RSI, state)
    rgba = np.asarray(image)
    y,x = np.indices((32,32))
    if state in ('spine', 'skull2'):
        l,t,_,_ = image.getbbox()
        dx,dy = np.abs(x-l-3),y-t
        field = np.select([dy >= 7,dy == 6,(dy == 3) & (dx > 0) & (dx < 3),
                           (dy == 5) & (dx <= 1), (dy <= 3) & (dx <= 1), dx >= 3],
                          [1,2,3,3,4,5], 6)
        sections = [('Vertebrae',.048), ('Jaw',.078), ('Recess',.062),
                    ('Crown',.173), ('Temple',.094), ('Cranium',.138)]
    elif state == 'torso':
        field = np.select([x == 15, y % 2 == 0, (x < 13) | (x > 17)], [1,2,3], 4)
        sections = [('Sternum',.109), ('Intercostal gap',.035), ('Rib tips',.061), ('Rib arch',.09)]
    else:
        assert state.split('_')[1] in ('leg','hand','arm','foot')
        _,t,_,b = image.getbbox()
        shaft = state.endswith(('leg','arm'))
        field = np.select([(y == t) | (y == b-1), rgba[:,:,0] < 125], [1,2], 3)
        sections = [('Joint',.061 if shaft else .038), ('Outer edge',.027), ('Shaft' if shaft else 'Digits',.045)]
    assert np.isin(rgba[:,:,3],[0,255]).all()
    parts = []
    for i,(rect,index) in enumerate(rectangles(np.where(rgba[:,:,3],field,0))):
        l,t,r,b = rect
        label,z = sections[index-1]
        texture = pool.crop(state.replace('_','')+str(i),image,rect)
        parts.append(part(label,[(l-16)/32,(16-b)/32,0],[(r-16)/32,(16-t)/32,z],
                          tint,surface=texture,surfaceAxis='XY'))
    return parts


def models(pool):
    source = Sources()
    rows = {v['id']:v for v in load_yaml(PROTOTYPES.read_bytes()) if v.get('type')=='entity'}
    # Shelf models already bind the eight props physically mounted on the rack.
    shelf = bm.WORLD_SOURCE / 'colony_architecture_hunter_shelf_equipment.yml'
    mounted = {p for m in load_yaml(shelf.read_bytes()) for p in m.get('sourcePrototypes', [])}
    for owner in sorted(k for k in rows if k not in mounted and k.startswith(PREFIX) and 'Trophy' in k and 'South' in k):
        row = rows[owner]
        base = rows.get(row.get('parent'),{})
        sprite = {**component_map(base).get('Sprite',{}),**component_map(row).get('Sprite',{})}
        if sprite.get('sprite') != RSI:
            continue
        assert sprite['enableOverrideDir'] and sprite['noRot'] and sprite['overrideDir']=='South'
        layer, = sprite['layers']
        assert set(layer) <= {'state','color'} and sprite.get('state',layer['state']) == layer['state']
        state,tint = layer['state'],layer.get('color','#FFFFFF')
        offset = sprite.get('offset','0,0')
        saved = tuple(map(float,offset.split(',')))
        aligned = tuple(round(n*32)/32 for n in saved)
        assert max(abs(a-b) for a,b in zip(saved,aligned)) < .00006
        parts = shapes(pool,source,state,tint)
        yield dict(type='cmu3DModel',id='CMU3DMapHunterBone'+owner.removeprefix(PREFIX),
                   label='Bone display '+state.replace('_',' '),status='draft',sourcePrototypes=[owner],
                   referencePrototype=owner,referenceRsi=RSI,referenceState=state,referenceDirection=0,
                   sourceDirections=1,sourcePinnedFacing=True,referenceTint=tint,sourceSpriteOffset=offset,
                   groundOffset=aligned,placement='surface',parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_HUNTER_BONES.md.')


def author(check):
    pool = FixtureSurfaces('HunterBones',49798,53247,check,reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_hunter_bones.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
