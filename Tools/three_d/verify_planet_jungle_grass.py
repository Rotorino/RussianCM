from PIL import Image
import numpy as np
from planet_placed_glb_check import placed_meshes
from author_planet_jungle_grass import RSI
import build_models as bm
from pathlib import Path

y,x=np.mgrid[:32,:32]
rays=np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))


def source(proto, turn):
    kind = "sides" if "Sides" in proto else "corner" if "Corner" in proto else ""
    frame = (0,2,1,3)[turn] if kind else 0
    image = Image.open(bm.resource_file(RSI)/("tallgrass"+("_"+kind if kind else "")+".png"))
    a,b = 32*(frame%2),32*(frame//2)
    rgba = np.array(image.convert("RGBA").crop((a,b,a+32,b+32)))
    if not kind:
        rgba = np.rot90(rgba, turn)
    return np.rint(rgba.reshape(-1,4) * (np.array([100,170,110,255])/255)).astype(np.uint8)


def diff(trace,node,ref):
    h,paint=trace(node,rays,highest=True,srgb_factors=True)
    return int(np.sum(np.any(paint!=ref,axis=1)&((paint[:,3]>0)|(ref[:,3]>0))))


if __name__=="__main__":
    from author_planet_terrain_flora import GLB_STAGE
    for proto in ["RMCGrassTallJungle","RMCGrassTallSidesJungle","RMCGrassTallCornerJungle"]:
        for turn in range(4 if "Sides" in proto or "Corner" in proto else 1):
            base = "CMU3DTallJungleGrass"+("Side" if "Sides" in proto else "Corner" if "Corner" in proto else "")
            name = base+str((0,2,1,3)[turn] or "")
            roots,trace=placed_meshes((GLB_STAGE or bm.OUTPUT)/(name+".glb"),standalone=True)
            errors=diff(trace,roots[None],source(proto,turn))
            print(name,errors)
            assert not errors
