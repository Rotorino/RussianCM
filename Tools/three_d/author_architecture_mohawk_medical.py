"""Bind the stock NanoMed mesh to the saved adjacent Mohawk bulkheads."""
from collections import defaultdict
from copy import deepcopy
import json
import yaml

from architecture_hunter_gallery_inventory import GENERATED
import build_models as bm
from placement import vector


def main():
    base,=[m for _,group in bm.model_files(bm.WORLD_SOURCE/'cmu_map_nanomed.yml')
           for m in group if m['type']=='cmu3DModel' and m['id']=='CMU3DMapNanoMed']
    rows=json.loads((GENERATED/'architecture-mohawk-assemblies.json').read_bytes())['placements']
    cat=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in cat['prototypes']}
    groups=defaultdict(set)
    for row in rows:
        if row['sprite']!=base['referenceRsi']:
            continue
        s=sprites[row['prototype']]
        assert not s.get('noRot') and row['world'][2]==0
        assert s['layers']==[{'state':'off'},{'state':'normal-unshaded'}]
        groups[s['offset']].add(row['prototype'])
    assert sum(map(len,groups.values()))==8
    models=[]
    for offset,(suffix,yaw) in {'-0.9375,0':('West',90),'0.9375,0':('East',-90),'0,0.84375':('North',0)}.items():
        refs=sorted(groups[offset])
        m=deepcopy(base)
        del m['wallMounted']
        m.update(id='CMU3DMohawkNanoMed'+suffix,referencePrototype=refs[0],sourcePrototypes=refs,
                 sourceSpriteOffset=offset,yawOffset=yaw,
                 description='Stock NanoMed casing and indicators on the adjacent cabin bulkhead selected by the saved sprite offset. Inferred depth and mounting height follow the original ThreeD dispenser.')
        for state in m['spriteStates'].values():
            for frame in state['frames']:
                for part in frame['parts']:
                    for corner in ('min','max'):
                        x,y,z=vector(part[corner])
                        part[corner]=f'{x}, {y+1.001:.6f}, {z}'
        m['parts']=deepcopy(m['spriteStates'][m['referenceState']]['frames'][0]['parts'])
        models.append(m)
    (bm.WORLD_SOURCE/'colony_architecture_mohawk_medical.yml').write_text(
        yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()
