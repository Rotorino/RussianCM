"""Bake a solid assembly once so map placements can share a core glTF mesh."""
from collections import defaultdict
from functools import lru_cache

import numpy as np


def bake_scene_meshes(document, binary, templates):
    old_views = document['bufferViews']
    old_accessors = document['accessors']
    old_meshes = document['meshes']
    data = bytearray()
    views, accessors, meshes = [], [], []

    def write_view(blob, target=None):
        view = {'buffer': 0, 'byteOffset': len(data), 'byteLength': len(blob)}
        if target:
            view['target'] = target
        views.append(view)
        data.extend(blob)
        data.extend(bytes(-len(data) % 4))
        return len(views) - 1

    for image in document.get('images', []):
        view = old_views[image['bufferView']]
        start = view.get('byteOffset', 0)
        image['bufferView'] = write_view(binary[start:start + view['byteLength']])

    @lru_cache(None)
    def read(index):
        accessor = old_accessors[index]
        view = old_views[accessor['bufferView']]
        channels = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[accessor['type']]
        dtype = {5123: '<u2', 5125: '<u4', 5126: '<f4'}[accessor['componentType']]
        offset = view.get('byteOffset', 0) + accessor.get('byteOffset', 0)
        return np.frombuffer(binary, dtype=dtype, offset=offset,
                             count=accessor['count'] * channels).reshape(-1, channels)

    def write_accessor(values, kind, component, target, bounds=False):
        view = write_view(values.tobytes(), target)
        accessor = {'bufferView': view, 'count': len(values), 'componentType': component, 'type': kind}
        if bounds:
            accessor.update(min=values.min(axis=0).tolist(), max=values.max(axis=0).tolist())
        accessors.append(accessor)
        return len(accessors) - 1

    @lru_cache(None)
    def rotation_matrix(rotation):
        x, y, z, w = rotation
        return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                         [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                         [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])

    @lru_cache(None)
    def bake(parts):
        if not parts:
            return None
        groups = defaultdict(list)
        for mesh, offset, scale, rotation in parts:
            matrix = rotation_matrix(rotation)
            for primitive in old_meshes[mesh]['primitives']:
                attrs = primitive['attributes']
                positions = (read(attrs['POSITION']) * scale) @ matrix.T + offset
                # The cofactor transform also handles zero-thickness legacy parts.
                sx, sy, sz = scale
                normals = (read(attrs['NORMAL']) * (sy*sz, sx*sz, sx*sy)) @ matrix.T
                lengths = np.linalg.norm(normals, axis=1, keepdims=True)
                normals = np.divide(normals, lengths, out=read(attrs['NORMAL']) @ matrix.T, where=lengths > 0)
                uv = read(attrs['TEXCOORD_0']) if 'TEXCOORD_0' in attrs else None
                groups[primitive['material'], uv is not None].append(
                    (positions, normals, uv, read(primitive['indices']).ravel()))
        primitives = []
        for (material, textured), sections in groups.items():
            points = np.concatenate([s[0] for s in sections]).astype('<f4')
            normals = np.concatenate([s[1] for s in sections]).astype('<f4')
            attrs = {'POSITION': write_accessor(points, 'VEC3', 5126, 34962, bounds=True),
                     'NORMAL': write_accessor(normals, 'VEC3', 5126, 34962)}
            if textured:
                attrs['TEXCOORD_0'] = write_accessor(np.concatenate([s[2] for s in sections]), 'VEC2', 5126, 34962)
            indices, base = [], 0
            for vertices, _, _, local_indices in sections:
                indices.append(local_indices.astype('<u4') + base)
                base += len(vertices)
            joined = np.concatenate(indices)
            wide = len(points) >= 65536
            index = write_accessor(joined if wide else joined.astype('<u2'), 'SCALAR', 5125 if wide else 5123, 34963)
            primitives.append({'attributes': attrs, 'indices': index, 'material': material})
        meshes.append({'primitives': primitives})
        return len(meshes) - 1

    result = {}
    for key, nodes in templates.items():
        parts = tuple((n['mesh'], tuple(n['translation']), tuple(n['scale']), tuple(n.get('rotation', (0, 0, 0, 1))))
                      for n in nodes)
        result[key] = bake(parts)
    document.update(meshes=meshes, bufferViews=views, accessors=accessors, buffers=[{'byteLength': len(data)}])
    return result, bytes(data)
