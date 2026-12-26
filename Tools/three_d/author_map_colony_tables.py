"""CMU14: model colony work tables with the source's four smoothed corners."""
import argparse
import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from author_skyblue_carpet import RECTS, QUADRANTS
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_colony_tables.yml'
SPECS = (
    ('CMTableWooden', 'wood', 12, 28),
    ('RMCTableHunter', 'hunter', 14, 28),
    ('AU14BuildTableReinforced', 'reinforced', 12, 32),
)


def tables(pool):
    sources = Sources()
    for uid, material, radius, south_end in SPECS:
        rsi = '_RMC14/Structures/Furniture/Tables/' + material + '.rsi'
        reference = sources.frame(rsi, 'full')
        slots = []
        supports = {}
        for state in range(8):
            for d, rect in enumerate(RECTS):
                image = sources.frame(rsi, f'state_{state}', d)
                # South is the Clockwise bit for SE and the CounterClockwise
                # bit for SW. If the apron ends here, the pixels below it are
                # the original projected feet. Model the legs in 3D instead.
                south_joined = (state & 4 if d == 0 else state & 1)
                if d in (0,3) and not south_joined and south_end < 32:
                    image.paste((0,0,0,0),(0,south_end,32,32))
                slots.append(pool.crop(uid+f'Corner{state}Dir{d}',image,rect))
                opaque = np.zeros((32,32), dtype=bool)
                left, top, right, bottom = rect
                opaque[top:bottom,left:right] = np.asarray(image.crop(rect))[:,:,3] >= 128
                supports[slots[-1]] = [
                    ','.join(str(v) for v in ((x0-16)/32,(16-y1)/32,(x1-16)/32,(16-y0)/32))
                    for (x0,y0,x1,y1), _ in rectangles(opaque)]
        parts = [part(label+' top', [left,bottom,.849], [right,top,.86], '#FFFFFF',
                      surface=slots[d],surfaceAxis='XY')
                 for label,left,bottom,right,top,d in QUADRANTS]
        tint = lambda x,y: '#%02X%02X%02X' % reference.getpixel((x,y))[:3]
        half = (radius-1)/32
        parts.append(part('Solid tabletop',[-half,-.31,.78],[half,.35,.849],tint(16,22)))
        for x in (-half+.05, half-.05):
            for y in (-.28,.29):
                parts.append(part('Corner leg',[x-.045,y-.045,0],[x+.045,y+.045,.78],tint(2,28)))
        for y in (-.28,.29):
            parts.append(part('Apron rail',[-half+.04,y-.025,.69],[half-.04,y+.025,.785],tint(16,27)))
        yield dict(type='cmu3DModel',id='CMU3DMap'+uid,label=uid,status='draft',
                   sourcePrototypes=[uid],referenceRsi=rsi,referenceState='full',
                   cornerSurfaces=slots,parts=parts,cornerSupportRects=supports,
                   description='Four source-driven tabletop corners over a solid apron and legs. See SOURCES_MAP_COLONY_TABLES.md.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('ColonyTables',38001,38200,check)
    entries=list(tables(pool))
    pool.finish()
    export_batch(MODEL,'author_map_colony_tables.py',entries,check)
