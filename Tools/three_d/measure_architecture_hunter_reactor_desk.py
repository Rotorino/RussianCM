"""Measure the central reactor control against the two lower-deck supply terminals."""
import argparse
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from measure_architecture_hunter_terminal_feet import common_rectangle
from planet_placed_glb_check import placed_meshes


def pixels(art,sprite,position):
    state,=sprite['layers']
    frame=np.asarray(art.frame(sprite['sprite'],state['state'],('South','North','East','West').index(sprite['overrideDir'])))
    yy,xx=np.where(frame[:,:,3]>0)
    x,y=np.rint(32*np.add(position,scene.finite_vector(sprite['offset']))).astype(int)
    return set(zip((x+xx-frame.shape[1]//2).tolist(),(y-yy+frame.shape[0]//2-1).tolist()))


def main(meshes, terminal_meshes):
    rows=json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    terminals=[r for r in rows if r['context'].startswith('Reinforced end table')]
    path,={r['path'] for r in terminals}
    _, records=scene.read_map(bm.ROOT/path)
    reactor,={n['uid'] for r in terminals for n in r['neighbors']['pivot'] if 'MachinesOverwatch' in n['prototype']}
    table_ids={n['uid'] for r in terminals for n in r['neighbors']['pivot'] if '1tileendtable' in n['prototype']}
    refs={records[u]['prototype'] for u in [reactor,*(r['uid'] for r in terminals)]}
    sprites={p['id']:p['sprite'] for p in json.loads((GENERATED/'all-maps/inventory.json').read_bytes())['prototypes'] if p['id'] in refs}
    art=Sources()
    sources={}
    for uid in [reactor,*(r['uid'] for r in terminals)]:
        rec=records[uid]
        sprite=sprites[rec['prototype']] | rec['components'].get('Sprite',{})
        assert sprite['sprite']==SOURCE
        sources[uid]=pixels(art,sprite,scene.finite_vector(rec['components']['Transform']['pos']))
    silhouette=sources[reactor]
    points=np.array(sorted(silhouette),dtype=float)
    points=(points+.5)/32
    points[:,1]*=-1
    screen_union=set.union(*(sources[r['uid']] for r in terminals))
    ordered=sorted(silhouette)
    left=min(x for x,y in ordered)
    top=max(y for x,y in ordered)
    width=max(x for x,y in ordered)-left+1
    height=top-min(y for x,y in ordered)+1
    measurements=[]
    for mode in ('region','whole'):
        nodes,trace=placed_meshes(meshes/f'end-tables-{mode}.glb')
        assert set(nodes)==table_ids
        touches={}
        for uid,node in nodes.items():
            x,h,z=node['translation']
            surface,_=trace(node,points-[x,z],highest=True)
            touches[uid]=np.isclose(surface+h,.86,atol=.00001)
        feet={}
        for uid,hit in touches.items():
            mask=np.zeros((height,width),bool)
            for xy,resting in zip(ordered,hit):
                if resting and xy not in screen_union:
                    mask[top-xy[1],xy[0]-left]=True
            l,t,r,b=common_rectangle(mask)
            feet[uid]=dict(worldPixelEdges=[left+l,top-b+1,left+r,top-t+1],contactPixels=(r-l)*(b-t))
        terminals_scene,terminal_trace=placed_meshes(terminal_meshes/f'saved-{mode}.glb')
        underside={}
        for row in terminals:
            uid=row['uid']
            node=terminals_scene[uid]
            x,h,z=node['translation']
            bottom,_=terminal_trace(node,points-[x,z],lowest=True)
            covered=np.isfinite(bottom)
            shared=np.array([pt in sources[uid] for pt in ordered])
            assert np.array_equal(shared,covered)
            underside[uid]=dict(pixels=int(covered.sum()),bottomHeights=np.unique((h+bottom[covered]).round(6)).tolist())
        measurements.append(dict(mode=mode,individual={k:int(v.sum()) for k,v in touches.items()},feet=feet,
                                 adjacentTerminalUnderside=underside,
                                 either=int(np.logical_or.reduce(list(touches.values())).sum())))
    assert measurements[0]|{'mode':'whole'}==measurements[1]
    review=dict(path=path,reactor=reactor,reactorPixels=len(silhouette),tableSupport=measurements,
                sharedPaint={r['uid']:len(sources[r['uid']] & silhouette) for r in terminals},
                note='Projected intersections refer to opaque pixel centers. The reactor control elevation and housing profile remain inferred.')
    (GENERATED/'architecture-hunter-reactor-desk.json').write_text(json.dumps(review,indent=2)+'\n')
    print(review)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',type=Path)
    parser.add_argument('terminal_meshes',type=Path)
    args=parser.parse_args()
    main(args.meshes,args.terminal_meshes)
