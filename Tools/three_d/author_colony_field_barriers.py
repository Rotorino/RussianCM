"""Four-direction barricade bodies, including each native replacement damage state."""
from copy import deepcopy
import json

from PIL import Image

from architecture_barricade_pose import DAMAGE_BODIES, dry_acid_placeholder
from architecture_surface_batch import SurfaceBatch
from author_colony_barricades import directional_parts
import build_models as bm
from inventory import Resolver, component_map, load_prototypes
from scene import normalize_tint
from sprite_states import saved_pose


def main():
    batch = SurfaceBatch('field_barriers','FieldBarriers','CMU3DFieldBarrierSkin')
    resolver = Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    models = []
    for ref in (*DAMAGE_BODIES,'RMCBarricadeSnow','CMBarricadeTurnstileMed'):
        defaults = component_map(resolver.resolve(ref))
        sprite = defaults['Sprite']
        body = sprite['layers'][0]
        rsi = body.get('sprite',sprite['sprite'])
        state = body['state']
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        batch.credit(rsi,meta)
        states = [state] if ref not in DAMAGE_BODIES else ['DamageOverlay_'+str(k) for k in (0,4,8,12)]
        bounds = defaults['Fixtures']['fixtures']['fix1']['shape']['bounds']
        _,near,_,far = map(float,bounds.split(','))
        assert defaults['RotationDrawDepth']['southDrawDepth']=='OverMobs'
        names = ['CMU3DField'+ref+d for d in ('South','North','East','West')]
        compositions = [{} for _ in names]
        for pose in states:
            assert {'name':pose,'directions':4} in meta['states']
            sheet = Image.open(folder/(pose+'.png')).convert('RGBA')
            cols = sheet.width//32
            frames = [sheet.crop((i%cols*32,i//cols*32,(i%cols+1)*32,(i//cols+1)*32)) for i in range(4)]
            for d,poses in enumerate(compositions):
                parts = directional_parts(frames,d,batch.surface,near,far)
                poses[pose] = dict(frames=[dict(parts=parts)],delays=[1])
        for d,(name,poses) in enumerate(zip(names,compositions)):
            model = dict(type='cmu3DModel',id=name,label=ref,status='draft',sourcePrototypes=[ref] if d==0 else [],
                referencePrototype=ref,referenceRsi=rsi,referenceState=state,referenceDirection=d,
                sourceDirections=4,directionalModels=names,useEntityRotation=True,sourceSpriteRotates=True,
                sourceSpriteOffset='0, 0',groundOffset='0, 0',spriteStates=poses,
                parts=deepcopy(poses[state]['frames'][0]['parts']),
                description='Source elevation and cap follow the narrow fixture. Visible extra layers use the native sprite.')
            if 'color' in sprite:
                model['referenceTint']=sprite['color']
            if len(sprite['layers'])>1:
                assert dry_acid_placeholder(model,sprite['layers'][1],defaults,{})
            assert saved_pose(model,defaults,{},normalize_tint)==(state,None)
            models.append(model)
    batch.write(models)
    print(len(models),'directional models;',sum(len(m['spriteStates']) for m in models),'source poses')


if __name__=='__main__':
    main()
