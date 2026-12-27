"""The printed-panel model follows the original single static layer and live entity tint."""
import math
from sprite_states import vector2


def resolve(instance, model, defaults, record):
    ref = instance['prototype']
    sprite = {**defaults.get('Sprite',{}),**record['components'].get('Sprite',{})}
    flag = model['referencePrototype'].startswith('AU14WallFlag') or ref=='RMCBannerTSE'
    expected = (0,0) if flag else (.5,0 if 'Wallmount' in ref else 1 if ref.startswith('RMCOverheadRoadsign') else .5)
    try:
        offset = vector2(sprite.get('offset',(0,0)))
        supported = (instance['matchKind']=='exact' and 'Sprite' not in record.get('missingComponents',()) and
            sprite.get('sprite','').removeprefix('/Textures/') == model['referenceRsi'].removeprefix('/Textures/') and
            sprite.get('state')==model['referenceState'] and not sprite.get('layers') and
            not sprite.get('postShader') and not sprite.get('postShaders') and not sprite.get('granularLayersRendering') and
            vector2(sprite.get('scale',(1,1)))==(1,1) and float(str(sprite.get('rotation',0)).removesuffix('rad'))==0)
        if offset!=expected:
            supported &= ref in ('AU14WallFlagTWE','AU14WallFlagTWEWorn') and offset in (
                (.46875,.875),(.71875,1.03125),(1,.90625))
            if supported:
                c,s = math.cos(instance['yaw']),math.sin(instance['yaw'])
                instance['materialOffset'] = [c*offset[0]-s*offset[1],s*offset[0]+c*offset[1]]
    except (TypeError,ValueError):
        supported = False
    if not supported:
        instance.update(baseModelId=model['id'],modelId=None,matchKind='unmapped',
                        unsupportedState='Printed mount requires its original static sprite and a known wall offset')
