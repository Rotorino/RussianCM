"""Build the loose floral wreath and the two objects supported by the Bush display."""
import argparse
import json
import math

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_cut_flowers import FLOWERS, regions
from author_planet_terrain_flora import GLB_STAGE, RESOURCES, emit, vec
from planet_placed_glb_check import placed_meshes

WREATH = "ClothingHeadHatFlowerWreath"
WREATH_RSI = "Clothing/Head/Misc/flower-wreath.rsi"
POPPY = "FoodPoppy"
HORIZON = "RMCHorizonFlower"
MEDAL = "RMCMedalBronzeService"
EMERALD = "RMCMedalEmeraldService"


def fit_base(points, support):
    """Rest one side on the floor and the other on the underlying petals."""
    best = None
    for degree in range(360):
        angle = math.radians(degree)
        run = points @ [math.cos(angle), math.sin(angle)]
        run -= run.min()
        if np.any((run < 1e-8) & (support > 0)):
            continue
        slope = np.max(support / np.maximum(run,1e-8))
        bottom = run*slope
        score = bottom.mean()
        if best is None or score < best[0]:
            best = score,bottom
    assert best is not None
    bottom = best[1]
    assert bottom.min()==0 and np.all(bottom >= support-1e-8)
    assert np.any((support>0)&np.isclose(bottom,support))
    return bottom


def appearance(prototype, rsi, hosts=()):
    folder = bm.resource_file(rsi)
    meta = json.loads((folder/"meta.json").read_bytes())
    state = next(s for s in meta["states"] if s["name"]=="icon")
    delays = state.get("delays",[[1.]])[0]
    sheet = np.array(Image.open(folder/"icon.png").convert("RGBA"))
    frames = []
    for index in range(len(delays)):
        ty,tx = divmod(index,sheet.shape[1]//32)
        frames.append(sheet[ty*32:ty*32+32,tx*32:tx*32+32])
    image = frames[0]
    row,column = np.where(image[:,:,3]>0)
    points = np.column_stack(((column-15.5)/32,(15.5-row)/32))
    support = np.zeros(len(row))
    for host,offset in hosts:
        if host == WREATH:
            # The eastern wreath is turned half a revolution on its deck.
            for p in appearance(WREATH,WREATH_RSI)["parts"]:
                low,high = np.array(bm.vector(p["min"])),np.array(bm.vector(p["max"]))
                center = -(low[:2]+high[:2])/2+offset
                hit = (np.abs(points-center)<1/32-1e-7).all(axis=1)
                support[hit] = np.maximum(support[hit],high[2])
            continue
        state = "icon" if host==HORIZON else "produce"
        frame = np.array(Image.open(bm.resource_file(FLOWERS[host])/(state+".png")).convert("RGBA"))
        for _,mask,height,_ in regions(host,frame):
            y,x = np.where(mask)
            host_points = np.column_stack(((x-15.5)/32,(15.5-y)/32))+offset
            # Two painted unit texels overlap whenever their centers are
            # less than one texel apart on both axes.
            overlaps = (np.abs(points[:,None,:]-host_points)<1/32-1e-7).all(axis=2).any(axis=1)
            support[overlaps] = np.maximum(support[overlaps],height)
    bottom = fit_base(points,support) if hosts else support
    parts = []
    for index,(y,x) in enumerate(zip(row,column)):
        rgb = image[y,x,:3]
        if prototype in (MEDAL,EMERALD):
            label,base,relief = ("Folded ribbon",.047,.024) if y<12 else (
                ("Suspension loop",.034,0) if y<15 else ("Struck bronze" if prototype==MEDAL else "Struck medal",.037,.022))
        else:
            leaf = rgb[1]>rgb[0] and rgb[1]>rgb[2]
            label,base,relief = ("Twined leaves",.022,.012) if leaf else ("Flower head",.037,.020)
        height = base+relief*int(rgb.max())/255
        px,py = points[index]
        z = bottom[index]
        parts.append(dict(label=label,min=vec((px-1/64,py-1/64,z)),max=vec((px+1/64,py+1/64,z+height)),
                          color="#"+rgb.tobytes().hex().upper()))
    # Each pair of source texels that shared an edge still has a connected
    # side face after the piece has been seated on the flowers.
    for i,p in enumerate(points):
        for j in np.where(np.isclose(np.abs(points-p).sum(axis=1),1/32))[0]:
            assert bm.vector(parts[i]["max"])[2] > bottom[j]
    name = "CMU3DPlanet"+prototype+("OnFlowers" if hosts else "")
    poses = []
    for frame in frames:
        assert np.array_equal(frame[:,:,3],image[:,:,3])
        poses.append(dict(parts=[{**p,"color":"#"+frame[y,x,:3].tobytes().hex().upper()}
                                 for p,y,x in zip(parts,row,column)]))
    return dict(type="cmu3DModel",id=name,label={MEDAL:"Bronze service medal",EMERALD:"Emerald service medal",WREATH:"Flower wreath"}[prototype],
                status="draft",referencePrototype=prototype,sourcePrototypes=[] if hosts else [prototype],
                referenceRsi=rsi,referenceState="icon",sourceDirections=1,sourceSpriteOffset="0,0",
                placement="surface",useEntityRotation=True,sourceSpriteRotates=True,parts=parts,
                spriteStates={"icon":dict(frames=poses,delays=delays)})


def poppy_on_medal(medal):
    folder = bm.resource_file(FLOWERS[POPPY])
    image = np.asarray(Image.open(folder/"produce.png").convert("RGBA"))
    y,x = np.where(image[:,:,3]>0)
    points = np.column_stack(((x-15.5)/32,(15.5-y)/32))
    support = np.zeros(len(x))
    for part in medal["parts"]:
        lo,hi = np.array(bm.vector(part["min"])),np.array(bm.vector(part["max"]))
        center = (lo[:2]+hi[:2])/2 + [.275446,.084886]
        hit = (np.abs(points-center)<1/32-1e-7).all(axis=1)
        support[hit] = np.maximum(support[hit],hi[2])
    # The east edge rests on the medal while the west edge rests on the
    # deck. Equal-height runs in each column can share one solid.
    run = points[:,0]-points[:,0].min()
    assert not np.any((run==0)&(support>0))
    bottom = run*np.max(support/np.maximum(run,1e-8))
    assert np.all(bottom>=support-1e-8) and np.any((support>0)&np.isclose(bottom,support))
    parts = []
    for label,mask,height,_ in regions(POPPY,image):
        for col in np.unique(x):
            ids = np.where((x==col)&mask[y,x])[0]
            if not len(ids):
                continue
            breaks = (np.diff(y[ids])!=1) | np.any(np.diff(image[y[ids],col],axis=0)!=0,axis=1)
            for stroke in np.split(ids,np.where(breaks)[0]+1):
                first,last = stroke[0],stroke[-1]
                px,top = points[first]
                parts.append(dict(label=label,min=vec((px-1/64,points[last,1]-1/64,bottom[first])),
                                  max=vec((px+1/64,top+1/64,bottom[first]+height)),
                                  color="#"+image[y[first],col,:3].tobytes().hex().upper()))
    return dict(type="cmu3DModel",id="CMU3DPlanetFoodPoppyOnMedal",label="Poppy resting on service medal",
                status="draft",referencePrototype=POPPY,sourcePrototypes=[],referenceRsi=FLOWERS[POPPY],
                referenceState="produce",sourceDirections=1,sourceSpriteOffset="0,0",placement="surface",
                useEntityRotation=True,sourceSpriteRotates=True,parts=parts,
                spriteStates={"produce":dict(frames=[dict(parts=parts)],delays=[1.])})


def main(check):
    loose = appearance(WREATH,WREATH_RSI)
    wreath = appearance(WREATH,WREATH_RSI,[(POPPY,(-.292684,.193258))])
    medal_rsi = "_RMC14/Objects/Medals/bronze.rsi"
    medal = appearance(MEDAL,medal_rsi,[(HORIZON,(-.185668,.264558)),(POPPY,(.338428,.114197))])
    emerald_rsi = "_RMC14/Objects/Medals/emerald.rsi"
    emerald = appearance(EMERALD,emerald_rsi)
    emerald_on_wreath = appearance(EMERALD,emerald_rsi,[(WREATH,(-.114858,.269268))])
    path = bm.WORLD_SOURCE/"planet_flower_wreath.yml"
    emit(path,yaml.safe_dump([loose,wreath,medal,emerald,emerald_on_wreath,poppy_on_medal(emerald_on_wreath)],sort_keys=False).encode(),check)
    meta = json.loads((bm.resource_file(WREATH_RSI)/"meta.json").read_bytes())
    emit(RESOURCES/"Textures/CMU14/ThreeD/PlanetCutFlowers/LICENSE-wreath.txt",
         f"{WREATH_RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    meta = json.loads((bm.resource_file(emerald_rsi)/"meta.json").read_bytes())
    emit(RESOURCES/"Textures/CMU14/ThreeD/PlanetCutFlowers/LICENSE-emerald-medal.txt",
         f"{emerald_rsi} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    for model in bm.load_models(path):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
        if check and model["referencePrototype"] == EMERALD:
            sheet = np.asarray(Image.open(bm.resource_file(emerald_rsi)/"icon.png").convert("RGBA"))
            delays = model["spriteStates"]["icon"]["delays"]
            yy,xx = np.indices((32,32))
            centers = np.column_stack(((xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32))
            for index in range(len(delays)+1):
                left = 32*(index % len(delays))
                expected = sheet[:,left:left+32].reshape(-1,4)
                roots,trace = placed_meshes(GLB_STAGE/(model["id"]+".glb"), standalone=True,
                                            animation="icon",seconds=sum(delays[:index])+.001)
                height,color = trace(roots[None],centers,highest=True,srgb_factors=True)
                assert np.array_equal(np.isfinite(height),expected[:,3]>0)
                assert np.array_equal(color,expected), (model["id"],index)
        print(model["id"],len(model["parts"]),"parts")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
