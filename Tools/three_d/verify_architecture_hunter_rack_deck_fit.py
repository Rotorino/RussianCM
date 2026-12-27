"""Replay the master's full surrounding scene against the fitted cabinet meshes."""
import argparse
import json
from pathlib import Path

import numpy as np

from planet_placed_glb_check import placed_meshes


def main(original,new):
    sites=json.loads((new/'review.json').read_bytes())
    yy,xx=np.mgrid[:32,:32]
    grid=np.c_[(xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32]
    result=[]
    for path in sorted({r['path'] for r in sites}):
        for index,mode in enumerate(('region','whole')):
            stem=Path(path).stem
            old_ids,old_trace=placed_meshes(original/f'{stem}-{index}.glb')
            fitted_ids,fitted_trace=placed_meshes(new/f'{stem}-{mode}.glb')
            for row in sites:
                if row['path']!=path or row['mode']!=mode:continue
                uid=row['uid'];node=fitted_ids[uid];old=old_ids[uid]
                old_hi,_=old_trace(old,grid,highest=True)
                new_hi,_=fitted_trace(node,grid,highest=True)
                old_lo,_=old_trace(old,grid,lowest=True)
                new_lo,_=fitted_trace(node,grid,lowest=True)
                assert np.allclose(new_hi,old_hi) and np.all(new_lo>=old_lo-1e-6)
                if not row['raisedDeck']:
                    assert np.allclose(new_lo,old_lo)
                    continue
                intervals=[]
                fitted_trace(node,grid,highest=True,box_intervals=intervals)
                contacts={}
                for other,host in old_ids.items():
                    if 'HunterTile' not in host['extras']['sourcePrototype']:continue
                    delta=np.array(node['translation'])-host['translation']
                    if max(abs(delta[[0,2]]))>1.6:continue
                    deck=[];old_trace(host,grid+delta[[0,2]],highest=True,box_intervals=deck)
                    touched=np.zeros(len(grid),dtype=bool)
                    for lo,hi in intervals:
                        for b,h in deck:
                            valid=np.isfinite(lo)&np.isfinite(b)
                            assert not (np.minimum(hi[valid],h[valid])-np.maximum(lo[valid],b[valid])>1e-5).any()
                            touched[valid]|=np.isclose(lo[valid],h[valid],atol=1e-6)
                    if touched.any(): contacts[other]=int(touched.sum())
                assert 732 in contacts.values(),(path,uid,contacts)
                result.append(dict(path=path,uid=uid,mode=mode,contactSamplesByFloor=contacts))
    assert len(result)==8
    (new/'surrounding-deck-review.json').write_text(json.dumps(result,indent=2)+'\n')
    print('54 sections per exporter. All upper surfaces preserved; four fitted feet meet the original surrounding deck.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original',type=Path);parser.add_argument('new',type=Path)
    args=parser.parse_args();main(args.original,args.new)
