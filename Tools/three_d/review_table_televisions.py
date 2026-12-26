"""Review an upright directional CRT on the saved table when a wall bracket has no bearing."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np
import yaml

from review_wall_television_mounts import face_distances, solid_meshes


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cabinet(model):
    """Get the common base of every animation frame in GLB coordinates."""
    frames = model['spriteStates']['security_det']['frames']
    assert len(frames) == 8
    shapes = []
    for frame in frames:
        parts = []
        for part in frame['parts']:
            assert part.get('shape', 'Box') == 'Box' and not any(part.get(k) for k in ('pitch', 'yaw'))
            lo, hi = [tuple(map(float, part[key].split(','))) for key in ('min', 'max')]
            parts.append(((lo[0], lo[2], -hi[1]), (hi[0], hi[2], -lo[1])))
        shapes.append(parts)
    assert all(parts == shapes[0] for parts in shapes)
    bottom = [box for box in shapes[0] if box[0][1] == 0]
    corners = np.asarray(bottom).reshape(-1, 3)
    return corners.min(axis=0), corners.max(axis=0), np.asarray(shapes[0])


def inspect(row, peers, roots, geometry, cabinets):
    uid = row['uid']
    extras = roots[uid]['extras']
    assert extras['sourcePrototype'] == 'RMCTelevisionWallMount'
    x, y, z = extras['sourcePosition']
    assert [x, y] == row['savedXY'] and z == 0
    yaw = extras['sourceYaw']
    turn = round(yaw * 2 / np.pi)
    assert abs(yaw - turn * np.pi / 2) < 1e-5
    model, (lo, hi, boxes) = cabinets[(0, 2, 1, 3)[turn % 4]]
    origin = np.array([x, 2., -y])
    probes = [origin + [lo[0]+u*(hi[0]-lo[0]), 0, lo[2]+v*(hi[2]-lo[2])]
              for u in (.02,.25,.5,.75,.98) for v in (.02,.25,.5,.75,.98)]
    candidates = []
    for proto, host, _, hx, hy, *_ in peers:
        if not proto.startswith(('CMTable','RMCTable','Table')) or abs(hx-x) > .51 or abs(hy-y) > .51:
            continue
        ds = face_distances(probes, np.array([0,-1,0]), geometry(host)) if host in roots else []
        candidates.append(dict(uid=host, prototype=proto, hits=len(ds),
                               height=round(float(2-ds.min()), 5) if len(ds) else None,
                               spread=round(float(np.ptp(ds)), 5) if len(ds) else None))
    duplicates = [other for proto, other, _, hx, hy, *_ in peers
                  if proto == extras['sourcePrototype'] and hx == x and hy == y]
    result = dict(path=row['path'], uid=uid, xy=[x,y], model=model, tables=candidates,
                  duplicatePivots=duplicates, missingPeers=sorted(p[1] for p in peers if p[1] not in roots))
    valid = [c for c in candidates if c['hits'] == 25]
    if len(valid) != 1:
        return dict(result, status='unresolved support')
    table, = valid
    elevation = round(table['height'] + .002, 5)
    boxes = boxes + [x, elevation, -y]
    intersections = []
    unknown = []
    for proto, peer, *_ in peers:
        if peer not in roots or peer in duplicates:
            continue
        tris = geometry(peer)
        if not len(tris):
            continue
        points = tris.reshape(-1,3)
        if not np.all(np.minimum(points.max(axis=0), boxes[:,1].max(axis=0)) -
                      np.maximum(points.min(axis=0), boxes[:,0].min(axis=0)) > 1e-6):
            continue
        if len(points) % 36:
            unknown.append(peer)
            continue
        groups = points.reshape(-1,36,3)
        low, high = groups.min(axis=1), groups.max(axis=1)
        if not np.all((np.abs(groups-low[:,None]) < 1e-5) | (np.abs(groups-high[:,None]) < 1e-5)):
            unknown.append(peer)
            continue
        hit = np.all(np.minimum(high[:,None], boxes[None,:,1]) -
                     np.maximum(low[:,None], boxes[None,:,0]) > 1e-6, axis=-1)
        if hit.any():
            intersections.append(dict(uid=peer, prototype=proto, boxPairs=int(hit.sum())))
    status = ('duplicate' if duplicates else 'overlap' if intersections else
              'unresolved mesh' if unknown else 'uneven surface' if table['spread'] > .0001 else
              'missing peers' if result['missingPeers'] else 'supported among measured peers')
    return dict(result, status=status, elevation=elevation, intersections=intersections, unresolvedMesh=unknown)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exports', type=Path, required=True)
    parser.add_argument('--mounts', type=Path, required=True)
    parser.add_argument('--models', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    neighbors = args.exports / 'wall-tv-neighbors.json'
    peers = {(r['path'],r['source'][1]): [p for p in r['near'] if p[2] == r['source'][2]]
             for r in json.loads(neighbors.read_bytes())}
    rows = [r for r in json.loads(args.mounts.read_bytes())['sites'] if r['bearing']=='no sampled rear wall']
    models = yaml.load(args.models.read_bytes(), Loader=getattr(yaml, 'CSafeLoader', yaml.SafeLoader))
    cabinets = {m['referenceDirection']: (m['id'], cabinet(m)) for m in models if m['type']=='cmu3DModel'}
    assert len(cabinets) == 4 and rows
    results = []
    hashes = {p.name:digest(p) for p in (args.models, args.mounts, neighbors)}
    for path in sorted({r['path'] for r in rows}):
        modes = []
        for whole in (False, True):
            file = args.exports / f'wall-tv-reviewed-{Path(path).stem}{whole}.glb'
            hashes[file.name] = digest(file)
            roots, geometry = solid_meshes(file, include_textured=True)
            modes.append([inspect(r, peers[path,r['uid']], roots, geometry, cabinets)
                          for r in rows if r['path']==path])
        assert modes[0] == modes[1], path
        results.extend(modes[0])
    summary = Counter(r['status'] for r in results)
    report = dict(scope='Candidate CRT at saved XY. 25 support rays and box intersections with available opaque '
                        'neighbors in regional and whole-map exports. Missing neighbors and non-box meshes are '
                        'reported separately. This does not change runtime placement.',
                  sha256=hashes, counts=summary, sites=results)
    args.output.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(summary)


if __name__ == '__main__':
    main()
