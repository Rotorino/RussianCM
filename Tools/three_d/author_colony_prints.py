"""CMU14 - model the stock paper and the overhead advertising panels."""
import hashlib
import json
from pathlib import Path

import yaml
from PIL import Image

from surfaces import png_bytes

HERE = Path(__file__).resolve().parent
FIRST = 62594


def box(label, low, high, color, **kwargs):
    def vector(numbers):
        return ','.join(format(v,'.8g') for v in numbers)
    return dict(label=label, min=vector(low), max=vector(high), color=color, **kwargs)


def build(project, output):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/ColonyPrints'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = image.size, image.tobytes()
        if key not in seen:
            slot = FIRST + len(textures)
            alpha = image.getchannel('A').getextrema()[0] < 255
            prefix = 'CMU3DPortableAlpha' if alpha else 'CMU3DColonyPrintArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    for owner, record in json.loads((HERE/'colony_prints.json').read_bytes()).items():
        folder = project / record['folder']
        for file, digest in record['hashes'].items():
            if hashlib.sha256((folder/file).read_bytes()).hexdigest() != digest:
                raise ValueError((owner,file))
        meta = json.loads((folder/'meta.json').read_bytes())
        state = record['state']
        if next(s for s in meta['states'] if s['name']==state) != {'name':state}:
            raise ValueError('Expected a single static layer')
        image = Image.open(folder/(state+'.png')).convert('RGBA')
        board = owner.startswith('RMCOverheadBillboard')
        mounted = 'Wallmount' in owner
        if image.size != ((64,32) if board else (32,32)):
            raise ValueError(image.size)
        left, top, right, bottom = image.getbbox()
        # All three canvases have their horizontal pivot 16 pixels from the left.
        ceiling = (2.72 if mounted else 2.84 if owner == 'RMCOverheadBillboard4H' else 2.82) if board else 1.9+(16-top)/32
        front = (-.56 if mounted else -.29) if board else -.511
        rear = (-.501 if mounted else -.24) if board else -.501
        depth = .008 if board else .002
        def corner(x, y, distance):
            return (x-16)/32, distance, ceiling+(top-y)/32
        parts = []
        # The backing follows the opaque rectangle. Retain even the nearly transparent
        # border samples in the front layer without an opaque halo behind them.
        alpha = image.getchannel('A').point(lambda a: 255 if a == 255 else 0)
        x0, y0, x1, y1 = alpha.getbbox()
        if alpha.crop((x0,y0,x1,y1)).getextrema() != (255,255):
            raise ValueError('Backing needs a new silhouette for ' + owner)
        if board:
            for start,end,label,inset,color in (
                    (y0,y0+2,'Top rail',0,'#46515C'),
                    (y0+2,y1-2,'Case',.009,'#292E36'),
                    (y1-2,y1,'Bottom rail',0,'#46515C')):
                parts.append(box(label,corner(x0,end,front+depth),corner(x1,start,rear-inset),color))
        else:
            parts.append(box('Paper',corner(x0,y1,front+depth),corner(x1,y0,rear),'#B8AD95'))
        for col in range(left,right,32):
            end = min(col+32,right)
            face = image.crop((col,top,end,bottom))
            parts.append(box('Print '+str(col-left),corner(col,bottom,front),
                             corner(end,top,front+depth),'#FFFFFF',surface=surface(face),surfaceAxis='XZ'))
        uid = ('CMU3DPrinted' if board else 'CMU3DColonyPaper') + owner
        model = dict(type='cmu3DModel',id=uid,status='draft',label=record['label'],
                     referencePrototype=owner,sourcePrototypes=[owner],
                     referenceRsi=record['rsi'],referenceState=state,sourceDirections=1,
                     useEntityRotation=True,parts=parts,
                     description='Original artwork. Height and thickness inferred. See SOURCES_COLONY_PRINTS.md.')
        if mounted or not board:
            model['wallMounted'] = True
        if not board:
            model.update(wallPaper=True,fitInsideWall=True,backWallMountTargets=record['walls'])
        models.append(model)
    if FIRST + len(textures) > 65536:
        raise ValueError('Surface index limit')
    for name, data in [('cmu_colony_prints', models), ('cmu_colony_prints_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    root = HERE.parents[1]
    build(root, root)
