"""Source-driven Hunter scanner shells placed in pairs on the lower deck."""
from copy import deepcopy
from graphlib import TopologicalSorter
from hashlib import sha256

from PIL import Image, ImageFilter

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from hunter_deck_order import compare
from inventory import Resolver, component_map, load_prototypes


def main():
    batch = SurfaceBatch('hunter_scanner_shells','HunterScannerShells','CMU3DHunterScannerArt')
    resolver = Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    maps = list((bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip').glob('*.yml'))
    src,models,textures = Sources(),[],{}
    for facing,index in [('North',1),('South',0)]:
        for suffix in ('','Offset0x16'):
            ref = 'CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesBodyScannerClosed'+facing+suffix
            sprite = component_map(resolver.resolve(ref))['Sprite']
            state,rsi = 'body_scanner_closed',sprite['sprite']
            assert sprite['layers']==[{'state':state}] and sprite['overrideDir']==facing and sprite['noRot']
            src.frame(rsi,state,index)
            meta = src.metadata[rsi]
            desc = next(s for s in meta['states'] if s['name']==state)
            assert desc['directions']==4
            delays = desc['delays'][index]
            frames = []
            for k in range(len(delays)):
                im = src.frame(rsi,state,index,k)
                alpha = im.getchannel('A')
                core = alpha.filter(ImageFilter.MinFilter(3))
                parts = []
                for inner,height,label in [(False,.90,'outer casting'),(True,.92,'instrument cover')]:
                    mask = im.copy()
                    mask.putalpha(Image.frombytes('L',im.size,bytes(a if bool(c)==inner else 0
                        for a,c in zip(alpha.get_flattened_data(),core.get_flattened_data()))))
                    for l,t,r,b,crop in opaque_rects(mask):
                        uid = sha256(bytes(crop.size)+crop.tobytes()).hexdigest()
                        textures[uid] = crop
                        parts.append(box(label,(l/32-.5,.5-b/32,0),(r/32-.5,.5-t/32,height),
                                         '#FFFFFF',surface=uid,surfaceAxis='XY'))
                frames.append(dict(parts=parts))
            offset = sprite.get('offset','0, 0')
            models.append(dict(type='cmu3DModel',id='CMU3DHunterScannerShell'+facing+suffix,
                label='Hunter scanner shell',status='draft',sourcePrototypes=[ref],referencePrototype=ref,
                referenceRsi=rsi,referenceState=state,referenceDirection=index,sourceDirections=4,
                sourcePinnedFacing=True,sourceSpriteOffset=offset,groundOffset=offset,parts=frames[0]['parts'],
                spriteStates={state:dict(frames=frames,delays=delays)},
                description='Fixed scanner casting and animated instrument cover. Body height and rim relief are inferred.'))
            batch.credit(rsi,meta)
    graph = {}
    def frame_models(k):
        return [{**m,'parts':m['spriteStates'][state]['frames'][k]['parts']} for m in models]
    def pair(lower,upper,a,b,mask,_z,_zz):
        for row in range(mask.shape[0]):
            if mask[row].any():
                graph.setdefault((upper,b[0].start+row),set()).add((lower,a[0].start+row))
    # Compare visible regions independently of their colors. Separate instances
    # may run their animations at different phases.
    coverage = deepcopy(frame_models(0))
    masks = {}
    for index,m in enumerate(coverage):
        for p in m['parts']:
            key = f"{index}_{p['surface']}"
            alpha = textures[p['surface']].getchannel('A')
            im = Image.new('RGBA',alpha.size,(index+1,0,0,255))
            im.putalpha(alpha)
            masks[key] = im
            p['surface'] = key
    compare(coverage,resolver,masks,map_paths=maps,on_overlap=pair)
    heights = {}
    for name in TopologicalSorter(graph).static_order():
        heights[name] = max((heights[pre]+.03125 for pre in graph.get(name,())),default=0)
    for model in models:
        for frame in model['spriteStates'][state]['frames']:
            parts = []
            for part in frame['parts']:
                left,_,bottom = bm.vector(part['min'])
                right,far,top = bm.vector(part['max'])
                tex = textures[part['surface']]
                y0 = round(16-far*32)
                levels = [heights.get((model['referencePrototype'],y0+i),0) for i in range(tex.height)]
                start = 0
                while start<tex.height:
                    end = start+1
                    while end<tex.height and levels[end]==levels[start]:
                        end+=1
                    crop = tex.crop((0,start,tex.width,end))
                    uid = batch.surface(crop)
                    textures[uid] = crop
                    parts.append(box(part['label'],(left,far-end/32,bottom),(right,far-start/32,top+levels[start]),
                                     '#FFFFFF',surface=uid,surfaceAxis='XY'))
                    start = end
            assert len(parts)<=128
            frame['parts'] = parts
        model['parts'] = deepcopy(model['spriteStates'][state]['frames'][0]['parts'])
    for k in range(len(delays)):
        _,counts,_ = compare(frame_models(k),resolver,textures,map_paths=maps)
        assert not counts['incorrect centered'] and not counts['incorrect offset'],counts
    batch.write(models)


if __name__=='__main__':
    main()
