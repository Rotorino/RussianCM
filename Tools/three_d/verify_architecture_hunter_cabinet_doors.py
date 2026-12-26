"""Check independent door combinations of neighboring Hunter storage cases with exported cuboids."""
import argparse
from collections import defaultdict
from itertools import combinations,product
import json
from pathlib import Path
import struct

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED


def cuboids(file,wanted):
    raw=file.read_bytes()
    size,=struct.unpack_from('<I',raw,12)
    doc=json.loads(raw[20:20+size])
    buf=memoryview(raw)[28+size:]
    result={}
    def walk(node,parent,boxes):
        qx,qy,qz,qw=node.get('rotation',[0,0,0,1])
        assert abs(qx)+abs(qz)<1e-6
        c,s=1-2*qy*qy,2*qw*qy
        matrix=np.array([[c,0,s,0],[0,1,0,0],[-s,0,c,0],[0,0,0,1.]],float)
        matrix[:3,:3]*=node.get('scale',[1,1,1])
        matrix[:3,3]=node.get('translation',[0,0,0])
        matrix=parent@matrix
        for child in node.get('children',[]):
            walk(doc['nodes'][child],matrix,boxes)
        if 'mesh' not in node:
            return
        for primitive in doc['meshes'][node['mesh']]['primitives']:
            a=doc['accessors'][primitive['attributes']['POSITION']]
            bv=doc['bufferViews'][a['bufferView']]
            assert a['componentType']==5126 and a['count']%24==0 and not bv.get('byteStride')
            off=a.get('byteOffset',0)+bv.get('byteOffset',0)
            vertices=np.frombuffer(buf,'<f4',a['count']*3,off).reshape(-1,3)@matrix[:3,:3].T+matrix[:3,3]
            for v in vertices.reshape(-1,24,3):
                points=np.unique(np.round(v[:,[0,2]],6),axis=0)
                assert len(points)==4
                delta=points-points.mean(axis=0)
                ring=points[np.argsort(np.arctan2(delta[:,1],delta[:,0]))]
                boxes.append((v.min(axis=0),v.max(axis=0),ring))
    for node in doc['nodes']:
        uid=node.get('extras',{}).get('savedUid')
        if uid in wanted:
            result[uid]=[]
            walk(node,np.eye(4),result[uid])
    assert set(result)==wanted
    return result


def intersects(a,b):
    if (np.minimum(a[1],b[1])-np.maximum(a[0],b[0])<=1e-6).any():
        return False
    for polygon in (a[2],b[2]):
        for edge in (polygon[1]-polygon[0],polygon[2]-polygon[1]):
            axis=np.array([-edge[1],edge[0]])/np.linalg.norm(edge)
            v,w=a[2]@axis,b[2]@axis
            if min(v.max(),w.max())-max(v.min(),w.min())<=1e-6:
                return False
    return True


def main(refrigerators,closets,out):
    d=json.loads((GENERATED/'architecture-hunter-storage-cabinets.json').read_bytes())
    sites=d['placements']
    geometry={}
    for path in sorted({r['path'] for r in sites}):
        for folder,states in [(refrigerators,['fridge1','fridgeopen']),(closets,['closed','open'])]:
            uids={r['uid'] for r in sites if r['path']==path and d['families'][r['prototype']]['visuals']['stateDoorClosed']==states[0]}
            for state in states:
                for mode in ('region','whole'):
                    file=folder/f'{Path(path).stem}-{state}-{mode}.glb'
                    for uid,data in cuboids(file,uids).items():
                        geometry[path,uid,state,mode]=data
    joint=[]
    for a,b in combinations(sites,2):
        if a['path']!=b['path'] or np.max(np.abs(np.array(a['position'])-b['position']))>1:
            continue
        def poses(row):
            visual=d['families'][row['prototype']]['visuals']
            return visual['stateDoorClosed'],visual['stateDoorOpen']
        for sa,sb in product(poses(a),poses(b)):
            for mode in ('region','whole'):
                aa=geometry[a['path'],a['uid'],sa,mode]
                bb=geometry[b['path'],b['uid'],sb,mode]
                findings=sum(intersects(x,y) for x in aa for y in bb)
                joint.append(dict(path=a['path'],uids=[a['uid'],b['uid']],states=[sa,sb],mode=mode,overlappingCuboids=findings))
    assert [r|{'mode':'whole'} for r in joint if r['mode']=='region']==[r for r in joint if r['mode']=='whole']
    out.write_text(json.dumps(dict(placements=len(sites),checks=joint),indent=2)+'\n')
    print(len(joint),'independent pair checks;',sum(r['overlappingCuboids'] for r in joint),'overlapping cuboids')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ['refrigerators','closets','out']:
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    main(args.refrigerators,args.closets,args.out)
