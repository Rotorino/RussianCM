"""CMU14. Ground items with a verified startup pose. Live state comes from SpriteComponent."""
NAIL = 'WeaponNailgun'
TRAP = 'CMUYautjaHuntingTrap'
PACK = 'RMCExplosivePlastic'
BOTTLE = 'RMCGrenadeMolotov'
PREFIX = 'CMU3DLoose'
SOURCES = {
    NAIL: ('CMU14/Weapons/SMGs/nailgun_old.rsi', ['icon', 'base']),
    TRAP: ('CMU14/Yautja/yautja_items.rsi', ['yauttrap0', 'yauttrap1', 'yauttrapgrass', 'yauttrapdirt']),
    PACK: ('_RMC14/Objects/Weapons/Explosives/plastic_explosives.rsi', ['icon', 'active']),
    BOTTLE: ('_RMC14/Objects/Weapons/Grenades/molotov.rsi', ['icon', 'primed']),
}


def startup(model, defaults, saved):
    owner = model.get('referencePrototype')
    if owner not in SOURCES or model['id'] != PREFIX + owner:
        return None, 'Ground appearance requires its original owner'
    rsi, states = SOURCES[owner]
    if (model.get('referenceRsi') != rsi or model.get('referenceState') != states[0] or
            set(model.get('spriteStates', {})) != set(states) or 'Appearance' not in defaults or
            {'RandomSprite', 'ItemCounter', 'Stack', 'RandomSpriteSpawner'}.intersection(defaults)):
        return None, 'Unexpected source or visual selection'
    allowed = {'Transform', 'MetaData'}
    sprite = dict(type='Sprite', drawdepth='Items', sprite=rsi, noRot=False)
    if owner == NAIL:
        allowed.update(('UseDelay', 'RMCWeaponAccuracy', 'CMULastHolder'))
        sprite['layers'] = [dict(state='base', map=['enum.GunVisualLayers.Base']),
                            dict(state='mag-0', map=['enum.GunVisualLayers.Mag'])]
        mag = defaults.get('ItemSlots', {}).get('slots', {}).get('gun_magazine', {})
        if (defaults.get('MagazineVisuals') != dict(type='MagazineVisuals', magState='mag', steps=1,
                                                   zeroVisible=True) or
                mag.get('startingItem') != 'RMCMagazineSMGNailgun' or 'MagazineAmmoProvider' not in defaults or
                'ChamberMagazineAmmoProvider' in defaults or 'GenericVisualizer' in defaults):
            return None, 'Unknown nailgun overlay'
    else:
        if owner == TRAP:
            trap = defaults.get('YautjaTrap')
            if not trap or trap.get('armed') or trap.get('camouflaged'):
                return None, 'Unknown trap startup appearance'
            sprite['layers'] = [dict(state=states[0], map=['base'])]
            visual = {'enum.ToggleableVisuals.Layer': {'base': {s: dict(state=s) for s in states}}}
        else:
            layer = 'base' if owner == PACK else 'enum.ConstructionVisuals.Layer'
            visual = {'enum.Trigger.TriggerVisuals.VisualState': {
                layer: dict(Primed=dict(state=states[1]), Unprimed=dict(state='icon'))}}
            if owner == PACK:
                sprite.update(state='icon', layers=[dict(state='icon', map=['base'])])
                if 'Transform' in saved and 'pos' not in saved['Transform']:
                    return None, 'No ground position for the charge inside its parent'
            else:
                sprite['layers'] = [dict(state='icon')]
        if defaults.get('GenericVisualizer', {}).get('visuals') != visual:
            return None, 'Unknown visualizer mapping'
    if defaults.get('Sprite') != sprite or set(saved) - allowed:
        return None, 'Ground pose requires the authored layers and an unmodified visual state'
    return states[0], None
