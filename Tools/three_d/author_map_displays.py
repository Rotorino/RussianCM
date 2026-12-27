"""Wall meter housings and intact or damaged Hybrisa screens."""
import argparse
import json

from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_displays.yml'
PREFIX = 'CMU3DMapHybrisaDisplay'
RSI = '_RMC14/Structures/hybrisa_computer_props.rsi'
BACKINGS = [
    'CMWallReinforced',
    'RMCWallBunker',
    'RMCWallChigusa',
    'RMCWallCorsatReinforced',
    'RMCWallHybrisa',
    'RMCWallHybrisaEngi',
    'RMCWallHybrisaResearchReinforced',
    'RMCWallHybrisaSpacePort',
    'RMCWallHybrisaSpacePortHull',
    'RMCWallHybrisaSpacePortReinforced',
    'RMCWallPrisonReinforced',
    'RMCWallStrataReinforced',
]
BINDINGS = {'RMCWallMeterRed':'redmeter', 'RMCWallMeterGreen':'biggreenmeter1',
            'RMCTelescreen':'telescreen', 'RMCTelescreenBroken':'telescreenb',
            'RMCTelescreenBrokenSparks':'telescreenbspark'}


def housing(pool, image, key, meter):
    center = 1.35 if meter else 1.45
    parts = []
    rebuilt = Image.new('RGBA',image.size)
    l,t,r,b = image.getbbox()

    def section(name, rect, depth, color):
        x0,y0,x1,y1 = rect
        lo = [(x0-16)/32,-.501-depth,center+(16-y1)/32]
        hi = [(x1-16)/32,-.501,center+(16-y0)/32]
        parts.append(part(name,lo,hi,color))
        face = pool.crop(key+name.replace(' ',''),image,rect)
        parts.append(part(name+' facing',[lo[0],lo[1]-.001,lo[2]],[hi[0],lo[1],hi[2]],
                          '#FFFFFF',surface=face,surfaceAxis='XZ'))
        with Image.open(pool.textures/(face+'.png')) as ink:
            rebuilt.paste(ink,rect[:2])

    if meter:
        section('Hood',(l,t,r,t+4),.133,'#515452')
        section('Left jamb',(l,t+4,l+2,b-2),.116,'#494B48')
        section('Right jamb',(r-2,t+4,r,b-2),.116,'#494B48')
        section('Gauge',(l+2,t+4,l+8,b-2),.095,'#202123')
        section('Indicators',(l+8,t+4,r-2,b-2),.105,'#323636')
        section('Base',(l,b-2,r,b),.119,'#343436')
    else:
        section('Hood',(l,t,r,t+4),.159,'#34343B')
        section('Left bezel',(l,t+4,l+3,b-6),.147,'#27272F')
        section('Right bezel',(r-3,t+4,r,b-6),.147,'#27272F')
        section('Glass',(l+3,t+4,r-3,b-6),.117,'#20212B')
        section('Controls',(l,b-6,r,b-2),.152,'#36363B')
        section('Lower trim',(l,b-2,r,b),.131,'#20212B')
    assert rebuilt.tobytes()==image.tobytes()
    return parts


def author(check):
    src = Sources()
    pool = FixtureSurfaces('Displays',36864,53247,check,reuse_crops=True)
    metadata = json.loads((bm.ROOT/'Resources/Textures'/RSI/'meta.json').read_bytes())
    entries = []
    for owner,state in BINDINGS.items():
        raw = next(v for v in metadata['states'] if v['name']==state)
        delays, = raw.get('delays',[[1]])
        frames = [dict(parts=housing(pool,src.frame(RSI,state,frame=i),owner+str(i),'Meter' in owner))
                  for i in range(len(delays))]
        # The ship display already owns the intact screen. Keep shared texture allocation stable.
        if owner == 'RMCTelescreen':
            continue
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner[3:],label=owner,status='draft',
                            sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=RSI,
                            referenceState=state,sourceDirections=1,sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True,useEntityRotation=True,wallMounted=True,
                            fitInsideWall=True,backWallMountTargets=BACKINGS,
                            parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
                            description='See SOURCES_MAP_DISPLAYS.md for the Hybrisa display artwork.'))
    pool.finish()
    export_batch(MODEL,'author_map_displays.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
