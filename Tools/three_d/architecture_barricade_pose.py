"""Proof for an empty mapped acid layer on explicitly audited barricade bodies."""

PROTOTYPES = {
    'RMCBarricadeHandrailAltDrawdepth':'handrail_b_0',
    'RMCBarricadeHandrailStrataAltDrawdepth':'handrail_strata',
    'RMCBarricadeWood':'wooden',
    'RMCBarricadeHybrisaCenterRoad':'centerroadbarrier2',
}
RSI = '_RMC14/Structures/Walls/Barricades/barricade.rsi'
DAMAGE_BODIES = {
    'CMBarricadeMetal': 'metal_barricade_cracks',
    'RMCBarricadeSandbagSoro': 'sandbag_cracks',
}
VISUAL_OWNERS = {'Sprite','Appearance','GenericVisualizer','SprayAcided','Corrodible','Barbed','Flammable','RotationDrawDepth'}

def folding_metal_pose(entity, model, defaults, saved):
    if entity['prototype'] == 'CMBarricadeMetal':
        rule=defaults['GenericVisualizer']['visuals']['enum.BarbedWireVisualLayers.Wire']['barbWired']
        if ((VISUAL_OWNERS - {'Barbed'} | {'Damageable','Injurable','DamageVisuals'}) & saved.keys() or
            saved.get('Barbed',{}).get('isBarbed') is not True or
            rule.get('WiredClosed') != {'state':'metal_wire','visible':True} or
            defaults['Sprite']['layers'][0].get('sprite') != model['referenceRsi']):
            return False
        entity.update(foldingBarricadeState='DamageOverlay_0',referenceState='DamageOverlay_0',metalWire=True)
        return True
    if (entity['prototype'] != 'CMBarricadeMetalDoor' or
            (VISUAL_OWNERS | {'Damageable','Injurable','DamageVisuals'}) & saved.keys()):
        return False
    pose = entity['doorState']
    if pose not in ('Open','Closed') or pose != model['doorState']:
        return False
    role = 'enum.RMCDamageOverlayVisuals.DamageOverlay'
    rules = defaults['GenericVisualizer']['visuals']
    rsi = rules['enum.DoorVisuals.State'][role][pose]['sprite']
    sprite = defaults['Sprite']
    layers = sprite['layers']
    if (len(layers) != 3 or layers[0].get('visible') is not False or layers[1]['map'] != [role] or
            layers[2] != {'map':['acided']} or layers[1]['state'] != 'DamageOverlay_0' or
            defaults['DamageVisuals'].get('hideIfZero') is not False or
            defaults.get('Barbed',{}).get('isBarbed') or defaults.get('Damageable',{}).get('damage') or
            defaults.get('Injurable',{}).get('damage') or rsi != model['referenceRsi']):
        return False
    entity.update(foldingBarricadeState=layers[1]['state'],referenceState=layers[1]['state'])
    return True


def saved_barricade_override(model,saved):
    ref=model.get('referencePrototype')
    if ref in DAMAGE_BODIES or ref in ('RMCBarricadeSnow','Barricade'):
        return bool((VISUAL_OWNERS | {'Damageable','Injurable','DamageVisuals'}) & saved.keys())
    return (ref in PROTOTYPES or ref=='CMBarricadeTurnstileMed') and bool(VISUAL_OWNERS & saved.keys())


def dry_acid_placeholder(model,layer,defaults,saved):
    ref = model.get('referencePrototype')
    body_rsi = RSI
    state = PROTOTYPES.get(ref,'turnstile_med' if ref == 'CMBarricadeTurnstileMed' else None)
    if ref in DAMAGE_BODIES:
        state = 'DamageOverlay_0'
        body_rsi = RSI.rsplit('/',1)[0]+'/'+DAMAGE_BODIES[ref]+'.rsi'
        damage = defaults.get('DamageVisuals',{})
        if ({'DamageVisuals','Damageable','Injurable'} & saved.keys() or
            not damage.get('trackAllDamage') or damage.get('overlay') is not False or damage.get('hideIfZero') is not False or
            damage.get('thresholds') != [4,8,12] or damage.get('damageDivisor') != 28.125 or
            defaults.get('Barbed',{}).get('isBarbed') or defaults.get('Damageable',{}).get('damage') or
            defaults.get('Injurable',{}).get('damage')):
            return False
    if state is None or model.get('referenceRsi') != body_rsi or model.get('referenceState') != state:
        return False
    if layer != {'map':['acided']} or saved_barricade_override(model,saved):
        return False
    if 'SprayAcided' in defaults or 'Barbed' in defaults and ref not in DAMAGE_BODIES:
        return False
    sprite = defaults.get('Sprite', {})
    rule = defaults.get('GenericVisualizer',{}).get('visuals',{}).get('enum.SprayAcidedVisuals.Acided',{})
    body = {'state':state}
    if ref in DAMAGE_BODIES:
        body.update(sprite=body_rsi,map=['enum.RMCDamageOverlayVisuals.DamageOverlay'])
    return (sprite.get('sprite') == RSI and sprite.get('layers') == [body,layer]
            and rule.get('acided') == {True:{'sprite':'_RMC14/Effects/xeno_spray_acid.rsi',
                                            'state':'acid','visible':True},False:{'visible':False}})
