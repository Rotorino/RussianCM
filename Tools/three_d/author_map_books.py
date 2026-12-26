"""Layered dropped books with a cloth spine, page edges and raised cover."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from book_states import COVERS, RSI
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_books.yml'
PREFIX = 'CMU3DMapPrintedBook'


def compose(src, layers):
    # Robust base-default.vert converts vertex modulation from sRGB before
    # the fragment shader multiplies it with the sampled texture.
    def linear(v):
        return np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4)

    pixels = np.zeros((32,32,4),np.uint8)
    for layer in layers:
        raw = np.asarray(src.frame(RSI,layer['state']))
        if not np.isin(raw[:,:,3],(0,255)).all():
            raise ValueError('Book artwork requires opaque or transparent pixels')
        mask = raw[:,:,3]==255
        tint = layer.get('color','#FFFFFF')
        tint = '#FFD700' if tint=='gold' else tint
        rgb = np.array(list(bytes.fromhex(tint[1:]))) / 255
        colors = linear(raw[mask,:3]/255)*linear(rgb)
        pixels[mask,:3] = np.rint(255*np.where(colors<=.0031308,12.92*colors,1.055*colors**(1/2.4)-.055))
        pixels[mask,3] = 255
    return pixels


def author(check):
    src = Sources()
    pool = FixtureSurfaces('Books',36864,53247,check,reuse_crops=True)
    entries = []
    y,x = np.indices((32,32))
    for owner,layers in COVERS.items():
        pixels = compose(src,layers)
        cloth = np.asarray(src.frame(RSI,layers[1]['state']))[:,:,3]>0
        field = np.select([~cloth,x<11,(y==6)|(x==23)|(y==26)],[1,2,3],4)
        levels = [('Page block',.072),('Spine',.106),('Board edge',.083),('Cover',.091)]
        parts = cable_relief(pool,owner,pixels,field,levels)
        verify_top_projection(pool,parts,pixels,owner)
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner[4:],label=owner,status='draft',
                            sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=RSI,
                            referenceState='paper',sourceDirections=1,sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                            parts=parts,spriteStates={'paper':dict(frames=[dict(parts=parts)],delays=[1])},
                            description='See SOURCES_MAP_BOOKS.md for the composite cover sources.'))
    pool.finish()
    export_batch(MODEL,'author_map_books.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
