"""Saved controls use the gas network for the independently painted pipe below."""
OWNERS = {'GasValve':'ManualValve', 'CMUGasValve':'ManualValve',
          'CMUGasPassiveGate':'PassiveGate', 'CMUGasVolumePump':'Volume',
          'CMUGasPressurePump':'Pressure', 'GasPressurePump':'Pressure'}


def resolve(instance, model, default, record, network, transforms, library, normalize_tint, exposed):
    from gas_pipe_network import resolve as pipe_pose, RSIS
    from sprite_states import resolve_scene_pose

    def reject(reason):
        instance.update(modelId=None, baseModelId=model['id'], modelStatus=None,
                        matchKind='unmapped', unsupportedState=reason)
        return False

    saved = record['components']
    family = OWNERS[instance['prototype']]
    component = {'ManualValve':'GasValve', 'PassiveGate':'GasPassiveGate',
                 'Volume':'GasVolumePump', 'Pressure':'GasPressurePump'}[family]
    if (exposed is None or record.get('missingComponents') or component not in default or
            set(saved) & {'Sprite', 'PipeAppearance', 'PipeColorVisuals', 'GenericVisualizer', 'ApcPowerReceiver'} or
            saved.get('Appearance', {}).get('data')):
        return reject('Binary control has unresolved layers, visibility or power')
    sprite = default['Sprite']
    root = 'pump' + family
    layers = sprite.get('layers', [])
    keys = ['enum.SubfloorLayers.FirstLayer'] + ([] if family == 'PassiveGate' else ['enabled'])
    lane = {**default['AtmosPipeLayers'], **saved.get('AtmosPipeLayers', {})}
    if (sprite.get('sprite') != model['referenceRsi'] or model['referenceState'] != root or
            lane.get('pipeLayer', 0) not in (0, 'Primary') or
            layers != [dict(sprite=RSIS[0], state='pipeStraight', map=['enum.PipeVisualLayers.Pipe']),
                       dict(state=root, map=keys)]):
        return reject('Unsupported binary control layer or pipe lane')
    device = {**default[component], **saved.get(component, {})}
    state = root
    if component == 'GasValve' and device.get('open', True):
        state += 'On'
    elif component in ('GasPressurePump', 'GasVolumePump') and device.get('enabled', True):
        # SharedApcPowerReceiver.Powered starts false and is not a serialized field.
        # Preserve the initial pose and record the dependency on the live power system.
        instance['binaryPowerPending'] = True
    if exposed:
        pipe = dict(instance, prototype='GasPipeStraight')
        base = library.get('CMU3DMapGasPipeStraightSouth')
        if not base or not pipe_pose(pipe, base, dict(default, Sprite=dict(sprite, layers=layers[:1])),
                                     record, network, transforms, library, normalize_tint):
            return reject(pipe.get('unsupportedState', 'Missing control pipe'))
        instance.update(binaryPipe=[pipe['modelId'], *pipe['gasPipeSleeves']],
                        binaryTint=pipe['spriteStateTint'], binaryMasks=pipe['gasPipeMasks'])
    visible = dict(sprite, visible=True, layers=[dict(state=state)])
    return resolve_scene_pose(instance, model, default, dict(saved, Sprite=visible), normalize_tint)


def compose(entity, parts, key, library):
    tint = entity['binaryTint']
    assembly = list(parts)
    for model in entity['binaryPipe']:
        for part in library[model]['parts']:
            color = part['color']
            product = '#' + ''.join(f'{round(int(color[i:i+2],16)*int(tint[i:i+2],16)/255):02X}'
                                    for i in (1,3,5))
            assembly.append(dict(part, color=product))
    return assembly, key + ':' + ':'.join(entity['binaryPipe']) + ':' + tint
# These same-cell arrangements have a higher stock draw depth than ThinPipe.
# Keep cable endpoints at their neighboring wire heights and step only the
# crossing span. Heights are the top of the print, not the cylinder's radius.
def fit_crossings(instances, transforms, variants):
    from layout import vector
    from math import pi, remainder
    controls = {}
    peers = []
    for e in instances:
        if not e.get('modelId') or e.get('geometryKey') not in variants:
            continue
        pos = (transforms.local(e['id']).get('parent'), *e['position'])
        if e.get('binaryPipe'):
            controls.setdefault(pos, []).append(e)
        elif e['modelId'] in ('CMU3DMapAtmosDeviceFanDirectional', 'CMU3DReduxCableApcExtension'):
            peers.append((pos, e))
    for pos, peer in peers:
        items = controls.get(pos, [])
        if len(items) != 1:
            continue
        device = items[0]
        if abs(remainder(device['yaw'], pi/2)) > .00001:
            continue
        facing = device['sourceDirection']
        valve = device['spriteState'] == 'pumpManualValveOn'
        fan = peer['modelId'] == 'CMU3DMapAtmosDeviceFanDirectional'
        if fan:
            if (not device['spriteState'].startswith('pumpPressure') or facing not in (2,3)
                    or abs(remainder(peer['yaw'] + pi/2, 2*pi)) > .00001):
                continue
            rise = .163 if facing == 3 else .15645
        else:
            if not valve or facing not in (0,2) or abs(remainder(peer['yaw'], 2*pi)) > .00001:
                continue
            if peer.get('cableMask') != (12 if facing == 0 else 3):
                continue
            rise = (.244 if facing == 0 else .15645) - .006
        parts = []
        key = peer['geometryKey'] + ':over:' + device['modelId']
        for p in variants[peer['geometryKey']]:
            a, b = vector(p['min']), vector(p['max'])
            if fan:
                parts.append(dict(p, min=[a[0],a[1],a[2]+rise], max=[b[0],b[1],b[2]+rise]))
                continue
            axis = 0 if facing == 0 else 1
            if p.get('shape') != ('CylinderX' if axis == 0 else 'CylinderY') or not a[axis] < 0 < b[axis]:
                parts.append(p)
                continue
            # Two vertical bends let the jacket return to the original height
            # before the tile boundary. The cable is .058 tiles in diameter.
            def segment(left, right, low, high, shape):
                lo, hi = list(a), list(b)
                lo[axis], hi[axis] = left, right
                lo[2], hi[2] = low, high
                parts.append(dict(p, min=lo, max=hi, shape=shape))
            bend = .15625
            segment(a[axis], -bend, a[2], b[2], p['shape'])
            segment(bend, b[axis], a[2], b[2], p['shape'])
            segment(-bend, bend, a[2]+rise, b[2]+rise, p['shape'])
            for mid in (-bend, bend):
                segment(mid-.029, mid+.029, .035, .035+rise, 'CylinderZ')
        variants[key] = parts
        peer['geometryKey'] = key
