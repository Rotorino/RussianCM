"""Create exact printed wall posters with cut paper edges and source-pixel placement."""
import argparse
from pathlib import Path

import yaml

import build_models as bm
from author_redux_coverage import Sources, part
from inventory import load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

from author_map_poster_fixtures import printed_parts


RSI='Structures/Wallmounts/posters.rsi'
SOURCE=bm.ROOT/'Resources/Prototypes/Entities/Structures/Wallmounts/Signs/posters.yml'
MODEL=bm.WORLD_SOURCE/'cmu_map_station_posters.yml'


def cut_print(pool, uid, image):
    if uid not in ('PosterBroken','PosterContrabandAtmosiaDeclarationIndependence'):
        return printed_parts(pool, uid, image, 1.75)

    def strip(i, rect, rear, shadow=False):
        a,b,c,e = rect
        crop = image
        if shadow:
            # Separate the translucent margin from the opaque center. Triple
            # the 5..30 alpha samples, then multiply by 85/255 on a single face.
            assert image.crop(rect).getchannel('A').getextrema()[1] <= 30
            crop = image.copy()
            crop.putalpha(image.getchannel('A').point(lambda v: min(255,3*v)))
        return part('Paper section '+str(i), [(a-16)/32,-.511,1.75+(16-e)/32],
                    [(c-16)/32,rear,1.75+(16-b)/32], '#FFFFFF55' if shadow else '#FFFFFF',
                    surface=pool.crop(uid+'Strip'+str(i), crop, rect), surfaceAxis='XZ',
                    **({'singleSided':True} if shadow else {}))

    if uid == 'PosterBroken':
        # The original silhouette consists of six disconnected scraps. Preserve
        # all six gaps in geometry, then trim the ragged edges with source alpha.
        pieces = []
        for l,r in ((0,16),(16,32)):
            for top,bottom in ((0,11),(13,24),(26,32)):
                x,y,u,v = image.crop((l,top,r,bottom)).getbbox()
                pieces.append(strip(len(pieces), (x+l,y+top,u+l,v+top), -.509))
        # Each scrap needs an opaque mounting patch. The edge relief and
        # horizontal seams on the physical wall bear against these patches.
        patches = [(5,2,9,5),(5,17,8,21),(5,28,8,30),
                   (24,3,28,7),(26,14,28,20),(25,27,28,30)]
        for i,(a,b,c,e) in enumerate(patches):
            assert image.crop((a,b,c,e)).getchannel('A').getextrema() == (255,255)
            pieces.append(part('Backing '+str(i), [(a-16)/32,-.509,1.75+(16-e)/32],
                               [(c-16)/32,-.501,1.75+(16-b)/32], '#B8AD95'))
        return pieces

    # Only the center rectangle is opaque. Keep the faint printed shadow
    # outside the paper on a single face to avoid blending it twice.
    return [part('Paper backing', [-11/32,-.509,1.75-14/32], [11/32,-.501,1.75+14/32], '#B8AD95'),
            strip(0, (5,2,27,30), -.509),
            strip(1, (3,0,28,2), -.509, True),
            strip(2, (3,30,28,32), -.509, True),
            strip(3, (3,2,5,30), -.509, True),
            strip(4, (27,2,28,30), -.509, True)]


def posters(pool):
    specs=yaml.safe_load(Path(__file__).with_name('map_station_poster_sources.yml').read_bytes())
    defs={p['id']:p for p in load_yaml(SOURCE.read_text(encoding='utf8'))}
    sources=Sources()
    for uid,row in specs.items():
        state=row['state']
        sprite=next(c for c in defs[uid]['components'] if c['type']=='Sprite')
        assert sprite['state']==state and sprite.get('sprite',RSI)==RSI
        image=sources.frame(RSI,state)
        parts=cut_print(pool, uid, image)
        yield dict(type='cmu3DModel',id='CMU3DMapStationPrint'+uid,label=defs[uid].get('name',uid),status='draft',
                   sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=RSI,referenceState=state,
                   sourceDirections=1,wallMounted=True,fitInsideWall=True,useEntityRotation=True,
                   wallPaper=True,**({'yawOffset':row['yawOffset']} if 'yawOffset' in row else {}),
                   backWallMountTargets=row['backing'],parts=parts,
                   description='Original print over a cut paper backing. The nearest open face keeps the print visible. See SOURCES_MAP_STATION_POSTERS.md.')


def author(check):
    pool = FixtureSurfaces('StationPrint', 36864, 53247, check)
    entries = list(posters(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_station_posters.py', entries, check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
