"""Build the deployable Mohawk ramp, bulkheads and lower ladder from their visible RSI layers."""
import json
from collections import defaultdict
from copy import deepcopy
from PIL import Image
import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes


def tread_strips(batch, art):
    strips, empty = {}, {}
    for d, turn in enumerate((None,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_90,Image.Transpose.ROTATE_270)):
        frame = art.transpose(turn) if turn else art
        for axis in ('x','y'):
            source = frame.resize((96,32) if axis=='x' else (32,96),Image.Resampling.NEAREST)
            tiles = []
            replay = Image.new('RGBA',source.size)
            mask = 0
            for i in range(12):
                rect = (8*i,0,8*i+8,32) if axis=='x' else (0,88-8*i,32,96-8*i)
                tile = source.crop(rect)
                if tile.getbbox():
                    tiles.append(batch.surface(tile))
                    replay.paste(tile,rect[:2])
                else:
                    tiles.append(None)
                    mask |= 1 << i
            assert source.getchannel('A').tobytes()==replay.getchannel('A').tobytes()
            # Empty strips are skipped by both renderers. The prototype array contains valid IDs throughout.
            sample = next(t for t in tiles if t)
            strips[f'{d}{axis}'] = [t or sample for t in tiles]
            empty[f'{d}{axis}'] = mask
    return strips,empty


def main():
    batch=SurfaceBatch('mohawk_lower_ramp','MohawkLowerRamp','CMU3DMohawkRampSkin')
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    groups=defaultdict(list)
    for ref,row in resolver.prototypes.items():
        if not ref.startswith('CMUMohawk') or row.get('abstract'):
            continue
        c=component_map(resolver.resolve(ref))
        ramp=c.get('MohawkRampSegment',{})
        if not ramp.get('lower') and 'MohawkLowerLadder' not in c:
            continue
        sprite=c.get('Sprite',{})
        layers=sprite.get('layers',[])
        if not layers:
            continue
        layer,=layers
        assert layer=={'state':layer['state'],'visible':False,'map':['enum.MohawkVisuals.Layer']}
        assert not sprite.get('noRot') and not sprite.get('snapCardinals')
        role='ladder' if 'MohawkLowerLadder' in c else 'bulkhead' if 'Bulkhead' in ref else 'ramp'
        groups[sprite['sprite'],layer['state'],role].append(ref)
    rows=[]
    for (rsi,state,role),refs in groups.items():
        folder=bm.resource_file(rsi);meta=json.loads((folder/'meta.json').read_bytes())
        batch.credit(rsi,meta)
        source=next(s for s in meta['states'] if s['name']==state)
        assert source.get('directions',1)==1 and 'delays' not in source
        art=Image.open(folder/(state+'.png')).convert('RGBA')
        assert art.size==(32,32)
        height=2.72 if role=='bulkhead' else .12
        parts=[box(f'{role} {l}.{t}',(l/32-.5,.5-b/32,0),(r/32-.5,.5-t/32,height),'#FFFFFF',
                   surface=batch.surface(crop),surfaceAxis='XY') for l,t,r,b,crop in opaque_rects(art)]
        assert 0<len(parts)<=128
        refs.sort()
        rows.append(dict(type='cmu3DModel',id='CMU3DDeployable'+refs[0],status='draft',label='Mohawk '+role,
            referencePrototype=refs[0],sourcePrototypes=refs,referenceRsi=rsi,referenceState=state,sourceDirections=1,
            useEntityRotation=True,sourceSpriteRotates=True,sourceSpriteOffset='0, 0',
            description='Original deployment layer and cutouts. Thickness is inferred. A deployed height curve owns the fitted incline.',
            parts=parts,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])}))
        if role=='ramp':
            strips,empty=tread_strips(batch,art)
            for ref in refs:
                rows.append(dict(type='cmu3DStairSkin',id='CMU3DCurve'+ref,referenceRsi=rsi,referenceState=state,
                                 sourceOffset='0, 0',rotatingSingleFrame=True,strips=strips,emptyStrips=empty))
    batch.write(rows)
    print(sum(len(r.get('sourcePrototypes',[])) for r in rows),'deployment owners;',
          sum(r['type']=='cmu3DStairSkin' for r in rows),'live curve skins')


if __name__=='__main__':
    main()
