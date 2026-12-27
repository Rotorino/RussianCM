"""CMU14: closed sheet stacks, staggered plank stacks and die-cut cardboard."""
import argparse
from copy import deepcopy

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_map_fixture_bindings import extend_existing
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_material_stacks.yml'
BASE = bm.WORLD_SOURCE / 'garrison_material_stacks.yml'
WOOD = '_RMC14/Objects/Materials/Sheets/wood.rsi'
CARD = '_RMC14/Objects/Materials/Sheets/rmc_cardboard.rsi'
PLANKS = {
    'wood': [(4,12)],
    'wood_2': [(6,12),(3,10)],
    'wood_3': [(4,13),(5,11),(3,9)],
    'wood_4': [(4,13),(5,11),(3,9),(5,7)],
}


def tile_part(label, rect, z0, z1, tint, **kw):
    x0,y0,x1,y1 = rect
    return part(label,[(x0-16)/32,(16-y1)/32,z0],[(x1-16)/32,(16-y0)/32,z1],tint,**kw)


def plank_states(pool, sources):
    states={}
    for state, origins in PLANKS.items():
        image=sources.frame(WOOD,state)
        plan=Image.new('RGBA',(32,32))
        parts=[]
        for i,(x,y) in enumerate(origins):
            rect=(x,y,x+24,y+9)
            # Continue the authored grain under the board above. Only the
            # exposed pixels come from the stacked reference.
            grain=sources.frame(WOOD,'wood').crop((4,12,28,21))
            visible=np.ones((9,24),dtype=bool)
            for xx,yy in origins[i+1:]:
                visible[max(0,yy-y):min(9,yy+9-y),max(0,xx-x):min(24,xx+24-x)]=False
            grain.paste(image.crop(rect),mask=Image.fromarray(visible))
            plan.paste(grain,(x,y),grain)
            surface=pool.crop('Plank'+state.replace('_','')+str(i),grain,(0,0,24,9))
            parts.append(tile_part('Solid board '+str(i+1),rect,i*.034,(i+1)*.034-.001,'#704421'))
            parts.append(tile_part('Printed grain '+str(i+1),rect,(i+1)*.034-.001,(i+1)*.034,
                                   '#FFFFFF',surface=surface,surfaceAxis='XY'))
        assert plan.tobytes()==image.tobytes(),state
        states[state]=dict(frames=[dict(parts=parts)],delays=[1])
    return states


def cardboard(pool,sources):
    image=sources.frame(CARD,'icon')
    plan=Image.new('RGBA',image.size)
    parts=[]
    # Front and rear folding flaps are slightly raised at their creases.
    for n,(rect,height) in enumerate([((11,6,20,11),.008),((7,11,11,21),.006),
                                      ((11,11,20,21),.004),((20,11,24,21),.006),
                                      ((11,21,20,26),.008)]):
        patch=image.crop(rect)
        assert patch.getchannel('A').getextrema()==(255,255)
        plan.paste(patch,rect[:2])
        surf=pool.crop('CardboardFold'+str(n),image,rect)
        parts.append(tile_part('Die-cut board',rect,0,height-.001,'#5F625C'))
        parts.append(tile_part('Fiber face',rect,height-.001,height,'#FFFFFF',surface=surf,surfaceAxis='XY'))
    assert plan.tobytes()==image.tobytes()
    return dict(type='cmu3DModel',id='CMU3DMapSheetCardboard',label='Die-cut cardboard',status='draft',
                sourcePrototypes=['RMCSheetCardboard'+n for n in ('','1','10','30')],
                referenceRsi=CARD,referenceState='icon',placement='surface',useEntityRotation=True,parts=parts,
                description='Source-shaped carton blank with four fold flaps. See SOURCES_MAP_MATERIAL_STACKS.md.')


def variants(template, states, default, uid, refs, rsi):
    model=deepcopy(template)
    model.update(id='CMU3DMap'+uid,label=uid,referencePrototype=refs[0],sourcePrototypes=refs,
                 referenceState=default,referenceRsi=rsi,parts=states[default]['frames'][0]['parts'],
                 spriteStates=states,description='Source stack poses and exact top print. See SOURCES_MAP_MATERIAL_STACKS.md.')
    return model


def models(pool):
    rows=yaml.load(BASE.read_bytes(),Loader=yaml.CSafeLoader)
    metal=next(m for m in rows if m['id']=='CMU3DCMSheetMetal')
    plastic=next(m for m in rows if m['id']=='CMU3DRMCSheetPlastic')
    sources=Sources()
    wood=plank_states(pool,sources)
    # CMU14 - saved map fixtures.
    # CMU14 prior: yield variants(metal,wood,'wood','PlankSingles',['RMCPlankWood1','RMCPlankWood2','RMCPlankWood10'],WOOD)
    yield variants(metal,wood,'wood','PlankSingles',['RMCPlankWood1','RMCPlankWood2','RMCPlankWood10','RMCPlankWood50'],WOOD)
    yield variants(metal,metal['spriteStates'],'metal_3','Metal30',['CMSheetMetal30'],metal['referenceRsi'])
    yield variants(plastic,plastic['spriteStates'],'plastic','PlasticSmall',['RMCSheetPlastic1','RMCSheetPlastic10'],plastic['referenceRsi'])
    yield cardboard(pool,sources)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('Materials',38201,38300,check)
    entries=list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_material_stacks.py',entries,check)
    extend_existing(BASE,'CMU3DCMSheetMetal10',['CMSheetMetal10'],['CMSheetMetal1','CMSheetMetal2'],check)
    extend_existing(BASE,'CMU3DCMSheetMetal',['CMSheetMetal'],['CMSheetMetal40'],check)
