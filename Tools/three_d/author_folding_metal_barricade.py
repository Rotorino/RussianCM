"""Build upright and folded skins from the damage visualizer's two full-body RSIs."""
from copy import deepcopy
import argparse
import json
from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_barricades import directional_parts
from architecture_barricade_pose import RSI


def frames(batch, rsi, state):
    folder = bm.resource_file(rsi)
    meta = json.loads((folder/'meta.json').read_bytes())
    batch.credit(rsi, meta)
    desc = next(s for s in meta['states'] if s['name'] == state)
    assert desc['directions'] == 4
    delays = desc.get('delays', [[1]] * 4)
    assert all(row == delays[0] for row in delays)
    sheet = Image.open(folder/(state + '.png')).convert('RGBA')
    result = []
    for i in range(len(delays[0])):
        directions = []
        for d in range(4):
            j = d*len(delays[0])+i
            x,y = j%(sheet.width//32)*32, j//(sheet.width//32)*32
            directions.append(sheet.crop((x,y,x+32,y+32)))
        result.append(directions)
    return result, delays[0]


def main(fixed):
    ref = 'CMBarricadeMetal' if fixed else 'CMBarricadeMetalDoor'
    batch = (SurfaceBatch('barbed_metal_barricade','WiredMetalBarricadeArt','CMU3DWiredMetalSkin') if fixed else
             SurfaceBatch('folding_metal_barricade','FoldingMetalBarricadeArt','CMU3DFoldingMetalSkin'))
    models = []
    acid = '_RMC14/Effects/xeno_spray_acid.rsi'
    cardinals = ('South','North','East','West')
    prefix = 'CMU3DWiredMetal' if fixed else 'CMU3DFoldingMetal'
    names = {p:[prefix+p+c for c in cardinals] for p in ('Open','Closed')}
    poses = [('Closed',None,'metal')] if fixed else [('Closed','Open','folding_metal'),('Open','Closed','folding_metal_closed')]
    for pose, other, source in poses:
        rsi = RSI.rsplit('/',1)[0]+'/'+('metal_barricade' if fixed else source)+'_cracks.rsi'
        body = frames(batch,rsi,'DamageOverlay_0')[0][0]
        assets = [(rsi,f'DamageOverlay_{grade}',0) for grade in (0,4,8,12)]
        assets.extend([(RSI,source+'_wire',.012),(acid,'acid',.006)])
        for d, name in enumerate(names[pose]):
            states = {}
            for path,state,depth in assets:
                art,delays = frames(batch,path,state)
                states[state] = dict(frames=[dict(parts=directional_parts(f,d,batch.surface,body_frames=body,
                                      overlay_depth=depth)) for f in art], delays=delays)
            models.append(dict(type='cmu3DModel',id=name,label=ref+' '+pose,status='draft',
                sourcePrototypes=[ref] if not fixed and pose=='Closed' and d==0 else [],referencePrototype=ref,
                referenceRsi=rsi,referenceState='DamageOverlay_0',referenceDirection=d,sourceDirections=4,
                useEntityRotation=True,directionalModels=names[pose],doorState=pose,
                foldingBarricadeLayers=states,parts=deepcopy(states['DamageOverlay_0']['frames'][0]['parts']),
                description='Original barricade damage, wire and acid layers on its south-edge fixture. Height and thickness are inferred.'))
            if other:
                models[-1]['alternateDoorModel']=names[other][d]
    batch.write(models)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--fixed-metal',action='store_true')
    main(parser.parse_args().fixed_metal)
