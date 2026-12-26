"""Locate unshared wall contact for the south screens, including clustered displays."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from measure_architecture_hunter_terminal_feet import common_rectangle
from planet_placed_glb_check import placed_meshes


def main(meshes,out):
    rows=json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    by_key={(r['path'],r['uid']):r for r in rows}
    faces=json.loads((GENERATED/'architecture-hunter-south-screen-faces.json').read_bytes())['placements']
    art=Sources()
    checks=[]
    pads={}
    seams=[]
    hull_pixels={}
    for mode in ('region','whole'):
        layer_pixels=defaultdict(list)
        evidence={}
        for path in sorted({r['path'] for r in faces}):
            nodes,trace=placed_meshes(meshes/(Path(path).stem+'-'+mode+'.glb'))
            for h in (r for r in faces if r['path']==path and r['mode']==mode):
                key=path,h['uid']
                r=by_key[key]
                x,y=r['position']
                dx,dy=r['spriteOffset']
                paint=np.asarray(art.frame(SOURCE,h['state']))
                opaque=paint[:,:,3]>0
                yy,xx=np.where(opaque)
                pts=np.c_[x+dx+(xx-15.5)/32,h['centerElevation']+(15.5-yy)/32]
                supported=np.zeros(len(xx),bool)
                hits={}
                for host in h['candidateHulls']:
                    node=nodes[host]
                    px,z,py=node['translation']
                    depth,_=trace(node,pts-[px,z],front=True,highest=True)
                    on_face=np.isclose(depth+py,-y-.522,atol=.00001,rtol=0)
                    supported|=on_face
                    host_mask=np.zeros_like(opaque)
                    host_mask[yy,xx]=on_face
                    hits[host]=host_mask
                hull_pixels[mode,key]=hits
                assert int(supported.sum())==h['backed']
                supported_mask=np.zeros_like(opaque)
                supported_mask[yy,xx]=supported
                evidence[key]=(supported_mask,np.zeros_like(opaque),set())
                # A single wall row shares a front plane. Round the original
                # serialized offsets to sprite pixels only for the overlap test.
                cx,cz=round(32*(x+dx)),round(32*dy)
                for py,px in zip(yy,xx):
                    layer_pixels[path,r['savedGrid'],y,cx+int(px),cz-int(py)].append((key,py,px,tuple(paint[py,px].tolist())))
        seam_pixels=defaultdict(list)
        for layers in layer_pixels.values():
            if len(layers)<2:
                continue
            assert len(layers)==2
            left,right=sorted(layers,key=lambda layer:-layer[2])
            assert left[3]==right[3],(left,right)
            seam_pixels[left[0][0],left[0][1],right[0][1]].append([int(left[2]),int(left[1]),int(right[2]),int(right[1]),list(left[3])])
            for key,py,px,_ in layers:
                _,covered,peers=evidence[key]
                covered[py,px]=True
                peers.update(other[1] for other,_,_,_ in layers if other!=key)
        for (path,left,right),pixels in sorted(seam_pixels.items()):
            seams.append(dict(mode=mode,path=path,left=left,right=right,pixels=sorted(pixels)))
        for (path,uid),(supported,covered,peers) in sorted(evidence.items()):
            free=supported & ~covered
            ref=by_key[path,uid]['prototype']
            if mode=='region':
                pads[ref]=pads.get(ref,np.ones_like(free)) & free
            checks.append(dict(path=path,uid=uid,mode=mode,prototype=ref,
                               paintedOverlapPixels=int(covered.sum()),unsharedHullPixels=int(free.sum()),
                               overlappingScreens=sorted(peers),largestPad=common_rectangle(free)))
    normalized=lambda mode:[r|{'mode':''} for r in checks if r['mode']==mode]
    assert normalized('region')==normalized('whole')
    common={ref:dict(pixels=int(mask.sum()),pixelEdges=common_rectangle(mask)) for ref,mask in pads.items()}
    for row in checks:
        key=row['path'],row['uid']
        l,t,r,b=common[row['prototype']]['pixelEdges']
        surfaces=hull_pixels[row['mode'],key]
        hosts={uid:int(mask[t:b,l:r].sum()) for uid,mask in surfaces.items() if mask[t:b,l:r].any()}
        assert sum(hosts.values())==(b-t)*(r-l)
        row['padHullPixels']=hosts
    assert normalized('region')==normalized('whole')
    region_seams=[r for r in seams if r['mode']=='region']
    assert [r|{'mode':'whole'} for r in region_seams]==[r for r in seams if r['mode']=='whole']
    out.write_text(json.dumps(dict(placements=checks,commonByPrototype=common,seams=[
        dict(path=row['path'],uids=[row['left'],row['right']],pixelCount=len(row['pixels']),
             localColumns=sorted({(p[0],p[2]) for p in row['pixels']}),
             localRows=sorted({(p[1],p[3]) for p in row['pixels']}),
             matchingColors=sorted({tuple(p[4]) for p in row['pixels']})) for row in region_seams],
        note='Pad rectangles are in stock 32-pixel canvas coordinates, exclusive at right and bottom. Each pixel has hull backing and belongs to only one screen at the saved registration. Seam columns and rows refer to the left and right screen respectively. Regional and whole measurements agree.'),indent=2)+'\n')
    print(len(common),'source wrappers;',sum(v['pixels']>0 for v in common.values()),'have shared reusable pad footprints')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    main(args.meshes,args.out)
