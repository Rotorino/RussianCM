"""Saved base-plus-door compositions of the CM wooden cabinet."""

# CMU14 - check station lockers against the selected door state and lock layer.
from stock_locker_states import CASES as STOCK_LOCKERS

LOCKABLE_STOCK = {'CMU3DMapStockLocker' + p for p, (_, _, secure) in STOCK_LOCKERS.items() if secure}

MODEL = 'CMU3DMapWoodenCabinet'
SECURE = 'CMU3DMapLockableWoodenCabinet'
ENGINEER = 'CMU3DMapEngineeringLocker'
HYDRO = 'CMU3DMapHydroResearchLocker'
TSEPA = 'CMU3DMapTSEPALocker'
SALVAGE = 'CMU3DMapSalvageLocker'
# CMU14 - preserve saved fixture clearances.
STEEL_CLOSETS = {'CMU3DMapSteelClosetLockerSteel': ('secure','secure_door'),
                 'CMU3DMapSteelClosetLockerSyndicate': ('syndicate','syndicate_door'),
                 'CMU3DMapSteelClosetWardrobeMixed': ('generic','mixed_door')}
WARDROBES = {f'CMU3DMapWardrobe{folder.title().replace("_", "")}':f'_RMC14/Structures/Storage/Closets/{folder}.rsi'
             for folder in ('standard','yellow','purple','radsuit','bio_virology','white','bio_security',
                            'mining','blue','black','red','bombsuit','green','orange')}
GRAVES = {'CMU3DPlanetStoneGrave':('stone','-0.3125,0.5625'), 'CMU3DPlanetWoodenGrave':('wooden','-0.28125,0.625')}
CRATES = {f'CMU3DMapStorageCrate{family}':f'_RMC14/Structures/Storage/Crates/{family.lower()}.rsi'
          for family in ('Construction','Science','Hydro','Plastic','Medical','Oxygen','Radioactive','Ammo_Alt','Ammo_Alt2')}
PIZZA = 'CMU3DMapStorageCrateDelivery'
CRATES[PIZZA] = 'Structures/Storage/Crates/plastic.rsi'
STEEL_BINS = {f'CMU3DMapStorageCrate{family}':f'Structures/Storage/Crates/{family.lower()}.rsi'
              for family in ('Generic','Freezer')}
LOCK_BINS = {
    # CMU14 - use the existing secure crate layers for the research variant.
    'CMU3DMapStorageCrateSecure_Basic': ('secure_basic', '0.28125,0.0'),
    'CMU3DMapStorageCrateSecureHydro': ('secure_hydro', '0.28125,0.0'),
    'CMU3DMapStorageCrateSecureWeYa': ('secure_we_ya', '0.3475,0.0'),
}
# CMU14 - farm storage artwork.
FARM_BINS = {'CMU3DMapStorageCrateLivestock':'livestock', 'CMU3DMapStorageCrateSeeds':'hydroponics',
             'CMU3DMapStorageCrateExoticSeeds':'hydro_secure'}
STEEL_BINS.update({key:f'Structures/Storage/Crates/{name}.rsi' for key,name in FARM_BINS.items()})
CRATES.update(STEEL_BINS)
CRATES.update({key:f'_RMC14/Structures/Storage/Crates/{name}.rsi' for key,(name,_) in LOCK_BINS.items()})
COFFINS = {f'CMU3DMap{proto}':f'_RMC14/Structures/Storage/Coffins/{family}.rsi'
           for proto,family in (('CMCoffin','standard'),('CMCoffinMarine','marine'),('CMCoffinPred','pred'))}
RSI = '_RMC14/Structures/Storage/Lockers/cabinet.rsi'
LAYERS = [
    {'state': 'base', 'map': ['enum.StorageVisualLayers.Base']},
    {'state': 'closed', 'map': ['enum.StorageVisualLayers.Door']},
    {'state': 'welded', 'visible': False, 'map': ['enum.WeldableLayers.BaseWelded']},
    {'state': 'paper', 'visible': False, 'sprite': 'Structures/Storage/closet_labels.rsi',
     'map': ['enum.PaperLabelVisuals.Layer']},
]
STAFF = {
    'CMU3DMapStaffLockerCMLockerCE': '_RMC14/Structures/Storage/Lockers/ce.rsi',
    'CMU3DMapStaffLockerCMLockerResearcher': '_RMC14/Structures/Storage/Lockers/researcher.rsi',
    'CMU3DMapStaffLockerCMLockerSEA': '_RMC14/Structures/Storage/Lockers/commander.rsi',
    'CMU3DMapStaffLockerCMLockerWarden': '_RMC14/Structures/Storage/Lockers/warden.rsi',
    'CMU3DMapStaffLockerRMCLockerDetective': '_RMC14/Structures/Storage/Lockers/detective.rsi',
    'CMU3DMapStaffLockerRMCLockerHydro': '_RMC14/Structures/Storage/Lockers/hydro.rsi',
    'CMU3DMapStaffLockerRMCLockerResearchDirector': '_RMC14/Structures/Storage/Lockers/rd.rsi',
}
SECURE_LAYERS = [*LAYERS[:2], {'state':'locked', 'map':['enum.LockVisualLayers.Lock'], 'shader':'unshaded'},
                 LAYERS[2], {**LAYERS[3], 'offset':'-0.065,0'}]
COFFIN_LAYERS = [{**LAYERS[0],'state':'closed'}, LAYERS[1]]
CRATE_LAYERS = [*LAYERS[:3], {**LAYERS[3], 'state':'invoice', 'sprite':'_RMC14/Structures/Storage/Crates/labels.rsi'}]
GRAVE_LAYERS = [{'state':'base'}, LAYERS[1], {'state':'paper', 'sprite':'Structures/Storage/Crates/labels.rsi',
                 'offset':'-0.3125,0.5625', 'map':['enum.PaperLabelVisuals.Layer']}]
MORTUARY = {'CMU3DHunterMortuaryCaseNorth': ('North', '0,1'),
            'CMU3DHunterMortuaryCaseSouth': ('South', '0,-1')}
SHIP_LOCKERS = {f'CMU3DShipLocker{key}':f'_RMC14/Structures/Storage/Lockers/{folder}.rsi'
                for key,folder in [('Cargo','cargo'),('CMO','cmo'),('CMP','cmp'),('Commander','commander'),
                                   ('CommanderSecure','safe'),('Pilot','pilot'),('QM','qm'),('Staff','staff'),('ArmoryBank','armory_locker')]}
COMMAND_CASE = 'CMU3DShipLockerCMDCabinet'
# CMU14 - preserve saved fixture clearances.
# CMU14 prior: MODELS = frozenset((COMMAND_CASE, *SHIP_LOCKERS, *STAFF, *MORTUARY, MODEL, SECURE, ENGINEER, HYDRO, TSEPA, SALVAGE, *GRAVES, *COFFINS, *CRATES, *WARDROBES))
# CMU14
STEEL_CLOSETS.update({'CMU3DMapStockLocker' + p: (base, door) for p, (base, door, _) in STOCK_LOCKERS.items()})
# CMU14 prior: MODELS = frozenset((*STEEL_CLOSETS, COMMAND_CASE, *SHIP_LOCKERS, *STAFF, *MORTUARY, MODEL, SECURE, ENGINEER, HYDRO, TSEPA, SALVAGE, *GRAVES, *COFFINS, *CRATES, *WARDROBES))
BOOKCASE = 'CMU3DMapBookcase'
MODELS = frozenset((BOOKCASE, *STEEL_CLOSETS, COMMAND_CASE, *SHIP_LOCKERS, *STAFF, *MORTUARY, MODEL, SECURE, ENGINEER, HYDRO, TSEPA, SALVAGE, *GRAVES, *COFFINS, *CRATES, *WARDROBES))


def resolve_mortuary(instance, model, defaults, saved, missing):
    from sprite_states import vector2
    direction, tray_offset = MORTUARY[model['id']]
    sprite = {**defaults.get('Sprite', {}), **saved.get('Sprite', {})}
    owner = {**defaults.get('EntityStorageVisuals', {}), **saved.get('EntityStorageVisuals', {})}
    storage = {**defaults.get('EntityStorage', {}), **saved.get('EntityStorage', {})}
    opened = storage.get('open', False)
    layers = [{'state':'sarcophagus1','map':['enum.StorageVisualLayers.Base']},
              {'state':'sarcomat','visible':False,'offset':tray_offset,'map':['enum.StorageVisualLayers.Door']}]
    try:
        offset_matches = vector2(sprite.get('offset')) == vector2(model['sourceSpriteOffset'])
    except (KeyError, TypeError, ValueError):
        offset_matches = False
    if (instance.get('matchKind') != 'exact' or missing or type(opened) is not bool or not offset_matches
            or sprite != dict(type='Sprite', sprite=model['referenceRsi'], drawdepth='SmallObjects', noRot=True,
                              offset=sprite.get('offset'), enableOverrideDir=True, overrideDir=direction, layers=layers)
            or owner.get('stateBaseClosed') != 'sarcophagus1' or owner.get('stateBaseOpen') != 'sarcophagus0'
            or owner.get('stateDoorOpen') != 'sarcomat' or owner.get('stateDoorClosed') is not None
            or set(saved.get('Appearance', {})) - {'type'} or 'Paintable' in defaults):
        instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                        unsupportedState='Hunter sarcophagus requires its saved case, direction and offset tray')
        return False
    state = 'sarcophagus0' if opened else 'sarcophagus1'
    instance.update(spriteState=state, spriteFrame=0, referenceState=state, spriteStateTint='#FFFFFF')
    return True


def resolve_scene_pose(instance, model, defaults, saved, missing):
    # CMU14 - preserve unresolved saved storage.
    if model['id'] == BOOKCASE:
        # EntityTableContainerFill runs after map loading. Do not guess the
        # random book count or draw a saved container as an empty shelf.
        expected = dict(type='Sprite', sprite='Structures/Furniture/bookshelf.rsi', snapCardinals=True,
                        layers=[dict(state='base'),dict(state='book-0'),dict(map=['enum.StorageFillLayers.Fill'])])
        if (instance.get('matchKind') != 'exact' or instance.get('prototype') not in model['sourcePrototypes'] or
                missing or set(saved) - {'Transform'} or defaults.get('Sprite') != expected or
                defaults.get('StorageFillVisualizer') != dict(type='StorageFillVisualizer',
                                                             maxFillLevels=21, fillBaseName='book')):
            instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                            unsupportedState='Bookcase requires its unmodified pre-fill layers')
            return False
        instance.update(spriteState='book-0', spriteFrame=0, referenceState='book-0', spriteStateTint='#FFFFFF')
        return True
    if model['id'] in MORTUARY:
        return resolve_mortuary(instance, model, defaults, saved, missing)
    sprite = defaults.get('Sprite', {})
    owner = defaults.get('EntityStorageVisuals', {})
    containers = saved.get('ContainerContainer', {}).get('containers', {})
    label = containers.get('paper_label', {})
    flagged = {'Sprite','Appearance','Weldable','PaperLabel','ItemSlots','EntityStorageVisuals','GenericVisualizer'}
    bomb_offset = None
    if model['id'] == 'CMU3DMapWardrobeBombsuit' and set(saved.get('Sprite', {})) <= {'type','offset'}:
        from sprite_states import vector2
        try:
            bomb_offset = vector2(saved.get('Sprite', {}).get('offset', (0,0)))
            flagged.remove('Sprite')
        except (TypeError,ValueError):
            pass
    storage = {**defaults.get('EntityStorage', {}), **saved.get('EntityStorage', {})}
    opened = storage.get('open', False)
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: secure = model['id'] in LOCK_BINS or model['id'] in STAFF or model['id'] in SHIP_LOCKERS or model['id'] in (COMMAND_CASE, SECURE, ENGINEER, HYDRO, TSEPA, SALVAGE)
    # CMU14 prior: secure = model['id'] in LOCK_BINS or model['id'] in STAFF or model['id'] in SHIP_LOCKERS or model['id'] in (COMMAND_CASE, SECURE, ENGINEER, HYDRO, TSEPA, SALVAGE, 'CMU3DMapSteelClosetLockerSteel')
    # CMU14 prior: secure = model['id'] in LOCKABLE_STOCK or model['id'] in LOCK_BINS or model['id'] in STAFF or model['id'] in SHIP_LOCKERS or model['id'] in (COMMAND_CASE, SECURE, ENGINEER, HYDRO, TSEPA, SALVAGE, 'CMU3DMapSteelClosetLockerSteel')
    secure = model['id'] == 'CMU3DMapStorageCrateExoticSeeds' or model['id'] in LOCKABLE_STOCK or model['id'] in LOCK_BINS or model['id'] in STAFF or model['id'] in SHIP_LOCKERS or model['id'] in (COMMAND_CASE, SECURE, ENGINEER, HYDRO, TSEPA, SALVAGE, 'CMU3DMapSteelClosetLockerSteel')
    coffin = COFFINS.get(model['id'])
    crate = CRATES.get(model['id'])
    source = '_RMC14/Structures/Storage/Lockers/engineer.rsi' if model['id'] == ENGINEER else coffin or crate or WARDROBES.get(model['id'], RSI)
    source = SHIP_LOCKERS.get(model['id'],source)
    source = STAFF.get(model['id'], source)
    if model['id']==COMMAND_CASE:
        source='_RMC14/Structures/Wallmounts/cmdcabinet.rsi'
        if sprite.get('drawdepth')!='WallMountedItems':
            instance.update(modelId=None, modelStatus=None, matchKind='unmapped', unsupportedState='Unexpected cabinet draw depth')
            return False
        sprite={k:v for k,v in sprite.items() if k!='drawdepth'}
        # The corporate cabinet drops only a storage restriction. Its visual owners are unchanged.
        if missing==['RMCEntityStorageWhitelist'] and saved.get('EntityStorage')=={'type':'EntityStorage','whitelist':None}:
            missing=[]
    if model['id'] == TSEPA:
        source = '_RMC14/Structures/Storage/Lockers/police.rsi'
    if model['id'] == HYDRO:
        source = '_RMC14/Structures/Storage/Lockers/medical_white.rsi'
    base = 'closed' if coffin else 'base'
    layers = COFFIN_LAYERS if coffin else CRATE_LAYERS if crate else SECURE_LAYERS if secure else LAYERS
    if model['id'] in LOCK_BINS:
        # LockSystem publishes Lock.Locked on startup. Both Barkers saves
        # omit only the reader, which does not supply the sprite state.
        if missing == ['AccessReader']:
            missing = None
        layers = [{'state':'base'}, LAYERS[1], LAYERS[2], SECURE_LAYERS[2],
                  {**CRATE_LAYERS[3],'offset':LOCK_BINS[model['id']][1]}]
    if model['id'] in STEEL_BINS:
        # LabelSystem publishes HasLabel at initialization. GenericVisualizer
        # hides the default paper even though its prototype starts visible.
        rules = defaults.get('GenericVisualizer',{}).get('visuals',{}).get(
            'enum.PaperLabelVisuals.HasLabel',{}).get('enum.PaperLabelVisuals.Layer',{})
        if ('PaperLabel' not in defaults or 'ItemSlots' not in defaults or
                rules.get('false',rules.get(False)) != {'visible':False} or
                rules.get('true',rules.get(True)) != {'visible':True}):
            instance.update(baseModelId=model['id'],modelId=None,matchKind='unmapped',
                            unsupportedState='Crate requires the original empty paper slot visualizer')
            return False
        layers = [*LAYERS[:3], {'state':'paper','sprite':'Structures/Storage/Crates/labels.rsi',
                                'map':['enum.PaperLabelVisuals.Layer']}]
        # CMU14 - unkeyed livestock base and exotic seed lock lamp.
        if model['id']=='CMU3DMapStorageCrateLivestock':
            layers = [dict(state='base'),LAYERS[1],dict(layers[-1],offset='-0.25,0.625')]
        elif model['id']=='CMU3DMapStorageCrateExoticSeeds':
            layers = [dict(state='base'),LAYERS[1],LAYERS[2],SECURE_LAYERS[2],dict(layers[-1],offset='-0.5,0')]
    if model['id']==PIZZA:
        layers=[*LAYERS[:3],{'state':'paper','sprite':'Structures/Storage/Crates/labels.rsi','map':['enum.PaperLabelVisuals.Layer']}]
    open_state, closed_state = 'open', 'closed'
    # CMU14 - preserve saved fixture clearances.
    if model['id'] in STEEL_CLOSETS:
        source = 'Structures/Storage/closet.rsi'
        base, closed_state = STEEL_CLOSETS[model['id']]
        open_state = base + '_open'
        layers = [{**layers[0], 'state':'generic'}, {**layers[1], 'state':'generic_door'}, *layers[2:]]
        flagged.update(('Paintable','LockVisuals'))
    if model['id'] == SALVAGE:
        source, base = 'Structures/Storage/closet.rsi', 'mining'
        open_state, closed_state = 'mining_open', 'mining_door'
        layers = [{**layers[0], 'state':'generic'}, {**layers[1], 'state':'generic_door'}, *layers[2:]]
        flagged.add('Paintable')
    if grave := GRAVES.get(model['id']):
        source = f'Structures/Storage/Crates/{grave[0]}_grave.rsi'
        layers = [*GRAVE_LAYERS[:2], {**GRAVE_LAYERS[2], 'offset':grave[1]}]
    locked = {**defaults.get('Lock', {}), **saved.get('Lock', {})}.get('locked', True)
    if secure:
        flagged.add('LockVisuals')
    if (instance['matchKind'] != 'exact' or missing or flagged.intersection(saved) or
            sprite.get('sprite') != source or sprite.get('noRot') is not True or
            sprite.get('layers') != layers or
            secure and ('Lock' not in defaults or defaults.get('LockVisuals', {}) != {'type':'LockVisuals'} or type(locked) is not bool) or
            set(sprite) - {'type','sprite','noRot','layers'} or
            owner.get('stateDoorOpen') != open_state or owner.get('stateDoorClosed') != closed_state or
            owner.get('stateBaseClosed', base if crate or grave else None) != base or owner.get('stateBaseOpen',base) != base or
            type(opened) is not bool or not isinstance(label, dict) or label.get('ent') is not None or
            label.get('ents') or label.get('id') or label.get('pvsDetachedEntities')):
        instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                        unsupportedState='Storage requires its audited case, door and empty overlay slots')
        return False
    state = open_state if opened else closed_state
    if secure and not opened:
        state = 'locked' if locked else 'unlocked'
    instance.update(spriteState=state, spriteFrame=0, referenceState=state, spriteStateTint='#FFFFFF')
    if bomb_offset and any(bomb_offset):
        instance['materialOffset'] = list(bomb_offset)
    return True
# CMU14 - preserve saved fixture clearances.


# CMU14 - fit paired bookcases at projecting wall trim.
def fit_bookcase_row(left, instances, records):
    # The Hybrisa wall trim projects .04 tile beyond its cell.
    grid = records[left['id']]['components']['Transform'].get('parent')
    x,y,_ = left['position']
    trim = False
    right = None
    for other in instances:
        if not other.get('modelId') or records[other['id']]['components']['Transform'].get('parent') != grid:
            continue
        ox,oy,_ = other['position']
        if y != oy:
            continue
        if ox == x+2:
            return
        if other.get('matchKind') != 'exact':
            continue
        if ox == x-1 and other['modelId'] == 'CMU3DHybrisaWall':
            trim = True
        if ox == x+1 and other['modelId'] == BOOKCASE:
            right = other
    if trim and right:
        for item in (left,right):
            item['renderOffset'] = [.042,0,0]


def seat_steel_lockers(instances, records, library):
    # Hybrisa Metro has one steel locker centered on a west-facing grille.
    from build_models import part_bounds
    for locker in instances:
        # CMU14 - keep the pair aligned.
        if locker.get('modelId') == BOOKCASE and locker.get('matchKind') == 'exact':
            fit_bookcase_row(locker, instances, records)
        if locker.get('modelId') != 'CMU3DMapSteelClosetLockerSteel' or locker['matchKind'] != 'exact':
            continue
        for vent in instances:
            if (vent.get('modelId') != 'CMU3DFloorVentPumpWest' or vent['matchKind'] != 'exact' or
                    vent['position'] != locker['position'] or
                    records[vent['id']]['components']['Transform'].get('parent') !=
                    records[locker['id']]['components']['Transform'].get('parent')):
                continue
            high = max(part_bounds(part)[1][2] for part in library[vent['modelId']]['parts'])
            if 0 < high < .2:
                locker['renderOffset'] = [0,0,round(high+.002,6)]
                locker['support'] = dict(entity=vent['id'], height=high, method='steel locker on vent grille')
            break
