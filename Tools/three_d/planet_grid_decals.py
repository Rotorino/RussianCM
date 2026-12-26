"""Resolve the first source frame used by DecalOverlay, including inherited decal prototypes."""
import json
import math
from collections import defaultdict
from functools import lru_cache
from urllib.parse import quote

from PIL import Image
import inventory


# CMU14 - an upright frame can extend far into a crop from an off-screen center.
def decal_intersects(x, y, size, angle, region, snap=False):
    if region is None:
        return True
    w, h = size
    c, s = abs(math.cos(angle)), abs(math.sin(angle))
    dx, dy = (w*c+h*s)/64, (h*c+w*s)/64
    if snap:
        # The viewer can turn after the scene is loaded.
        dx = dy = max(dx, dy)
    return (x+dx > region[0]+1e-8 and x-dx < region[2]-1e-8 and
            y+dy > region[1]+1e-8 and y-dy < region[3]-1e-8)


def indexed_decals(components):
    """Yield source data, position, native (chunk X, chunk Y, id), and original saved id."""
    used=defaultdict(set)
    def entry(data,pos,uid,chunk=None,legacy=False):
        saved=int(uid)
        if chunk is None:
            chunk=tuple(math.floor(float(v)/16) for v in pos.split(","))
        else:
            chunk=tuple(int(v) for v in str(chunk).split(","))
        index=saved
        if legacy:
            seen=used[chunk]
            if saved>65279 or saved in seen:
                index=next(i for i in range(65280) if i not in seen)
            seen.add(index)
        return data,pos,[*chunk,index],saved

    grid=components.get("DecalGrid",{}).get("chunkCollection",{})
    version=grid.get("version",1)
    if version==2:
        for group in grid["nodes"]:
            for uid,pos in group["decals"].items():
                yield entry(group["node"],pos,uid,legacy=True)
    elif version==3:
        for group in grid["nodes"]:
            for uid,data in group["decals"].items():
                yield entry(data,data.get("coordinates","0,0"),uid,group["chunk"])
    elif version==1:
        for chunk in grid.values():
            if isinstance(chunk,dict):
                for uid,data in chunk.items():
                    yield entry(data,data.get("coordinates","0,0"),uid,legacy=True)
    else:
        raise ValueError(f"Unsupported DecalGrid version {version}")
    chunk=components.get("DecalChunk",{}).get("decals") or {}
    origin=components.get("ChunkEntity",{}).get("chunk")
    if "version" in chunk:
        if chunk["version"]!=1:
            raise ValueError(f"Unsupported DecalChunk version {chunk['version']}")
        for group in chunk["nodes"]:
            for uid,pos in group["decals"].items():
                yield entry(group["node"],pos,uid,origin)
    else:
        for uid,data in chunk.items():
            yield entry(data,data.get("coordinates","0,0"),uid,origin)


def source_definitions(kinds):
    resolver=inventory.Resolver(kinds.get("decal",{}))
    definitions={}
    for uid, declaration in kinds.get("decal",{}).items():
        if declaration.get("abstract"):
            continue
        decal=resolver.resolve(uid)
        definitions[uid]={"sprite":decal.get("sprite"),"snapCardinals":bool(decal.get("snapCardinals"))}
    return definitions


@lru_cache(maxsize=256)
def rsi_size(folder):
    size=json.loads((folder/"meta.json").read_text(encoding="utf8"))["size"]
    return [size["x"],size["y"]]


def appearance(root,definition):
    sprite=definition["sprite"]
    if isinstance(sprite,str):
        path=inventory.texture_reference(sprite)
        source=inventory.resource_path(root,path)
        if not source:
            return None
        with Image.open(source) as image:
            size=list(image.size)
    elif isinstance(sprite,dict) and sprite.get("sprite") and sprite.get("state") is not None:
        path=inventory.texture_reference(sprite["sprite"])
        folder=inventory.resource_path(root,path)
        state=str(sprite["state"])
        if not folder or not (folder/(state+".png")).is_file():
            return None
        size=rsi_size(folder)
        path+="/"+state+".png"
    else:
        return None
    return {"size":size,"textureUrl":"/resources"+quote(path,safe="/"),"snapCardinals":definition["snapCardinals"]}
