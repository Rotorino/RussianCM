"""Measure intersecting convex part meshes and preserve the saved owners for cabinet contact review."""
import json
import struct

import numpy as np

from author_redux_coverage import Sources

# Positive mesh volume is intentional only for these pairs of authored overlapping anchors.
# Pixel areas integrate fractional stock pixels before either sprite is drawn.
AUTHORED = {
    ('almayer_rucm.yml',394,13880):48.24, ('almayer_rucm.yml',394,13894):219.76,
    ('almayer_rucm.yml',394,9631):6.2, ('portneroidmultiz0.yml',77,6026):540.,
    ('portneroidmultiz0.yml',78,6027):540., ('portneroidmultiz0.yml',79,6023):540.,
}


def stock_overlap(cabinet, neighbor, dx, dy):
    """Measure continuous pixel area, including the fractional seam of the legacy coffee vendor."""
    art = Sources()
    a, b = cabinet['sprite'], neighbor['sprite']
    assert not any(s.get('offset') or s.get('scale') or s.get('rotation') for s in (a,b))
    if abs(dx) >= 1-1e-7 or abs(dy) >= 1-1e-7:
        # All these owners have a maximum 32x32 stock frame and cardinal saved rotation.
        for sprite in (a,b):
            from build_models import resource_file
            size = json.loads((resource_file(sprite['sprite'])/'meta.json').read_bytes())['size']
            assert max(size.values()) <= 32
        return 0.
    frame = art.frame(a['sprite'], a.get('state') or a['layers'][0]['state'])
    if cabinet['state'] not in (None,a.get('state'),(a.get('layers') or [{}])[0].get('state')):
        from PIL import Image
        frame = Image.alpha_composite(frame,art.frame(a['sprite'],cabinet['state']))
    own = np.asarray(frame)[:,:,3] > 0
    if neighbor['prototype'] == 'CMWallReinforcedAlmayer':
        # SE, NE, NW and SW have identical coverage for every legal smoothing mask.
        masks = [[np.asarray(art.frame(b['sprite'],f'wall{i}',direction))[:,:,3] > 0
                  for direction in range(4)] for i in range(8)]
        assert all(np.array_equal(m,masks[0][d]) for row in masks for d,m in enumerate(row))
        other = np.logical_or.reduce(masks[0])
    else:
        state = b.get('state') or b['layers'][0]['state']
        other = np.asarray(art.frame(b['sprite'],state))[:,:,3] > 0
    assert own.shape == other.shape == (32,32)
    # Integrate the intersection of two unit pixel squares. Each own pixel can
    # straddle up to four source pixels in the neighbor at a fractional anchor.
    yy, xx = np.where(own)
    x = xx - 32*dx
    y = yy + 32*dy
    area = 0.
    for ox in (0,1):
        for oy in (0,1):
            u = np.floor(x).astype(int)+ox
            v = np.floor(y).astype(int)+oy
            keep = (u>=0)&(u<32)&(v>=0)&(v<32)
            area += ((1-np.abs(u[keep]-x[keep]))*(1-np.abs(v[keep]-y[keep]))*other[v[keep],u[keep]]).sum()
    return round(float(area), 6)


def directions(vectors):
    vectors = np.asarray(vectors)
    lengths = np.linalg.norm(vectors, axis=1)
    unit = vectors[lengths > 1e-9] / lengths[lengths > 1e-9, None]
    # Opposite axes give the same separating-plane test.
    first = np.argmax(np.abs(unit) > 1e-9, axis=1)
    unit *= np.sign(unit[np.arange(len(unit)), first, None])
    return np.unique(unit.round(9), axis=0)


def mesh_parts(path, *, triangles_only=False):
    data = path.read_bytes()
    size, = struct.unpack_from('<I', data, 12)
    doc = json.loads(data[20:20+size])
    buf = data[28+size:]

    def array(index):
        acc = doc['accessors'][index]
        view = doc['bufferViews'][acc['bufferView']]
        width = {'VEC3': 3, 'SCALAR': 1}[acc['type']]
        dtype = {5126: '<f4', 5123: '<u2', 5125: '<u4'}[acc['componentType']]
        return np.frombuffer(buf, dtype, count=acc['count'] * width,
            offset=view.get('byteOffset', 0) + acc.get('byteOffset', 0)).reshape(-1, width)

    owners = {}
    def walk(index, parent, owner):
        node = doc['nodes'][index]
        owner = node.get('extras', {}).get('savedUid', owner)
        x,y,z,w = node.get('rotation', (0,0,0,1))
        xyz = np.array([x,y,z])
        cross = np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
        rot = (2*w*w-1)*np.eye(3) + 2*np.outer(xyz,xyz) + 2*w*cross
        matrix = np.eye(4)
        matrix[:3,:3] = rot * node.get('scale',(1,1,1))
        matrix[:3,3] = node.get('translation',(0,0,0))
        matrix = parent @ matrix
        if 'mesh' in node:
            for primitive in doc['meshes'][node['mesh']]['primitives']:
                vertices = array(primitive['attributes']['POSITION']) @ matrix[:3,:3].T + matrix[:3,3]
                triangles = vertices[array(primitive['indices']).reshape(-1,3)]
                if triangles_only:
                    owners.setdefault(owner, []).extend(triangles)
                    continue
                edges = np.roll(triangles, -1, axis=1) - triangles
                normals = np.cross(edges[:,0],edges[:,1])
                # A convex part has every vertex on one side of every triangle plane.
                sides = (vertices[None,:,:]-triangles[:,:1,:]) @ normals[:,:,None]
                assert not ((sides.min(axis=1)<-1e-7) & (sides.max(axis=1)>1e-7)).any(), node['name']
                owners.setdefault(owner, []).append((node['name'], vertices, vertices.min(axis=0),
                    vertices.max(axis=0), directions(normals), directions(edges.reshape(-1,3))))
        for child in node.get('children', []):
            walk(child, matrix, owner)
    for root in doc['scenes'][doc.get('scene', 0)]['nodes']:
        walk(root, np.eye(4), None)
    return owners


def verify_baked_triangles(region, whole):
    left = mesh_parts(region, triangles_only=True)
    right = mesh_parts(whole, triangles_only=True)
    assert left.keys() == right.keys()
    for uid in left:
        def ordered(triangles):
            data = np.asarray(triangles).reshape(-1,9)
            # The baked exporter groups by material and stores local points at float32 precision.
            # Compare sorted points within equal coarse keys independently of primitive order.
            return data[np.lexsort(np.vstack((data.T[::-1], data.round(5).T[::-1])))]
        a, b = ordered(left[uid]), ordered(right[uid])
        if a.shape != b.shape or not np.allclose(a,b,atol=2e-6,rtol=0):
            # Coordinates on rounding boundaries can change sorted order. Match within
            # coarse spatial buckets and consume duplicates exactly once.
            from collections import defaultdict
            buckets = defaultdict(list)
            for row in b:
                buckets[tuple(np.floor(row[:3]*100).astype(int))].append(row)
            for row in a:
                key = np.floor(row[:3]*100).astype(int)
                found = False
                for k in [key, *(key+np.array(d)-1 for d in np.ndindex(3,3,3))]:
                    group = buckets[tuple(k)]
                    match = next((i for i,other in enumerate(group) if np.max(np.abs(row-other))<2e-6), None)
                    if match is not None:
                        group.pop(match)
                        found = True
                        break
                assert found, (uid,row)
            assert not any(buckets.values()), uid


def intersections(left, right):
    hits = []
    for a, va, low, high, na, ea in left:
        for b, vb, lo, hi, nb, eb in right:
            if (np.minimum(high,hi)-np.maximum(low,lo)).min() <= 1e-6:
                continue
            axes = directions(np.concatenate((na, nb, np.cross(ea[:,None,:],eb).reshape(-1,3))))
            pa, pb = va @ axes.T, vb @ axes.T
            overlap = np.minimum(pa.max(axis=0),pb.max(axis=0))-np.maximum(pa.min(axis=0),pb.min(axis=0))
            if overlap.min() > 1e-6:
                hits.append((round(float(overlap.min()),6),a,b))
    return sorted(hits, reverse=True)


def review_pairs(file, pairs, entries, records, defaults):
    parts = mesh_parts(file)
    def source(uid):
        e = entries[uid]
        stock = defaults[e['prototype']]
        saved = records[uid]['components']
        sprite = {**stock.get('Sprite', {}), **saved.get('Sprite', {})}
        fixtures = {**stock.get('Fixtures',{}),**saved.get('Fixtures',{})}
        return dict(uid=uid, prototype=e['prototype'], transform=saved.get('Transform', {}),
            anchored=saved.get('Transform', {}).get('anchored', stock.get('Transform', {}).get('anchored',False)),
            sprite=sprite, state=e.get('spriteState'), model=e['modelId'], elevation=e.get('elevation',0),
            renderOffset=e.get('renderOffset'), reference=e.get('referenceState'),
            stockFixtures={k:v.get('shape',{}) for k,v in fixtures.get('fixtures',{}).items()})
    results = []
    for path, uid, _, neighbor, _, _, dx, dy in pairs:
        hits = intersections(parts[uid], parts[neighbor])
        a,b = source(uid),source(neighbor)
        area = stock_overlap(a,b,dx,dy)
        expected = AUTHORED.get((path.rsplit('/',1)[-1],uid,neighbor))
        assert bool(hits) == (expected is not None), (path,uid,neighbor,hits[:2])
        assert expected is None or abs(area-expected)<1e-5, (path,uid,neighbor,area)
        results.append(dict(path=path, cabinet=a, neighbor=b, stockOverlapPixelArea=area,
            convexPartPairs=len(hits), deepestPairs=sorted(set(hits),reverse=True)[:8]))
    return results
