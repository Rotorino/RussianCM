# CMU14 - saved fixture artwork and contact validation.
"""Tool cases with a recessed tray, catches, handle and hinged lid."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_repaircases.yml'
PREFIX = 'CMU3DMapTravelKit'
CASES = {
    'RMCToolboxEmergency': ('_RMC14/Objects/Tools/Toolboxes/toolbox_red.rsi', 'icon'),
    'RMCToolboxSyndicate': ('_RMC14/Objects/Tools/Toolboxes/toolbox_syndi.rsi', 'icon'),
}


def geometry(image, opened):
    # Align the illustrated hinge with the back lip of the tray. Each raised
    # lid strip meets the next along its whole edge, clear of the tabletop.
    # Recess the underside around the centered foot to clear tabletop fasteners.
    yield part('Base foot', [-.135,-.125,0], [.135,.05,.01], '#302C2C')
    if opened:
        for y in range(4, 12):
            z = .16 + (11-y)*.029
            for l,t,r,b,c in runs(image.crop((0,y,32,y+1)),top=y):
                yield part(f'Lid {l}.{t}', [(l-16)/32,(16-b)/32,z],
                           [(r-16)/32,(16-t)/32,z+.052], '#%02X%02X%02X%02X'%c)
    for l,t,r,b,c in runs(image.crop((0,12 if opened else 11,32,23)),top=12 if opened else 11):
        if opened:
            if t>=14 and b<=18 and l>=9 and r<=24:
                label, height = 'Tray floor', .046
            else:
                label, height = 'Tray rim', .187
        elif t in (12,13) and l>=11 and r<=22:
            label, height = 'Handle', .269
        elif t>=16 and b<=21 and l>=10 and r<=23 and r-l<=3:
            label, height = 'Catch', .234
        else:
            label, height = 'Case', .218
        yield part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,.01],
                   [(r-16)/32,(16-t)/32,height], '#%02X%02X%02X%02X'%c)


def models():
    source=Sources()
    for owner,(art,state) in CASES.items():
        poses = {}
        for name in (state, 'icon-open'):
            relief = list(geometry(source.frame(art, name), name == 'icon-open'))
            poses[name] = dict(frames=[dict(parts=relief)], delays=[1])
        parts = poses[state]['frames'][0]['parts']
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState=state,sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates=poses,
                   description='See SOURCES_MAP_REPAIRCASES.md for the source item.')


def author(check):
    export_batch(MODEL,'author_map_repaircases.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
