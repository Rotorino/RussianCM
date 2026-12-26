"""Headless top-face sampling of single-root and baked placed GLB meshes."""
import io
import json
import struct

import numpy as np
from PIL import Image


def placed_meshes(path, *, standalone=False, animation=None, seconds=0., scene_name=None):
    raw = path.read_bytes()
    size, = struct.unpack_from("<I", raw, 12)
    doc = json.loads(raw[20:20+size])
    buf = raw[28+size:]
    roots = {n["extras"]["savedUid"]:n for n in doc["nodes"] if "savedUid" in n.get("extras",{})}
    if standalone:
        scene = doc["scenes"][doc.get("scene",0)]
        if scene_name is not None:
            scene, = (s for s in doc["scenes"] if s.get("name")==scene_name)
        roots[None] = {"children":scene["nodes"]}
    def array(index):
        attr = doc["accessors"][index]
        view = doc["bufferViews"][attr["bufferView"]]
        width = {"VEC3":3,"VEC2":2,"SCALAR":1}[attr["type"]]
        return np.frombuffer(buf, {5126:"<f4",5123:"<u2",5125:"<u4"}[attr["componentType"]],
                             count=attr["count"]*width,offset=view.get("byteOffset",0)+attr.get("byteOffset",0)).reshape(-1,width)

    if animation is not None:
        clip, = (clip for clip in doc["animations"] if clip["name"]==animation)
        for channel in clip["channels"]:
            sampler = clip["samplers"][channel["sampler"]]
            assert sampler["interpolation"]=="STEP" and channel["target"]["path"]=="scale"
            times = array(sampler["input"]).ravel()
            selected = max(0,int(np.searchsorted(times,seconds,side="right"))-1)
            doc["nodes"][channel["target"]["node"]]["scale"] = array(sampler["output"])[selected].tolist()

    def trace(root,xy, *, front=False, side=False, underside=False, oblique=False, lowest=False, highest=False,
              box_intervals=None, fragments=None, srgb_factors=False, unlit_only=False):
        depth_axis=0 if side else 2 if front else 1
        projection=[2,1] if side else [0,1] if front else [0,2]
        height = np.full(len(xy),np.inf if lowest else -np.inf)
        rgba = np.zeros((len(xy),4),dtype=np.uint8)
        def walk(node, parent):
            x,y,z,w = node.get("rotation",(0,0,0,1))
            basis = np.array([[1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),0],
                              [2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),0],
                              [2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y),0],[0,0,0,1.]])
            basis[:3,:3] *= node.get("scale",(1,1,1))
            if node is not root:
                basis[:3,3] = node.get("translation",(0,0,0))
            matrix = parent @ basis
            if abs(np.linalg.det(matrix[:3,:3]))<1e-14:
                return
            for i in node.get("children",[]):
                walk(doc["nodes"][i],matrix)
            if "mesh" not in node:
                return
            for prim in doc["meshes"][node["mesh"]]["primitives"]:
                attr = prim["attributes"]
                pos = array(attr["POSITION"]) @ matrix[:3,:3].T + matrix[:3,3]
                # Isolate the horizontal ground pass, below the trunk and canopy.
                if not front and pos[:,1].min() > .011:
                    continue
                norms = array(attr["NORMAL"]) @ np.linalg.inv(matrix[:3,:3])
                norms /= np.maximum(np.linalg.norm(norms,axis=1,keepdims=True),1e-12)
                definition = doc["materials"][prim["material"]]
                if unlit_only and "KHR_materials_unlit" not in definition.get("extensions", {}):
                    continue
                material = definition["pbrMetallicRoughness"]
                tex = None
                if "baseColorTexture" in material:
                    image = doc["images"][doc["textures"][material["baseColorTexture"]["index"]]["source"]]
                    view = doc["bufferViews"][image["bufferView"]]
                    off = view.get("byteOffset",0)
                    tex = np.array(Image.open(io.BytesIO(buf[off:off+view["byteLength"]])).convert("RGBA"))
                    uv = array(attr["TEXCOORD_0"])
                triangles = array(prim["indices"]).reshape(-1,3)
                if box_intervals is not None:
                    assert highest and len(triangles)%12==0, "Box intervals require indexed cuboids"
                for number,ids in enumerate(triangles):
                    if box_intervals is not None and number%12==0:
                        vertices = np.unique(triangles[number:number+12])
                        assert len(np.unique(pos[vertices].round(8),axis=0))==8, "Expected a separate cuboid"
                        lo,hi = np.full(len(xy),np.inf),np.full(len(xy),-np.inf)
                        box_intervals.append((lo,hi))
                    if not front and (pos[ids,1].max() > .011 or pos[ids,1].min() < .006):
                        continue
                    facing = norms[ids,1] + norms[ids,2] if oblique else norms[ids,depth_axis] * (-1 if underside else 1)
                    if fragments is not None and not definition.get("doubleSided", False) and min(facing) <= 0:
                        continue
                    if not (lowest or highest) and min(facing) < .99:
                        continue
                    tri = pos[ids]
                    corners = tri[:,projection]
                    if side:
                        corners[:,0] *= -1
                    if oblique:
                        corners = np.column_stack((tri[:,0], tri[:,2]-tri[:,1]))
                    edges = corners[1:]-corners[0]
                    # Hidden animation frames can have zero scale in a standalone GLB.
                    if abs(np.linalg.det(edges)) < 1e-12:
                        continue
                    # Regular source grids only. Restrict each triangle to intersecting pixel centers.
                    width = int(round(1 + (xy[-1,0]-xy[0,0])*32))
                    scale = np.array([32, 32 if xy[-1,1]>xy[0,1] else -32])
                    grid = (corners-xy[0])*scale
                    x0,y0 = np.maximum(0,np.ceil(grid.min(axis=0)-1e-6).astype(int))
                    x1,y1 = np.minimum([width,len(xy)//width],np.floor(grid.max(axis=0)+1e-6).astype(int)+1)
                    if x1<=x0 or y1<=y0:
                        continue
                    samples = (np.arange(y0,y1)[:,None]*width+np.arange(x0,x1)).ravel()
                    weights = (xy[samples]-corners[0]) @ np.linalg.inv(edges)
                    weights = np.column_stack((1-weights.sum(axis=1),weights))
                    which = np.where((weights>=-1e-8).all(axis=1))[0]
                    if not len(which):
                        continue
                    weights = weights[which]
                    which = samples[which]
                    depths = tri[:,2]+tri[:,1] if oblique else tri[:,depth_axis]
                    z = weights @ depths
                    keep = z<=height[which] if lowest else z>=height[which]
                    if tex is not None:
                        u,v = (weights @ uv[ids]).T
                        h,w = tex.shape[:2]
                        paint = tex[np.clip((v*h).astype(int),0,h-1),np.clip((u*w).astype(int),0,w-1)]
                        keep &= paint[:,3]>0
                        rgba[which[keep]] = paint[keep]
                    else:
                        factor = np.array(material.get("baseColorFactor",[1,1,1,1]),dtype=float)
                        if srgb_factors:
                            rgb = factor[:3]
                            factor[:3] = np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
                        rgba[which[keep]] = np.round(255*factor)
                    if fragments is not None:
                        # glTF base color texture and factor both contribute to alpha.
                        # Keep all intersected faces for an unlit transmission audit.
                        alpha = np.full(len(which), material.get("baseColorFactor",[1,1,1,1])[3], dtype=float)
                        if tex is not None:
                            alpha *= paint[:,3]/255
                        mode = definition.get("alphaMode","OPAQUE")
                        if mode == "MASK":
                            alpha = (alpha >= definition.get("alphaCutoff",.5)).astype(float)
                        elif mode == "OPAQUE":
                            alpha.fill(1)
                        hits = alpha > 0
                        if hits.any():
                            fragments.append((which[hits], z[hits], alpha[hits]))
                    if box_intervals is not None:
                        hit = paint[:,3]>0 if tex is not None else slice(None)
                        rays = which[hit]
                        lo[rays] = np.minimum(lo[rays],z[hit])
                        hi[rays] = np.maximum(hi[rays],z[hit])
                    height[which[keep]] = z[keep]
        walk(root,np.eye(4))
        return height,rgba
    return roots,trace
