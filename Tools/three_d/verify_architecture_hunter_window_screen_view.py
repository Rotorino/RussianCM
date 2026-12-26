"""Check the red pane's sightline to the mounted display from the two open aisle cells."""
import argparse
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from architecture_hunter_console_ensembles import SOURCE
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids


def main(meshes):
    yy,xx=np.where(np.asarray(Sources().frame(SOURCE,'smallmonitor'))[:,:,3]>0)
    points=np.c_[(xx-15.5)/32,1.46+(15.5-yy)/32]
    rows=[]
    for mode in ('region','whole'):
        file=meshes/f'huntership-{mode}.glb'
        nodes,trace=placed_meshes(file)
        screen,window=nodes[203766],nodes[201891]
        assert screen['extras']['modelId']=='CMU3DHunterGroupMonitor7x23Glass'
        raw=file.read_bytes()
        size=int.from_bytes(raw[12:16],'little')
        doc=json.loads(raw[20:20+size])
        buf=memoryview(raw)[28+size:]
        pieces=[window] if 'mesh' in window else [doc['nodes'][i] for i in window['children']]
        materials={p['material'] for n in pieces for p in doc['meshes'][n['mesh']]['primitives']}
        opaque={}
        for index in materials:
            material=doc['materials'][index]
            pbr=material['pbrMetallicRoughness']
            texture=pbr['baseColorTexture']['index']
            image=doc['images'][doc['textures'][texture]['source']]
            view=doc['bufferViews'][image['bufferView']]
            start=view.get('byteOffset',0)
            alpha=np.asarray(Image.open(io.BytesIO(buf[start:start+view['byteLength']])).convert('RGBA'))[:,:,3]
            mode_name=material.get('alphaMode','OPAQUE')
            if mode_name=='MASK':
                assert alpha.min()/255*pbr['baseColorFactor'][3]>=material.get('alphaCutoff',.5)
            elif mode_name=='BLEND':
                assert 0<alpha.min() and alpha.max()<255
            opaque[index]=mode_name!='BLEND'
        opaque_boxes=np.array([opaque[p['material']] for n in pieces for p in doc['meshes'][n['mesh']]['primitives']
                               for _ in range(doc['accessors'][p['attributes']['POSITION']]['count']//24)])
        depth,_=trace(screen,points,front=True,highest=True)
        targets=np.column_stack([points,depth])+screen['translation']
        boxes=exported_solids(raw,{201891:window})[201891]
        for x in (20.5,21.5):
            eye=np.array([x,1.65,-66.5])
            direction=targets-eye
            assert np.all(direction!=0)
            a=(boxes[:,None,0]-eye)/direction
            b=(boxes[:,None,1]-eye)/direction
            enter=np.maximum(np.minimum(a,b).max(axis=2),0)
            leave=np.minimum(np.maximum(a,b).min(axis=2),1)
            contacts=leave>enter+1e-7
            blocked=np.any(contacts[opaque_boxes],axis=0)
            tinted=np.any(contacts[~opaque_boxes],axis=0)&~blocked
            rows.append(dict(mode=mode,eye=eye.tolist(),painted=len(xx),
                             blockedByOpaqueGlassOrFrame=int(blocked.sum()),throughTintOnly=int(tinted.sum()),
                             clearOfPane=int((~(blocked|tinted)).sum())))
    assert [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
    (meshes/'aisle-view.json').write_text(json.dumps(dict(placements=rows,
        note='Perspective segments to every painted pixel center at normal 1.65-tile eye height. The two aisle cells have no saved entities. Counts test the pane only. Opaque masked surfaces and translucent blended glass are classified from the exported materials.'),indent=2)+'\n')
    print(rows[:2])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',type=Path)
    main(parser.parse_args().meshes)
