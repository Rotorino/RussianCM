"""Compare the two exported wall-stain regions against original map transforms and RSI texels."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import struct

from PIL import Image

import build_models as bm
from author_planet_wall_stains import ART, OUTPUT, RSI, STATES
from author_planet_terrain_flora import RESOURCES
from inventory import load_yaml
from scene import radians, read_map
from layout import vector


def pose(record):
    transform = record["components"]["Transform"]
    return (transform["parent"], *map(float, transform.get("pos", "0,0").split(",")),
            radians(transform.get("rot", 0)))


def portable(path, expected):
    data = path.read_bytes()
    size, = struct.unpack_from("<I", data, 12)
    doc = json.loads(data[20:20+size])
    binary = data[28+size:]
    roots = {n.get("extras",{}).get("savedUid"):n for n in doc["nodes"]}
    for uid, fragments in expected.items():
        children = roots[uid]["children"]
        assert len(children) == len(fragments)
        for index, part in zip(children,fragments):
            node = doc["nodes"][index]
            prim, = doc["meshes"][node["mesh"]]["primitives"]
            assert doc["accessors"][prim["indices"]]["count"] == 6
            mat = doc["materials"][prim["material"]]
            assert mat["alphaMode"] == "BLEND" and part["surface"] in mat["name"]
            assert math.isclose(node["translation"][1], (part["min"][2]+part["max"][2])/2, abs_tol=1e-6)
            acc = doc["accessors"][prim["attributes"]["TEXCOORD_0"]]
            view = doc["bufferViews"][acc["bufferView"]]
            uv = list(struct.iter_unpack("<ff", binary[view["byteOffset"]:view["byteOffset"]+view["byteLength"]]))
            u,v = zip(*uv)
            assert all(math.isclose(a,b,abs_tol=1e-6) for a,b in zip(
                [min(u),min(v),max(u),max(v)],part["stainUV"]))
    print("Portable GLB retained both stain roots, crown and floor heights, texture bounds and blended materials")


def check(files, glb=None):
    models = {row["id"]: row for row in load_yaml(OUTPUT.read_text())}
    patches = {row["id"]: RESOURCES / row["texture"].lstrip("/") for row in load_yaml(ART.read_text())}
    result = {}
    projected = {}
    for file in files:
        scene = json.loads(file.read_text(encoding="utf8"))
        path = bm.ROOT / scene["map"]["path"]
        _, records = read_map(path)
        walls = [pose(r) for r in records.values() if r["prototype"] in
                 ("RMCWallCorsatReinforced", "RMCWallCorsat", "RMCWallStrataReinforced",
                  "RMCWindowCorsatReinforced", "RMCWindowStrataReinforced")]
        for entity in scene["instances"]:
            uid = entity["id"]
            if entity["prototype"] not in STATES:
                continue
            grid, x, y, yaw = pose(records[uid])
            assert entity["outdoorPresentation"] == "saved blood stain" and entity["matchKind"] == "exact"
            state = STATES[entity["prototype"]]
            sheet = Image.open(bm.resource_file(RSI) / (state + ".png")).convert("RGBA")
            count = 1 if state == "wallblood_floorblood" else 4
            direction = (0, 2, 1, 3)[round(yaw/(math.pi/2)) % 4] if count == 4 else 0
            angle = yaw if count == 1 else 0
            assert math.isclose(entity["renderYaw"], angle, abs_tol=1e-7)
            model = models[entity["modelId"]]
            assert model["referenceState"] == state and model["referenceDirection"] == direction
            col, row = direction % (sheet.width//64), direction // (sheet.width//64)
            source = sheet.crop((col*64, row*96, (col+1)*64, (row+1)*96))
            restored = Image.new("RGBA", source.size)
            for part in model["parts"]:
                l, b, _ = map(float, part["min"].split(","))
                r, t, _ = map(float, part["max"].split(","))
                patch = Image.open(patches[part["surface"]]).convert("RGBA")
                assert (round((r-l)*32), round((t-b)*32)) == patch.size
                restored.paste(patch, (round(l*32+32), round(48-t*32)))
            assert restored.convert("RGBa").tobytes() == source.convert("RGBa").tobytes()
            near = [(u,v) for g,u,v,_ in walls if g == grid and abs(x-u)<3 and abs(y-v)<3]
            if uid in (18038,18041):
                projected[uid] = scene["geometryVariants"][entity["geometryKey"]]
            fragments = [(vector(p["min"]),vector(p["max"]),p.get("stainUV",[0,0,1,1]),
                          Image.open(patches[p["surface"]]).convert("RGBA"))
                         for p in scene["geometryVariants"].get(entity.get("geometryKey"), model["parts"])]
            samples = Counter()
            for j in range(96):
                for i in range(64):
                    if not source.getpixel((i,j))[3]:
                        continue
                    dx, dy = (i+.5-32)/32, (48-j-.5)/32
                    px = x + dx*math.cos(angle) - dy*math.sin(angle)
                    py = y + dx*math.sin(angle) + dy*math.cos(angle)
                    on_wall = any(abs(px-u)<.5 and abs(py-v)<.5 for u,v in near)
                    samples["wall" if on_wall else "floor"] += 1
                    (lo,hi,(u0,v0,u1,v1),texture), = [p for p in fragments
                        if p[0][0]<=dx<p[1][0] and p[0][1]<=dy<p[1][1]]
                    assert math.isclose(hi[2], 2.812 if on_wall else .012, abs_tol=.0001), (uid,i,j,hi[2])
                    u = u0+(u1-u0)*(dx-lo[0])/(hi[0]-lo[0])
                    v = v0+(v1-v0)*(hi[1]-dy)/(hi[1]-lo[1])
                    assert texture.getpixel((int(32*u),int(32*v))) == source.getpixel((i,j)), (uid,i,j)
            result[uid] = samples["wall"], samples["floor"]
    expected = {18038:(215,1),18039:(0,768),18040:(0,768),18041:(8,760),
                10872:(0,152),10873:(0,152),10874:(0,152),10981:(0,216)}
    assert result == expected, result
    if glb:
        portable(glb, projected)
    print("8 saved source footprints verified;", sum(a for a,b in result.values()),
          "texels intersect wall cells,", sum(b for a,b in result.values()), "off wall")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenes", type=Path, nargs=2, help="Corsat and Fort McNeil stain region scene exports")
    parser.add_argument("--glb", type=Path, help="Portable Corsat region around both reinforced wall stains")
    options = parser.parse_args()
    check(options.scenes, options.glb)
