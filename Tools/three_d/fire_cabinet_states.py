"""Fire cabinet appearance follows the Openable and ItemCabinet slot owners."""
DIRECTIONS = ('South','North','East','West')
FAMILIES = {
    'Hybrisa': ('CMU14/fireextingushercabinet.rsi',1,'0,0',
                {'CMUHybrisaExtinguisherCabinetFilled':(True,'closed')}),
    'Marine': ('_RMC14/Structures/Wallmounts/extinguisher_cabinet.rsi',1,'0,-0.25',
               {'RMCExtinguisherCabinetFilled':(True,'closed'), 'RMCExtinguisherCabinet':(False,'closed'),
                'RMCExtinguisherCabinetOpen':(False,'open'),'RMCExtinguisherCabinetFilledOpen':(True,'open')}),
    'MarineAlt': ('_RMC14/Structures/Wallmounts/extinguisher_cabinet_alt.rsi',1,'0,-0.25',
                  {'RMCExtinguisherCabinetAlt':(False,'closed'),'RMCExtinguisherCabinetAltOpen':(False,'open'),
                   'RMCExtinguisherCabinetAltFilledOpen':(True,'open')}),
    'Station': ('Structures/Wallmounts/extinguisher-cabinet.rsi',4,'0,-0.25',
                {'ExtinguisherCabinetOpen':(False,'open'),'ExtinguisherCabinet':(False,'closed'),
                 'ExtinguisherCabinetFilled':(True,'closed'),'ExtinguisherCabinetFilledOpen':(True,'open'),
                 'AU14ExtinguisherCabinetOpen':(False,'open'),'AU14ExtinguisherCabinetFilled':(True,'closed'),
                 'AU14ExtinguisherCabinetFilledOpen':(True,'open')}),
}


def model_id(family,filled,door,direction=0):
    return 'CMU3DFireCabinet'+family+('Filled' if filled else 'Empty')+door.title()+DIRECTIONS[direction]


POSES = {model_id(family,filled,door,d):(rsi,door) for family,(rsi,directions,_,_) in FAMILIES.items()
         for d in range(directions) for filled in (False,True) for door in ('closed','open')}
AXE_RSI = 'Structures/Wallmounts/fireaxe_cabinet.rsi'
AXE_BINDINGS = {'RMCFireAxeCabinet':False,'RMCFireAxeCabinetFilled':True}
AXE_POSES = {model_id('Axe',filled,pose):(filled,pose)
             for filled in (False,True) for pose in ('open','locked','unlocked')}
POSES.update({uid:(AXE_RSI,'glass-up' if pose=='open' else 'glass') for uid,(_,pose) in AXE_POSES.items()})


def is_cabinet(model):
    return model.get('id') in POSES and POSES[model['id']] == (model.get('referenceRsi'),model.get('referenceState'))


def select(instance,model,library,defaults,record,records):
    saved = record['components']
    for family,(rsi,_,offset,bindings) in FAMILIES.items():
        if instance['prototype'] in bindings and model.get('referenceRsi','').removeprefix('/Textures/')==rsi:
            break
    else:
        if instance['prototype'] in AXE_BINDINGS and model.get('referenceRsi') == AXE_RSI:
            family, rsi, offset = 'Axe', AXE_RSI, '0,0'
        else:
            return None
    axe = family == 'Axe'
    if (instance['matchKind']!='exact' or record.get('missingComponents') or
            {'Sprite','Appearance','ItemCabinet','GenericVisualizer','ItemSlots'}.intersection(saved)):
        return None
    sprite = defaults.get('Sprite',{})
    layers = [{'state':'cabinet' if axe else 'frame'},
              {'state':'fireaxe' if axe else 'extinguisher','map':['enum.ItemCabinetVisuals.Layer'],'visible':True},
              {'state':'glass' if axe else 'closed','map':['enum.OpenableVisuals.Layer']}]
    if axe:
        layers.append({'state':'locked','shader':'unshaded','map':['enum.LockVisualLayers.Lock']})
    if (sprite.get('sprite') != rsi or sprite.get('offset','0,0').replace(' ','') != offset or
            defaults.get('ItemCabinet',{}).get('slot','ItemCabinet') != 'ItemCabinet' or sprite.get('layers') != layers):
        return None
    opened = {**defaults.get('Openable',{}),**saved.get('Openable',{})}.get('opened',False)
    if type(opened) is not bool:
        return None
    saved_slots = saved.get('ContainerContainer',{}).get('containers',{})
    slots = {**defaults.get('ContainerContainer',{}).get('containers',{}), **saved_slots}
    slot = slots.get('ItemCabinet')
    # Prototype indexing normalizes a bare !type:ContainerSlot to an empty scalar.
    if 'ItemCabinet' not in saved_slots and slot == '':
        slot = {'__type_tag__':'ContainerSlot'}
    if not isinstance(slot,dict) or slot.get('__type_tag__')!='ContainerSlot':
        return None
    uid = slot.get('ent')
    if uid is not None and (type(uid) is not int or uid not in records):
        return None
    filled = uid is not None
    if not filled and not record.get('postMapInit'):
        fill = {**defaults.get('ContainerFill',{}),**saved.get('ContainerFill',{})}.get('containers',{})
        starting = fill.get('ItemCabinet',[])
        contents = ([],['RMCFireAxe']) if axe else ([],['CMFireExtinguisher'],['FireExtinguisher'])
        if starting not in contents:
            return None
        filled = bool(starting)
    pose = 'open' if opened else 'closed'
    if axe:
        locked = {**defaults.get('Lock',{}),**saved.get('Lock',{})}.get('locked',True)
        if type(locked) is not bool or 'LockVisuals' in saved:
            return None
        if not opened:
            pose = 'locked' if locked else 'unlocked'
    return library.get(model_id(family,filled,pose))
