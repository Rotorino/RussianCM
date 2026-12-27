"""Appearance binding for the ice-colony roll saved on a plasteel stack."""
RSI = 'CMU14/HunterShip/obj/structures/props/ice_colony/props.rsi'
PREFIX = 'CMU3DMapKevlonRoll'


def selected(instance, saved):
    sprite = saved.get('Sprite',{})
    return (instance.get('modelId')=='CMU3DMapCrateSheetPlasteel' and instance.get('matchKind')=='exact' and
            instance['prototype']=='CMSheetPlasteel1' and sprite.get('sprite','').removeprefix('/Textures/')==RSI and
            sprite.get('layers')==[{'state':'kevlon_roll'}] and not sprite.get('enableOverrideDir'))
