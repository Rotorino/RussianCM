"""Account for the saved empty Mohawk attachment artwork without inventing hardware."""
from collections import Counter
import json
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
import build_models as bm
import scene


def main():
    rows=json.loads((GENERATED/'architecture-mohawk-assemblies.json').read_bytes())['placements']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    art=Sources()
    checks=[]
    for path in sorted({r['path'] for r in rows if 'attachment' in r['sprite']}):
        _,records=scene.read_map(bm.ROOT/path,catalog['mapPrototypeMigrations'])
        for r in rows:
            if r['path']!=path or 'attachment' not in r['sprite']:
                continue
            saved=records[r['uid']]
            assert set(saved['components'])=={'Transform'} and saved['prototype']==r['prototype']
            sprite=sprites[r['prototype']]
            assert sprite['sprite']==r['sprite']
            layers=sprite['layers']
            assert len(layers)==2
            visible=[]
            for layer in layers:
                if not layer.get('visible',True) or layer.get('color')=='#FFFFFF00':
                    continue
                if 'state' not in layer:
                    assert set(layer)=={'map','offset'}
                    continue
                assert layer['state']=='equip_base_front'
                frame=art.frame(sprite['sprite'],layer['state'])
                assert set(frame.getchannel('A').tobytes())=={0,5}
                visible.append(dict(state=layer['state'],pixels=frame.getchannel('A').histogram()[5],alpha=5))
            checks.append(dict(path=path,uid=r['uid'],prototype=r['prototype'],layers=layers,
                               markerLayers=visible,disposition='empty marker' if visible else 'hidden base'))
    assert Counter(len(r['markerLayers']) for r in checks)=={0:10,1:16,2:8}
    (GENERATED/'architecture-mohawk-marker-review.json').write_text(json.dumps(dict(
        scope='Saved map only. No installed content on the saved records. Preserve stock hidden and low-alpha states. Live attachment visuals remain with the source visualizer. Master disposition pending.',
        placements=checks),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
