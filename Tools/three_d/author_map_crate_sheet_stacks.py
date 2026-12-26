"""Model the plasteel stack levels and aluminum sheet found on closed crates."""
import argparse

from PIL import Image

import build_models as bm
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_crate_sheet_stacks.yml'
PLASTEEL = ['CMSheetPlasteel'+suffix for suffix in ('1','10','15','20','30','40','')]
FAMILIES = {'plasteel':PLASTEEL,'aluminum':['RMCSheetAluminum1']}
# Upper-left source pixel of each 19 by 14 sheet, starting at the lowest ply.
ORIGINS = [[(7,9)], [(7,10),(7,8)], [(8,11),(6,9),(8,7)],
           [(8,13),(6,11),(8,9),(6,6)]]


def models(pool):
    source = Sources()
    for family, refs in FAMILIES.items():
        rsi = f'_RMC14/Objects/Materials/Sheets/{family}.rsi'
        poses = {}
        names = ('plasteel','plasteel_2','plasteel_3','plasteel_4') if family=='plasteel' else ('icon',)
        for index, state in enumerate(names):
            image = source.frame(rsi, state)
            rects = ([(x,y,x+19,y+14) for x,y in ORIGINS[index]] if family=='plasteel' else [image.getbbox()])
            parts = []
            painted = Image.new('RGBA', image.size)
            for i, rect in enumerate(rects):
                crop = image.crop(rect)
                assert crop.getchannel('A').getextrema() == (255,255)
                painted.paste(crop, rect[:2])
                ink = pool.crop(family.title()+str(index)+'Ply'+str(i), image, rect)
                color = '#%02X%02X%02X' % crop.getpixel((0,0))[:3]
                parts.append(box('Sheet edge', rect, i*.020, (i+1)*.020-.002, color))
                parts.append(box('Printed upper face', rect, (i+1)*.020-.002, (i+1)*.020, '#FFFFFF', ink))
            assert painted.tobytes() == image.tobytes()
            poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
        yield dict(type='cmu3DModel', id='CMU3DMapCrateSheet'+family.title(), label=family.title()+' sheet',
                   status='draft', sourcePrototypes=refs, referencePrototype=refs[0], referenceRsi=rsi,
                   referenceState=names[0], sourceDirections=1, useEntityRotation=True, placement='surface',
                   sourceSpriteRotates=True, sourceSpriteOffset='0,0', parts=poses[names[0]]['frames'][0]['parts'],
                   spriteStates=poses, description='Separate source-painted sheet tiers. See SOURCES_MAP_CRATE_SHEETS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('CrateSheets', 45720, 45749, check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_crate_sheet_stacks.py', entries, check)
