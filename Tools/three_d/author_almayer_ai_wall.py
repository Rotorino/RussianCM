"""Stage Almayer AI wall corner art for a live four-layer frame owner."""
from hashlib import sha256
import json

from PIL import Image
import yaml

from author_colony_architecture import CORNERS, compose
from author_ship_hulls import box
import build_models as bm
from inventory import Resolver,component_map,load_prototypes
from layout import corner_parts

REFS=('CMWallReinforcedHeavyAlmayerAI','CMWallReinforcedAlmayerAI')
OUTPUT=bm.WORLD_SOURCE/'colony_architecture_ai_wall.yml'
ART=bm.ROOT/'Content.CMU/Resources/Textures/CMU14/ThreeD/AlmayerAIWall'


def main():
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    comps=[component_map(resolver.resolve(ref)) for ref in REFS]
    assert comps[0]['Sprite']==comps[1]['Sprite'] and comps[0]['IconSmooth']==comps[1]['IconSmooth']
    rsi=comps[0]['Sprite']['sprite']
    folder=bm.resource_file(rsi)
    meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
    states={s['name']:s for s in meta['states']}
    timing=states['aiwall0']['delays'][0]
    assert meta['size']=={'x':32,'y':32} and len(timing)==7
    occupied,previous=set(),{}
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        for row in yaml.load(path.read_bytes(),Loader=yaml.CSafeLoader):
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
    slots=iter(i for i in range(15000,20480) if i not in occupied)
    ART.mkdir(parents=True,exist_ok=True)
    ids,images={},{}
    def surface(im):
        uid='CMU3DAICorner'+sha256(bytes(im.size)+im.tobytes()).hexdigest()[:20]
        if uid not in ids:
            im.save(ART/(uid+'.png'))
            ids[uid]=dict(type='cmu3DSurface',id=uid,atlasIndex=previous[uid] if uid in previous else next(slots),
                texture=f'/Textures/CMU14/ThreeD/AlmayerAIWall/{uid}.png')
            images[uid]=im
        return uid
    rects=((16,6,32,32),(0,0,16,6),(16,0,32,6),(0,6,16,32))
    tables=[[] for _ in timing]
    original=[{} for _ in timing]
    for state in range(8):
        name=f'aiwall{state}'
        desc=states[name]
        sheet=Image.open(folder/(name+'.png')).convert('RGBA')
        offset=0
        for d,seq in enumerate(desc.get('delays',[[1]]*4)):
            assert seq==timing or len(seq)==1
            for phase in range(len(timing)):
                index=offset+(phase if len(seq)>1 else 0)
                x,y=index%(sheet.width//32)*32,index//(sheet.width//32)*32
                full=sheet.crop((x,y,x+32,y+32))
                assert full.getbbox()==rects[d]
                original[phase][state,d]=full.crop(rects[d])
                tables[phase].append(surface(original[phase][state,d]))
            offset+=len(seq)
    parts=[]
    for label,d in CORNERS:
        l,t,r,b=rects[d]
        parts.append(box(label+' crown',(l/32-.5,.5-b/32,2.76),(r/32-.5,.5-t/32,2.8),
                         '#FFFFFF',surface=tables[0][d],surfaceAxis='XY'))
    straight=compose(original[0],[1,4,1,4],rects)
    for label,rows,z0,z1,radius in [('sill',(27,32),0,.23,.5),('field',(11,27),.23,2.32,.478),('head',(6,11),2.32,2.76,.5)]:
        band=straight.crop((0,rows[0],32,rows[1]))
        # Use the sampled metal for inferred side courses. Pulsing pixels belong
        # to the source crown; the native source supplies no side elevations.
        rgb=max(band.getcolors(1024))[1][:3]
        parts.append(box(label,(-radius,-radius,z0),(radius,radius,z1),'#%02X%02X%02X'%rgb))
    model=dict(type='cmu3DModel',id='CMU3DAlmayerAnimatedAIWall',label='Almayer AI core wall',status='draft',
        sourcePrototypes=list(REFS),animatedCornerBase=comps[0]['IconSmooth']['base'],
        referencePrototype=REFS[0],referenceRsi=rsi,referenceState='aiwall0',referenceDirection=0,
        sourceDirections=4,cornerSurfaces=tables[0],liquidCornerFrames=tables[1:],liquidFrameDelays=timing,
        parts=parts,description='Four native IconSmooth layers own their independent corner '
        'states and frame positions. The seven portable frames preview synchronised playback. Sides are inferred.')
    for phase,table in enumerate(tables):
        for mask in range(256):
            n,s,e,w,ne,se,sw,nw=[bool(mask&bit) for bit in (1,2,4,8,16,32,64,128)]
            expected=compose(original[phase],[e+2*se+4*s,n+2*ne+4*e,w+2*nw+4*n,s+2*sw+4*w],rects)
            got=Image.new('RGBA',(32,32))
            for part,(_,d) in zip(corner_parts({**model,'cornerSurfaces':table},mask),CORNERS):
                got.alpha_composite(images[part['surface']],rects[d][:2])
            assert got.tobytes()==expected.tobytes()
    OUTPUT.write_text(yaml.safe_dump([model,*ids.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text(f"{rsi}: {meta['license']}. {meta['copyright']}\n",encoding='utf-8')
    print(len(tables)*256,'mask/phase combinations;',len(images),'source crops;',len(REFS),'exact bindings.')


if __name__=='__main__':
    main()
