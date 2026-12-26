"""Measure the displayed clan sword and the lower-deck dirt against every chamber pose."""
import argparse
import json
from pathlib import Path

import numpy as np

from planet_placed_glb_check import placed_meshes


def main(out):
    review = json.loads((out/'review.json').read_bytes())
    yy,xx = np.indices((32,32))
    xy = np.c_[(xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32]
    tops = {}
    for model in {r['model'] for r in review['placements']}:
        clip = []
        for state,count in [('body_scanner_open',1),('body_scanner_closed',7)]:
            for i in range(count):
                pose = dict(scene_name=state) if count==1 else dict(animation=state,seconds=(i+.5)*.2)
                nodes,trace = placed_meshes(out/(model+'.glb'),standalone=True,**pose)
                height,rgba = trace(nodes[None],xy,highest=True)
                clip.append(np.where(rgba[:,3]>0,height,np.inf))
        tops[model] = clip
    floor_checks = []
    sword_checks = []
    for mode in ('region','whole'):
        for stem in ('huntership_upper','huntership_lower'):
            ns,tr = placed_meshes(out/f'{stem}-{mode}.glb')
            for r in review['placements']:
                if r['mode']!=mode or Path(r['path']).stem!=stem:
                    continue
                chamber = ns[r['uid']]
                x,h,z = chamber['translation']
                clip = tops[r['model']]
                if r['uid']==302907:
                    sword = ns[301588]
                    nx,nh,nz = sword['translation']
                    # These three source pixels intersected the closed hood in the first furnished replay.
                    target = np.array([23*32+28,24*32+27,24*32+28])
                    underside,_ = tr(sword,xy[target]+[x-nx,z-nz],lowest=True)
                    for index,top in enumerate(clip):
                        gap = underside+nh-top[target]-h
                        assert np.isfinite(gap).all() and (gap>0).all()
                        sword_checks.append(dict(mode=mode,pose=index,chamber=r['uid'],sword=301588,
                                                 minimumGap=round(float(gap.min()),6)))
                if stem=='huntership_lower':
                    decals = {int(uid) for frame in r['frames'] for uid in frame['overlappingEnvelopes']}
                    for uid in sorted(decals):
                        decal = ns[uid]
                        assert uid in {100150,100324,100154,100159,100144,100318,100151,100155,100338,100160}
                        nx,nh,nz = decal['translation']
                        hi,rgba = tr(decal,xy+[x-nx,z-nz],highest=True)
                        top = np.minimum.reduce(clip)
                        mask = np.isfinite(top)&(rgba[:,3]>0)
                        gap = top[mask]+h-hi[mask]-nh
                        assert len(gap)>0 and (gap>0).all()
                        floor_checks.append(dict(mode=mode,chamber=r['uid'],decal=uid,
                            coveringDrawsAboveDecalPixels=int(mask.sum()),minimumVisibleSeparation=round(float(gap.min()),6)))
    for rows in (floor_checks,sword_checks):
        assert [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
    assert len(floor_checks)==20 and len(sword_checks)==16
    (out/'layer-review.json').write_text(json.dumps(dict(floorPaintOrder=floor_checks,swordOrder=sword_checks),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
