"""Measure the television's rear bracket and underbody on emitted cardinal meshes."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct

import numpy as np


def solid_meshes(path, *, include_textured=False):
    raw = path.read_bytes()
    size, = struct.unpack_from('<I', raw, 12)
    doc = json.loads(raw[20:20+size])
    buf = memoryview(raw)[28+size:]

    def array(index):
        acc = doc['accessors'][index]
        view = doc['bufferViews'][acc['bufferView']]
        width = {'SCALAR': 1, 'VEC3': 3}[acc['type']]
        dtype = {5123: '<u2', 5125: '<u4', 5126: '<f4'}[acc['componentType']]
        return np.frombuffer(buf, dtype, acc['count']*width,
                             view.get('byteOffset', 0)+acc.get('byteOffset', 0)).reshape(-1, width)

    def triangles(node, parent):
        x,y,z,w = node.get('rotation', (0,0,0,1))
        matrix = np.eye(4)
        matrix[:3,:3] = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                                 [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                                 [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]]) * node.get('scale', (1,1,1))
        matrix[:3,3] = node.get('translation', (0,0,0))
        matrix = parent @ matrix
        if abs(np.linalg.det(matrix[:3,:3])) < 1e-12:
            return
        for child in node.get('children', []):
            yield from triangles(doc['nodes'][child], matrix)
        if 'mesh' not in node:
            return
        for prim in doc['meshes'][node['mesh']]['primitives']:
            mat = doc['materials'][prim['material']]['pbrMetallicRoughness']
            if ('baseColorTexture' in mat and not include_textured) or mat.get('baseColorFactor', [1,1,1,1])[3] < .99:
                continue
            points = array(prim['attributes']['POSITION']) @ matrix[:3,:3].T + matrix[:3,3]
            yield points[array(prim['indices']).reshape(-1,3)]

    roots = {n['extras']['savedUid']:n for n in doc['nodes'] if 'savedUid' in n.get('extras', {})}
    cache = {}
    def geometry(uid):
        if uid not in cache:
            parts = list(triangles(roots[uid], np.eye(4)))
            cache[uid] = np.concatenate(parts) if parts else np.empty((0,3,3))
        return cache[uid]
    return roots, geometry


def face_distances(points, direction, triangles):
    """Signed distance to the outward solid face looking back toward each probe."""
    if not len(triangles):
        return np.empty(0)
    a,b,c = triangles.transpose(1,0,2)
    e1,e2 = b-a,c-a
    h = np.cross(direction, e2)
    det = np.einsum('ij,ij->i', e1, h)
    valid = det > 1e-9
    a,e1,e2,h,det = (v[valid] for v in (a,e1,e2,h,det))
    result = []
    for origin in points:
        s = origin-a
        u = np.einsum('ij,ij->i', s, h)/det
        q = np.cross(s,e1)
        v = q @ direction/det
        inside = (u >= -1e-7) & (v >= -1e-7) & (u+v <= 1+1e-7)
        hits = np.einsum('ij,ij->i', e2[inside], q[inside])/det[inside]
        if len(hits):
            result.append(hits.min())
    return np.asarray(result)


def measure(node, mesh, peers, geometry):
    # The canonical bracket is the only part with its bottom at 0.99 tile.
    height = node['translation'][1]
    bracket = mesh[np.isclose(mesh[:,:,1].min(axis=1), height+.99, atol=1e-5)]
    if not len(bracket):
        raise ValueError(f"Missing bracket on {node['name']}")
    lo, hi = bracket.reshape(-1,3).min(axis=0), bracket.reshape(-1,3).max(axis=0)
    axis = 0 if hi[0]-lo[0] < hi[2]-lo[2] else 2
    side = 2-axis
    housing = mesh[np.isclose(mesh[:,:,1].min(axis=1), height+1.18, atol=1e-5)]
    rear = np.zeros(3)
    rear[axis] = np.sign((lo[axis]+hi[axis])/2-housing[:,:,axis].mean())
    contact = (lo+hi)/2
    contact[axis] = hi[axis] if rear[axis]>0 else lo[axis]
    probes = []
    for x in (.1,.3,.5,.7,.9):
        for y in (.1,.3,.5,.7,.9):
            p = contact.copy()
            p[side] = lo[side]+x*(hi[side]-lo[side])
            p[1] = lo[1]+y*(hi[1]-lo[1])
            probes.append(p)
    bearings = []
    tables = []
    for proto,uid,*_ in peers:
        if proto.startswith(('CMWall', 'RCMWall', 'RMCWall', 'RMCWindow', 'CMUShutter', 'RMCShutter')):
            ds = face_distances(probes,rear,geometry(uid))
            if len(ds) and -.55 <= ds.min() <= .65:
                bearings.append(dict(uid=uid, prototype=proto, rays=len(ds),
                                     minGap=round(float(ds.min()),5), maxGap=round(float(ds.max()),5)))
        if proto.startswith(('CMTable', 'RMCTable', 'Table')):
            footprint = [np.array([lo[0]+x*(hi[0]-lo[0]),lo[1],lo[2]+y*(hi[2]-lo[2])])
                         for x in (.1,.5,.9) for y in (.1,.5,.9)]
            ds = face_distances(footprint,np.array([0,-1,0]),geometry(uid))
            if len(ds) and -.15 <= ds.min() <= .65:
                tables.append(dict(uid=uid, prototype=proto, rays=len(ds), minGap=round(float(ds.min()),5)))
    return dict(rearFace=np.round(contact,5).tolist(),wallCandidates=bearings,tableCandidates=tables)


def bearing_status(row):
    wall = min(row['wallCandidates'], key=lambda w:abs(w['minGap']), default=None)
    if wall is None:
        return 'no sampled rear wall'
    if wall['minGap'] < -.0001:
        return 'penetration'
    if wall['rays'] == 25 and wall['maxGap'] <= .0021:
        return 'full measured contact'
    return 'partial contact or gap'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exports', required=True, type=Path)
    parser.add_argument('--neighbors', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    neighbors = json.loads(args.neighbors.read_bytes())
    result = []
    for path in sorted({r['path'] for r in neighbors}):
        modes = []
        for whole in (False,True):
            rows = []
            roots,geometry = solid_meshes(args.exports/f'wall-tv-reviewed-{Path(path).stem}{whole}.glb')
            for row in (r for r in neighbors if r['path']==path):
                uid = row['source'][1]
                peers = [p for p in row['near'] if p[1] in roots]
                row = dict(path=path, uid=uid, savedXY=row['source'][3:5],
                           **measure(roots[uid],geometry(uid),peers,geometry))
                rows.append(dict(row, bearing=bearing_status(row)))
            modes.append(rows)
        if modes[0] != modes[1]:
            raise ValueError(f'Regional and whole-map bracket measurements diverge for {path}')
        result.extend(modes[0])
    report = dict(scope='Regional and merged neighborhood exports. Five by five rays on each rear bracket, nine '
                        'downward rays on its foot. Wall, window and shutter evidence uses opaque solid faces within '
                        'the signed distance range [-0.55, 0.65] tiles. Negative distances indicate penetration.',
                  placements=len(result), files=len({r['path'] for r in result}),
                  bearings=Counter(r['bearing'] for r in result), sites=result)
    args.output.write_text(json.dumps(report,indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
