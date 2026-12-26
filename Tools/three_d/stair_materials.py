"""Select the source RSI strips for the existing fitted stair geometry."""
from functools import lru_cache
import math
import surfaces
import yaml


@lru_cache(maxsize=1)
def stair_skins(source):
    paths = [source / name for name in ('colony_architecture_curve_treads.yml','colony_architecture_mohawk_lower_ramp.yml')]
    return {row['id']:row for path in paths if path.is_file()
            for row in yaml.load(path.read_bytes(),Loader=getattr(yaml, 'CSafeLoader', yaml.SafeLoader))
            if row['type']=='cmu3DStairSkin'}


def paint_stair(entity, parts):
    skin = stair_skins(surfaces.SOURCE).get('CMU3DCurve'+entity.get('prototype', ''))
    sprite = entity['zStair'].get('sourceSprite')
    if not skin or len(parts)!=12 or not sprite:
        return
    rotating=skin.get('rotatingSingleFrame',False)
    if rotating:
        layers=sprite.get('layers',[])
        if len(layers)!=1 or layers[0].get('visible',True) is not True or sprite.get('noRot') or sprite.get('snapCardinals'):
            return
        state=layers[0].get('state')
    else:
        if sprite.get('layers'):
            return
        state=sprite.get('state')
    if (sprite.get('sprite')!=skin['referenceRsi'] or state!=skin['referenceState'] or
            sprite.get('enableOverrideDir') or sprite.get('rotation') or
            sprite.get('postShader') or sprite.get('visible', True) is not True):
        return
    def vector(value):
        return tuple(map(float,value.split(',') if isinstance(value,str) else value))
    if vector(sprite.get('offset','0,0'))!=vector(skin['sourceOffset']) or vector(sprite.get('scale','1,1'))!=(1,1):
        return
    from scene import normalize_tint
    tint = normalize_tint(sprite.get('color','#FFFFFF'))
    yaw=entity['yaw']-(entity['zStair'].get('gridYaw',0) if rotating else 0)
    facing = math.floor(yaw/(math.pi/2)+.5)%4
    axis = 'x' if parts[0]['max'][0]-parts[0]['min'][0]<.5 else 'y'
    key=f'{(0,2,1,3)[facing]}{axis}'
    tiles = skin['strips'][key]
    for part, surface in zip(parts, tiles, strict=True):
        part.update(surface=surface,surfaceAxis='XY',color=tint)
    empty=skin.get('emptyStrips',{}).get(key,0)
    if empty:
        parts[:]=[part for i,part in enumerate(parts) if not empty & (1<<i)]
