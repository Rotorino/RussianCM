"""Build the wooden cabinet body and the open and closed door assemblies."""
import argparse

from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

RSI = '_RMC14/Structures/Storage/Lockers/cabinet.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_wooden_cabinet.yml'


def cabinet(pool):
    sources = Sources()
    base = sources.frame(RSI, 'base')
    common = []
    rebuilt = Image.new('RGBA', base.size)

    def panel(target, label, source, rect, front, rear, color):
        l, t, r, b = rect
        x0, x1 = (l - 16) / 32, (r - 16) / 32
        z0, z1 = (32 - b) / 17, (32 - t) / 17
        target.append(part(label, [x0, front, z0], [x1, rear, z1], color))
        ink = pool.crop(label.replace(' ', ''), source, rect)
        target.append(part(label + ' facing', [x0, front-.002, z0], [x1, front, z1],
                           '#FFFFFF', surface=ink, surfaceAxis='XZ'))

    for label, rect, front, rear, color in (
            ('Left foot', (5,31,7,32), -.29,.29,'#4C372B'),
            ('Right foot', (22,31,24,32), -.29,.29,'#4C372B'),
            ('Lower plinth', (4,29,25,31), -.32,.32,'#53392D'),
            ('Left stile', (4,7,6,29), -.32,.32,'#644834'),
            ('Right stile', (23,7,25,29), -.32,.32,'#644834'),
            ('Cabinet header', (4,1,25,7), -.32,.32,'#69513F'),
            ('Cupboard back', (6,7,23,29), .29,.32,'#594136')):
        panel(common, label, base, rect, front, rear, color)
        rebuilt.paste(base.crop(rect), rect[:2])
    for y in (16,22):
        rect = (6,y,23,y+2)
        panel(common, 'Shelf '+str(y), base, rect, -.30,.29,'#785F4D')
    assert rebuilt.getchannel('A').tobytes() == base.getchannel('A').tobytes()
    states = {}
    for state in ('closed','open'):
        parts = common.copy()
        door = sources.frame(RSI, state)
        overlay = Image.new('RGBA', door.size)
        leaves = ((6,7,15,29),(15,7,23,29)) if state == 'closed' else ((1,8,4,29),(25,8,28,29))
        for side, rect in zip(('Left','Right'), leaves):
            # Open leaves show their narrow edges and project out of the case.
            front, rear = (-.35,-.323) if state == 'closed' else (-.58,-.29)
            panel(parts, side+' '+state+' leaf', door, rect, front,rear,'#705340')
            overlay.paste(door.crop(rect),rect[:2])
        background = Image.new('RGBA', base.size, '#FFFFFF')
        assert Image.alpha_composite(background,Image.alpha_composite(rebuilt,overlay)).tobytes() == Image.alpha_composite(background,Image.alpha_composite(base,door)).tobytes()
        states[state] = dict(frames=[dict(parts=parts)], delays=[1])
    return dict(type='cmu3DModel',id='CMU3DMapWoodenCabinet',label='Wooden cabinet',status='draft',
                sourcePrototypes=['RMCCabinetBase','RMCCabinetBaseUnanchored'], referencePrototype='RMCCabinetBase',
                referenceRsi=RSI,referenceState='closed',sourceDirections=1,sourceSpriteOffset='0,0',
                parts=states['closed']['frames'][0]['parts'],spriteStates=states,
                description='Wooden frame, inset shelves and paired panel doors. See SOURCES_MAP_WOODEN_CABINET.md.')


def lockable(cabinet_model, pool):
    sources = Sources()
    original = cabinet_model['spriteStates']
    states = {'open': original['open']}
    for status in ('locked', 'unlocked'):
        lamp = sources.frame(RSI, status)
        left, top, right, bottom = lamp.getbbox()
        surface = pool.crop(status.title(), lamp, lamp.getbbox())
        indicator = part('Lock indicator', [(left-16)/32, -.355, (32-bottom)/17],
                         [(right-16)/32, -.352, (32-top)/17], '#FFFFFF', surface=surface, surfaceAxis='XZ', unshaded=True)
        states[status] = dict(frames=[dict(parts=[*original['closed']['frames'][0]['parts'], indicator])], delays=[1])
    return {**cabinet_model, 'id':'CMU3DMapLockableWoodenCabinet', 'label':'Lockable wooden cabinet',
            'referencePrototype':'RMCCabinet', 'sourcePrototypes':['RMCCabinet','RMCCabinetTSEPAInspector'],
            'referenceState':'locked', 'parts':states['locked']['frames'][0]['parts'], 'spriteStates':states}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('WoodenCabinet',39980,39999,check)
    model = cabinet(pool)
    pool.finish()
    lamps = FixtureSurfaces('WoodenCabinetLocks',40720,40721,check)
    secure = lockable(model, lamps)
    lamps.finish()
    export_batch(MODEL, 'author_map_wooden_cabinet.py', [model,secure], check)
