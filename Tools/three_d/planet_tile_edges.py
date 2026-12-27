"""Compose original Clyde tile edges in grid axes, ahead of the viewer's world transform."""
import base64
from collections import defaultdict
from functools import lru_cache
from io import BytesIO

from PIL import Image

import inventory

DIRECTIONS = {(0,-1):("South",0), (1,-1):("SouthEast",0), (1,0):("East",1), (1,1):("NorthEast",1),
              (0,1):("North",2), (-1,1):("NorthWest",2), (-1,0):("West",3), (-1,-1):("SouthWest",3)}
ROTATIONS = (None,Image.Transpose.ROTATE_90,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_270)


def edge_layers(cells,palette):
    layers=defaultdict(list)
    for (x,y), tile in cells.items():
        definition=palette[str(tile["palette"])]
        edges=definition.get("edgeSprites") or {}
        priority=definition.get("edgeSpritePriority") or 0
        if not edges:
            continue
        for (dx,dy),(direction,turn) in DIRECTIONS.items():
            path=edges.get(direction)
            if not path:
                continue
            dest=(x+dx,y+dy)
            target=cells.get(dest)
            target_priority=(palette[str(target["palette"])].get("edgeSpritePriority") or 0) if target else 0
            if priority > target_priority:
                # Clyde visits neighbors of the destination in X-major then Y-major order.
                layers[dest].append((-dx,-dy,path,turn))
    return {cell:tuple((path,turn) for _,_,path,turn in sorted(items)) for cell,items in layers.items()}


def tiles_with_edges(decoded,palette,chunk_size=16):
    if not any(p.get("edgeSprites") for p in palette.values()):
        yield from decoded
        return
    decoded=list(decoded)
    cells={(t["x"],t["y"]):t for t in decoded if str(t["palette"]) in palette}
    layers=edge_layers(cells,palette)
    for tile in decoded:
        edge=layers.pop((tile["x"],tile["y"]),None)
        yield {**tile,"edgeLayers":edge} if edge else tile
    if not layers:
        return
    # Saved indices are local to the map. An absent chunk always has Tile.Empty.
    empty = next((key for key, entry in palette.items()
                  if entry.get("prototype") == "Space" and "edgeComposition" not in entry), None)
    if empty is None:
        empty = "empty"
        palette[empty] = {"prototype": "Space", "sprite": None}
    for (x,y),edges in layers.items():
        # Each populated chunk draws its one-cell border when the receiving
        # chunk is absent. At a corner up to three chunks draw the same stack.
        owners = {((x+dx)//chunk_size, (y+dy)//chunk_size)
                  for dx,dy in DIRECTIONS if (x+dx,y+dy) in cells}
        yield dict(x=x,y=y,palette=empty,variant=0,flags=0,rotationMirroring=0,
                   edgeLayers=edges*max(1,len(owners)))


def assign_material(tile,palette,cache):
    edges=tile.get("edgeLayers")
    if not edges:
        return
    base=palette[str(tile["palette"])]
    if not base.get("sprite"):
        tile["edgeOnly"] = True
    flags=tile["rotationMirroring"] if base.get("allowRotationMirror") else 0
    key=(tile["palette"],tile["variant"],flags,edges)
    if key not in cache:
        material=f"edge-{len(cache)}"
        cache[key]=material
        palette[material]={**base,"edgeComposition":dict(sprite=base.get("sprite"),variant=tile["variant"],
                            rotation=flags, overlays=edges), "variants":1,"allowRotationMirror":False}
    tile.update(palette=cache[key],rotationMirroring=0,variant=0)
    del tile["edgeLayers"]


@lru_cache(maxsize=256)
def source(root,path):
    file=inventory.resource_path(root,inventory.texture_reference(path))
    with Image.open(file) as image:
        return image.convert("RGBA")


def compose(root,spec):
    if spec["sprite"]:
        x=32*spec["variant"]
        image=source(root,spec["sprite"]).crop((x,0,x+32,32))
        rotation=ROTATIONS[spec["rotation"]%4]
        if rotation is not None:
            image=image.transpose(rotation)
        if spec["rotation"]>=4:
            image=image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    else:
        image=Image.new("RGBA",(32,32))
    for path,turn in spec["overlays"]:
        overlay=source(root,path)
        assert overlay.size==(32,32),path
        image.alpha_composite(overlay.transpose(ROTATIONS[turn]) if turn else overlay)
    return image


def data_url(image):
    encoded=BytesIO()
    image.save(encoded,format="PNG")
    return "data:image/png;base64,"+base64.b64encode(encoded.getvalue()).decode()
