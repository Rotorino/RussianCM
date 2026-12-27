"""Build placed platform edges and end caps from opposing cardinal sprite frames."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image, ImageOps
import yaml

import build_models as bm
from author_colony_glazing import color_blocks
from inventory import Resolver, component_map, load_prototypes

ROOT = bm.ROOT
OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_platforms.yml'
TEXTURES = ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonyPlatforms'
NOTE = ROOT / 'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_COLONY_PLATFORMS.md'
# Narrow step-lip prototypes are platform borders too. Round frame corners and
# broken edge debris use different footprints and are handled separately.
STRAIGHT = ('RMCPlatformKutjevo', 'CMUPlatformLamentRock', 'RMCPlatformHybrisa', 'RMCPlatformShivaRock',
            'RMCPlatformStrataTwo', 'RMCPlatformHybrisaStone', 'RMCPlatformShiva', 'RMCPlatformAlmayer',
            'RMCPlatformKutjevoStairRight', 'RMCPlatformKutjevoStairLeft', 'RMCPlatformStrataStairAlt',
            'RMCPlatformSandstoneStairRight', 'RMCPlatformSandstoneStairLeft')
CORNER = ('RMCPlatformKutjevoCornerSmall', 'RMCPlatformStrataCornerSmall', 'RMCPlatformSandstoneCornerSmall',
          'CMUPlatformLamentRockCornerSmall', 'RMCPlatformShivaRockCornerSmall', 'RMCPlatformHybrisaCornerSmall',
          'RMCPlatformHybrisaStoneCornerSmall', 'RMCPlatformAlmayerCorner', 'RMCPlatformShivaCornerSmall')
IRREGULAR = ('RMCPlatformKutjevoSMRound','RMCPlatformHybrisaEdgeBroken','RMCPlatformHybrisa3Broken')


def opaque_rects(image):
    mask = Image.new('RGBA',image.size,'white')
    mask.putalpha(image.getchannel('A').point(lambda a: 255 if a else 0))
    projected = Image.new('RGBA',image.size)
    for l,t,r,b,_ in color_blocks(mask):
        crop = image.crop((l,t,r,b))
        projected.paste(crop,(l,t))
        yield l,t,r,b,crop
    assert projected.getchannel('A').tobytes() == image.getchannel('A').tobytes()
    back = Image.new('RGBA',image.size,'black')
    assert Image.alpha_composite(back,image).tobytes() == Image.alpha_composite(back,projected).tobytes()


def main():
    kinds, _, _ = load_prototypes(ROOT,include_art=False)
    resolver = Resolver(kinds['entity'])
    occupied, previous, bound_elsewhere = set(), {}, set()
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        text=path.read_text(encoding='utf-8-sig')
        if 'atlasIndex:' not in text and 'Platform' not in text:
            continue
        for row in yaml.load(text,Loader=yaml.CSafeLoader):
            if path != OUTPUT and row['type'] == 'cmu3DModel':
                bound_elsewhere.update(row.get('sourcePrototypes', []))
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
    slots=iter(i for i in range(18000,20480) if i not in occupied)
    surfaces={}
    TEXTURES.mkdir(parents=True,exist_ok=True)

    def surface(im):
        digest=sha256(bytes(im.size)+im.tobytes()).hexdigest()[:20]
        uid='CMU3DPlatformEdgeArt'+digest
        if uid not in surfaces:
            im.save(TEXTURES/(uid+'.png'))
            surfaces[uid]=dict(type='cmu3DSurface',id=uid,atlasIndex=previous[uid] if uid in previous else next(slots),
                               texture=f'/Textures/CMU14/ThreeD/ColonyPlatforms/{uid}.png')
        return uid

    groups=defaultdict(list)
    for key in [*STRAIGHT,*CORNER,*IRREGULAR]:
        if key in bound_elsewhere:
            continue
        c=component_map(resolver.resolve(key))
        s=c['Sprite']
        assert 'layers' not in s
        groups[s['sprite'],s['state'],s.get('color','#FFFFFF'),key in CORNER].append(key)
    models,rows,credits=[],[],set()
    for (rsi,state,tint,corner),refs in groups.items():
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        desc=next(e for e in meta['states'] if e['name']==state)
        assert desc.get('directions')==4 and 'delays' not in desc and meta['size']=={'x':32,'y':32}
        sheet=Image.open(folder/(state+'.png')).convert('RGBA')
        assert sheet.size==(64,64)
        south=sheet.crop((0,0,32,32))
        north=sheet.crop((32,0,64,32))
        assert all(sheet.crop((x,y,x+32,y+32)).getbbox() for y in (0,32) for x in (0,32))
        # For a south-facing edge the S frame exposes just the cap and the N
        # frame the fascia. For a NW corner those roles are reversed.
        cap=north.transpose(Image.Transpose.ROTATE_180) if corner else south
        elevation=south if corner else ImageOps.mirror(north)
        l,t,r,b=cap.getbbox()
        depth=b-t
        irregular=refs[0] in IRREGULAR
        assert (t==0 if corner else b==32) and (depth<=10 or irregular)
        front_end=elevation.getbbox()[3]
        lip=.045
        ymin,ymax=.5-b/32,.5-t/32
        parts=[]
        def box(name,low,high,crop,axis):
            v=lambda coords:', '.join(f'{x:.7f}' for x in coords)
            parts.append(dict(label=name,min=v(low),max=v(high),color=tint,surface=surface(crop),surfaceAxis=axis))
        if irregular:
            for xl,yt,xr,yb,crop in opaque_rects(cap):
                # The returned U-shaped sill has the same 8px rise as the
                # straight Kutjevo sill. Torn plating follows the remaining
                # height of the opposite painted fascia at this interval.
                strip=elevation.crop((xl,0,xr,32)).getbbox()
                height=.25 if refs[0]==IRREGULAR[0] else max(1,strip[3]-strip[1]-depth)/32 if strip else lip
                box(f'edge {xl}.{yt}',(xl/32-.5,.5-yb/32,0),(xr/32-.5,.5-yt/32,height+lip),crop,'XY')
        else:
            assert depth<front_end
            height=(front_end-depth)/32
            face=elevation.crop((0,depth,32,front_end))
            for xl,zt,xr,zb,crop in opaque_rects(face):
                box(f'fascia {xl}.{zt}',(xl/32-.5,ymin,height-zb/32),
                    (xr/32-.5,ymax,height-zt/32),crop,'XZ')
            for xl,yt,xr,yb,crop in opaque_rects(cap):
                box(f'cap {xl}.{yt}',(xl/32-.5,.5-yb/32,height),
                    (xr/32-.5,.5-yt/32,height+lip),crop,'XY')
        models.append(dict(type='cmu3DModel',id='CMU3DColonyPlatform'+refs[0],label=state.replace('_',' '),
            status='draft',sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=rsi,referenceState=state,
            referenceTint=tint,bakedSpriteTint=tint,sourceDirections=4,parts=parts,
            description='Source cap and fascia taken from opposite cardinal views. Alpha cutouts retain the feet '
                        'and gaps. Height follows the exposed sprite rows. See SOURCES_COLONY_PLATFORMS.md.'))
        rows.append(f"| `{rsi}` | `{state}` | {tint} | {', '.join(refs)} |")
        credits.add(meta['license']+'. '+meta['copyright'])
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(OUTPUT):
        assert bm.glb_bytes(model)[:4]==b'glTF'
    text=('# Platform edges and end caps\n\nThe four-direction source sprites project a horizontal cap and '
          'an exposed vertical fascia. Their opaque runs form physical sections at the south edge or northwest '
          'corner. The returned Kutjevo sill retains its U-shaped footprint. Broken metal follows the original '
          'fragment outlines and fascia heights.\n\n| World RSI | State | Tint | Exact prototypes |\n| --- | --- | --- | --- |\n'
          +'\n'.join(rows)+'\n\n## Original credits\n\n'+'\n\n'.join(sorted(credits))+'\n')
    NOTE.write_text(text,encoding='utf-8')
    (TEXTURES/'LICENSE.txt').write_text('\n\n'.join(sorted(credits))+'\n',encoding='utf-8')
    print(f'{len(models)} platform assemblies, {sum(len(m["sourcePrototypes"]) for m in models)} bindings, {len(surfaces)} surfaces.')


if __name__=='__main__':
    main()
