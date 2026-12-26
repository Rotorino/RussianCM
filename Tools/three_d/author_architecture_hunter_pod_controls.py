"""Fit the Hunter pod controls to the three saved hull types and adjacent monitor strips."""
from copy import deepcopy
import json

import yaml

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources


def main():
    template=next(m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_shuttle_lockdown.yml')
                  for m in group if m['id']=='CMU3DHunterShuttleLockdown')
    art=Sources()
    survey=json.loads((GENERATED/'architecture-hunter-appliances.json').read_bytes())
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    models=[]
    for r in survey['placements']:
        ref=r['prototype']
        if 'RMCPodDoorButton' not in ref:
            continue
        sprite=sprites[ref]
        source=sprite['sprite']
        assert [l['state'] for l in sprite['layers']]==['doorctrl','doorctrl-p']
        dx,dy=[round(float(v)*32) for v in sprite['offset'].split(',')]
        wall,=[n for n in r['neighbors'] if 'WallTurfClosedWallHuntership' in n['prototype']
               and sum(map(abs,n['delta']))==1]
        side=0 if dy else (1 if dx>0 else -1)
        assert wall['delta']==[side,0 if side else 1]
        m=deepcopy(template)
        m.update(id='CMU3DHunterPodControl'+ref.split('Offset')[1],sourcePrototypes=[ref],
                 referencePrototype=ref,referenceRsi=source,label='Hunter hull pod control',
                 placement='floor',
                 groundOffset=f'{0 if side else dx/32},0',yawOffset=-90*side,useEntityRotation=False,
                 description='Rear case follows the recessed hull face. North cases register to the bottom of the small monitor. Side height and the one-pixel case depth are inferred.')
        def upright(parts):
            for p in parts:
                x,y,z=map(float,p['min'].split(','))
                a,b,c=map(float,p['max'].split(','))
                p.update(min=f'{x}, {.522-c}, {1.46+y}',max=f'{a}, {.522-z}, {1.46+b}',surfaceAxis='XZ')
        for key,states in m['doorButtonStates'].items():
            for name,frames in states.items():
                for i,frame in enumerate(frames):
                    for state,idx in ((key,i),('doorctrl-p',0)):
                        assert art.frame(source,state,frame=idx).tobytes()==art.frame(template['referenceRsi'],state,frame=idx).tobytes()
                    upright(frame['parts'])
        for state in ('doorctrl1','doorctrl-denied'):
            a,b=(next(v for v in art.metadata[src]['states'] if v['name']==state)
                 for src in (source,template['referenceRsi']))
            assert a['delays']==b['delays']
        m['parts']=deepcopy(m['doorButtonStates']['doorctrl']['frames'][0]['parts'])
        models.append(m)
    assert len(models)==8
    (bm.WORLD_SOURCE/'colony_architecture_hunter_pod_controls.yml').write_text(
        yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()
