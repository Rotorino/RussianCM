"""South-facing Hunter Ship ore specimens on the reinforced display tables."""
import argparse

import numpy as np

import build_models as bm
from author_map_hunter_galley import PROTOTYPES
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_ores.yml'
RSI = 'CMU14/HunterShip/obj/structures/props/mining.rsi'
PREFIX = 'CMU3DMapHunterOre'
TYPES = ('CoalOre','DiamondOre','GlassOre','GoldOre','IronOre','PhoronOre',
         'PlatinumOre','SilverOre','UraniumOre','Slag')
OWNERS = tuple('CMUHunterShipPlacedBaseItem'+v+'South' for v in TYPES)


def ore(pool, src, state):
    pixels = np.asarray(src.frame(RSI,state))
    solid = pixels[:,:,3]>0
    assert np.array_equal(solid,pixels[:,:,3]==255)
    intensity = pixels[:,:,:3].astype(int).sum(axis=2)
    # Separate silhouette and internal ridges. Preserve holes in the source rock.
    core = solid.copy()
    for dx,dy in [(1,0),(-1,0),(0,1),(0,-1)]:
        core &= np.roll(solid,(dy,dx),axis=(0,1))
    low, high = np.percentile(intensity[core],[32,78])
    field = np.select([~core,intensity<=low,intensity>=high],[1,2,3],4)
    height = (.122 if state in ('Coal_ore','Glass_ore','Phoron_ore') else
              .086 if state in ('slag','Silver_ore') else .105)
    levels = [('Skirt',.034),('Cleavage',height*.58),('Ridge',height),('Facet',height*.81)]
    # The contact solver tests individual boxes. Masked rectangles would
    # bridge transparent gaps and lift nearby specimens off the table.
    parts = []
    for i,(rect,region) in enumerate(rectangles(np.where(solid,field,0))):
        label,z = levels[region-1]
        face = pool.crop(state.replace('_','')+'Facet'+str(i),src.frame(RSI,state),rect)
        parts.append(box(label,rect,0,z,'#FFFFFF',face))
    verify_top_projection(pool,parts,pixels,state)
    return parts


def author(check):
    src = Sources()
    pool = FixtureSurfaces('Ores',36864,53247,check,reuse_crops=True)
    rows = {e['id']:e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type')=='entity'}
    entries = []
    shapes = {}
    for owner in sorted(k for k in rows if k.startswith(OWNERS)):
        row = rows[owner]
        sprite = {**component_map(rows.get(row['parent'],{})).get('Sprite',{}),**component_map(row)['Sprite']}
        assert sprite['noRot'] and sprite['enableOverrideDir'] and sprite['overrideDir']=='South'
        layer, = sprite['layers']
        state = layer['state']
        assert set(layer)=={'state'} and sprite['sprite']==RSI
        offset = sprite.get('offset','0,0')
        saved = tuple(map(float,offset.split(',')))
        aligned = tuple(round(n*32)/32 for n in saved)
        assert max(abs(a-b) for a,b in zip(saved,aligned)) < .00006
        if state not in shapes:
            shapes[state] = ore(pool,src,state)
        parts = shapes[state]
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner.removeprefix('CMUHunterShipPlacedBaseItem'),
                            label=state.replace('_',' '),status='draft',sourcePrototypes=[owner],
                            referencePrototype=owner,referenceRsi=RSI,referenceState=state,referenceDirection=0,
                            sourceDirections=1,sourcePinnedFacing=True,referenceTint='#FFFFFF',sourceSpriteOffset=offset,
                            groundOffset=aligned,placement='surface',parts=parts,
                            spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                            description='See SOURCES_MAP_ORES.md for specimen artwork and placement.'))
    pool.finish()
    export_batch(MODEL,'author_map_ores.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
