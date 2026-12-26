"""Resolve the saved canister's map-init pressure light from its gas mixture."""
import math

from sprite_states import resolve_scene_pose


def pressure_level(air):
    # GasMixture.Pressure and SharedGasCanisterSystem.UpdateAppearance.
    volume, temperature = air['volume'], air['temperature']
    moles = air.get('moles', {})
    if not isinstance(moles, dict) or not all(
            type(x) in (int, float) and math.isfinite(x) and x >= 0
            for x in (volume, temperature, *moles.values())) or volume <= 0:
        raise ValueError('Unknown gas mixture')
    pressure = sum(moles.values()) * 8.314462618 * temperature / volume
    return sum(pressure >= threshold for threshold in (10, 101.325, 15 * 101.325))


def resolve(entity, model, defaults, record, normalize_tint):
    saved = record['components']
    if not resolve_scene_pose(entity, model, defaults, saved, normalize_tint):
        return False
    try:
        air = {**defaults['GasCanister'], **saved.get('GasCanister', {})}['air']
        level = pressure_level(air)
        if model['id']=='CMU3DMapGasCanisterLiquidOxygen':
            lock=defaults['GenericVisualizer']['visuals']['enum.LockVisuals.Locked']['locked']
            if (set(saved)-{'Transform'} or defaults['Lock']['locked'] is not False
                    or lock[False]!={'state':'unlocked','shader':'unshaded'}):
                raise ValueError('Unrecognized cylinder lock appearance')
        state = f'can-o{level}'
        visuals = defaults['GenericVisualizer']['visuals']['enum.GasCanisterVisuals.PressureState']
        valid = (entity['matchKind'] == 'exact' and not record.get('missingComponents')
                 and entity['spriteState'] == model['referenceState']
                 and not {'Appearance', 'GenericVisualizer', 'ContainerContainer'}.intersection(saved)
                 and not saved.get('Transform', {}).get('anchored', defaults['Transform'].get('anchored'))
                 and visuals['pressureLight'][level] == {'state': state, 'shader': 'unshaded'}
                 and state in model['spriteStates'])
    except (KeyError, TypeError, ValueError, OverflowError):
        valid = False
    if not valid:
        entity.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                      unsupportedState='Canister appearance requires its resolved gas mixture and stock layers')
        return False
    entity.update(spriteState=state, referenceState=state)
    return True
