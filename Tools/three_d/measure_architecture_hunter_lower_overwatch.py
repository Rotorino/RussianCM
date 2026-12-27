"""Compare the saved lower Overwatch console with both flanking terminal faces."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from measure_architecture_hunter_gallery import CENTER
from planet_placed_glb_check import placed_meshes


def main(meshes):
    ref = 'CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesOverwatchSouthOffset0x27'
    path = 'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip/huntership_lower.yml'
    _, records = scene.read_map(bm.ROOT/path)
    uid = 103437
    assert records[uid]['prototype']==ref
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites = {p['id']:p.get('sprite') for p in catalog['prototypes']}
    x,y = scene.finite_vector(records[uid]['components']['Transform']['pos'])
    sprite = sprites[ref]
    dx,dy = scene.finite_vector(sprite['offset'])
    assert dx==0 and round(32*dy)==27
    center = CENTER + (round(32*dy)-23)/32
    yy,xx = np.indices((32,32))
    points = np.c_[(x+(xx.ravel()-15.5)/32),center+(15.5-yy.ravel())/32]
    art = Sources()
    image = art.frame(sprite['sprite'],'overwatch')
    state = next(s for s in art.metadata[sprite['sprite']]['states'] if s['name']=='overwatch')
    frames = [np.asarray(art.frame(sprite['sprite'],'overwatch',frame=i)).reshape(-1,4)
              for i in range(len(state['delays'][0]))]
    snapshot = json.loads((GENERATED/'architecture-hunter-screen-groups-review.json').read_bytes())['snapshot']
    rows = []
    for mode in ('region','whole'):
        f = meshes/f'huntership_lower-{mode}.glb'
        assert sha256(f.read_bytes()).hexdigest()==snapshot[f.name]
        nodes,trace = placed_meshes(f)
        peers=[]
        for peer in (102081,102083):
            node = nodes[peer]
            px,h,z = node['translation']
            front,colors = trace(node,points-[px,h],front=True,highest=True)
            back,_ = trace(node,points-[px,h],front=True,lowest=True)
            shared = [(frame[:,3]>0)&(colors[:,3]>0) for frame in frames]
            hits = np.logical_or.reduce(shared)
            diff = [int(((frame!=colors).any(axis=1)&mask).sum()) for frame,mask in zip(frames,shared)]
            depths = np.round(-(front+z+y),6)
            steps = {str(d):np.flatnonzero(hits & (depths==d)).tolist() for d in sorted(set(depths[hits]))}
            peers.append(dict(uid=peer,sharedPaintedPixels=[int(mask.sum()) for mask in shared],
                              terminalFacePixelIndices=steps,
                              differingColors=diff,frontDepthFromPivot=sorted(set(np.round(-(front[hits]+z+y),6))),
                              rearDepthFromPivot=sorted(set(np.round(-(back[hits]+z+y),6)))))
        hull = nodes[104420]
        hx,hz,hd = hull['translation']
        face,_ = trace(hull,points-[hx,hz],front=True,highest=True)
        depths = np.round(-(face+hd+y),6)
        painted = np.logical_or.reduce([frame[:,3]>0 for frame in frames])
        pad = (xx.ravel()>=8)&(xx.ravel()<24)&(yy.ravel()>=9)&(yy.ravel()<17)
        assert np.isfinite(face[pad]).all() and all((frame[pad,3]>0).all() for frame in frames)
        rows.append(dict(mode=mode,peers=peers,centralHullIncluded=True,
                         backedPaintPixels=int((np.isfinite(face)&painted).sum()), padSamples=int(pad.sum()),
                         padDepths=sorted(set(depths[pad])), faceDepths=sorted(set(depths[painted&np.isfinite(face)]))))
    assert rows[0]|{'mode':'whole'}==rows[1]
    report=dict(path=path,uid=uid,savedPosition=[x,y],rearHull=104420,centerElevation=center,
                sourceFrames=len(frames),samplesPerFrame=image.width*image.height,placements=rows,
                note='Elevation uses the same inferred wall datum as the adjacent terminals. Depth is measured north from the saved console pivot. The earlier terminal export only establishes contact where it contains the corresponding hull.')
    (GENERATED/'architecture-hunter-lower-overwatch.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',type=Path)
    main(parser.parse_args().meshes)
