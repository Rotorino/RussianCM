# CMU14 - saved fixture artwork and contact validation.
"""Steel lockers and mixed wardrobe with their original case, door and lock layers."""
import argparse
import math

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_steelclosets.yml'
RSI = 'Structures/Storage/closet.rsi'
CASES = {'LockerSyndicate': ('syndicate', 'syndicate_door'),
         'LockerSteel': ('secure', 'secure_door'),
         'WardrobeMixed': ('generic', 'mixed_door')}


def panels(image, label, front, rear, area=(0,0,32,32), **options):
    for l,t,r,b,color in runs(image.crop(area), left=area[0], top=area[1]):
        yield part(label, [(l-16)/32,front,(32-b)/18], [(r-16)/32,rear,(32-t)/18],
                   '#%02X%02X%02X%02X'%color, **options)


def models():
    src = Sources()
    for owner,(base,door) in CASES.items():
        image = src.frame(RSI,base)
        body = []
        for rect in ((9,1,23,8),(9,8,10,30),(22,8,23,30),(9,30,23,31)):
            body.extend(panels(image,'Case',-.16,.37,rect))
        body.extend(panels(image,'Back',.34,.37,(10,8,22,30)))
        # The projecting leaf reaches one source row below the case.
        for x in (11,21):
            body.append(part('Foot',[(x-16.42)/32,-.15,0],[(x-15.58)/32,.36,1/18],'#292929'))
        closed = body + list(panels(src.frame(RSI,door),'Door',-.185,-.16))
        poses = {}
        if owner=='LockerSteel':
            for state in ('locked','unlocked'):
                l,t,r,b = src.frame(RSI,state).getbbox()
                light = [part('Indicator',[(l-16)/32,-.19,(32-b)/18],[(r-16)/32,-.185,(32-t)/18],
                              '#FFFFFF',unshaded=True,surfaceAxis='XZ',
                              surface='CMU3DMapSalvageLocker'+state.title()+'Lamp')]
                poses[state] = dict(frames=[dict(parts=closed+light)],delays=[1])
        else:
            poses[door] = dict(frames=[dict(parts=closed)],delays=[1])
        opened = list(body)
        leaf = base+'_open'
        angle = math.acos(9/12)
        for l,t,r,b,color in runs(src.frame(RSI,leaf)):
            # Allow for the projected thickness at the free edge. The corner
            # must remain inside the sprite cell next to the prison table.
            if l == 0:
                l = 32 * .0125 * math.sin(angle)
            cx = ((l+r)/2-16)/32
            cy = -.1725 - (9-(l+r)/2)*math.tan(angle)/32
            half = (r-l)/(64*math.cos(angle))
            opened.append(part('Hinged leaf',[cx-half,cy-.0125,max(0,32-b)/18],
                               [cx+half,cy+.0125,(32-t)/18],'#%02X%02X%02X%02X'%color,
                               yaw=math.degrees(angle)))
        poses[leaf] = dict(frames=[dict(parts=opened)],delays=[1])
        default = next(iter(poses))
        yield dict(type='cmu3DModel',id='CMU3DMapSteelCloset'+owner,label=owner,status='draft',
                   sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=RSI,referenceState=default,
                   sourceDirections=1, sourceSpriteOffset='0,0',parts=poses[default]['frames'][0]['parts'],
                   spriteStates=poses,description='See SOURCES_MAP_STEELCLOSETS.md for case and door sources.')


def author(check):
    export_batch(MODEL,'author_map_steelclosets.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
