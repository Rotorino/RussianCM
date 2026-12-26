"""Wall signs, department plates and atmosphere warnings from their station RSI."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from inventory import load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_station_signs.yml'
SOURCE = bm.ROOT/'Resources/Prototypes/Entities/Structures/Wallmounts/Signs/signs.yml'
RSI = 'Structures/Wallmounts/signs.rsi'


def signs(pool):
    prototypes = {p['id']:p for p in load_yaml(SOURCE.read_bytes())}
    backings = load_yaml(Path(__file__).with_name('map_station_sign_backings.yml').read_bytes())
    source = Sources()
    for uid, walls in backings.items():
        prototype = prototypes[uid]
        sprite = next(c for c in prototype['components'] if c['type'] == 'Sprite')
        state = sprite['state']
        image = source.frame(RSI,state)
        pixels = np.asarray(image)
        projection = Image.new('RGBA',image.size)
        parts = []
        center_height = .78 if uid in ('SignDangerMed','SignSecureSmallRed') else 1.75
        # Keep the thin back plate flush with the modeled trim and cut it to
        # the opaque shape, including clipped plaque corners and round edges.
        def plate(label,rect,front,rear,color,**kwargs):
            left,top,right,bottom = rect
            return part(label,[(left-16)/32,front,center_height+(16-bottom)/32],
                        [(right-16)/32,rear,center_height+(16-top)/32],color,**kwargs)
        for rect in alpha_rectangles(image):
            region = np.asarray(image.crop(rect))
            edge = '#%02X%02X%02X' % tuple(np.median(region[:,:,:3],axis=(0,1)).astype(int))
            parts.append(plate('Sign plate',rect,-.516,-.501,edge))
            projection.paste(edge,rect)
        rect = image.getbbox()
        face = pool.crop(uid+'Face',image,rect)
        parts.append(plate('Printed face',rect,-.518,-.516,'#FFFFFF',surface=face,surfaceAxis='XZ'))
        with Image.open(pool.textures/(face+'.png')) as printed:
            projection.alpha_composite(printed,rect[:2])
        assert np.array_equal(np.asarray(projection),pixels)
        yield dict(type='cmu3DModel',id='CMU3DMap'+uid,label=prototype.get('name',uid),status='draft',
                   sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=RSI,referenceState=state,
                   sourceDirections=1,useEntityRotation=True,wallMounted=True,fitInsideWall=True,
                   wallPaper=True,backWallMountTargets=walls,parts=parts,
                   description='Printed sign on a cut plate. See SOURCES_MAP_STATION_SIGNS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('StationSigns',41580,41619,check)
    models = list(signs(pool))
    pool.finish()
    export_batch(MODEL,'author_map_station_signs.py',models,check)
