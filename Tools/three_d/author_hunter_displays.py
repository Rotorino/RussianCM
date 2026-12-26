"""CMU14 - model the saved Hunter display items on the three ship decks and Charon."""
import copy
import hashlib
import json
from pathlib import Path

import yaml
from PIL import Image

from author_portable_items import partition
from surfaces import png_bytes

HERE = Path(__file__).resolve().parent
FIRST = 62633



def relief(state,x,y,rim,core):
    if state == 'Normal_Hellhound_Sleeping':
        if y < 45:
            return 'Dorsal spines',.29
        if x < 19:
            return ('Snout',.12) if y >= 52 else ('Ear',.17)
        if x < 28:
            return ('Resting foreleg',.095) if y >= 58 else ('Head',.28)
        if x >= 45 or y >= 61:
            return 'Hind paw',.10
        if y < 50:
            return 'Back ridge',.37
        return ('Flank',.255) if rim else ('Torso',.34)
    if state == 'ashtray_bork_gl':
        return 'Glass fragment', .013
    if state == 'bucket':
        if y <= 14:
            return 'Lip', .24
        return ('Foot', .12) if y >= 21 else ('Pail',.20)
    if state == 'soapsyndie':
        return ('Edge', .05) if rim else ('Bar',.08)
    if state in ('general_helmet','mercenary_heavy_helmet'):
        return ('Rim',.11) if rim else (('Crown',.24) if core else ('Shell',.195))
    if state in ('ancient_shield_temple','disc'):
        return ('Rim',.038) if rim else (('Raised boss',.108) if core else ('Plate',.065))
    if state == 'rmc_grenade_fire':
        return ('Cap',.044) if y <= 11 else (('Body',.069) if y<20 else ('Base',.046))
    if state == 'whip':
        return ('Coil', .027) if x<20 or y<16 else ('Handle',.061)
    if state in ('g_deagle','pkd_double','plasma_ebony','m4a345_s'):
        return ('Grip',.076) if y>=18 else (('Edge',.042) if rim else ('Housing',.091))
    if state in ('predscythe','duelling_hatchet','duelling_club','war_axe','d2_breacher','glaive'):
        if x+y<18 or (y<14 and state not in ('duelling_hatchet','duelling_club')):
            return ('Bevel',.043) if rim else ('Head',.091)
        return 'Haft',.051
    if state in ('staff','combistick','spearhunter','spike'):
        return ('Point',.026) if y<9 else (('Shaft',.043) if rim else ('Collar',.059))
    if y>=20:
        return 'Hilt',.056
    return ('Edge',.019) if rim else ('Blade',.034)


def parts(image,state,tint,surface):
    w,h = image.size
    mask = {(x,y) for y in range(h) for x in range(w) if image.getpixel((x,y))[3]}
    def edge(x,y):
        return any(p not in mask for p in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)))
    def center(x,y):
        return all((x+i,y+j) in mask for i,j in ((3,0),(-3,0),(0,3),(0,-3)))
    grid = {(x,y):relief(state,x,y,edge(x,y),center(x,y)) for x,y in mask}
    rows = list(partition(grid))
    cols = [(y,x,b,r,value) for x,y,r,b,value in partition({(y,x):v for (x,y),v in grid.items()})]
    pieces = []
    for l,t,r,b,(label,z) in min((rows,cols),key=len):
        for x in range(l,r,32):
            for y in range(t,b,32):
                end, bottom = min(r,x+32), min(b,y+32)
                crop = image.crop((x,y,end,bottom))
                solid = crop.getcolors(1)
                if solid and solid[0][1][3] == 255 and tint.upper() == '#FFFFFF':
                    style = dict(color='#%02X%02X%02X' % solid[0][1][:3])
                else:
                    style = dict(color=tint,surface=surface(crop),surfaceAxis='XY')
                pieces.append(dict(label=label,min=vec((x-w/2)/32,(h/2-bottom)/32,0),
                    max=vec((end-w/2)/32,(h/2-y)/32,z),**style))
    if not 1 <= len(pieces) <= 128:
        raise ValueError((state,len(pieces)))
    return pieces


def vec(*nums):
    return ','.join(format(n,'.8g') for n in nums)


def build(project, output):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/HunterDisplays'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = image.size, image.tobytes()
        if key not in seen:
            slot = FIRST + len(textures)
            alpha = image.getchannel('A').getextrema()[0] < 255
            prefix = 'CMU3DPortableAlpha' if alpha else 'CMU3DHunterDisplayArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    for owner, record in json.loads((HERE/'hunter_displays.json').read_bytes()).items():
        folder = project / record['folder']
        for file, digest in record['hashes'].items():
            if hashlib.sha256((folder/file).read_bytes()).hexdigest() != digest:
                raise ValueError((owner,file))
        meta = json.loads((folder/'meta.json').read_bytes())
        state = record['state']
        source = next(s for s in meta['states'] if s['name'] == state)
        directions = source.get('directions',1)
        if 'delays' in source or directions not in (1,4):
            raise ValueError(source)
        w,h = meta['size']['x'],meta['size']['y']
        frame = Image.open(folder/(state+'.png')).convert('RGBA').crop((0,0,w,h))
        geometry = parts(frame,state,record['tint'],surface)
        # The whip shares a south-facing wall display with the shield. Hang it in front.
        if state == 'whip' and owner.endswith('OffsetNeg3x32'):
            for part in geometry:
                x,y,_ = map(float,part['min'].split(','))
                u,v,z = map(float,part['max'].split(','))
                part.update(min=vec(x,-.584-z,1.5+y),max=vec(u,-.584,1.5+v))
                if 'surface' in part:
                    part['surfaceAxis'] = 'XZ'
        offset = record['offset']
        pivot = vec(*(round(float(x)*32)/32 for x in offset.split(',')))
        pinned = record['pinned']
        model = dict(type='cmu3DModel',id='CMU3DDeckDisplay'+owner,label=record['label'],status='draft',
                     sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=record['rsi'],
                     referenceState=state,sourceDirections=directions,
                     referenceTint=record['tint'],sourceSpriteOffset=offset,groundOffset=pivot,
                     parts=geometry,spriteStates={state:dict(frames=[dict(parts=copy.deepcopy(geometry))],delays=[1])},
                     description='Artwork, tint and pivot from the saved display. Relief inferred. See SOURCES_HUNTER_DISPLAYS.md.')
        if pinned:
            model.update(referenceDirection=0,sourcePinnedFacing=True)
        else:
            model.update(sourceSpriteRotates=True,useEntityRotation=True,rotateGroundOffset=True)
        models.append(model)
    if FIRST + len(textures) > 65536:
        raise ValueError('Surface index limit')
    for name, data in [('cmu_hunter_displays', models), ('cmu_hunter_displays_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    root = HERE.parents[1]
    build(root, root)
