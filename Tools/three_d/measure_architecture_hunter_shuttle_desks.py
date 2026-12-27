"""Read the deck under the three console tables and measure control support on stock art."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from export_scene import export_region
from measure_architecture_hunter_terminal_feet import common_rectangle
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    banks=json.loads((GENERATED/'architecture-hunter-shuttle-console-banks.json').read_bytes())['banks']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={r['id']:r.get('sprite') for r in catalog['prototypes']}
    art=Sources()
    base='CMUYautjaHunterShuttleConsoleBase'
    floor='CMUYautjaStructureHunterFloorsHunterTile2West'
    top=np.asarray(art.frame(sprites[base]['sprite'],'full'))[:,:,3]>0
    # The lowest two painted rows show two exposed leg tips.
    # All sampled foot rectangles below also fit above the front edge of the apron.
    top[25:,:]=False
    source=bm.WORLD_SOURCE/'colony_architecture_hunter_shuttle_overlays.yml'
    models=bm.load_models(source,scene_model_ids={'CMU3DShuttleDeck'+floor+'West'})
    defaults=furniture_defaults({floor},catalog)
    checks=[]
    hashes={}
    for bank in banks:
        path=bank['path']
        rows=bank['placements']
        decks={r['cellBase']:r['uid'] for r in rows if r['prototype']==floor}
        host_pos={r['uid']:r['position'] for r in rows if r['prototype']==base}
        header,records=scene.read_map(bm.ROOT/path)
        snapshot={k:v for k,v in records.items() if k in decks.values() or {'MapGrid','Map'} & v['components'].keys()}
        data=scene.build_scene(header,snapshot,catalog,models,defaults)
        data['map']['path']=path
        data['tiles']=[]
        data['instances']=[e for e in data['instances'] if e['id'] in decks.values()]
        assert len(decks)==len(data['instances'])==3
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
            file=out/f'{Path(path).stem}-{mode}.glb'
            file.write_bytes(raw)
            hashes[file.name]=sha256(raw).hexdigest()
            nodes,trace=placed_meshes(file)
            ii,jj=np.indices((32,32))
            for host,deck in decks.items():
                surface,_=trace(nodes[deck],np.c_[(jj.ravel()-15.5)/32,(ii.ravel()-15.5)/32],highest=True)
                levels=np.unique((surface+nodes[deck]['translation'][1]).round(6))
                assert len(levels)==1 and np.isfinite(levels[0])
                controls=[]
                for r in (r for r in rows if r['cellBase']==host and 'paintedPixels' in r):
                    sprite=sprites[r['prototype']]
                    layers=[l for l in r['layers'] if l.get('visible') is not False and l.get('state')]
                    mask=np.logical_or.reduce([np.asarray(art.frame(sprite['sprite'],l['state']))[:,:,3]>0 for l in layers])
                    origin=np.asarray(r['position'])+r['spriteOffset']-host_pos[host]
                    u,v=np.round(origin*32).astype(int)
                    yy,xx=np.where(mask)
                    in_canvas=(xx+u>=0)&(xx+u<32)&(yy-v>=0)&(yy-v<32)
                    supported=np.zeros_like(mask)
                    xx,yy=xx[in_canvas],yy[in_canvas]
                    supported[yy,xx]=top[yy-v,xx+u]
                    controls.append(dict(uid=r['uid'],painted=r['paintedPixels'],overTop=int(supported.sum()),padEdges=common_rectangle(supported)))
                checks.append(dict(path=path,mode=mode,base=host,deck=deck,deckTop=float(levels[0]),deckPixels=len(surface),controls=controls))
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    result=dict(placements=checks,snapshot=hashes,note='The existing deck surface is measured in binary exports. Suggested device pads lie entirely over painted pixels in source tabletop rows 0 through 24; the front apron and legs are excluded.')
    (GENERATED/'architecture-hunter-shuttle-desk-support.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Six table sites;',sorted({r['deckTop'] for r in checks}),'deck height;',sum(len(r['controls']) for r in checks if r['mode']=='region'),'visible controls.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
