"""Folded kits and unoccupied beds with source-matched projected faces."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_map_hunter_galley import PROTOTYPES
from author_redux_coverage import Sources, part
from field_bed_states import BED, HUNTER, MEDICAL, OWNERS, PREFIX, ROLL, STRETCHER, SURGICAL
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_field_beds.yml'


def geometry(pool,source,rsi,state,direction):
    image = source.frame(rsi,state,direction)
    alpha = np.asarray(image)[:,:,3].astype(int)
    y,x = np.indices((32,32))
    l,t,r,b = image.getbbox()
    if state.endswith('_down'):
        pad = ((x>=3)&(x<=10) | (x>=13)&(x<=19) | (x>=22)&(x<=28)) & (y>=19)&(y<27)
        field = np.select([y==31,y>=29,y<17,pad], [1,2,3,4],5)
        levels = [('Castors',0,.094),('Lower crossbar',.091,.232),('Headrest',.229,.349),
                  ('Cushion',.229,.345),('Frame',.205,.32)]
    elif state.endswith('_folded'):
        field = np.select([y<t+3,y>=b-3,y==t+11,(x>=l+4)&(x<r-4)&(y<t+10)], [1,2,3,4],5)
        levels = [('Hinge',0,.081),('Folded feet',0,.073),('Strap',0,.097),
                  ('Cushion',0,.105),('Rail',0,.092)]
    else:
        seam = ((x>=8)&(x<=10) | (x>=21)&(x<=23)) if state=='bedroll_o' else (x>=14)&(x<=16)
        field = np.select([y>=b-2,(y<t+2)|(x<l+2)|(x>=r-2),seam],[1,2,3],4)
        levels = [('Lower fold',0,.067),('Piping',0,.101),('Tie',0,.155),('Quilt',0,.144)]
    image.putalpha(255)
    parts = []
    for i,(rect,key) in enumerate(rectangles(np.where(alpha,field*256+alpha,0))):
        index,opacity = divmod(key,256)
        label,base,height = levels[index-1]
        x0,y0,x1,y1 = rect
        texture = pool.crop(state.replace('_','')+'D'+str(direction)+'P'+str(i),image,rect)
        parts.append(part(label,[(x0-16)/32,(16-y1)/32,base],[(x1-16)/32,(16-y0)/32,height],
                          '#FFFFFF' if opacity==255 else f'#FFFFFF{opacity:02X}',surface=texture,
                          surfaceAxis='XY',**({'singleSided':True} if opacity<255 else {})))
    return parts


def author(check):
    pool = FixtureSurfaces('FieldBeds',49798,53247,check,reuse_crops=True)
    rows = {e['id']:e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type')=='entity'}
    source = Sources()
    models = []
    for owner,states in OWNERS.items():
        pinned = owner not in (SURGICAL,STRETCHER)
        rsi = HUNTER if pinned else MEDICAL
        direction = 3 if owner==BED+'West' else 0
        offset = '0,0'
        if pinned:
            sprite = component_map(rows[owner])['Sprite']
            offset = sprite.get('offset','0,0')
        ids = [PREFIX+owner.removeprefix('CMUHunterShipPlaced')+suffix for suffix in ('Open','Packed')]
        # Packed ship rolls already have geometry fitted between the rack posts.
        if owner.startswith(ROLL):
            ids[1] = 'CMU3DHunterShelf' + owner
        for folded,state in enumerate(states):
            if folded and owner.startswith(ROLL):
                continue
            parts = geometry(pool,source,rsi,state,direction)
            models.append(dict(type='cmu3DModel',id=ids[folded],label=state.replace('_',' '),status='draft',
                sourcePrototypes=[owner] if folded==int(not owner.startswith(BED)) else [],
                referencePrototype=owner,referenceRsi=rsi,referenceState=state,referenceDirection=direction,
                sourceDirections=8 if state=='bedroll_o' else 1,
                groundOffset=[round(float(v)*32)/32 for v in offset.split(',')],folded=bool(folded),
                alternateFoldModel=ids[1-folded],placement='surface' if folded else 'floor',parts=parts,
                description='See SOURCES_MAP_FIELD_BEDS.md for the original field bed layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_field_beds.py',models,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
