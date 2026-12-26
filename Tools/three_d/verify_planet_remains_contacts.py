"""Compare the stock draw layers with the ash and parasite contact sites in both placed GLBs."""
from functools import lru_cache
import json
from pathlib import Path
from tempfile import gettempdir

import numpy as np
from PIL import Image

from build_models import resource_file
from planet_placed_glb_check import placed_meshes
from verify_planet_ground_remains import OUT, original


def vector(value):
    return np.array(list(map(float,value.strip("<>()").split(","))))


@lru_cache
def frame(rsi, state, direction):
    path = resource_file(rsi.removeprefix("/Textures/"))
    meta = json.loads((path/"meta.json").read_bytes())
    width,height = meta["size"]["x"],meta["size"]["y"]
    layer = next(item for item in meta["states"] if item["name"] == state)
    assert "delays" not in layer and width == height == 32
    basis = 0 if layer.get("directions",1) == 1 else ("South","North","East","West").index(direction)
    with Image.open(path/(state+".png")) as src:
        row,col = divmod(basis,src.width//width)
        return np.array(src.crop((col*width,row*height,(col+1)*width,(row+1)*height)).convert("RGBA"))


def source_alpha(row, points):
    assert row["entityYaw"] == row["rotation"] == 0 and row["visible"]
    pivot = vector(row["position"]) + vector(row["offset"])
    transmission = np.ones(len(points))
    for layer in row["layers"]:
        if not layer["Visible"]:
            continue
        assert layer["frame"] == 0
        img = frame(layer["rsi"],layer["state"],layer["dir"])
        local = points-pivot-vector(layer["offset"])
        x,y = np.floor(16+32*local*[1,-1]).astype(int).T
        valid = (x>=0)&(x<32)&(y>=0)&(y<32)
        tint = int(row["tint"][-2:],16)/255 * int(layer["color"][-2:],16)/255
        transmission[valid] *= 1-tint*img[y[valid],x[valid],3]/255
    return 1-transmission


def audit():
    stock_dir = Path(gettempdir())/"cmu-ground-contact-stock"
    sites = json.loads((OUT/"vertical-contacts.json").read_bytes())
    result = []
    for name in ("LV624MultiZ0","ShivasSnowballMultiZ0"):
        stock = {r["saved"]:r for r in json.loads((stock_dir/(name+".json")).read_bytes())}
        targets = [r for r in sites if r["map"]==name and r["possibleVerticalContacts"]]
        for whole in (False,True):
            roots,trace = placed_meshes(OUT/f"{name}-{whole}.glb")
            for site in targets:
                uid = site["uid"]
                row,item = stock[uid],roots[uid]
                y,x = np.where(original(row["proto"])[:,:,3])
                # Sub-pixel jitter avoids shared triangle edges in optical-depth sums.
                rays = np.c_[(x-15.5)/32+.00000031,(y-15.5)/32+.00000019]
                points = vector(row["position"])+rays*[1,-1]
                target_top,_ = trace(item,rays,highest=True)
                target_oblique,_ = trace(item,rays,oblique=True)
                report = dict(map=name,whole=whole,uid=uid,painted=len(x))
                if uid == 21394:
                    for peer in (7872,22149):
                        other = stock[peer]
                        source = source_alpha(other,points)>0
                        dx,dy,dz = np.subtract(item["translation"],roots[peer]["translation"])
                        depth,_ = trace(roots[peer],rays+[dx,dz-dy],oblique=True)
                        cover = depth-dy-dz > target_oblique+.00001
                        target_first = (row["DrawDepth"],row["RenderOrder"],-vector(row["position"])[1],row["clientUid"]) < (
                            other["DrawDepth"],other["RenderOrder"],-vector(other["position"])[1],other["clientUid"])
                        expected = source & target_first
                        report[other["proto"]] = dict(sourceOverlap=int(source.sum()),peerDrawnAfter=bool(target_first),
                            expectedCover=int(expected.sum()),actualCover=int(cover.sum()),
                            excess=int((cover&~expected).sum()),missing=int((expected&~cover).sum()))
                else:
                    expected = np.ones(len(x))
                    transmission = np.ones(len(x))
                    faces = np.zeros(len(x),int)
                    for peer,other in stock.items():
                        if other["proto"] != "RMCFoamedAluminiumMetal":
                            continue
                        assert other["DrawDepth"] > row["DrawDepth"]
                        dx,dy,dz = np.subtract(item["translation"],roots[peer]["translation"])
                        if max(abs(dx),abs(dz)) > 2:
                            continue
                        expected *= 1-source_alpha(other,points)
                        fragments = []
                        trace(roots[peer],rays+[dx,dz],highest=True,fragments=fragments)
                        for indices,depth,alpha in fragments:
                            nearer = depth > target_top[indices]+dy+.00001
                            hit = indices[nearer]
                            transmission[hit] *= 1-alpha[nearer]
                            faces[hit] += 1
                    visible = np.isfinite(target_top)
                    report.update(topPainted=int(visible.sum()),stockOverlaps=int((expected<1).sum()),
                        comparable=int(visible.sum()),differentTransmission=int((np.abs(transmission[visible]-expected[visible])>1/255).sum()),
                        stockMeanTransmission=float(expected[visible].mean()),glbMeanTransmission=float(transmission[visible].mean()),
                        maxFoamFaces=int(faces[visible].max()))
                result.append(report)
    assert len(result)==24
    (OUT/"source-contact-order.json").write_text(json.dumps(result,indent=2))
    for row in result:
        if not row["whole"]:
            print(row)


if __name__ == "__main__":
    audit()
