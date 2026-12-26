"""Retain each Hunter safety-glass state, its pinned direction, and the red layer tint."""
from copy import deepcopy
import json
from PIL import Image
from architecture_surface_batch import SurfaceBatch
from author_colony_glazing import color_blocks
from author_ship_hulls import box
import build_models as bm
from inventory import Resolver,component_map,load_prototypes


def main():
    batch=SurfaceBatch('red_hunter_glazing','HunterSafetyGlass','CMU3DHunterSafetyGlassSkin')
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    models=[]
    for d,facing in enumerate(('South','North','East','West')):
        ref='CMUHunterShipObjStructureWindowReinforcedToughenedRwindow'+facing
        comps=component_map(resolver.resolve(ref))
        sprite=comps['Sprite']; layer,=sprite['layers']
        assert sprite['overrideDir']==facing and sprite['noRot'] and sprite['enableOverrideDir']
        assert layer=={'state':'rwindow','color':'#912727'} and comps['IconSmooth']['base']=='col_rwindow'
        assert any(c['type']=='IconSmooth' for c in comps['RemoveComponents']['components'])
        outer=sprite.get('color','#FFFFFF').upper()
        material='#'+''.join(f'{round(int(outer[i:i+2],16)*int(layer["color"][i:i+2],16)/255):02X}' for i in (1,3,5))
        folder=bm.resource_file(sprite['sprite'])
        meta=json.loads((folder/'meta.json').read_bytes());batch.credit(sprite['sprite'],meta)
        states={}
        for desc in meta['states']:
            state=desc['name']
            if state!='rwindow' and not (state.startswith('col_rwindow') and state[11:].isdigit()):continue
            raw=Image.open(folder/(state+'.png')).convert('RGBA')
            idx=d if desc.get('directions',1)==4 else 0
            x,y=32*(idx%(raw.width//32)),32*(idx//(raw.width//32))
            frame=raw.crop((x,y,x+32,y+32))
            mask=Image.new('RGBA',(32,32),'white')
            mask.putalpha(frame.getchannel('A').point(lambda alpha:255 if alpha==255 else 128 if alpha else 0))
            parts=[]
            for l,t,r,b,color in color_blocks(mask):
                art=frame.crop((l,t,r,b))
                parts.append(box(f'window {l}.{t}',(l/32-.5,.5-b/32,0),(r/32-.5,.5-t/32,2.65),
                                 material,surface=batch.surface(art),surfaceAxis='XY'))
            assert 0<len(parts)<=128,(state,len(parts))
            states[state]=parts
        assert len(states)==12
        models.append(dict(type='cmu3DModel',id='CMU3DHunterRedGlass'+facing,label='Hunter safety glass',status='draft',
                           sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=sprite['sprite'],referenceState='rwindow',
                           sourceDirections=4,referenceDirection=d,referenceTint=material,bakedSpriteTint=outer,hunterWindowStates=states,
                           parts=deepcopy(states['rwindow']),description='Original opacity and layer tint extend through the inferred 2.65-tile glazing height.'))
    batch.write(models)
    print('4 pinned root bindings, 12 real source states per root')


if __name__=='__main__':
    main()
