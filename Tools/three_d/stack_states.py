"""Resolve audited cash, material and cable appearances after stack initialization."""
from functools import cache
from pathlib import Path

import inventory

ROOT = Path(__file__).resolve().parents[2]
MATERIAL_STACKS = {
    'CMUPyrotrinium': ('pyrotrinium', 'Content.CMU/Resources/Prototypes/CMU14/Entities/Objects/CharonsCrucible/stacks.yml'),
    'CMGlass': ('glass', 'Resources/Prototypes/_RMC14/Entities/Objects/Materials/Sheets/glass.yml'),
    'CMURunedSandstone': ('runed', 'Content.CMU/Resources/Prototypes/CMU14/Threats/Yautja/Structures/lodge.yml'),
    'CMPlasteel': ('plasteel', 'Resources/Prototypes/_RMC14/Entities/Objects/Materials/Sheets/metal.yml'),
    'CMSteel': ('metal', 'Resources/Prototypes/_RMC14/Entities/Objects/Materials/Sheets/metal.yml'),
    'RMCPlastic': ('plastic', 'Resources/Prototypes/_RMC14/Entities/Objects/Materials/Sheets/plastic.yml'),
    'RMCWood': ('wood', 'Resources/Prototypes/_RMC14/Entities/Objects/Materials/Sheets/other.yml'),
}
# CMU14 - preserve saved fixture clearances.
# CMU14 - preserve saved fixture clearances.
# CMU14 prior: SUPPLY_STACKS = {'Diamond':'ore_refined.yml','Durathread':'cloth.yml','Bones':'organic.yml'}
SUPPLY_STACKS = {'Diamond':'ore_refined.yml','Durathread':'cloth.yml','Bones':'organic.yml','WoodPlank':'organic.yml'}
# CMU14 - include the two stock metal sheets.
SHEET_STACKS = {
    'Brass': ('brass', 'metal'),
    'Plasteel': ('plasteel', 'metal'),
    'ClockworkGlass': ('cglass', 'glass'),
    'Glass': ('glass', 'glass'),
    'Paper': ('paper', 'organic'),
    'Plasma': ('plasma', 'other'),
    'PlasmaGlass': ('pglass', 'glass'),
    'Plastic': ('plastic', 'other'),
    'ReinforcedGlass': ('rglass', 'glass'),
    'ReinforcedPlasmaGlass': ('rpglass', 'glass'),
    'ReinforcedUraniumGlass': ('ruglass', 'glass'),
    'Uranium': ('uranium', 'other'),
    'UraniumGlass': ('uglass', 'glass'),
}


@cache
def sheet_limit(stack_type):
    folder = ROOT / 'Resources/Prototypes/Stacks'
    _, source = SHEET_STACKS[stack_type]
    kinds = inventory.load_yaml((folder / 'Sheets' / (source+'.yml')).read_bytes())
    bases = inventory.load_yaml((folder / 'base_stacks.yml').read_bytes())
    kind = next((row for row in kinds if row.get('id') == stack_type), None)
    base = next((row for row in bases if row.get('id') == 'BaseSheetStack'), None)
    if not kind or not base or kind.get('parent') != base['id'] or 'maxCount' in kind or base.get('maxCount') != 30:
        raise ValueError(f'{stack_type} stack source maximum has changed')
    return base['maxCount']


COIL_STACKS = {'Cable':'lv', 'CMUThinCableLV':'lv', 'CableMV':'mv', 'CMUThinCableMV':'mv',
               'CableHV':'hv', 'CMUThinCableHV':'hv'}
ROD_STACKS = {'CMRodMetal':'rods', 'CMRodPlasteel':'rods_plasteel'}


@cache
def medium_stack_limit(stack_type):
    folder = ROOT / 'Resources/Prototypes/Stacks'
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: source = 'ore_refined.yml' if stack_type == 'Gold' else 'Specific/engineering.yml'
    source = SUPPLY_STACKS.get(stack_type,'ore_refined.yml' if stack_type == 'Gold' else 'Specific/engineering.yml')
    kinds = inventory.load_yaml((folder / source).read_bytes())
    base = inventory.load_yaml((folder / 'base_stacks.yml').read_bytes())
    coil = next((row for row in kinds if row.get('id') == stack_type), None)
    medium = next((row for row in base if row.get('id') == 'BaseMediumStack'), None)
    if not coil or not medium or coil.get('parent') != medium['id'] or 'maxCount' in coil or medium.get('maxCount') != 30:
        raise ValueError(f'{stack_type} stack source maximum has changed')
    return medium['maxCount']


@cache
def dollar_limit():
    # The source stack prototype is unparented. Verify it instead of assuming
    # every stack uses an unlimited maximum or fabricating appearance data.
    path = ROOT / 'Resources/Prototypes/_RMC14/Entities/Objects/Misc/spacecash.yml'
    records = inventory.load_yaml(path.read_text(encoding='utf-8'))
    matches = [row for row in records if row.get('type') == 'stack' and row.get('id') == 'Dollar']
    if len(matches) != 1 or matches[0].get('parent'):
        raise ValueError('Dollar stack prototype needs a source maximum audit')
    value = matches[0].get('maxCount')
    if value is None:
        return 2**31 - 1
    if type(value) is not int or value <= 0:
        raise ValueError('Dollar stack maximum is invalid')
    return value


@cache
def material_limit(stack_type):
    """Read the source maximum for an audited, unparented material stack."""
    if stack_type in ROD_STACKS:
        filename = 'Resources/Prototypes/_RMC14/Stacks/Materials/parts.yml'
    elif stack_type in MATERIAL_STACKS:
        _, filename = MATERIAL_STACKS[stack_type]
    else:
        raise ValueError('Material stack owner has not been audited')
    records = inventory.load_yaml((ROOT / filename).read_text(encoding='utf-8'))
    matches = [row for row in records if row.get('type') == 'stack' and row.get('id') == stack_type]
    if len(matches) != 1 or matches[0].get('parent'):
        raise ValueError('Material stack prototype needs a source maximum audit')
    maximum = matches[0].get('maxCount')
    if type(maximum) is not int or not 0 < maximum <= 2**31 - 1:
        raise ValueError('Material stack prototype requires an explicit positive Int32 maximum')
    return maximum


@cache
def rope_limit():
    path = ROOT / 'Content.CMU/Resources/Prototypes/CMU14/Threats/Yautja/Equipment/trophies_traps.yml'
    row, = (r for r in inventory.load_yaml(path.read_bytes()) if r.get('type')=='stack' and r.get('id')=='CMUYautjaRope')
    return row['maxCount']


def saved_threshold_state(defaults, saved, layer, states):
    """Resolve source-owned opaque stack layers with threshold or equal-level counts."""
    stack = {**defaults.get('Stack', {}), **saved.get('Stack', {})}
    threshold = {**defaults.get('StackLayerThreshold', {}), **saved.get('StackLayerThreshold', {})}
    stack_type = stack.get('stackType')
    # CMU14 - the zero and single-shell entries share one state.
    from shotgun_handfuls import SHELLS, pose
    if stack_type in SHELLS:
        return pose(ROOT, defaults, saved, layer, states)
    cash = stack_type == 'Dollar' and stack.get('layerFunction') == 'Threshold'
    material = (stack_type in MATERIAL_STACKS and stack.get('layerFunction', 'None') == 'None' and
                'StackLayerThreshold' not in defaults and 'StackLayerThreshold' not in saved)
    # CMU14 - preserve saved fixture clearances.
    supply = (stack_type in SUPPLY_STACKS and stack.get('layerFunction','None') == 'None' and
              'StackLayerThreshold' not in defaults and 'StackLayerThreshold' not in saved and
              defaults.get('Sprite',{}).get('sprite') == 'Objects/Materials/materials.rsi' and
              not set(saved.get('Stack',{})) - {'type','count'})
    sheet = (stack_type in SHEET_STACKS and stack.get('layerFunction', 'None') == 'None' and
             'StackLayerThreshold' not in defaults and 'StackLayerThreshold' not in saved and
             defaults.get('Sprite',{}).get('sprite') == 'Objects/Materials/Sheets/' +
             # CMU14 prior: ('glass' if SHEET_STACKS[stack_type][1]=='glass' else 'other') + '.rsi')
             ('other' if SHEET_STACKS[stack_type][1]=='organic' else SHEET_STACKS[stack_type][1]) + '.rsi')
    coil = (stack_type in COIL_STACKS and stack.get('layerFunction', 'None') == 'None' and
            'StackLayerThreshold' not in defaults and 'StackLayerThreshold' not in saved)
    bars = (stack_type == 'Gold' and stack.get('layerFunction','None') == 'None' and
            'StackLayerThreshold' not in defaults and 'StackLayerThreshold' not in saved and
            defaults.get('Sprite',{}).get('sprite') == 'Objects/Materials/ingots.rsi')
    rods = (stack_type in ROD_STACKS and stack.get('layerFunction', 'None') == 'None' and
            'StackLayerThreshold' not in defaults and 'StackLayerThreshold' not in saved and
            defaults.get('Sprite', {}).get('sprite') == '_RMC14/Objects/Materials/parts.rsi')
    rope = (stack_type == 'CMUYautjaRope' and stack.get('layerFunction','None') == 'None' and
            'StackLayerThreshold' not in defaults and 'StackLayerThreshold' not in saved and
            defaults.get('Sprite', {}).get('sprite') == '_RMC14/Objects/Power/coil.rsi' and
            not set(saved.get('Stack', {})) - {'type','count'})
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if (not (cash or material or sheet or coil or bars or rods or rope) or
    if (not (cash or material or supply or sheet or coil or bars or rods or rope) or
            stack.get('composite', False) or 'Appearance' not in defaults and 'Appearance' not in saved or
            any(key in defaults or key in saved for key in ('GenericVisualizer', 'ItemCounter', 'RandomSprite'))):
        return None, 'Stack appearance requires its audited opaque cash, material or cable owner'
    keys = layer.get('map', [])
    if not stack.get('baseLayer') or not isinstance(keys, list) or stack['baseLayer'] not in keys:
        return None, 'Stack base layer is not the authored visible layer'
    count = stack.get('count', 30)
    maximum = stack.get('maxCountOverride')
    if maximum is None:
        maximum = (rope_limit() if rope else dollar_limit() if cash else sheet_limit(stack_type) if sheet else
                   # CMU14 - preserve saved fixture clearances.
                   # CMU14 prior: medium_stack_limit(stack_type) if coil or bars else material_limit(stack_type))
                   medium_stack_limit(stack_type) if coil or bars or supply else material_limit(stack_type))
    levels, cuts = stack.get('layerStates'), threshold.get('thresholds')
    if (type(count) is not int or not 0 < count <= 2**31 - 1 or type(maximum) is not int or maximum <= 0 or
            not isinstance(levels, list) or not 2 <= len(levels) <= 32 or
            any(not isinstance(state, str) or state not in states for state in levels) or
            len(set(levels)) != len(levels)):
        return None, 'Stack count, maximum or complete source compositions are unsupported'
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if material or sheet or coil or bars or rods or rope:
    if material or supply or sheet or coil or bars or rods or rope:
        if rope:
            expected = ['coil1','coil2','coil3']
        # CMU14 - preserve saved fixture clearances.
        elif supply:
            # CMU14 - preserve saved fixture clearances.
            # CMU14 prior: prefix = stack_type.lower()
            prefix = 'wood' if stack_type == 'WoodPlank' else stack_type.lower()
            expected = [prefix, prefix + '_2', prefix + '_3']
        elif sheet:
            prefix = SHEET_STACKS[stack_type][0]
            expected = [prefix, prefix + '_2', prefix + '_3']
        elif rods:
            expected = [ROD_STACKS[stack_type], ROD_STACKS[stack_type] + '_5']
        elif bars:
            expected = ['gold','gold_2','gold_3']
        elif coil:
            expected = [f'coil{COIL_STACKS[stack_type]}-{n}' for n in (10,20,30)]
        else:
            prefix = MATERIAL_STACKS[stack_type][0]
            expected = [prefix, prefix + '_2', prefix + '_3', prefix + '_4']
        if maximum > 2**31 - 1 or levels != expected:
            return None, 'Stack requires its audited ordered source states and Int32 maximum'
        # No ApplyLayerFunction adjustment. ItemCounterSystem uses
        # RoundToEqualLevels(actual, maximum, levels.Length), with ToZero rounding.
        index = len(levels) - 1 if count >= maximum else count * len(levels) // maximum
        return levels[index], None
    if (not isinstance(cuts, list) or len(cuts) != len(levels) - 1 or
            any(type(cut) is not int or cut <= 0 for cut in cuts) or cuts != sorted(set(cuts))):
        return None, 'Stack count, thresholds or complete source compositions are unsupported'
    # StackSystem.ApplyThreshold then RoundToEqualLevels(..., MidpointRounding.ToZero).
    maximum = min(len(cuts) + 1, maximum)
    index = 0
    for cut in cuts:
        if count >= cut and index < maximum:
            index += 1
        else:
            break
    index = len(levels) - 1 if index >= maximum else index * len(levels) // maximum
    return levels[index], None
