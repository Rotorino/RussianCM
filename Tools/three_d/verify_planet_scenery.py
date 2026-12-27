"""Headless export, connection, material, and projection checks for the planetary scenery batch."""
import argparse
import json
import math
from pathlib import Path
import struct

import numpy as np
from PIL import Image, ImageDraw
import yaml

import build_models as bm
import inventory
from author_planet_terrain_flora import GLB_STAGE, WALLS, make_wall
from scene import sampled_color

REVIEW=bm.REVIEW/"planet-scenery"

def verify_mineral_faces(model, file, gltf):
    from author_planet_scenery import components, extent
    from planet_placed_glb_check import placed_meshes

    source = bm.resource_file(model["referenceRsi"]) / (model["referenceState"] + ".png")
    pixels = np.array(Image.open(source).convert("RGBA"))
    tint = np.array(list(bytes.fromhex(model["referenceTint"][1:])[:3]), dtype=float)
    pixels[:,:,:3] = np.rint(pixels[:,:,:3] * tint / 255).astype(np.uint8)
    height, width = pixels.shape[:2]
    yy, xx = np.mgrid[:height, :width]
    roots, trace = placed_meshes(file, standalone=True)
    rise = .98 if "stalagmite" in model["referencePrototype"].lower() else .65
    for index, group in enumerate(components(zip(*np.nonzero(pixels[:,:,3].T))), 1):
        label = f"mineral {index} "
        nodes = [i for i in roots[None]["children"] if gltf["nodes"][i]["name"].startswith(label)]
        left, _, _, bottom = extent(group)
        face = next(p for p in model["parts"] if p["label"] == label + "face 0")
        rays = np.column_stack(((xx.ravel()+.5-left)/32+face["min"][0], (bottom-yy.ravel()-.5)*rise/32))
        depth, paint = trace({"children":nodes}, rays, front=True, highest=True, srgb_factors=True)
        mask = np.zeros((height,width),dtype=bool)
        x,y = zip(*group)
        mask[y,x] = True
        assert np.array_equal(np.isfinite(depth).reshape(mask.shape),mask), (model["id"],label)
        assert np.array_equal(paint.reshape(pixels.shape)[mask],pixels[mask]), (model["id"],label)
        # A backing may miss a clear pixel's center but still cover one of its
        # corners. Test the shortest distance to each non-opaque pixel rectangle.
        clear = rays[~(mask & (pixels[:,:,3] == 255)).ravel()]
        for part in model["parts"]:
            if part.get("shape") != "Ellipsoid" or not part["label"].startswith(label):
                continue
            low, high = (np.asarray(part[key])[[0,2]] for key in ("min","max"))
            center = (low + high) / 2
            authored_half = (high-low)/2
            half = np.maximum(authored_half, np.rint(authored_half*2048)/2048)
            # Allow half a native center unit at any saved sub-tile position.
            clearance = np.maximum(np.abs(clear-center) - np.array([1,rise])/64 - .5/1024, 0)
            assert np.all(np.sum((clearance/half)**2,axis=1) > 1), (model["id"],part["label"])

def verify_botanical_silhouettes(models):
    counts = {}
    for suffix in ("RMCFlowersy2", "RMCFloraTreeSnow06", "RMCFloraTreeTyrargoBald01", "CMPottedPlant12",
                   "RMCCactus", "RMCAtmosTree", "PottedPlantBioluminscent", "RMCFlowerVase", "RMCFlowerVaseBlue"):
        model = models["CMU3DPlanet" + suffix]
        if suffix == "RMCCactus":
            state = "cacti_10"
            model = {**model, "referenceState": state, "parts": model["spriteStates"][state]["frames"][0]["parts"]}
        source, _ = bm.reference_frame(model, {})
        width, height = source.size
        left, _, _, bottom = source.getbbox()
        skins = [part for part in model["parts"] if part.get("surface")]
        offset = min(part["min"][0] for part in skins) - (left - width / 2) / 32
        view = dict(yaw=-math.pi/2, pitch=0, pixels_per_unit=32, screen_origin=(width/2-32*offset, bottom))
        background = np.array([23, 33, 43])
        def mask(parts):
            frame = bm.render_model({**model, "parts": parts}, source.size, **view)
            return np.any(np.asarray(frame) != background, axis=2)
        silhouette = mask(model["parts"])
        assert np.array_equal(silhouette, mask(skins)), suffix
        alpha = np.asarray(source)[:, :, 3]
        assert not np.any(silhouette & (alpha < 128)), suffix
        assert not np.any(~silhouette & (alpha == 255)), suffix
        counts[suffix] = int(silhouette.sum())
    return counts


def verify_vase_placements(models):
    from author_planet_terrain_flora import RESOURCES
    from scene import read_map, normalize_tint
    from sprite_states import resolve_scene_pose
    from placement import resolve_placements

    total=shifted=0
    for filename in ('USSBushMultiZ1.yml','BosenmoriBashoMultiZ-1.yml','BosenmoriBashoMultiZ0.yml'):
        path,=(RESOURCES/'Maps').rglob(filename)
        _,records=read_map(path)
        for record in records.values():
            uid=record['prototype']
            if uid not in ('RMCFlowerVase','RMCFlowerVaseBlue'):
                continue
            model=models['CMU3DPlanet'+uid]
            defaults=dict(Sprite=dict(sprite=model['referenceRsi'],state=model['referenceState'],noRot=False))
            sprite=record['components'].get('Sprite',{})
            x,y=map(float,sprite.get('offset','0,0').split(','))
            for yaw,expected in ((0,(x,y)),(math.pi/2,(-y,x))):
                entity=dict(id=1,prototype=uid,matchKind='exact',modelId=model['id'],yaw=yaw,position=[0,0,0])
                assert resolve_scene_pose(entity,model,defaults,record['components'],normalize_tint)
                resolve_placements([entity],[model])
                assert np.allclose(entity.get('renderOffset',[0,0])[:2],expected)
            total+=1
            shifted+=bool(x or y)
    assert (total,shifted)==(8,6)
    return dict(placements=total,savedOffsets=shifted)


def verify(check_images):
    REVIEW.mkdir(parents=True,exist_ok=True)
    models={}
    materials=[]
    for path in sorted(bm.WORLD_SOURCE.glob("planet_*.yml")):
        for row in inventory.load_yaml(path.read_text(encoding="utf8")):
            if row["type"]=="cmu3DModel":
                assert row["id"] not in models
                models[row["id"]]=bm.validate_model(row)
            elif row["type"]=="cmu3DTileMaterial":
                materials.append(row)
    surfaces=bm.surfaces.load_surfaces()
    part_count,frame_count,source_states=0,0,0
    for uid,m in models.items():
        file=GLB_STAGE/(uid+".glb")
        blob=file.read_bytes()
        assert blob==bm.glb_bytes(m),uid
        length=struct.unpack_from("<I",blob,12)[0]
        gltf=json.loads(blob[20:20+length])
        assert gltf["asset"]["version"]=="2.0" and gltf["meshes"]
        if any(p.get("label") == "mineral 1 face 0" for p in m["parts"]):
            verify_mineral_faces(m,file,gltf)
        folder=bm.resource_file(m["referenceRsi"])
        meta=json.loads((folder/"meta.json").read_text(encoding="utf8"))
        state=next(s for s in meta["states"] if s["name"]==m["referenceState"])
        assert (folder/(state["name"]+".png")).is_file() and meta.get("license"),uid
        source_states+=1
        if m.get("directionalModels"):
            for i,ref in enumerate(m["directionalModels"]):
                assert models[ref]["referenceDirection"]==i
        parts=m["parts"]
        for name,s in m.get("spriteStates",{}).items():
            original=next(q for q in meta["states"] if q["name"]==name)
            assert original.get("delays",[[1.]])[0]==s["delays"]
            frame_count+=len(s["frames"])
            parts=parts+[p for frame in s["frames"] for p in frame["parts"]]
        part_count+=len(parts)
        for p in parts:
            low,high=bm.part_bounds(p)
            assert np.isfinite([*low,*high]).all()
            if p.get("surface"):
                assert surfaces[p["surface"]]["file"].is_file()
    art={}
    for wall in WALLS:
        make_wall(wall,art,True)  # compares every crown pixel under all 256 masks
    probes=0
    for m in models.values():
        if not any(p["label"]=="solid geological backing" for p in m["parts"]):
            continue
        sides=m["parts"][4:]
        # A rectangular partition is exhaustive for this axis-aligned core and
        # cladding. Check every interval and included endpoint on X, Y and Z.
        axes=[]
        for i in range(3):
            values=sorted({p[k][i] for p in sides for k in ("min","max")})
            axes.append(sorted({*values,*[(a+b)/2 for a,b in zip(values,values[1:])]}))
        assert axes[0][0]==axes[1][0]==-.5 and axes[0][-1]==axes[1][-1]==.5
        assert axes[2][0]==0 and axes[2][-1]==m["parts"][0]["min"][2]
        for x in axes[0]:
            for y in axes[1]:
                for z in axes[2]:
                    assert any(all(lo<=v<=hi for lo,v,hi in zip(p["min"],(x,y,z),p["max"])) for p in sides),m["id"]
                    probes+=1
    variants=0
    for m in materials:
        img=Image.open(bm.resource_file(m["sourceSprite"])).convert("RGBA")
        expected=[sampled_color(img.crop((x,0,x+32,32))) for x in range(0,img.width,32)]
        assert expected==m["colors"],m["id"]
        variants+=len(expected)
    if check_images:
        showcase=["CMU3DPlanetTerrainShivaBlackIce","CMU3DPlanetTerrainStrataIce","CMU3DPlanetTerrainStrataJungle",
                  "CMU3DPlanetRMCBoulder3","CMU3DPlanetDecorStalagmite1","CMU3DPlanetRMCRockColourable8",
                  "CMU3DPlanetRMCTreeJoshua","CMU3DPlanetRMCFloraTreeSnow02","CMU3DPlanetRMCAlienBush1",
                  "CMU3DPlanetCMPottedPlant25","CMU3DPlanetRMCGrassDesert","CMU3DPlanetRMCCactus"]
        sheet=Image.new("RGB",(720,660),"#17212b")
        draw=ImageDraw.Draw(sheet)
        for i,uid in enumerate(showcase):
            x,y=i%4*180,i//4*220
            sheet.paste(bm.render_model(models[uid],(180,195)),(x,y))
            draw.text((x+4,y+199),uid.removeprefix("CMU3DPlanet"))
        sheet.save(REVIEW/"scenery-samples.png")
    result={"models":len(models),"sourceStatesChecked":source_states,"glbByteMatches":len(models),
            "partRecords":part_count,"animatedFrameRecords":frame_count,"wallMasks":256*len(WALLS),
            "sealedWallPartitionSamples":probes,"newGroundMaterials":len(materials),"groundVariantColours":variants}
    result["matchedBotanicalSilhouettes"] = verify_botanical_silhouettes(models)
    result["flowerVases"] = verify_vase_placements(models)
    for suffix in ("RMCTreeJoshua", "RMCBoulderWide", "RMCBoulderLarge", "RMCBoulderLarge1"):
        model = models["CMU3DPlanet" + suffix]
        assert model["referenceState"] in model["spriteStates"] and "sourceSpriteOffset" in model
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images",action="store_true")
    verify(parser.parse_args().images)
