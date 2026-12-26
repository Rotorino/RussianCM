"""Check the saved control footprints against furnished shuttle exports and the captured sprite stack."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes


def main(pinned, flight):
    art=Sources()
    captures=json.loads((GENERATED/'architecture-hunter-shuttle-stock-controls.json').read_bytes())
    report=[]
    for source_map,bank in captures.items():
        name=Path(source_map).stem
        for mode in ('region','whole'):
            path=pinned/f'{name}-pin-{mode}.glb'
            nodes,trace=placed_meshes(path)
            flight_path=flight/f'{name}-saved-{mode}.glb'
            flight_nodes,flight_trace=placed_meshes(flight_path)
            contexts={uid:(node,trace) for uid,node in nodes.items()}
            contexts[69]=(flight_nodes[69],flight_trace)
            for control in bank['controls']:
                uid=control['uid']
                if uid not in (48,85):
                    continue
                layers=[layer for layer in control['layers'] if layer['visible']]
                assert all(layer['matrix']==layers[0]['matrix'] and layer['color']=='#FFFFFFFF' and
                           layer['rsi']=='/Textures/'+SOURCE and layer['direction']=='South' for layer in layers)
                a,b,c,d,x,y=layers[0]['matrix']
                assert [a,b,c,d]==[1,0,0,1]
                state=layers[-1]['state']
                first=np.asarray(art.frame(SOURCE,state))
                alpha=first[:,:,3]
                assert set(np.unique(alpha))=={0,255}
                opaque=alpha>0
                yy,xx=np.where(opaque)
                points=np.c_[x+(xx-15.5)/32,-y+(yy-15.5)/32]
                neighbors={}
                for peer,(node,sample) in contexts.items():
                    nx,h,nz=node['translation']
                    if peer==uid or max(abs(nx-x),abs(nz+y))>1.75:
                        continue
                    probes=points-[nx,nz]
                    top,_=sample(node,probes,highest=True)
                    bottom,_=sample(node,probes,lowest=True)
                    hits=np.isfinite(top)
                    if hits.any():
                        neighbors[peer]=dict(pixels=int(hits.sum()),lowest=float(bottom[hits].min()+h),
                                             highest=float(top[hits].max()+h))
                frames=1 if uid==48 else 9
                images=[np.asarray(art.frame(SOURCE,state,frame=i)) for i in range(frames)]
                assert all(np.array_equal(image[:,:,3],alpha) for image in images)
                report.append(dict(path=source_map,uid=uid,mode=mode,exportSHA256=sha256(path.read_bytes()).hexdigest(),
                    opaquePixels=len(xx),southFrames=frames,animatedPixels=int(np.any(np.any(np.array(images)!=first,axis=3),axis=0).sum()),
                    flightExportSHA256=sha256(flight_path.read_bytes()).hexdigest(),
                    visibleShaders=[layer['shader'] for layer in layers],
                    uppermostLayer=max(i for i,l in enumerate(control['layers']) if l['visible']),
                    neighbors=neighbors))
    assert len(report)==8
    for row in report[::2]:
        assert row['uid']==48 and row['neighbors'][44]['pixels']==54
    out=dict(placements=report,scope='Pixel-center vertical rays against furnished mesh roots within 1.75 tiles of the captured control pivot; only opaque South source pixels were sampled.')
    (GENERATED/'architecture-hunter-shuttle-control-neighbors.json').write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pinned',type=Path)
    parser.add_argument('flight',type=Path)
    args=parser.parse_args()
    main(args.pinned,args.flight)
