"""Build podlock slats from each directional strip, including the closed indicator cycle."""
from copy import deepcopy
import json

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes


def main():
    batch = SurfaceBatch('podlocks', 'PodlockSlats', 'CMU3DPodlockSurface')
    refs = ['RMCPodDoor', 'RMCPodDoorIndestructible']
    resolver = Resolver(load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    owners = [component_map(resolver.resolve(ref)) for ref in refs]
    sprite = owners[0]['Sprite']
    assert sprite == owners[1]['Sprite']
    assert sprite['layers'] == [{'state':'closed', 'map':['enum.DoorVisualLayers.Base']}]
    duration = {state: owners[0]['Door'].get(state+'AnimationTime', .8) for state in ('opening','closing')}
    assert all(c['Door'].get(k+'AnimationTime', .8) == v for c in owners for k,v in duration.items())
    rsi = sprite['sprite']
    folder = bm.resource_file(rsi)
    meta = json.loads((folder/'meta.json').read_bytes())
    batch.credit(rsi, meta)
    names = {s: ['CMU3DPodlock'+s.title()+d for d in ('South','North','East','West')] for s in ('open','closed')}
    models = []
    turns = [None,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_270,Image.Transpose.ROTATE_90]
    for direction, inverse in enumerate(turns):
        poses = {}
        for source in meta['states']:
            state = source['name']
            assert source['directions'] == 4
            timing = source.get('delays', [[1]]*4)
            assert all(row == timing[0] for row in timing)
            sheet = Image.open(folder/(state+'.png')).convert('RGBA')
            frames = []
            for index in range(len(timing[direction])):
                j = direction*len(timing[0])+index
                x,y = j%(sheet.width//32)*32,j//(sheet.width//32)*32
                image = sheet.crop((x,y,x+32,y+32))
                if inverse is not None:
                    image = image.transpose(inverse)
                parts = []
                replay = Image.new('RGBA',(32,32))
                for start in range(0,32,4):
                    for l,t,r,b,crop in opaque_rects(image.crop((0,start,32,start+4))):
                        replay.paste(crop,(l,start+t))
                        depth = .075 if start%8 == 0 else .067
                        parts.append(box(f'slat {l}.{start+t}',(l/32-.5,-depth,(32-start-b)*2.74/32),
                                         (r/32-.5,depth,(32-start-t)*2.74/32),'#FFFFFF',
                                         surface=batch.surface(crop),surfaceAxis='XZ'))
                assert replay.getchannel('A').tobytes() == image.getchannel('A').tobytes()
                assert Image.alpha_composite(Image.new('RGBA',(32,32),'black'),replay).tobytes() == Image.alpha_composite(Image.new('RGBA',(32,32),'black'),image).tobytes()
                frames.append(dict(parts=parts))
            poses[state] = dict(frames=frames,delays=timing[direction])
        for state, alternate in [('open','closed'),('closed','open')]:
            models.append(dict(type='cmu3DModel',id=names[state][direction],label='Podlock '+state,status='draft',
                sourcePrototypes=refs if state=='closed' and direction==0 else [],referencePrototype=refs[0],
                referenceRsi=rsi,referenceState=state,referenceDirection=direction,sourceDirections=4,
                directionalModels=names[state],useEntityRotation=True,doorState=state.title(),
                alternateDoorModel=names[alternate][direction],doorAnimationDurations=duration,
                doorSpriteStates=deepcopy(poses),parts=deepcopy(poses[state]['frames'][0]['parts']),
                description='Directional podlock slats and closed indicator use the original RSI frames. Height and leaf thickness are inferred.'))
    batch.write(models)
    print('8 directional stable poses, 92 source images, 2 exact bindings')


if __name__ == '__main__':
    main()
