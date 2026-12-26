"""Reproduce the grille smoothing layers, rod cutouts and six electrical frames."""
from copy import deepcopy
import json
from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes


def main():
    batch=SurfaceBatch('station_grilles','StationGrilleArt','CMU3DGrilleSurface')
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    models=[]
    for ref in ('Grille','GrilleDiagonal'):
        c=component_map(resolver.resolve(ref))
        sprite=c['Sprite'];rsi=sprite['sprite'];spark=sprite['layers'][-1];spark_rsi=spark['sprite']
        assert spark['map']==['enum.ElectrifiedLayers.Sparks'] and spark['shader']=='unshaded' and not spark['visible']
        states={}
        for source_rsi in (rsi,spark_rsi):
            folder=bm.resource_file(source_rsi)
            meta=json.loads((folder/'meta.json').read_bytes());batch.credit(source_rsi,meta)
            for source in meta['states']:
                name=source['name'];is_spark=source_rsi==spark_rsi
                if is_spark and name!=spark['state'] or name=='broken':continue
                dirs=source.get('directions',1);times=source.get('delays',[[1]]*dirs)
                sheet=Image.open(folder/(name+'.png')).convert('RGBA')
                for d in range(4 if is_spark else dirs):
                    i=0 if is_spark else d
                    key=f'{name}/{d}' if is_spark or dirs==4 else name
                    frames=[]
                    for n in range(len(times[i])):
                        idx=sum(map(len,times[:i]))+n
                        x,y=idx%(sheet.width//32)*32,idx//(sheet.width//32)*32
                        frame=sheet.crop((x,y,x+32,y+32))
                        if is_spark and d:
                            frame=frame.transpose((None,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_90,Image.Transpose.ROTATE_270)[d])
                        parts=[]
                        for l,t,r,b,crop in opaque_rects(frame):
                            p=box(f'{key} {l}.{t}',(l/32-.5,.5-b/32,2.26 if is_spark else 0),
                                  (r/32-.5,.5-t/32,2.29 if is_spark else 2.25),'#FFFFFF',
                                  surface=batch.surface(crop),surfaceAxis='XY')
                            if is_spark:p['unshaded']=True
                            parts.append(p)
                        frames.append(dict(parts=parts))
                    states[key]=dict(frames=frames,delays=times[i])
        base='full' if ref=='Grille' else 'state0'
        if ref=='GrilleDiagonal':states[base]=deepcopy(states['state0/0'])
        models.append(dict(type='cmu3DModel',id='CMU3DStation'+ref,label=ref,status='draft',referencePrototype=ref,
            sourcePrototypes=[ref],referenceRsi=rsi,referenceState=base,referenceDirection=0,
            sourceDirections=1 if ref=='Grille' else 4,grilleLayers=states,
            parts=deepcopy(states[base]['frames'][0]['parts']),
            description='Original grille rods follow the smoothing owner. Electrical sparks use the source shader and six-frame clock. Rod height is inferred.'))
    batch.write(models)
    print('2 grille shapes with source cutouts, smoothing states and live sparks')


if __name__=='__main__':
    main()
