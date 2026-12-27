"""Replay the Fort McNeil stain stack against its two source frames and both portable mesh layouts."""
import argparse
import json
from io import BytesIO
from pathlib import Path
import struct

from PIL import Image


def source_frames(root):
    folder = root/"Resources/Textures/_RMC14/Structures/hybrisa_props_decals.rsi"
    lower = Image.open(folder/"wall_blood_1.png").convert("RGBA").crop((64,0,128,96))
    upper = Image.open(folder/"wall_blood_2.png").convert("RGBA").crop((0,0,64,96))
    overlap = [(x,y) for y in range(96) for x in range(64)
               if lower.getpixel((x,y))[3] and upper.getpixel((x,y))[3]]
    different = [p for p in overlap if lower.getpixel(p)!=upper.getpixel(p)]
    assert len(overlap)==35 and len(different)==6
    return lower,upper,overlap,different


def native_replay(root, order, basis, render, native_srgb):
    assert order == [10873,10981], order
    lower,upper,shared,different = source_frames(root)
    # Native DrawEntity writes premultiplied color to its sprite cell. A single
    # composed source plane supplies an independent reference through the same GPU.
    def plane(image, slot):
        # Clyde blends source textures in linear light into Rgba8Srgb. The
        # emulated path uses a linear RGBA8 attachment for the intermediate.
        def channel(value, alpha):
            s = value / 255
            linear = (s/12.92 if s <= .04045 else ((s+.055)/1.055)**2.4) * alpha/255
            if native_srgb:
                linear = linear*12.92 if linear <= .0031308 else 1.055*linear**(1/2.4)-.055
            return round(linear*255)
        cell = Image.new("RGBA",(128,128))
        paint = Image.new("RGBA",image.size)
        paint.putdata([(channel(r,a),channel(g,a),channel(b,a),a) for r,g,b,a in image.getdata()])
        cell.paste(paint,(32,16))
        return dict(x=4,y=4,z=0,width=4,height=4,tilt=-1.570796327,emissive=-1.25,
                    rgbaPixels=cell.tobytes(),slot=slot)
    samples = [dict(name=f'{x},{y}',pixel=[32+x,111-y],cpuBoxIndex=-1,greenRange=[0,255]) for x,y in shared]
    def pixels(layers):
        return [s["rgba"] for s in render(dict(basis,width=128,height=128,spriteCell=128,
            spriteAtlasSrgb=native_srgb,origin=[4,4,2],forward=[0,0,-1],right=[1,0,0],up=[0,1,0],tanHalfFov=1,
            billboard=plane(layers[0],0),additionalBillboards=[plane(im,i+1) for i,im in enumerate(layers[1:])],
            samples=samples))["samples"]]
    expected = pixels([Image.alpha_composite(lower,upper)])
    frames = {10873:lower,10981:upper}
    got = pixels([frames[uid] for uid in order])
    # Separate per-layer RGBA8 premultiplication can round a fractional channel once per layer.
    max_delta = max(abs(v-w) for a,b in zip(got,expected) for v,w in zip(a,b))
    assert max_delta <= 1
    assert all(got[shared.index(p)] == expected[shared.index(p)] for p in different), [
        (p,got[shared.index(p)], expected[shared.index(p)]) for p in different]
    assert all(got[shared.index(p)][0] > 80 for p in different)
    # These six source samples vary in alpha only. Distinct paint proves the
    # regression detects reversing the two layers, even when their asset colors agree.
    tinted=Image.new("RGBA",upper.size,(0,0,92,255))
    tinted.putalpha(upper.getchannel("A"))
    assert pixels([lower,tinted]) != pixels([tinted,lower])
    return dict(order=order,intersections=len(shared),differentPaint=len(different),maxChannelDelta=max_delta,
                sixRgba=[got[shared.index(p)] for p in different],sixMatches=True,tintedControlDistinguishesOrder=True)


def portable(path, source, overlaps):
    data = path.read_bytes()
    size, = struct.unpack_from("<I",data,12)
    doc = json.loads(data[20:20+size])
    binary = data[28+size:]
    roots = {n.get("extras",{}).get("savedUid"):n for n in doc["nodes"]}
    lower,upper = roots[10873], roots[10981]
    assert not lower.get("children") and "mesh" not in lower
    assert upper["extras"]["stainSources"] == [10873,10981]
    node = doc["nodes"][upper["children"][0]] if upper.get("children") else upper
    primitive, = doc["meshes"][node["mesh"]]["primitives"]
    assert doc["accessors"][primitive["indices"]]["count"] == 6
    material = doc["materials"][primitive["material"]]
    assert material["alphaMode"] == "BLEND"
    tex = material["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    image = doc["images"][doc["textures"][tex]["source"]]
    view = doc["bufferViews"][image["bufferView"]]
    actual = Image.open(BytesIO(binary[view["byteOffset"]:view["byteOffset"]+view["byteLength"]])).convert("RGBA")
    assert actual.tobytes() == source.tobytes()
    def accessor(index):
        a = doc["accessors"][index]
        v = doc["bufferViews"][a["bufferView"]]
        fmt = "<" + {"SCALAR":"","VEC2":"2","VEC3":"3"}[a["type"]] + {5123:"H",5125:"I",5126:"f"}[a["componentType"]]
        start = v.get("byteOffset",0) + a.get("byteOffset",0)
        stride = v.get("byteStride",struct.calcsize(fmt))
        return [struct.unpack_from(fmt,binary,start+i*stride) for i in range(a["count"])]
    positions = accessor(primitive["attributes"]["POSITION"])
    uvs = accessor(primitive["attributes"]["TEXCOORD_0"])
    indices = [i for i, in accessor(primitive["indices"])]
    assert upper["translation"] == [87.5,0,-53.5] and upper["rotation"] == [0,0,0,1]
    scale = node.get("scale",[1,1,1])
    offset = node.get("translation",[0,0,0]) if node is not upper else [0,0,0]
    vertices = [tuple(v*s+d for v,s,d in zip(p,scale,offset)) for p in positions]
    for x,y in overlaps:
        px,pz = (x+.5-32)/32,(y+.5-48)/32
        hits = []
        for i in range(0,len(indices),3):
            ids=indices[i:i+3]
            a,b,c=(vertices[j] for j in ids)
            bx,bz,cx,cz=b[0]-a[0],b[2]-a[2],c[0]-a[0],c[2]-a[2]
            det=bx*cz-cx*bz
            if abs(det)<1e-12:
                continue
            u=((px-a[0])*cz-(pz-a[2])*cx)/det
            v=(bx*(pz-a[2])-bz*(px-a[0]))/det
            weights=[1-u-v,u,v]
            if min(weights)<-1e-7:
                continue
            assert all(abs(vertices[j][1]-.012)<1e-6 for j in ids)
            tu,tv=(sum(w*uvs[j][k] for w,j in zip(weights,ids)) for k in range(2))
            hits.append(actual.getpixel((int(tu*actual.width),int(tv*actual.height))))
        assert hits and all(color == source.getpixel((x,y)) for color in hits), (x,y,hits)
    print(path.name, "one blended top face, both saved UIDs, 35 geometry/UV rays and all 6144 source pixels matched")


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("glbs",nargs=2,type=Path)
    lower,upper,shared,changed=source_frames(Path(__file__).resolve().parents[2])
    composed=Image.alpha_composite(lower,upper)
    for path in args.parse_args().glbs:
        portable(path,composed,shared)
    print("Six differing source texels:",[(p,composed.getpixel(p)) for p in changed])
