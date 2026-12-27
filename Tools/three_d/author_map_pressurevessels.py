# CMU14 - saved fixture artwork and contact validation.
"""Stock upright canisters, separate from the CMU single-layer canister RSI."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_lifebelts import plates
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_pressurevessels.yml'
ART = 'Structures/Storage/canister.rsi'
PROFILES = {
    'blue': ('OxygenCanister',),
    'grey': ('AirCanister',),
    'redws': ('NitrousOxideCanister',),
    'greenys': ('AmmoniaCanister',),
    'green': ('TritiumCanister',),
    'frezon': ('FrezonCanister',),
    'black': ('CarbonDioxideCanister',),
    'red': ('NitrogenCanister',),
    'orange': ('PlasmaCanister',),
    'water_vapor': ('WaterVaporCanister',),
}
UNLOCKED = {'blue','grey','red','water_vapor'}


def shell(image):
    # The projecting shell and two shallower side staves meet under a hollow guard.
    for name,bounds,depth in [('Guard',(7,1,25,6),.12),('Left',(7,6,11,30),.173),
                              ('Shell',(11,6,21,30),.26),('Right',(21,6,25,30),.173)]:
        for i,(l,t,r,b,color) in enumerate(plates(image,bounds,.8)):
            half = depth-i*.00035
            yield part(f'{name} {i}',[(l-16)/32,-half,(30-b)/26],
                       [(r-16)/32,half,(30-t)/26],f'#{color:06X}')


def lamp(source,state,index=0):
    for l,t,r,b,c in runs(source.frame(ART,state,frame=index)):
        yield part(state,[(l-16)/32,-.264,(30-b)/26],[(r-16)/32,-.235,(30-t)/26],
                   '#%02X%02X%02X' % c[:3],surface='CMU3DMapBottledfill4X15Y17',unshaded=True)


def author(check):
    source = Sources()
    entries = []
    for state,owners in PROFILES.items():
        body = list(shell(source.frame(ART,state)))
        lock = 'unlocked' if state in UNLOCKED else 'locked'
        poses = {state:dict(frames=[dict(parts=body)],delays=[1])}
        for key in ('locked','unlocked','can-o0','can-o1','can-o2','can-o3'):
            meta = next(s for s in source.metadata[ART]['states'] if s['name']==key)
            delays = meta.get('delays',[[1]])[0]
            frames = []
            for i in range(len(delays)):
                parts = body + list(lamp(source,key,i))
                if key.startswith('can-o'):
                    parts += list(lamp(source,lock))
                frames.append(dict(parts=parts))
            poses[key] = dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id='CMU3DMapPressureVessel'+state.title().replace('_',''),
            label=state+' canister',status='draft',referencePrototype=owners[0],sourcePrototypes=list(owners),
            referenceRsi=ART,referenceState=state,sourceDirections=1,sourceSpriteOffset='0,0',
            parts=deepcopy(body),spriteStates=poses,
            description='See SOURCES_MAP_PRESSUREVESSELS.md for the stock pressure and lock layers.'))
    export_batch(MODEL,'author_map_pressurevessels.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
