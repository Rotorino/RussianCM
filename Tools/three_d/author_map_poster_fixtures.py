"""Create exact printed wall posters with cut paper edges and source-pixel placement."""
import argparse
from pathlib import Path

import numpy as np
import yaml

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from inventory import load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

RSI='_RMC14/Structures/Wallmounts/posters.rsi'
SOURCE=bm.ROOT/'Resources/Prototypes/_RMC14/Entities/Structures/Wallmounts/Signs/posters.yml'
MODEL=bm.WORLD_SOURCE/'cmu_map_poster_fixtures.yml'


def printed_parts(pool, uid, image, center_height):
    alpha=np.asarray(image)[:,:,3]>0
    sheet=np.zeros_like(alpha)
    parts=[]
    z=lambda y:center_height+(16-y)/32
    x=lambda px:(px-16)/32
    for i,(x0,y0,x1,y1) in enumerate(alpha_rectangles(image)):
        sheet[y0:y1,x0:x1]=True
        parts.append(part('Paper backing '+str(i),[x(x0),-.509,z(y1)],[x(x1),-.501,z(y0)],'#B8AD95'))
    assert np.array_equal(sheet,alpha)
    rect=image.getbbox()
    x0,y0,x1,y1=rect
    art=pool.crop(uid+'Print',image,rect)
    parts.append(part('Printed face',[x(x0),-.511,z(y1)],[x(x1),-.509,z(y0)],
                      '#FFFFFF',surface=art,surfaceAxis='XZ'))
    return parts


def posters(pool):
    specs=yaml.safe_load(Path(__file__).with_name('map_poster_sources.yml').read_bytes())
    defs={p['id']:p for p in load_yaml(SOURCE.read_text(encoding='utf8'))}
    sources=Sources()
    for uid,row in specs.items():
        state=row['state']
        sprite=next(c for c in defs[uid]['components'] if c['type']=='Sprite')
        assert sprite['state']==state and sprite.get('sprite',RSI)==RSI
        image=sources.frame(RSI,state)
        parts=printed_parts(pool, uid, image, 1.9)
        yield dict(type='cmu3DModel',id='CMU3DMap'+uid,label=defs[uid].get('name',uid),status='draft',
                   sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=RSI,referenceState=state,
                   sourceDirections=1,wallMounted=True,fitInsideWall=True,useEntityRotation=True,
                   wallPaper=True,backWallMountTargets=row['backing'],parts=parts,
                   description='Original print over a cut paper backing. Saved yaw selects the physical face. See SOURCES_MAP_POSTER_FIXTURES.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('Posters',38900,39049,check)
    entries=list(posters(pool))
    pool.finish()
    export_batch(MODEL,'author_map_poster_fixtures.py',entries,check)
