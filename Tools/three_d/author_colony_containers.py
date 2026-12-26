"""Build the remaining placed industrial container sections from their original artwork."""
from hashlib import sha256
from copy import deepcopy
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_container_sections import large_section, medical_section, box, vec
from author_colony_platforms import opaque_rects
from inventory import Resolver, component_map, load_prototypes

OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_containers.yml'
ART = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonyContainers'


class Artwork:
    def __init__(self):
        self.entries = {}
        previous = {}
        occupied = set()
        self.bound = set()
        for path in bm.WORLD_SOURCE.glob('*.yml'):
            text = path.read_text(encoding='utf-8-sig')
            if 'atlasIndex:' not in text and 'Container' not in text:
                continue
            for row in yaml.load(text, Loader=yaml.CSafeLoader):
                if row['type'] == 'cmu3DSurface':
                    occupied.add(row['atlasIndex'])
                    if path == OUTPUT:
                        previous[row['id']] = row['atlasIndex']
                if path != OUTPUT:
                    self.bound.update(row.get('sourcePrototypes', []))
        self.previous = previous
        self.free = iter(i for i in range(12000, 16000) if i not in occupied)

    def crop(self, state, image, role, rect):
        crop = image.crop(rect)
        assert crop.getbbox(), (state, role)
        uid = 'CMU3DColonyContainerArt' + sha256(bytes(crop.size) + crop.tobytes()).hexdigest()[:20]
        if uid not in self.entries:
            path = ART / (uid + '.png')
            crop.save(path)
            assert Image.open(path).convert('RGBA').tobytes() == crop.tobytes()
            self.entries[uid] = dict(type='cmu3DSurface', id=uid,
                                     atlasIndex=self.previous[uid] if uid in self.previous else next(self.free),
                                     texture=f'/Textures/CMU14/ThreeD/ColonyContainers/{uid}.png')
        return uid


def compact_section(state, image, pool, top, split, bottom, back):
    parts = []
    height = (bottom - split) / 20
    for l,t,r,b,_ in opaque_rects(image.crop((0,split,32,bottom))):
        art = pool.crop(state,image,'front',(l,split+t,r,split+b))
        box(parts,'cargo panel','#FFFFFF',(l/32-.5,-.495,height-b/20),(r/32-.5,back,height-t/20),
            surface=art,surfaceAxis='XZ')
    for l,t,r,b,_ in opaque_rects(image.crop((0,top,32,split))):
        art = pool.crop(state,image,'lid',(l,top+t,r,top+b))
        y = lambda row: back - (back+.495)*row/(split-top)
        box(parts,'painted lid','#FFFFFF',(l/32-.5,y(b),height),(r/32-.5,y(t),height+.035),
            surface=art,surfaceAxis='XY')
    return parts


def main():
    ART.mkdir(parents=True,exist_ok=True)
    pool = Artwork()
    kinds, _, _ = load_prototypes(bm.ROOT, include_art=False)
    resolver = Resolver(kinds['entity'])
    placed = set()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(v.decode() for v in re.findall(rb'(?m)^- proto: (\w*Container\w*)\s*$',path.read_bytes()))
    models, credits = [], set()
    for uid in sorted(placed-pool.bound):
        if uid not in kinds['entity']:
            continue
        proto = resolver.resolve(uid)
        if not {'RMCContainerBase','AU14ContainerBase'}.intersection(proto['_ancestors']):
            continue
        c = component_map(proto)
        s = c['Sprite']
        if set(s) != {'type','sprite','state','offset'} or s['offset'].replace(' ','') != '0,0.5':
            continue
        rsi, state = s['sprite'], s['state']
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        if {'name': state} not in meta['states']:
            continue
        image = Image.open(folder/(state+'.png')).convert('RGBA')
        if image.size != (32,64):
            continue
        l,top,r,bottom = image.getbbox()
        bounds = c['Fixtures']['fixtures']['fix1']['shape']['bounds']
        back = float(bounds.split(',')[3])
        if (top,bottom) in ((2,62),(4,64)) and .45 <= back <= 1.5:
            side = 'Left' if l else 'Right' if r<32 else 'Middle'
            shifted = Image.new('RGBA',image.size)
            shifted.paste(image,(0,2-top))
            assert shifted.getchannel('A').histogram() == image.getchannel('A').histogram()
            parts = large_section(side,state,shifted,pool)
            if back != 1.5:
                for part in parts:
                    for key in ('min','max'):
                        part[key][1] = -.5+(part[key][1]+.5)*(back+.5)/2
        elif state in ('emptymedicalleft','medicalright'):
            parts = medical_section(uid,state,image,pool)
        elif top == 22 and bottom in (61,62) and .45 <= back <= 1.5:
            parts = compact_section(state,image,pool,top,42,bottom,back)
        else:
            continue
        for p in parts:
            p['min'],p['max'] = vec(p['min']),vec(p['max'])
        models.append(dict(type='cmu3DModel',id='CMU3DColony'+uid, label=uid+' freight section',status='draft',
            sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=rsi,referenceState=state,
            sourceSpriteOffset='0, 0.5',sourceSpriteRotates=True,useEntityRotation=True,
            sourceDirections=1,placement='floor',groundOffset='0, 0',parts=parts,
            spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
            description='Painted roof and front panels cover the original section footprint. Joined edges continue '
                        'to the tile boundary. Rear panels, height and rib depths are inferred.'))
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*pool.entries.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n\n'.join(sorted(credits))+'\n',encoding='utf-8')
    for m in bm.load_models(OUTPUT):
        assert bm.glb_bytes(m)[:4] == b'glTF'
    print(f'{len(models)} freight sections, {len(pool.entries)} original panel crops.')


if __name__ == '__main__':
    main()
