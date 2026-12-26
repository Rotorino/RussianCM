"""Build source-cut botanical volumes; coordinates and colors remain in the RSI pixel grid."""
import math
from PIL import Image

from author_planet_terrain_flora import vec


def cut(image, pixels, rect):
    l,t,r,b = rect
    region = Image.new("RGBA",(r-l,b-t))
    for x,y in pixels:
        region.putpixel((x-l,y-t),image.getpixel((x,y)))
    return region


def botanical(image, offset, uid, pool, components, extent):
    w,h=image.size
    pixels={(x,y) for y in range(h) for x in range(w) if image.getpixel((x,y))[3]}
    loose = "GrassDesert" in uid or "Stick" in uid or "Trunk" in uid
    potted = "Potted" in uid or uid.startswith("RMCFlowerVase")
    cactus = "Cactus" in uid
    tree = "Tree" in uid and not potted
    whole = extent(pixels)
    pieces=[]
    for group in components(pixels):
        l,t,r,b=extent(group)
        if loose:
            # Grass tufts and fallen twigs lie across the ground plane. Split each
            # tuft at its own crown; avoid bridging to a different patch of grass.
            split=max(2,min(8,(b-t+1)//2))
        else:
            # Each band can contain several disconnected boughs. Keep them separate.
            split=max(3,math.ceil((b-t)/(8 if tree else 5)))
        for start in range(t,b,split):
            for branch in components(p for p in group if start<=p[1]<start+split):
                pieces.append((branch,(l,t,r,b)))
    assert 0<len(pieces)<=128,(uid,len(pieces))
    parts=[]
    proof=Image.new("RGBA",(w,h))
    for i,(sample,bounds) in enumerate(pieces,start=1):
        x0,y0,x1,y1=extent(sample)
        l,t,r,b=bounds
        region=cut(image,sample,(x0,y0,x1,y1))
        proof.alpha_composite(region,(x0,y0))
        uid_surface=pool(region)
        left,right=(x0-w/2)/32+offset[0],(x1-w/2)/32+offset[0]
        if loose:
            low=(h/2-y1)/32+offset[1]
            high=(h/2-y0)/32+offset[1]
            # Source footprint is projected from above. Outer blades rise from the
            # common root, with different heights for tips and woody ground litter.
            rise=(.035 if "Grass" in uid else .08)*(1+.7*(b-y0)/max(1,b-t))
            parts.append(dict(label=f"ground {'blades' if 'Grass' in uid else 'wood'} {i}",
                              min=vec((left,low,0)),max=vec((right,high,rise)),color="#FFFFFF",
                              shape="WedgeY",surface=uid_surface,surfaceAxis="XY"))
            continue
        bottom = whole[3]
        z0,z1=(bottom-y1)/32,(bottom-y0)/32
        anchor=(h/2-bottom)/32+offset[1]
        fraction=(bottom-(y0+y1)/2)/max(1,bottom-whole[1])
        width=right-left
        if potted and fraction<.38:
            label="vessel"
            depth=width*.85
        elif cactus:
            label="succulent stem"
            depth=width*.85
        elif tree and fraction<.4:
            label="woody branch"
            depth=width*.80
        else:
            label="crown cluster" if tree else "leaf cluster"
            depth=min((r-l)/32*.65,width*.82)
        # Narrow branches have shallower sections than the central trunk or crown.
        # Variation in section depth preserves exposed crotches seen from oblique views.
        depth=max(.012, depth)
        # A shallow source skin preserves fine branching and the exact front view.
        # The rounded section behind it supplies the depth without stretching its
        # edge texels across an entire bough in oblique views.
        skin = min(.020, depth*.20)
        parts.append(dict(label=f"{label} {i}",min=vec((left,anchor-skin,z0)),
                          max=vec((right,anchor,z1)),color="#FFFFFF",surface=uid_surface,surfaceAxis="XZ"))
        if 2*len(pieces)>128:
            continue
        # Find the largest opaque rectangle in this section. Its enclosed curved
        # solid cannot leak through fork openings or outside the visible source.
        heights=[0]*(x1-x0)
        area,best=0,None
        region_pixels={p for p in sample if image.getpixel(p)[3]==255}
        for py in range(y0,y1):
            for j in range(x1-x0):
                heights[j]=heights[j]+1 if (x0+j,py) in region_pixels else 0
            stack=[]
            for j,height in enumerate(heights+[0]):
                start=j
                while stack and stack[-1][1]>height:
                    start,old=stack.pop()
                    if old*(j-start)>area:
                        area=old*(j-start)
                        best=(x0+start,py+1-old,x0+j,py+1)
                if height and (not stack or stack[-1][1]<height):
                    stack.append((start,height))
        if not best:
            continue
        a,top,c,base=best
        rgb=image.getpixel(((a+c-1)//2,(top+base-1)//2))[:3]
        reach=min(depth*.54,max(.018,(c-a)/32*.62))
        parts.append(dict(label=f"{label} reverse {i}",
            min=vec(((a-w/2)/32+offset[0],anchor-skin*.4,(bottom-base)/32)),
            max=vec(((c-w/2)/32+offset[0],anchor+reach,(bottom-top)/32)),
            color="#"+"".join(f"{v:02X}" for v in rgb),
            shape="CylinderZ" if label in ("vessel","succulent stem","woody branch") else "Ellipsoid"))
    assert proof.tobytes()==image.tobytes() or all(
        proof.getpixel((x,y))==image.getpixel((x,y)) for x,y in pixels)
    return parts
