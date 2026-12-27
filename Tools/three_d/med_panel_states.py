# CMU14 - saved fixture artwork and contact validation.
"""Exact powered cases with distinct, unshaded indicator layers."""
ROOT = '_RMC14/Structures/Machines/Science/'
PANELS = {'CMU3DMapMedPanelDispenser': ('dispenser','base','onlight',('RMCChemDispenserGroundWeYu',))}

def snapshot(model, defaults, saved, layers):
    name, case, light, _ = PANELS[model['id']]
    power = 'enum.PowerDeviceVisualLayers.Powered'
    if (set(saved) - {'Transform'} or model['referenceRsi'] != ROOT + name + '.rsi' or
            layers != [{'state': case}, {'state': light, 'shader': 'unshaded', 'map': [power]}] or
            defaults.get('ApcPowerReceiver', {}).get('needsPower') is not False):
        return None
    states = defaults.get('GenericVisualizer', {}).get('visuals', {}).get('enum.PowerDeviceVisuals.Powered', {}).get(power)
    expected = {True: {'visible': True}}
    if name != 'chem_master':
        expected[False] = {'visible': False}
    if not isinstance(states, dict) or not all(type(k) is bool for k in states) and not all(type(k) is str for k in states):
        return None
    if any(type(v) is not dict or type(v.get('visible')) is not bool for v in states.values()):
        return None
    if states not in (expected, {str(k).lower(): v for k, v in expected.items()}):
        return None
    return {'state': light}
