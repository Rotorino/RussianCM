"""Remove saved supports and replay the same generator placement resolver used by exports."""
import argparse
import json
from pathlib import Path

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from hunter_rack_placement import resolve_transformer_mounts
from planet_placed_glb_check import placed_meshes
import scene


def main(directory):
    survey = json.loads((GENERATED/'architecture-hunter-transformers.json').read_bytes())
    results = []
    for path in sorted({r['path'] for r in survey['placements']}):
        _, records = scene.read_map(bm.ROOT/path)
        houses = [r for r in survey['placements'] if r['path'] == path and r['mode'] == 'region']
        for mode in ('region', 'whole'):
            nodes, _ = placed_meshes(directory/f'{Path(path).stem}-{mode}.glb')
            inputs = []
            for uid, node in nodes.items():
                record = records[uid]
                t = record['components']['Transform']
                inputs.append(dict(id=uid, modelId=node['extras']['modelId'], prototype=record['prototype'],
                                   position=[*scene.finite_vector(t['pos']), 0], matchKind='exact'))

            def disabled(removed):
                kept = [r.copy() for r in inputs if r['id'] not in removed]
                resolve_transformer_mounts(kept, records)
                return sorted(e['id'] for e in kept if e['matchKind'] == 'unmapped')

            assert disabled(set()) == []
            for house in houses:
                casing = house['uid']
                x, y = house['position']
                rear = {int(v) for v in house['vents'] if 'Rear' in nodes[int(v)]['extras']['modelId']}
                cases = [('casing', {casing}, rear)]
                for suffix, dy in [('HeaterHeaterSouth', 0), ('RouterRouterSouth', 1)]:
                    supports = {e['id'] for e in inputs if e['prototype'].endswith(suffix) and
                                e['position'][0] in (x, x+1) and e['position'][1] == y+dy}
                    assert len(supports) == 2
                    cases.append((suffix, supports, rear | {casing}))
                for vent in (int(v) for v in house['vents'] if int(v) not in rear):
                    v = next(e for e in inputs if e['id'] == vent)
                    vx, vy, _ = v['position']
                    (router,) = [e['id'] for e in inputs if e['prototype'].endswith('RouterRouterSouth') and
                                 e['position'] == [vx, vy-1, 0]]
                    cases.append(('forward vent router', {router}, {vent}))
                for kind, removed, expected in cases:
                    actual = disabled(removed)
                    assert actual == sorted(expected), (path, mode, removed, actual, expected)
                    results.append(dict(path=path, mode=mode, casing=casing, support=kind,
                                        removed=sorted(removed), disabled=actual))
    (GENERATED/'architecture-hunter-generator-support-removal.json').write_text(
        json.dumps(dict(cases=results), indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    main(parser.parse_args().directory)
