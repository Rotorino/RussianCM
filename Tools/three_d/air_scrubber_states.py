"""Floor intake visibility and separately tinted atmospheric pipes."""
import math
from layout import source_cardinal_turn, vector

UNARY=('GasPassiveVent','CMUPassiveVent','GasVentPump','CMUOutletInjector')
TRINARY={'GasFilter':('GasFilter','gasFilter'),'CMUGasFilter':('GasFilter','gasFilter'),
         'GasMixer':('GasMixer','gasMixer'),'CMUGasMixer':('GasMixer','gasMixer'),
         'CMUGasMixerFlipped':('GasMixer','gasMixerF')}
REFS=UNARY+tuple(TRINARY)+('CMVentScrubber','CMVentScrubberAlt1','CMVentScrubberAlt2','CMVentPump','CMVentPumpAlt1','CMVentPumpAlt2')
PREFIX='CMU3DMapAirScrubber'
ALWAYS='enum.SubfloorLayers.FirstLayer'
RSI='_RMC14/Structures/Piping/Atmospherics/vent_scrubber.rsi'
PUMP_RSI='_RMC14/Structures/Piping/Atmospherics/vent_pump.rsi'


def resolve(instance,model,defaults,record,subfloor,library,normalize_tint):
    saved=record['components']
    def reject(reason):
        instance.update(modelId=None,baseModelId=model['id'],modelStatus=None,matchKind='unmapped',unsupportedState=reason)
        return False
    sprite=defaults.get('Sprite',{})
    trinary=TRINARY.get(instance['prototype'])
    if trinary or instance['prototype'] in UNARY:
        for field in ('scrubberPipe','scrubberPipeTurn','scrubberPipeColor'):
            instance.pop(field,None)
        outlet=instance['prototype']=='CMUOutletInjector'
        passive=instance['prototype'] in ('GasPassiveVent','CMUPassiveVent')
        owner='GasPassiveVent' if passive else 'GasVentPump'
        state='vent_passive' if passive else 'vent_off'
        expected=[dict(state='pipeUnaryConnectors',sprite='Structures/Piping/Atmospherics/pipe.rsi',
                       map=['enum.PipeVisualLayers.Pipe']),
                  dict(state=state,map=[ALWAYS] if passive else ['enabled',ALWAYS])]
        layers=[ALWAYS]
        art='Structures/Piping/Atmospherics/vent.rsi'
        component=owner
        if trinary:
            component,state=trinary
            owner='CMUGasMixerFlipped' if state=='gasMixerF' else component
            art='Structures/Piping/Atmospherics/'+component.lower()+'.rsi'
            expected[0]['state']='pipeTrinaryConnectors'
            expected[1]=dict(state=state,map=[ALWAYS,'enabled'])
            visual=defaults.get('GenericVisualizer',{}).get('visuals',{}).get('enum.FilterVisuals.Enabled',{})
            poses={str(k).lower():v for k,v in visual.get('enabled',{}).items()}
            enabled={**defaults.get(component,{}),**saved.get(component,{})}.get('enabled')
            if type(enabled) is not bool or poses!={'true':{'state':state+'On'},'false':{'state':state}}:
                return reject('Trinary housing needs its original enabled and disabled poses')
            instance.pop('trinaryDetail',None)
        if outlet:
            owner,component,state='CMUOutletInjector','GasOutletInjector','injector'
            art='Structures/Piping/Atmospherics/outletinjector.rsi'
            layers.append('enum.LightLayers.Unshaded')
            expected[1]=dict(state=state,map=[ALWAYS])
            expected.append(dict(state='injector-unshaded',shader='unshaded',map=layers[1:],color='#990000'))
            visual=defaults.get('GenericVisualizer',{}).get('visuals',{}).get('enum.OutletInjectorVisuals.Enabled',{})
            colors={str(k).lower():v for k,v in visual.get(layers[1],{}).items()}
            enabled={**defaults.get(component,{}),**saved.get(component,{})}.get('enabled',True)
            if type(enabled) is not bool or colors!={'true':{'color':'#5eff5e'},'false':{'color':'#990000'}}:
                return reject('Outlet indicator requires its original appearance colors')
        if (instance['matchKind']!='exact' or model.get('referencePrototype')!=owner or
                model.get('referenceState')!=state or record.get('missingComponents') or
                set(saved)&{'Sprite','SubFloorHide','GenericVisualizer','AtmosPipeLayers','Weldable',
                            'GasPassiveVent','GasVentPump','PipeAppearance','PipeColorVisuals'} or
                saved.get('Appearance',{}).get('data') or sprite.get('layers')!=expected or
                sprite.get('sprite')!=art or
                sprite.get('noRot') or sprite.get('snapCardinals') or sprite.get('offset') or
                not {'SubFloorHide',component,'AtmosPipeLayers','PipeColorVisuals','PipeAppearance'}<=defaults.keys() or
                defaults['AtmosPipeLayers'].get('pipeLayer',0)!=0 or
                defaults['SubFloorHide'].get('visibleLayers')!=layers or
                ('GenericVisualizer' in defaults)==passive):
            return reject('Atmospheric device requires its original housing and primary connector')
        exposed,reason,_=subfloor.check(record['id'],always_visible_layers=tuple(layers))
        if exposed is None:
            return reject(reason)
        if exposed:
            direction=model['referenceDirection']
            helper=PREFIX+('TrinaryDir' if trinary else 'OutletDir' if outlet else 'UnaryDir')+str(direction)
            try:
                color=normalize_tint({**defaults.get('AtmosPipeColor',{}),
                                      **saved.get('AtmosPipeColor',{})}.get('color','#FFFFFF'))
            except ValueError:
                return reject('Invalid unary pipe color')
            if helper not in library or len(color)!=7:
                return reject('Missing primary connector or unsupported pipe tint')
            instance.update(scrubberPipe=helper,scrubberPipeTurn=0,scrubberPipeColor=color)
        if trinary and enabled:
            facing=('South','North','East','West')[model['referenceDirection']]
            detail=model['id'].removesuffix(facing)+'Detail'+facing
            state+='On'
            if state not in library.get(detail,{}).get('spriteStates',{}):
                return reject('Missing powered inlay')
            instance['trinaryDetail']=detail
        if outlet and not enabled:
            state='injector-off'
        instance.update(spriteState=state,spriteFrame=0,referenceState=state,spriteStateTint='#FFFFFF')
        return True
    pump=instance['prototype'].startswith('CMVentPump')
    expected=[dict(state='pipeFourway',sprite='Structures/Piping/Atmospherics/pipe.rsi',map=['enum.PipeVisualLayers.Pipe']),
              dict(state='off',map=['enabled',ALWAYS])]
    if (instance['matchKind']!='exact' or instance['prototype'] not in REFS or record.get('missingComponents') or
            set(saved)&{'Sprite','SubFloorHide','GenericVisualizer','AtmosPipeLayers','Weldable','GasVentScrubber','GasVentPump'} or
            saved.get('Appearance',{}).get('data') or sprite.get('layers')!=expected or
            sprite.get('sprite')!=(PUMP_RSI if pump else RSI) or sprite.get('noRot') or sprite.get('snapCardinals') or
            not {'SubFloorHide','GasVentPump' if pump else 'GasVentScrubber','GenericVisualizer','AtmosPipeLayers'}<=defaults.keys()):
        return reject('Vent requires its mapped intake, pipe and saved source appearance')
    exposed,reason,_=subfloor.check(record['id'],always_visible_layers=(ALWAYS,))
    if exposed is None:
        return reject(reason)
    if exposed:
        layer=defaults['AtmosPipeLayers'].get('pipeLayer',0)
        if layer not in (0,1,2):
            return reject('Unrecognized source pipe layer')
        turn=source_cardinal_turn(instance['yaw'])
        helper=PREFIX+f'Pipe{layer}Dir{int(layer==1 and turn in (2,3))}'
        try:
            color=normalize_tint({**defaults.get('AtmosPipeColor',{}),**saved.get('AtmosPipeColor',{})}.get('color','#FFFFFF'))
        except ValueError:
            return reject('Invalid saved pipe color')
        if helper not in library or len(color)!=7:
            return reject('Pipe needs its source mesh and an opaque color')
        instance.update(scrubberPipe=helper,scrubberPipeTurn=0 if pump else turn,scrubberPipeColor=color)
    # The serialized prototype displays off before its power system updates the appearance.
    instance.update(spriteState='off',spriteFrame=0,referenceState='off',spriteStateTint='#FFFFFF')
    return True


def compose(entity,parts,key,library):
    if detail:=entity.get('trinaryDetail'):
        pose=library[detail]['spriteStates'][entity['spriteState']]
        parts=[*parts,*pose['frames'][entity['spriteFrame']]['parts']]
        key+=':'+detail
    if not (helper:=entity.get('scrubberPipe')):
        return parts,key
    turn=entity['scrubberPipeTurn']
    tint=entity['scrubberPipeColor']
    result=list(parts)
    for part in library[helper]['parts']:
        low,high=vector(part['min']),vector(part['max'])
        x,y=(low[0]+high[0])/2,(low[1]+high[1])/2
        cx,cy=((x,y),(y,-x),(-x,-y),(-y,x))[turn]
        color=part['color']
        product='#'+''.join(f'{round(int(color[i:i+2],16)*int(tint[i:i+2],16)/255):02X}' for i in (1,3,5))
        if helper.startswith(PREFIX+'TrinaryDir'):
            # The pipe texture is sampled in linear light before layer modulation.
            from build_models import rgba, linear
            def channel(x,y):
                c=linear(x)*linear(y)
                return round(255*(12.92*c if c<=.0031308 else 1.055*c**(1/2.4)-.055))
            product='#%02X%02X%02X'%tuple(channel(x,y) for x,y in zip(rgba(color)[:3],rgba(tint)[:3]))
        result.append(dict(part,min=[low[0]+cx-x,low[1]+cy-y,low[2]],
                           max=[high[0]+cx-x,high[1]+cy-y,high[2]],yaw=-90*turn,color=product))
    return result,f'{key}:{helper}:{turn}:{tint}'


def fit_unary_vents(instances,library,variants,records):
    """Honor ThinWire < FloorObjects < Objects/Items at shared floor pivots."""
    from sheet_pile_placement import vertical_range_over_box
    cable='CMU3DReduxCableApcExtension'
    groups={}
    for item in instances:
        model=item.get('modelId') or ''
        if model.startswith(('CMU3DMapUnaryVent','CMU3DMapTrinary','CMU3DMapGasPipeStraightAlt1')) or model in (
                cable,'CMU3DMapAtmosDeviceFanDirectional','CMU3DReduxIgniter'):
            key=(records[item['id']]['components']['Transform'].get('parent'),*item['position'])
            groups.setdefault(key,[]).append(item)

    def geometry(item):
        model=library[item['modelId']]
        parts=variants.get(item.get('geometryKey'),model['parts'])
        yaw=item['yaw']+math.radians(model.get('yawOffset',0))
        return parts,(*item.get('renderOffset',(0,0,0)),yaw)

    for group in groups.values():
        for vent in group:
            if not vent['modelId'].startswith(('CMU3DMapUnaryVent','CMU3DMapTrinary')):
                continue
            parts,pose=geometry(vent)
            for host in group:
                if host['modelId']==cable:
                    wire,base=geometry(host)
                    height=pose[2]
                    for foot in parts:
                        if vector(foot['min'])[2]!=0:
                            continue
                        for part in wire:
                            span=vertical_range_over_box(part,base,foot,pose,exclude_touch=True)
                            if span is not None:
                                height=max(height,base[2]+span[1]+.002)
                    if height>pose[2]:
                        vent['renderOffset']=[*pose[:2],height]
                        vent['support']=dict(entity=host['id'],height=height-.002,method='vent over floor cable')
                        parts,pose=geometry(vent)
            # Bush has coincident ThinPipe sprites at equal render order.
            # The top sprite follows client allocation, or map allocation in a saved scene.
            if vent['modelId'].startswith('CMU3DMapTrinary'):
                from placement import map_allocation_order
                for host in group:
                    if not host['modelId'].startswith('CMU3DMapGasPipeStraightAlt1'):
                        continue
                    ids=[vent['id'],host['id']]
                    order=({i:records[i]['observedClientUid'] for i in ids}
                           if all('observedClientUid' in records[i] for i in ids)
                           else map_allocation_order(records,ids))
                    above=order[host['id']]>order[vent['id']]
                    tubes,base=geometry(host)
                    upper,lower=(host,vent) if above else (vent,host)
                    position,bottom=(base,pose) if above else (pose,base)
                    height=position[2]
                    for box in parts:
                        for tube in tubes:
                            span=vertical_range_over_box(tube,base,box,pose,exclude_touch=True)
                            if span is None:
                                continue
                            rise=(vector(box['max'])[2]-span[0] if above else span[1]-vector(box['min'])[2])
                            height=max(height,bottom[2]+rise+.002)
                    if height>position[2]:
                        upper['renderOffset']=[*position[:2],height]
                        upper['support']=dict(entity=lower['id'],method='trinary pipe crossing',height=height-.002)
                        parts,pose=geometry(vent)
            for upper in group:
                if upper['modelId'] not in ('CMU3DMapAtmosDeviceFanDirectional','CMU3DReduxIgniter'):
                    continue
                solids,body=geometry(upper)
                height=body[2]
                for box in parts:
                    for part in solids:
                        span=vertical_range_over_box(part,body,box,pose,exclude_touch=True)
                        if span is not None:
                            height=max(height,pose[2]+vector(box['max'])[2]-span[0]+.002)
                if height>body[2]:
                    upper['renderOffset']=[*body[:2],height]
                    upper['support']=dict(entity=vent['id'],height=height-.002,method='floor object above vent')
