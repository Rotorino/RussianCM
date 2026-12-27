"""Compare exported axis-aligned cuboids of the private mortuary drafts and their saved deck."""
import argparse
import json
from pathlib import Path
import struct

import numpy as np
import yaml

from architecture_hunter_gallery_inventory import GENERATED
from scene import finite_vector


def boxes(file):
    raw=file.read_bytes()
    length=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+length])
    buf=memoryview(raw)[28+length:]
    result=[]
    def walk(index,parent):
        node=doc['nodes'][index]
        x,y,z,w=node.get('rotation',[0,0,0,1])
        rot=np.array([[1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y)],
                      [2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x)],
                      [2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)]])
        assert np.allclose(rot,np.rint(rot),atol=1e-6)
        local=np.eye(4)
        local[:3,:3]=np.rint(rot) @ np.diag(node.get('scale',[1,1,1]))
        local[:3,3]=node.get('translation',[0,0,0])
        world=parent @ local
        if 'mesh' in node:
            for prim in doc['meshes'][node['mesh']]['primitives']:
                acc=doc['accessors'][prim['attributes']['POSITION']]
                view=doc['bufferViews'][acc['bufferView']]
                assert acc['componentType']==5126 and acc['count']%24==0 and not view.get('byteStride')
                pts=np.frombuffer(buf,dtype='<f4',count=acc['count']*3,offset=view.get('byteOffset',0)+acc.get('byteOffset',0)).reshape(-1,24,3)
                pts=pts @ world[:3,:3].T + world[:3,3]
                result.extend(np.stack((pts.min(axis=1),pts.max(axis=1)),axis=1))
        for child in node.get('children',[]):
            walk(child,world)
    for idx in doc['scenes'][doc.get('scene',0)]['nodes']:
        walk(idx,np.eye(4))
    return np.asarray(result)


def main(deck_dir,body_dir):
    rows=json.loads((GENERATED/'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
    source = GENERATED.parent/'model-alignment/drafts/hunter_operational_sarcophagus_underbodies.yml'
    offsets = {m['id']:finite_vector(m['groundOffset']) for m in yaml.safe_load(source.read_bytes())}
    results=[]
    for mode in ('region','whole'):
        deck=boxes(deck_dir/(mode+'.glb'))
        for row in rows:
            model='CMU3DHunterSarcophagusUnderbody'+row['direction']
            x,y=row['position']
            dx,dy=offsets[model]
            body=boxes(body_dir/(model+'.glb'))+[x+dx,0,-y-dy]
            overlap=np.minimum(body[:,None,1],deck[None,:,1])-np.maximum(body[:,None,0],deck[None,:,0])
            positive=np.all(overlap>1e-7,axis=2)
            contacts=(overlap[:,:,0]>1e-7)&(overlap[:,:,2]>1e-7)&(np.abs(body[:,None,0,1]-deck[None,:,1,1])<1e-6)
            results.append(dict(uid=row['uid'],mode=mode,contactPairs=int(contacts.sum()),
                                intersectionPairs=int(positive.sum()),maxIntersectionWidth=
                                float(overlap[positive][:,[0,2]].min(axis=1).max()) if positive.any() else 0))
    (body_dir/'solid-fit.json').write_text(json.dumps(results,indent=2)+'\n')
    assert all(r['contactPairs'] and not r['intersectionPairs'] for r in results)
    assert [r | {'mode':''} for r in results[:8]] == [r | {'mode':''} for r in results[8:]]
    print(len(results), 'solid placement checks passed')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('deck_dir',type=Path)
    parser.add_argument('body_dir',type=Path)
    main(**vars(parser.parse_args()))
