"""Bake the stock ordered decal pass into transparent GLB quads for a fixed reference view."""
from collections import defaultdict
from functools import lru_cache
from io import BytesIO
import math
# CMU14 - include incident plant light on saved grid decals.
import numpy as np
import zlib
# CMU14 prior: from planet_decal_light import transformed_light
from planet_decal_light import rotate_decal, transformed_light
from urllib.parse import unquote

from PIL import Image, ImageChops, ImageColor
from inventory import resource_path


def bake_decals(selected, sources, root):
    planes=defaultdict(list)
    for entity in selected:
        if entity["modelId"] not in sources or "decalCoordinates" not in entity:
            continue
        z=entity["position"][2]+entity.get("renderOffset",(0,0,0))[2]
        planes[entity["decalGrid"],entity.get("level"),z].append(entity)

    @lru_cache(maxsize=512)
    def pixels(url,size,tint):
        path=resource_path(root,unquote(url.removeprefix("/resources")))
        with Image.open(path) as sheet:
            frame=sheet.crop((0,0,*size)).convert("RGBA")
        return ImageChops.multiply(frame,Image.new("RGBA",size,ImageColor.getcolor(tint,"RGBA")))

    output=[]
    for (_,_,z),entities in planes.items():
        layers=[]
        resolution=32
        for e in sorted(entities,key=lambda e:(e["decalZIndex"],*e["decalIndex"])):
            art=sources[e["modelId"]]
            w,h=art["size"]
            x,y=e["decalCoordinates"]
            yaw=e["decalOwnerYaw"]
            angle=e["yaw"]-yaw
            if art["snapCardinals"]:
                angle-=math.floor(yaw/(math.pi/2)+.5)*(math.pi/2)
            if any(abs(v-round(v))>1e-5 for v in (x*32,y*32,angle/(math.pi/2))):
                resolution=128
            layers.append((e,art,x+w/64,y+h/64,angle))
        # Work in original grid coordinates so grid rotation never resamples the common pixel lattice.
        block=8*resolution
        chunks=defaultdict(list)
        for e,art,x,y,angle in layers:
            frame=pixels(art["textureUrl"],tuple(art["size"]),e["decalTint"])
            if resolution!=32:
                frame=frame.resize((frame.width*4,frame.height*4),Image.Resampling.NEAREST)
            # CMU14 - include incident plant light on saved grid decals.
            # CMU14 - measure saved centers in image axes before rounding the paste location.
            offset = (0, 0)
            degrees = 0
            if abs(angle)>1e-7:
                turns = angle/(math.pi/2)
                degrees = round(turns)*90 if abs(turns-round(turns))<1e-5 else math.degrees(angle)
                # CMU14 prior: frame=frame.rotate(degrees,expand=True,resample=Image.Resampling.NEAREST)
                # CMU14 prior: frame=rotate_decal(frame, degrees, e)
                if degrees % 90 and not e.get("decalMarker"):
                    offset = (x*resolution - round(x*resolution), -y*resolution - round(-y*resolution))
                frame = rotate_decal(frame, degrees, e, offset)
            # CMU14 - include incident plant light on saved grid decals.
            # CMU14 prior: light = transformed_light(e, resolution//32, degrees)
            light = transformed_light(e, resolution//32, degrees, offset)
            # CMU14 - use the same rounded center for sampling and placement.
            # At half a pixel, rounding after subtracting an odd radius flips the tie.
            # CMU14 prior: left=round(x*resolution-frame.width/2)
            # CMU14 prior: top=round(-y*resolution-frame.height/2)
            if offset != (0, 0):
                left = round(x*resolution) - frame.width//2
                top = round(-y*resolution) - frame.height//2
            else:
                left = round(x*resolution-frame.width/2)
                top = round(-y*resolution-frame.height/2)
            for bx in range(left//block,(left+frame.width-1)//block+1):
                for by in range(top//block,(top+frame.height-1)//block+1):
                    ox,oy=bx*block,by*block
                    x0,y0=max(left,ox),max(top,oy)
                    x1,y1=min(left+frame.width,ox+block),min(top+frame.height,oy+block)
                    piece=frame.crop((x0-left,y0-top,x1-left,y1-top))
                    if not piece.getchannel("A").getbbox():
                        continue
                    # CMU14 - include incident plant light on saved grid decals.
                    # CMU14 prior: chunks[bx,by].append((piece,x0-ox,y0-oy,e.get("sceneKey",e["id"])))
                    field = None if light is None else light[y0-top:y1-top, x0-left:x1-left]
                    chunks[bx,by].append((piece,x0-ox,y0-oy,e.get("sceneKey",e["id"]),field))
        e,_,x,y,_=layers[0]
        yaw=e["decalOwnerYaw"]
        c,s=math.cos(yaw),math.sin(yaw)
        for bx,by in list(chunks):
            image=Image.new("RGBA",(block,block))
            ids=[]
            # CMU14 - include incident plant light on saved grid decals.
            # CMU14 prior: for piece,px,py,uid in chunks.pop((bx,by)):
            incident = None
            for piece,px,py,uid,field in chunks.pop((bx,by)):
                if field is not None:
                    if incident is None:
                        incident = np.zeros((block, block, 3), dtype=np.float32)
                    target = incident[py:py+piece.height, px:px+piece.width]
                    # Overlapping paint shares one light field. Never add the same lamp twice.
                    np.maximum(target, field, out=target)
                image.alpha_composite(piece,(px,py))
                ids.append(uid)
            bounds=image.getchannel("A").getbbox()
            l,t,r,b=bounds
            dx=8*bx+(l+r)/(2*resolution)-x
            dy=-8*by-(t+b)/(2*resolution)-y
            # Keep large map exports bounded while preserving lossless pixels for embedding.
            encoded=BytesIO()
            image.crop(bounds).save(encoded,format="PNG")
            output.append(dict(png=encoded.getvalue(),ids=ids,yaw=yaw,level=e.get("level"),
                position=[e["position"][0]+c*dx-s*dy,e["position"][1]+s*dx+c*dy,z],
                size=[(r-l)/resolution,(b-t)/resolution]))
            # CMU14 - include incident plant light on saved grid decals.
            if incident is not None and incident[t:b,l:r].any():
                # Preserve the bounded memory of the original PNG batch list.
                output[-1]['incident'] = zlib.compress(incident[t:b,l:r].tobytes(), level=1)
    return output
