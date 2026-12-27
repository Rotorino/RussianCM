"""Measure exposed port paint, paired cooling pipes and trim clearance in each deck export."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids


def main(directory):
    survey = json.loads((GENERATED/'architecture-hunter-cooling.json').read_bytes())
    art = Sources()
    rows, hashes = [], {}
    for path in sorted({r['path'] for r in survey['placements']}):
        for mode in ('region','whole'):
            f = directory/f'{Path(path).stem}-{mode}.glb'
            raw = f.read_bytes()
            hashes[f.name] = sha256(raw).hexdigest()
            nodes,trace = placed_meshes(f)
            boxes = {uid:exported_solids(raw,{uid:node})[uid] for uid,node in nodes.items()}
            doc = json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
            port, = [node for node in nodes.values() if node['extras']['modelId']=='CMU3DHunterOxygenPort']
            tint = np.array([107,103,94])/255
            expected = ((tint+.055)/1.055)**2.4
            pieces = [port] if 'mesh' in port else [doc['nodes'][i] for i in port['children']]
            assert pieces
            for piece in pieces:
                for primitive in doc['meshes'][piece['mesh']]['primitives']:
                    material = doc['materials'][primitive['material']]['pbrMetallicRoughness']
                    assert np.allclose(material['baseColorFactor'],[*expected,1],atol=1e-6)
            for site in (r for r in survey['placements'] if r['path']==path):
                uid = site['uid']
                node = nodes[uid]
                sprite = survey['sources'][site['prototype']]['Sprite']
                side = sprite['overrideDir']
                assert node['extras']['modelId']=='CMU3DHunterCooling'+side
                x,y = site['position']
                assert node['translation']==[x,0,-y]
                direction = 2 if side=='East' else 3
                base = np.asarray(art.frame(sprite['sprite'],'freezer_0',direction))
                layer = np.asarray(art.frame(sprite['layers'][1]['sprite'],'pipe',direction))
                pipe = layer[:,:,3]>0
                assert np.array_equal(base[pipe],layer[pipe])
                py,px = np.where(base[:,:,3]>0)
                levels,colors = trace(node,np.c_[(px-15.5)/32,(py-15.5)/32],highest=True)
                assert np.array_equal(colors,base[py,px])
                assert np.allclose(levels[pipe[py,px]],.47)
                case = boxes[uid]
                assert abs(case[:,0,1].min())<1e-6
                contacts = {}
                trim = None
                for other,peer in boxes.items():
                    if other==uid:
                        continue
                    span = np.minimum(case[:,None,1],peer[None,:,1])-np.maximum(case[:,None,0],peer[None,:,0])
                    assert not (span>1e-6).all(axis=2).any(),(uid,other)
                    touches = (span>=-1e-6).all(axis=2) & ((span>1e-6).sum(axis=2)==2)
                    if touches.any():
                        contacts[other] = round(float(np.prod(np.sort(span[touches],axis=1)[:,1:],axis=1).sum()),7)
                    if any(n['uid']==other and n['delta']==[0,0] and 'FakePlatform' in n['prototype']
                           for n in site['neighbors']):
                        overlap = (span[:,:,[0,2]]>1e-6).all(axis=2)
                        trim = round(float(-span[:,:,1][overlap].max()),7)
                        assert trim > 0
                partners = [n['uid'] for n in site['neighbors'] if n['prototype'] in survey['sources']]
                if partners:
                    partner, = partners
                    assert contacts[partner]>0
                else:
                    assert trim is not None
                rows.append(dict(path=path,mode=mode,uid=uid,faceSamples=len(py),pipeSamples=int(pipe.sum()),
                                 contactArea=contacts,trimClearance=trim,
                                 unexported=[n for n in site['neighbors'] if n['uid'] not in nodes]))
    assert len(rows)==6 and [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
    (GENERATED/'architecture-hunter-cooling-fit.json').write_text(
        json.dumps(dict(placements=rows,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    main(parser.parse_args().directory)
