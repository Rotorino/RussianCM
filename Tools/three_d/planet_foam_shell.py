"""Keep a source coat of foam translucent over loose remains by exporting its outside faces."""
from collections import defaultdict
from functools import lru_cache
from math import hypot

import numpy as np


def split_polygon(poly, distances):
    """Split a convex face on a plane, interpolating positions, normals and UVs together."""
    inside, outside = [], []
    for i, vertex in enumerate(poly):
        j = (i+1) % len(poly)
        here, there = distances[i], distances[j]
        (inside if here<=0 else outside).append(vertex)
        if (here<=0) != (there<=0):
            crossing = vertex + (poly[j]-vertex)*(here/(here-there))
            inside.append(crossing)
            outside.append(crossing)
    return np.asarray(inside), np.asarray(outside)


def subtract(piece, planes, outward):
    # Test just outside the subject face. This removes shared internal faces
    # while preserving two coplanar exterior faces next to one another.
    remaining = piece
    exposed = []
    for normal,limit in planes:
        distances = (remaining[:,:3]+outward*1e-7) @ normal-limit
        if np.all(distances>0):
            return [piece]
        if np.all(distances<=0):
            continue
        remaining,outside = split_polygon(remaining,distances)
        if len(outside)>=3:
            exposed.append(outside)
        if len(remaining)<3:
            return [piece]
    return exposed


def attach(document, binary, templates, selected, geometry_key):
    def position(item):
        offset = item.get("renderOffset",(0,0,0))
        return tuple(round(item["position"][i]+(offset[i] if i<2 else 0),6) for i in range(3))

    underlays = defaultdict(list)
    for item in selected:
        if item.get("modelId") in ("CMU3DPlanetAsh","CMU3DPlanetRMCParasiteProp") and item.get("matchKind")=="exact":
            x,y,level = position(item)
            underlays[level].append((x,y))

    def near_remains(item):
        x,y,level = position(item)
        # Four RSI edge layers reach the adjacent tiles. Include the half-tile
        # remains footprint and its rotation when selecting the local templates.
        reach = hypot(.5,.5) + hypot(1.5,.5)
        return any(hypot(x-u,y-v) <= reach for u,v in underlays.get(level,()))

    overrides = {id(item):geometry_key(item)+":foam-exterior" for item in selected if
                 item.get("prototype")=="RMCFoamedAluminiumMetal" and item.get("foamPose") and near_remains(item)}
    if not overrides:
        return binary, overrides

    data = bytearray(binary)

    @lru_cache(None)
    def read(index):
        acc = document["accessors"][index]
        view = document["bufferViews"][acc["bufferView"]]
        width = {"SCALAR":1,"VEC2":2,"VEC3":3}[acc["type"]]
        return np.frombuffer(binary,{5126:"<f4",5123:"<u2",5125:"<u4"}[acc["componentType"]],
                             count=width*acc["count"],offset=view.get("byteOffset",0)+acc.get("byteOffset",0)).reshape(-1,width)

    def write(values,kind):
        index = kind=="SCALAR"
        arr = np.asarray(values,dtype="<u4" if index else "<f4")
        data.extend(bytes(-len(data)%4))
        views = document["bufferViews"]
        acc = dict(bufferView=len(views),count=len(arr),componentType=5125 if index else 5126,type=kind)
        if not index and kind=="VEC3":
            acc.update(min=arr.min(axis=0).tolist(),max=arr.max(axis=0).tolist())
        views.append(dict(buffer=0,byteOffset=len(data),byteLength=arr.nbytes,target=34963 if index else 34962))
        data.extend(arr.tobytes())
        document["accessors"].append(acc)
        return len(document["accessors"])-1

    @lru_cache(None)
    def outer_material(index):
        mats = document["materials"]
        assert mats[index].get("alphaMode")=="BLEND"
        mats.append({**mats[index],"name":mats[index]["name"]+" exterior","doubleSided":False})
        return len(mats)-1

    for key in sorted(set(overrides.values())):
        solids = []
        for node in templates[key.removesuffix(":foam-exterior")]:
            assert "rotation" not in node
            prim, = document["meshes"][node["mesh"]]["primitives"]
            attrs = prim["attributes"]
            pos = read(attrs["POSITION"])*node["scale"]+node["translation"]
            normals = read(attrs["NORMAL"])/node["scale"]
            normals /= np.linalg.norm(normals,axis=1,keepdims=True)
            verts = np.column_stack((pos,normals,read(attrs["TEXCOORD_0"])))
            tri = read(prim["indices"]).reshape(-1,3)
            planes = np.unique(np.column_stack((normals,(pos*normals).sum(axis=1))).round(10),axis=0)
            solids.append((verts,tri,[(p[:3],p[3]) for p in planes],pos.min(axis=0),pos.max(axis=0),prim["material"]))
        groups = defaultdict(list)
        for i,(verts,tri,_,low,high,material) in enumerate(solids):
            neighbors = [s for j,s in enumerate(solids) if j!=i and np.all(s[4]>=low-1e-9) and np.all(s[3]<=high+1e-9)]
            for ids in tri:
                face = verts[ids]
                if np.linalg.norm(np.cross(face[1,:3]-face[0,:3],face[2,:3]-face[0,:3]))<1e-12:
                    continue
                pieces = [face]
                for neighbor in neighbors:
                    pieces = [p for piece in pieces for p in subtract(piece,neighbor[2],face[0,3:6])]
                    if not pieces:
                        break
                for p in pieces:
                    for j in range(1,len(p)-1):
                        triangle = p[[0,j,j+1]].astype("<f4")
                        if np.linalg.norm(np.cross(triangle[1,:3]-triangle[0,:3],triangle[2,:3]-triangle[0,:3]))>1e-12:
                            groups[material].extend(triangle)
        primitives = []
        for material,rows in groups.items():
            verts,indices = np.unique(np.asarray(rows,dtype="<f4"),axis=0,return_inverse=True)
            attrs = dict(POSITION=write(verts[:,:3],"VEC3"),NORMAL=write(verts[:,3:6],"VEC3"),
                         TEXCOORD_0=write(verts[:,6:],"VEC2"))
            primitives.append(dict(attributes=attrs,indices=write(indices.ravel(),"SCALAR"),material=outer_material(material)))
        meshes = document["meshes"]
        templates[key] = [dict(mesh=len(meshes),translation=[0,0,0],scale=[1,1,1])]
        meshes.append(dict(primitives=primitives))
    document["buffers"][0]["byteLength"] = len(data)
    return bytes(data), overrides
