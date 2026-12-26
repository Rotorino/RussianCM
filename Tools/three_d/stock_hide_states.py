# CMU14
"""Single-layer material overrides on Bosenmori."""
MATERIAL = 'Objects/Materials/materials.rsi'
RESEARCH = 'CMU14/HunterShip/obj/items/Marine_Research.rsi'
BINDINGS = {
    ('MaterialHideCorgi', MATERIAL, 'cathide'): 'CMU3DMapHideCat',
    ('MaterialHideBear', MATERIAL, 'alienhide'): 'CMU3DMapHideAlien',
    ('MaterialHideBear', RESEARCH, 'chitin'): 'CMU3DMapHideChitin',
}


def selected(owner, saved):
    sprite = saved.get('Sprite', {})
    if not isinstance(sprite,dict) or not isinstance(sprite.get('sprite'),str):
        return None
    layers = sprite.get('layers')
    if (set(sprite) - {'type','sprite','layers'} or not isinstance(layers,list) or len(layers)!=1 or
            not isinstance(layers[0],dict) or set(layers[0]) != {'state'} or
            not isinstance(layers[0]['state'],str)):
        return None
    return BINDINGS.get((owner, sprite.get('sprite'), layers[0]['state']))
