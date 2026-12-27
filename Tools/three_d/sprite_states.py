"""Single visible RSI-layer compositions; native timing remains owned by the source sprite."""
from __future__ import annotations

import json
import math
import re
# CMU14 - tools, clothes and other models share the loose prefix.
from loose_item_states import PREFIX as GROUND_PREFIX, SOURCES as GROUND_SOURCES, startup as ground_startup
from candle_states import CANDLES, RSI as candle_rsi
from fire_cabinet_states import AXE_POSES, is_cabinet
from architecture_barricade_pose import dry_acid_placeholder, saved_barricade_override
from dice_states import DICE, RSI as DICE_RSI, faces as dice_faces, snapshot as dice_snapshot
# CMU14 - preserve saved fixture clearances.
from med_panel_states import PANELS, snapshot as med_panel_snapshot
from telecom_states import MODELS as TELECOM_MODELS, snapshot as telecom_snapshot

GROUND_STARTUP_MODELS = frozenset(GROUND_PREFIX + owner for owner in GROUND_SOURCES)
FIELDS = ('spriteStates', 'sourceSpriteOffset', 'sourceSpriteRotates', 'sourcePinnedFacing')
SPECIALIST_AID_CASES = {'CMU3DMapBurnAidCase', 'CMU3DMapToxinAidCase', 'CMU3DMapRadiationAidCase'}
AID_CASES = SPECIALIST_AID_CASES | {'CMU3DMapFirstAidCase', 'CMU3DMapFirstAidWallCase'}
ARCADES = {'CMU3DShopSpaceVillainArcade','CMU3DShopBlockGameArcade'}
COLMARTECH_VENDORS = {'CMU3DMapColMarTechEquipment','CMU3DMapColMarTechFood','CMU3DMapColMarTechGuns',
                      'CMU3DMapUniformRackClothing',
                      'CMU3DMapUniformRackDress',
                      'CMU3DMapUniformRackExperimental',
                      'CMU3DMapUniformRackGear',
                      'CMU3DMapUniformRackMedicalGear',
                      'CMU3DShipColMarTechClothing','CMU3DShipColMarTechPolice',
                      'CMU3DShipColMarTechMedicalGear',
                      'CMU3DShipColMarTechCombatTechnicianGear',
                      'CMU3DShipColMarTechFireteamLeaderGear',
                      'CMU3DShipColMarTechGear',
                      'CMU3DShipColMarTechSmartGunOperatorGear',
                      'CMU3DShipColMarTechSpecialistGear',
                      'CMU3DShipColMarTechMedicalEquipment',
                      'CMU3DShipColMarTechIntel',
                      'CMU3DShipColMarTechRequisitionsAmmo',
                      'CMU3DShipColMarTechMedical','CMU3DShipColMarTechMedicalRaisedDeck','CMU3DShipColMarTechMedicalInset',
                      'CMU3DShipColMarTechAttachments','CMU3DShipColMarTechCargoAmmo',
                      'CMU3DShipColMarTechCargoAttachments','CMU3DShipColMarTechCargoGuns'}
LAYERED_VENDORS = COLMARTECH_VENDORS | {
    'CMU3DMapNanoMed','CMU3DMohawkNanoMedNorth','CMU3DMohawkNanoMedWest','CMU3DMohawkNanoMedEast',
}
INCOMPATIBLE = ('doorButtonStates', 'frameAnimations', 'doorSpriteStates', 'doorAnimationDurations',
                'poweredLightStates', 'barricadeDamageStates', 'barricadeWiredStates', 'barricadeAcidStates',
                'alternateDoorModel', 'alternateFoldModel', 'randomSpritePrototypes', 'randomSpriteLayer',
                'wallMounted', 'wallFacingTargets', 'backWallMountTargets', 'windowMountTargets',
                'panelEndTargets', 'openingFacingTargets', 'faceAwayFromWall', 'connectToNeighbours',
                'cornerSurfaces', 'terrainCutoutTargets', 'supportSurface', 'supportSurfaces')


def vector2(value):
    values = value.split(',') if isinstance(value, str) else value
    if not isinstance(values, (list, tuple)) or len(values) != 2:
        raise ValueError('Expected two finite sprite-offset coordinates')
    result = tuple(float(v) for v in values)
    if not all(math.isfinite(v) and abs(v) <= 32 for v in result):
        raise ValueError('Sprite offset is nonfinite or outside the model budget')
    return result


def contact_parts(parts):
    from build_models import part_bounds
    bounds = [(part, part_bounds(part)[0][2]) for part in parts]
    bottom = min(z for _, z in bounds)
    return [{k:v for k,v in part.items() if k not in ('surface','color')} for part,z in bounds if z == bottom]


def validate(model, validate_model):
    states = model.get('spriteStates')
    directions = model.get('sourceDirections', 1)
    direction = model.get('referenceDirection', 0)
    rotating = model.get('sourceSpriteRotates', False)
    pinned = model.get('sourcePinnedFacing', False)
    if type(pinned) is not bool or pinned and (rotating or model.get('useEntityRotation') or model.get('directionalModels') or
            'referenceDirection' not in model or model.get('yawOffset', 0) != 0):
        raise ValueError('A pinned sprite model requires a fixed source frame and independent entity yaw')
    static_surface_mount = (rotating and model.get('placement') == 'surface' and isinstance(states, dict) and
        len(states) == 1 and all(isinstance(s, dict) and isinstance(s.get('frames'), list) and len(s['frames']) == 1
                                 for s in states.values()))
    incompatible = tuple(k for k in INCOMPATIBLE if not (static_surface_mount and k == 'backWallMountTargets'))
    static_pinned = pinned and isinstance(states, dict) and len(states) == 1 and all(
            isinstance(s, dict) and isinstance(s.get('frames'), list) and len(s['frames']) == 1 for s in states.values())
    if static_pinned:
        # Static pinned furniture exposes the same validated support boxes in every presentation.
        incompatible = tuple(k for k in incompatible if k not in ('supportSurface', 'supportSurfaces'))
    # CMU14 - preserve saved fixture clearances.
    if (model['id'] in ('CMU3DMapCourtHoopEast','CMU3DMapCourtHoopWest') and directions==4 and
            model.get('referencePrototype')=='RMCBasketballHoop' and
            model.get('referenceRsi')=='_RMC14/Structures/basketball_hoop.rsi' and
            model.get('backWallMountTargets')==['RMCBarricadeWireRail'] and set(states or {})=={'hoop'}):
        incompatible=tuple(k for k in incompatible if k!='backWallMountTargets')
    if (model['id']=='CMU3DMapFirstAidWallCase' and rotating and
            model.get('referenceRsi')=='_RMC14/Objects/Medical/first_aid_kits.rsi' and
            set(states or {})=={'firstaid','kit_empty'}):
        incompatible=tuple(k for k in incompatible if k!='backWallMountTargets')
    if (model['id'].startswith('CMU3DMapCigaretteVendor') and set(states or {})=={'off','normal-unshaded','broken','panel'} or
            model['id']=='CMU3DMapCashSnackVendor' and set(states or {})=={'off','normal-unshaded'}):
        incompatible=tuple(k for k in incompatible if k!='faceAwayFromWall')
        if model['id']=='CMU3DMapCashSnackVendor' and model.get('faceAwayFromWall'):
            incompatible=tuple(k for k in incompatible if k!='backWallMountTargets')
    nanomed = (model.get('id') == 'CMU3DMapNanoMed' and
               model.get('referenceRsi') == '_RMC14/Structures/Machines/VendingMachines/nanomed.rsi' and
               model.get('referenceState') == 'normal-unshaded' and
               set(states or {}) == {'off','normal-unshaded','eject-unshaded','deny-unshaded'})
    intercom = (model.get('id')=='CMU3DWallIntercom' and set(states or {})=={'intercom-p','intercom','speaker','broadcasting'}
                and model.get('referenceRsi')=='_RMC14/Structures/Wallmounts/intercom.rsi')
    display = (model['id'].startswith('CMU3DMapHybrisaDisplay') and
               model.get('referenceRsi') == '_RMC14/Structures/hybrisa_computer_props.rsi' and
               set(states or {}) == {model.get('referenceState')})
    # CMU14 - only the stock single-state dartboard uses the saved display artwork.
    if (model['id']=='CMU3DMapDartBoard' and model.get('referencePrototype')=='TargetDarts' and
            model.get('referenceRsi')=='Objects/Fun/Darts/target.rsi' and directions==1 and not rotating and
            set(states or {})=={'target_dart'} and model.get('referenceState')=='target_dart'):
        display = True
    # CMU14 - stock notice board.
    if (model['id']=='CMU3DMapCorkBoard' and model.get('referencePrototype')=='NoticeBoard' and
            model.get('referenceRsi')=='Structures/Wallmounts/noticeboard.rsi' and
            set(states or {})=={'noticeboard'} and model.get('referenceState')=='noticeboard'):
        display = True
    if (model['id'].startswith('CMU3DMapSignalControl') and directions==4 and
            set(states or {})=={model.get('referenceState')} and
            (model.get('referenceRsi'),model.get('referenceState')) in (
                ('Structures/Wallmounts/switch.rsi','base'),
                ('Structures/Wallmounts/switch-frame.rsi','caution'),
                ('Structures/Wallmounts/switch-frame.rsi','caution-security'))):
        display = True
    # CMU14 - preserve saved fixture clearances.
    if model['id'].startswith('CMU3DMapStockApc'):
        from stock_apc_states import IDS, ART, OWNERS, STATES
        if (directions==4 and type(direction) is int and 0<=direction<4 and model['id']==IDS[direction] and model.get('referencePrototype')==OWNERS[0] and
                model.get('referenceRsi')==ART and set(states or {})==set(STATES)):
            display = True
    # CMU14 - only these state sets come from the Charon fixture sheets.
    if (model.get('referencePrototype') == 'CMUCharonsCrucibleTransmitterSaveStationColonyNet' and
            model.get('referenceRsi') == 'CMU14/Structures/CharonsCrucible/phone.rsi' and directions == 4 and
            type(direction) is int and 0 <= direction < 4 and rotating and
            model['id'] == 'CMU3DCharonFixturePhone' + ('South','North','East','West')[direction] and
            set(states or {}) == {'savestation_phone','savestation_phone_ring','savestation_phone_ear'} or
            model.get('referencePrototype') == 'CMUCharonsCrucibleMachineryNewscasterSeegson' and
            model.get('referenceRsi') == 'CMU14/Structures/CM13/terminals.rsi' and directions == 1 and
            model['id'] == 'CMU3DCharonFixtureNews' and not rotating and set(states or {}) == {'altnewscaster_normal'}):
        incompatible = tuple(k for k in incompatible if k != 'wallMounted')
    if model.get('wallMounted') and (nanomed or intercom or display or is_cabinet(model) and set(states or {}) == {model.get('referenceState')}):
        incompatible = tuple(k for k in incompatible if k != 'wallMounted')
        if display or model['id'] in AXE_POSES:
            incompatible = tuple(k for k in incompatible if k != 'backWallMountTargets')
    if type(rotating) is not bool or rotating and (model.get('floorOpening') or model.get('ceilingOpening')):
        raise ValueError('sourceSpriteRotates requires an explicit boolean independent of slab openings')
    orbital_seat = (model.get('referencePrototype') == 'RMCOrbitalCannonChair' and
                    model.get('referenceRsi') == '_RMC14/Structures/objects.rsi' and
                    model.get('referenceState') == 'ob_chair' and directions == 4 and
                    set(states or {}) == {'ob_chair'})
    # A fixed-facing tabletop display can animate its materials while keeping
    # the same bottom and contact geometry used by the surface solver.
    animated_surface = pinned and not static_pinned and model.get('placement') == 'surface' and isinstance(states, dict)
    if (model['id'] == 'CMU3DPaperBin' and model.get('referenceRsi') == '_RMC14/Objects/Misc/paper.rsi'
            and directions == 1 and not model.get('useEntityRotation') and set(states or {}) == {'paper_bin0', 'paper_bin1'}):
        animated_surface = model.get('placement') == 'surface'
    owner = model.get('referencePrototype')
    # CMU14 - preserve saved fixture clearances.
    if (owner == 'CMUBosenmoriExactf09fa2fa3b1465b2' and model['id'] == 'CMU3DMapBosenScrap' and
            model.get('referenceRsi') == 'CMU14/Bosenmori/Exact/7a1e0023eb742390ac1e.rsi' and
            set(states or {}) == {'source'} and directions == 1 and not model.get('useEntityRotation') and not rotating):
        animated_surface = model.get('placement') == 'surface'
    if (owner in DICE and model['id'] == 'CMU3DMap' + owner and model.get('referenceRsi') == DICE_RSI
            and set(states or {}) == dice_faces(DICE[owner]) and directions == 1
            and not model.get('useEntityRotation') and not rotating):
        animated_surface = model.get('placement') == 'surface'
    if (owner in CANDLES or owner in ('RMCCandle', 'RMCCandle4')) and model['id'] == 'CMU3DMap' + owner:
        rsi = candle_rsi if owner in CANDLES else '_RMC14/' + candle_rsi
        expected = CANDLES[owner][2] if owner in CANDLES else ('candle1' if owner == 'RMCCandle' else 'candle4')
        if (model.get('referenceRsi') == rsi and set(states or {}) == {expected} and
                directions == 1 and not model.get('useEntityRotation') and not rotating):
            animated_surface = model.get('placement') == 'surface'
    if (model['id']=='CMU3DCoffeeMachineCloud' and model.get('referenceRsi')=='CMU14/Structures/Furniture/coffee_machine.rsi'
            and directions==1 and not rotating and not model.get('useEntityRotation') and
            set(states or {})=={'coffee_empty_on','coffee_cup','coffee_cup_generic','coffee_mug','coffee_mug_wy','coffee_mug_uscm'}):
        animated_surface=model.get('placement')=='surface'
    if (model['id']=='CMU3DShipWoodTelevision' and model.get('referenceRsi')=='Structures/Machines/computers.rsi'
            and directions==1 and not rotating and not model.get('useEntityRotation') and
            set(states or {})=={'television','detective_television'}):
        animated_surface=model.get('placement')=='surface'
    if (model['id']=='CMU3DShipLabScanner' and model.get('referenceRsi')=='_RMC14/Structures/Machines/Science/reagent_analyzer.rsi'
            and directions==1 and not rotating and not model.get('useEntityRotation') and
            set(states or {})=={'base','sample','error','processing','failed','finished'}):
        animated_surface=model.get('placement')=='surface'
    if (model['id']=='CMU3DShipRequisitionLaptop' and model.get('referenceRsi')=='CMU14/Bosenmori/Exact/33f02f49f1f6a965daa2.rsi'
            and directions==1 and not rotating and not model.get('useEntityRotation') and set(states or {})=={'source'}):
        animated_surface=model.get('placement')=='surface'
    # CMU14 - keep vial animation on its saved support.
    if (model['id']=='CMU3DShipWorktopVials' and model.get('referenceRsi')=='CMU14/Bosenmori/Exact/00b0bc6030959750a65f.rsi'
            and directions==1 and not rotating and not model.get('useEntityRotation') and set(states or {})=={'source'}):
        animated_surface=model.get('placement')=='surface'
    # CMU14 - plant-26 blooms above an invariant ceramic contact footprint.
    if (model['id'] == 'CMU3DUpstreamPottedPlant26' and owner == 'PottedPlant26' and
            model.get('referenceRsi') == 'Structures/Furniture/potted_plants.rsi' and
            directions == 1 and not rotating and not model.get('useEntityRotation') and
            set(states or {}) == {'plant-26'}):
        animated_surface = model.get('placement') == 'surface'
    footprint = contact_parts(model['parts']) if animated_surface else None
    if (not isinstance(states, dict) or not 1 <= len(states) <= 32 or model.get('referenceState') not in states or
            not model.get('referenceRsi') or type(directions) is not int or directions not in (1, 4, 8) or type(direction) is not int or
            not 0 <= direction < directions or 'sourceSpriteOffset' not in model or
            model.get('placement', 'floor') not in (('floor', 'surface') if rotating or orbital_seat or static_pinned or animated_surface else ('floor',)) or any(model.get(k) for k in incompatible) or
            'doorState' in model or 'folded' in model or
            model.get('bakedSpriteTint', '#FFFFFF').upper() not in ('#FFFFFF', '#FFFFFFFF') or
            directions > 1 and not pinned and model['id'] not in ARCADES and (len(model.get('directionalModels', [])) != directions or 'referenceDirection' not in model)):
        raise ValueError('Sprite states require a matching directional RSI model and explicit source offset')
    offset = vector2(model['sourceSpriteOffset'])
    template = {k: v for k, v in model.items() if k not in FIELDS}
    checked = {}
    for state, definition in states.items():
        # CMU14 - saved pastry and candy display.
        # The baked cookie uses a literal exclamation-mark state in its RSI.
        cookie = (model['id']=='CMU3DMapSweetFoodBakedCookie' and state=='COOKIE!!!' and
                  model.get('referenceRsi')=='Objects/Consumable/Food/Baked/misc.rsi')
        if (not isinstance(state, str) or not cookie and not re.fullmatch(r'(?:[A-Za-z0-9_][A-Za-z0-9_.-]*|[0-9]+,[0-9]+)', state) or
                not isinstance(definition, dict) or set(definition) != {'frames', 'delays'}):
            raise ValueError('Sprite state requires a safe source state, frames and delays')
        frames, delays = definition['frames'], definition['delays']
        if (not isinstance(frames, list) or not 1 <= len(frames) <= 64 or not isinstance(delays, list) or
                len(frames) != len(delays) or any(type(d) not in (int, float) or not math.isfinite(d) or d <= 0 for d in delays) or
                not math.isfinite(sum(delays))):
            raise ValueError('Sprite frames require matching finite positive source delays')
        validated = []
        for frame in frames:
            if not isinstance(frame, dict) or set(frame) != {'parts'}:
                raise ValueError('Each sprite frame must contain only parts')
            validated.append({'parts': validate_model({**template, 'parts': frame['parts']})['parts']})
            if animated_surface and contact_parts(validated[-1]['parts']) != footprint:
                raise ValueError('Animated pinned surface props require a fixed contact footprint')
        checked[state] = {'frames': validated, 'delays': delays[:]}
    if checked[model['referenceState']]['frames'][0]['parts'] != model['parts']:
        raise ValueError('Default sprite geometry must equal referenceState frame zero')
    return {**model, 'spriteStates': checked, 'sourceSpriteOffset': offset}


LIT_GARMENTS = ('CMU3DMapLockerWearCMArmorM3VLBallistics', 'CMU3DMapLockerWearRMCArmorTMCCAlt',
                'CMU3DMapOuterwearCMArmorM3Medium',
                'CMU3DMapOuterwearRMCArmorCBRNAdvanced',
                'CMU3DMapOuterwearRMCArmorM4RLight',
                'CMU3DMapOuterwearRMCArmorM4RMarshallMedium',
                'CMU3DMapOuterwearRMCArmorTMCC',
                'CMU3DMapOuterwearRMCArmourM4TSEPA')
GARMENT_LAMP = '_RMC14/Objects/Clothing/OuterClothing/Armor/armor_overlays.rsi'


# CMU14 - preserve saved fixture clearances.
CERAMIC_POSES = {
    'disposal': ('disposal', 'dispover-ready'),
    'disposal-charging': ('disposal-charging', 'dispover-charge'),
    'condisposal': ('condisposal', None),
    'disposal-dark': ('disposal', None),
    'disposal-charging-dark': ('disposal-charging', None),
    'disposal-red': ('disposal', 'dispover-charge'),
    'disposal-charging-green': ('disposal-charging', 'dispover-ready'),
}


def validate_source(model, resource_file):
    """Require the native RSI frame index to identify the same time interval in every direction."""
    folder = resource_file(model['referenceRsi'])
    if folder is None or not (folder / 'meta.json').is_file():
        raise ValueError(f"{model['id']}: source RSI metadata was not found")
    meta = json.loads((folder / 'meta.json').read_text(encoding='utf-8-sig'))
    states = {s['name']: s for s in meta['states']}
    # CMU14 - preserve saved fixture clearances.
    if model['id'].startswith('CMU3DMapCeramic'):
        if (model['referenceRsi'] != 'Structures/Furniture/toilet.rsi' or
                set(model['spriteStates']) != set(CERAMIC_POSES) or
                any(states.get(k,{}).get('directions') != 4 or states[k].get('delays',[[1]]*4) != [[1]]*4
                    for pair in CERAMIC_POSES.values() for k in pair if k)):
            raise ValueError('Ceramic disposal requires all four static directions for the bowl and lamp')
        states = {key:states[base] for key,(base,_) in CERAMIC_POSES.items()}
    if model['id'] in LIT_GARMENTS:
        overlay = resource_file(GARMENT_LAMP)
        if not overlay:
            raise ValueError('Missing clothing lamp source')
        lamp_meta = json.loads((overlay / 'meta.json').read_text(encoding='utf-8-sig'))
        accents = {s['name']: s for s in lamp_meta['states']}
        if lamp_meta['size'] != meta['size'] or accents.get('lamp-off', {}).get('name') != 'lamp-off':
            raise ValueError('Clothing lamp differs from its source')
        # All mapped garments face south. Keep the base icon's one direction
        # and use only the south row of the directional light overlay.
        if any(accents[k].get('directions') != 4 for k in ('lamp-off', 'lamp-on')):
            raise ValueError('Expected directional clothing lamp')
        states['lamp-on'] = dict(name='lamp-on', delays=accents['lamp-on']['delays'][:1])
    direction, directions = model.get('referenceDirection', 0), model.get('sourceDirections', 1)
    width, height = meta['size']['x'], meta['size']['y']
    if type(width) is not int or type(height) is not int or width <= 0 or height <= 0:
        raise ValueError('RSI frames need positive integer dimensions')
    if model['id'].startswith('CMU3DMapUnaryVentOutlet'):
        # The off pose changes the lamp modulation, not the underlying RSI state.
        if (model.get('referenceRsi') != 'Structures/Piping/Atmospherics/outletinjector.rsi' or
                set(model['spriteStates']) != {'injector','injector-off'} or
                any(states.get(k, {}).get('directions') != 4 or 'delays' in states[k]
                    for k in ('injector','injector-unshaded'))):
            raise ValueError('Outlet injector requires both stock directional layers')
        states['injector-off'] = states['injector']
    # CMU14 - lifter arms use the idle layer.
    if model['id'] == 'CMU3DShipGymLifter':
        if (model.get('referencePrototype') != 'CMUFitnessWeightLifter' or
                model['referenceRsi'] != 'CMU14/Structures/Gym/fitness.rsi' or
                model['referenceState'] != 'fitnesslifter' or
                set(model['spriteStates']) != {'fitnesslifter','fitnesslifter_rest','fitnesslifter2'}):
            raise ValueError('Stack lifter requires its fixed rack and both source poses')
        # The resting arms and frame are cut from the same static source.
        states['fitnesslifter_rest'] = states['fitnesslifter']
    checked = {}
    for name, definition in model['spriteStates'].items():
        source = states.get(name)
        # CMU14 - M40 HIDP shares one idle icon across the four flashing views.
        shared_icon = (model['id'] in {'CMU3DTimerRMCGrenadeIncendiary' + n for n in
                       ('South','North','East','West')} and name == 'icon' and directions == 4 and
                       model['referencePrototype'] == 'RMCGrenadeIncendiary' and
                       model['referenceRsi'] == '_RMC14/Objects/Weapons/Grenades/m40hidp.rsi' and
                       set(model['spriteStates']) == {'icon','primed'})
        source_count = 1 if shared_icon else directions
        if source is None or source.get('directions', 1) != source_count:
            raise ValueError(f"{model['id']}: missing source state or incorrect directions: {name}")
        sheet_delays = source.get('delays', [[1]] * source_count)
        if (not isinstance(sheet_delays, list) or len(sheet_delays) != source_count or
                any(not isinstance(row, list) or not row or
                    any(type(d) not in (int, float) or not math.isfinite(d) or d <= 0 for d in row)
                    for row in sheet_delays)):
            raise ValueError(f"{model['id']}: invalid source frame delays: {name}")
        if model['id']=='CMU3DBushGravityGenerator' and name=='on':
            core=resource_file('Structures/Machines/gravity_generator_core.rsi')
            meta_core=json.loads((core/'meta.json').read_text(encoding='utf-8-sig'))
            if (model['referenceRsi']!='Structures/Machines/gravity_generator.rsi' or (width,height)!=(96,96)
                    or sheet_delays!=[[1]] or meta_core['size']!={'x':32,'y':32}):
                raise ValueError('The gravity assembly requires the original centered core and static base')
            sheet_delays=next(s['delays'] for s in meta_core['states'] if s['name']=='activated')
        delays = sheet_delays * directions if shared_icon else sheet_delays
        if model['id'] in ARCADES and name.startswith('screen_'):
            # The three other elevations each refer to one empty screen frame.
            # Robust folds all directions onto a common millisecond clock.
            if direction != 0 or directions != 4 or any(len(row) != 1 for row in sheet_delays[1:]):
                raise ValueError('Arcade screen must use its measured four-direction source clock')
            folded = list(sheet_delays[0])
            folded[-1] = round(folded[-1] + max(map(sum, sheet_delays)) - sum(folded), 6)
            delays = [folded] * directions
        if (any(row != delays[0] for row in delays[1:]) or
                len(delays[direction]) != len(definition['frames']) or
                len(delays[direction]) != len(definition['delays']) or
                any(not math.isclose(a, b, rel_tol=1e-7, abs_tol=1e-8) for a, b in zip(delays[direction], definition['delays']))):
            raise ValueError(f"{model['id']}: source frame count or timing differs: {name}")
        checked[name] = sheet_delays
    return folder, (width, height), checked


# CMU14 - match the storage and weld visualizers, in stock draw order.
def fire_locker_image(folder, state):
    from PIL import Image
    image = Image.open(folder / 'fire.png').convert('RGBA')
    door = 'fire_open' if state == 'fire_open' else 'fire_door'
    image.alpha_composite(Image.open(folder / (door + '.png')).convert('RGBA'))
    if state == 'welded':
        image.alpha_composite(Image.open(folder / 'welded.png').convert('RGBA'))
    return image


def viewer_references(model, resource_file, png_bytes):
    from PIL import Image
    folder, (width, height), source = validate_source(model, resource_file)
    direction = model.get('referenceDirection', 0)
    outputs, references = {}, {}
    for state, definition in model['spriteStates'].items():
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: if model['id'] in LIT_GARMENTS:
        # CMU14 prior: if model['id'].startswith('CMU3DMapUnaryVentOutlet'):
        # CMU14 - compose the visible load overlay over the magazine shell.
        # CMU14 prior: if model['id'] == 'CMU3DShipGymLifter' and state == 'fitnesslifter_rest':
        # CMU14 - use the two declared magazine layers.
        # CMU14 prior: if model['id'].startswith('CMU3DMapMagazine') and state == 'mag-1':
        # CMU14 prior: sheet = Image.open(folder / 'base.png').convert('RGBA')
        # CMU14 prior: sheet.alpha_composite(Image.open(folder / 'mag-1.png').convert('RGBA'))
        # CMU14 - the visible speedloader overlay always sits above the base frame.
        # CMU14 - show the combined original layers, including the fill and lid markings.
        # CMU14 prior: if model['id'].startswith('CMU3DMapModular'):
        # CMU14 - the generic visualizer reserves a second layer above the closed ration.
        if model['id'].startswith('CMU3DMapRation'):
            sheet = Image.open(folder / 'closed.png').convert('RGBA')
            sheet.alpha_composite(Image.open(folder / (state + '.png')).convert('RGBA'))
        # CMU14 prior: if model['id'].startswith('CMU3DMapSidearm'):
        elif model['id'].startswith('CMU3DMapSidearm'):
            from ground_sidearms import composite
            sheet = composite(folder, state)
        # CMU14 prior: if model['id'] == 'CMU3DMapWallFireLocker':
        elif model['id'] == 'CMU3DMapWallFireLocker':
            sheet = fire_locker_image(folder, state)
        elif model['id'].startswith('CMU3DMapModular'):
            from modular_supplies import reference_image
            sheet = reference_image(model, folder, state)
        # CMU14 prior: if model['id'].startswith('CMU3DMapMagazineSpeedloader') and state != 'base':
        elif model['id'].startswith('CMU3DMapMagazineSpeedloader') and state != 'base':
            sheet = Image.open(folder / 'base.png').convert('RGBA')
            sheet.alpha_composite(Image.open(folder / (state + '.png')).convert('RGBA'))
        # CMU14 prior: if model['id'].startswith('CMU3DMapMagazine') and state == model['referenceState']:
        elif model['id'].startswith('CMU3DMapMagazine') and state == model['referenceState']:
            body, = set(model['spriteStates']) - {state}
            sheet = Image.open(folder / (body + '.png')).convert('RGBA')
            sheet.alpha_composite(Image.open(folder / (state + '.png')).convert('RGBA'))
        elif model['id'] == 'CMU3DShipGymLifter' and state == 'fitnesslifter_rest':
            sheet = Image.open(folder / 'fitnesslifter.png').convert('RGBA')
        elif model['id'].startswith('CMU3DMapUnaryVentOutlet'):
            from build_models import rgba, stock_sprite_modulation
            sheet = Image.open(folder / 'injector.png').convert('RGBA')
            lamp = Image.open(folder / 'injector-unshaded.png').convert('RGBA')
            sheet.alpha_composite(stock_sprite_modulation(lamp, rgba('#5EFF5E' if state == 'injector' else '#990000')))
        elif model['id'].startswith('CMU3DMapCeramic'):
            body, lamp = CERAMIC_POSES[state]
            sheet = Image.open(folder / (body+'.png')).convert('RGBA')
            if lamp:
                with Image.open(folder / (lamp+'.png')) as light:
                    sheet.alpha_composite(light.convert('RGBA'))
        elif model['id'] in LIT_GARMENTS:
            base = Image.open(folder / 'icon.png').convert('RGBA')
            with Image.open(resource_file(GARMENT_LAMP) / 'lamp-off.png') as layer:
                base.alpha_composite(layer.convert('RGBA').crop((0, 0, width, height)))
            sheet = base
            if state == 'lamp-on':
                sheet = Image.new('RGBA', (width * len(source[state][0]), height))
                with Image.open(resource_file(GARMENT_LAMP) / 'lamp-on.png') as layer:
                    for i in range(len(source[state][0])):
                        x, y = i % (layer.width // width) * width, i // (layer.width // width) * height
                        sheet.paste(base, (i * width, 0))
                        sheet.alpha_composite(layer.convert('RGBA').crop((x, y, x+width, y+height)), (i * width, 0))
        else:
            sheet = Image.open(folder / (state + '.png')).convert('RGBA')
        if model['id']=='CMU3DBushGravityGenerator' and state=='on':
            core=resource_file('Structures/Machines/gravity_generator_core.rsi')
            with Image.open(core/'activated.png') as raw:
                glow=raw.convert('RGBA')
            if sheet.size!=(96,96) or glow.size!=(64,64):
                raise ValueError('Unexpected gravity field sheet')
            composed=Image.new('RGBA',(192,192))
            for i in range(4):
                x,y=(i%2)*32,(i//2)*32
                projected=sheet.copy()
                projected.alpha_composite(glow.crop((x,y,x+32,y+32)),(32,32))
                composed.paste(projected,(x*3,y*3))
            sheet=composed
        if sheet.width % width or sheet.height % height or sheet.width // width * (sheet.height // height) < sum(map(len, source[state])):
            raise ValueError(f"{model['id']}: source sheet does not contain all frames: {state}")
        references[state] = []
        for frame in range(len(definition['frames'])):
            source_direction = 0 if len(source[state]) == 1 else direction
            index = sum(len(row) for row in source[state][:source_direction]) + frame
            x, y = index % (sheet.width // width) * width, index // (sheet.width // width) * height
            image = sheet.crop((x, y, x + width, y + height))
            # CMU14 - preserve saved fixture clearances.
            # CMU14 - select the unoccupied ChemMaster and its screen.
            # CMU14 prior: if model['id'] in PANELS and state == PANELS[model['id']][2]:
            if (model['id'] in PANELS and state == PANELS[model['id']][2] or
                    model['id'] == 'CMU3DMapMixerCase' and state == 'mixer_screens'):
                with Image.open(folder/(model['referenceState']+'.png')) as case:
                    image = Image.alpha_composite(case.convert('RGBA'), image)
            # CMU14 - preserve saved fixture clearances.
            if model['id'].startswith('CMU3DMapStockApc') and state!='base':
                with Image.open(folder/'base.png') as base:
                    x0,y0=direction%(base.width//width)*width,direction//(base.width//width)*height
                    image=Image.alpha_composite(base.convert('RGBA').crop((x0,y0,x0+width,y0+height)),image)
            if model['id'].startswith('CMU3DMapOfficePaper'):
                from author_map_officepaper import composite
                def read_office(name):
                    with Image.open(folder/(name+'.png')) as layer:
                        return layer.convert('RGBA')
                image = composite(model['referencePrototype'],state,read_office)
            if model['id'].startswith('CMU3DMapLetterhead'):
                from author_map_letterhead import composite
                def read_paper(name):
                    with Image.open(folder/(name+'.png')) as layer:
                        return layer.convert('RGBA')
                image = composite(model['referencePrototype'],state,read_paper)
            if model['id']=='CMU3DMapEngineeringStockRMCEngineerKit' and state=='toolkit_empty':
                with Image.open(folder/'toolkit.png') as base:
                    image = Image.alpha_composite(base.convert('RGBA'),image)
            if model['id'].startswith('CMU3DMapStationFood'):
                from author_map_stationfood import composite
                def read_food(name):
                    with Image.open(folder/(name+'.png')) as source_layer:
                        return source_layer.convert('RGBA')
                image = composite(model['referencePrototype'],state,read_food)
            if model['id'].startswith('CMU3DMapCarryBag') and state in ('open','closed'):
                with Image.open(folder/'icon.png') as base:
                    image = Image.alpha_composite(base.convert('RGBA'),image)
            if model['id']=='CMU3DMapDrinkStockRMCBeerPack':
                for count in range(int(state[-1])-1,0,-1):
                    with Image.open(folder/f'6-pack-{count}.png') as layer:
                        image=Image.alpha_composite(layer.convert('RGBA'),image)
            if model['id'].startswith(('CMU3DShipVideoBank','CMU3DShipWallTelevision','CMU3DShipWoodTelevision','CMU3DShipMedbayDispenser','CMU3DShipIndustrialMixer','CMU3DShipLabDispenser','CMU3DShipLabStim')) and state!=model['referenceState']:
                with Image.open(folder/(model['referenceState']+'.png')) as case:
                    col=direction%(case.width//width)*width
                    row=direction//(case.width//width)*height
                    image=Image.alpha_composite(case.convert('RGBA').crop((col,row,col+width,row+height)),image)
            if model['id']=='CMU3DShipFreezer' and state=='freezerPanelOpen':
                with Image.open(folder/'freezerOff.png') as body:
                    image=Image.alpha_composite(body.convert('RGBA'),image)
            if model['id'].startswith('CMU3DShipAirAlarm') and state!='base':
                with Image.open(folder/'base.png') as body:
                    col=direction%(body.width//width)*width
                    row=direction//(body.width//width)*height
                    image=Image.alpha_composite(body.convert('RGBA').crop((col,row,col+width,row+height)),image)
            if model['id']=='CMU3DMapGasCanisterLiquidOxygen' and state!='blue':
                with Image.open(folder/'blue.png') as tank:
                    base=tank.convert('RGBA')
                if state in ('can-o0','can-o1','can-o2','can-o3'):
                    with Image.open(folder/'unlocked.png') as lock:
                        base=Image.alpha_composite(base,lock.convert('RGBA'))
                image=Image.alpha_composite(base,image)
            if model['id']=='CMU3DShipPortableGenerator' and state=='portgen3on_unlit':
                with Image.open(folder/'portgen3on.png') as body:
                    col=frame%(body.width//width)*width
                    row=frame//(body.width//width)*height
                    image=Image.alpha_composite(body.convert('RGBA').crop((col,row,col+width,row+height)),image)
            if model['id']=='CMU3DShipSmartFridge' and state=='smartfridge':
                for overlay in ('smartfridge_open','smartfridge_door'):
                    with Image.open(folder/(overlay+'.png')) as ink:
                        image=Image.alpha_composite(image,ink.convert('RGBA'))
            if model['id']=='CMU3DShipCellCharger' and state not in ('empty','full'):
                base='full' if state in ('light-charged','light-charging') else 'empty'
                with Image.open(folder/(base+'.png')) as case:
                    image=Image.alpha_composite(case.convert('RGBA'),image)
            if model['id']=='CMU3DShipMopCart' and state.startswith('mopbucket_water-'):
                from author_architecture_ship_bucket import water
                with Image.open(folder/'mopbucket.png') as shell:
                    image=water(shell.convert('RGBA'),image)
            if model['id']=='CMU3DShipWaterCart':
                from PIL import ImageChops
                with Image.open(folder/'highwatertank-2-7.png') as gauge:
                    mask=gauge.convert('RGBA')
                    image=Image.alpha_composite(image,ImageChops.multiply(mask,Image.new('RGBA',mask.size,(0,100,200,255))))
            if model['id'].startswith('CMU3DMapPocket'):
                from pocket_pack_states import source_layers
                layers = source_layers(model['referencePrototype'], state)
                for name in reversed(layers[:-1]):
                    with Image.open(folder / (name + '.png')) as base:
                        image = Image.alpha_composite(base.convert('RGBA'), image)
            if state == 'lighter_flame' and model.get('referencePrototype') in ('RMCLighter','RMCZippo','RMCZippoGold'):
                body = 'lighter_c' if model['referencePrototype']=='RMCLighter' else 'open'
                with Image.open(folder / (body + '.png')) as layer:
                    image = Image.alpha_composite(layer.convert('RGBA'), image)
            if model['id'].startswith('CMU3DMapMarineGasMask'):
                import numpy as np
                from author_map_marine_gas_mask import composite, ID
                color = '#' + (model['id'][len(ID):] or 'FFFFFF')
                with Image.open(folder / 'camo.png') as rubber:
                    image = Image.fromarray(composite(np.asarray(image), np.asarray(rubber.convert('RGBA')), color))
            if model['id'] in AXE_POSES:
                filled, door = AXE_POSES[model['id']]
                with Image.open(folder/'cabinet.png') as case:
                    housing = case.convert('RGBA')
                if filled:
                    with Image.open(folder/'fireaxe.png') as axe:
                        housing.alpha_composite(axe.convert('RGBA'))
                housing.alpha_composite(image)
                if door != 'open':
                    with Image.open(folder/(door+'.png')) as lock:
                        housing.alpha_composite(lock.convert('RGBA'))
                image = housing
            if model['id'].startswith('CMU3DMapWardrobe'):
                with Image.open(folder/'base.png') as case:
                    image=Image.alpha_composite(case.convert('RGBA'),image)
            if model['id'] in ARCADES and state!='arcade':
                with Image.open(folder/'arcade.png') as housing:
                    image=Image.alpha_composite(housing.convert('RGBA').crop((0,0,width,height)),image)
            # CMU14 - preserve saved fixture clearances.
            # CMU14 - preserve saved fixture clearances.
            if model['id'] in ('CMU3DMapHeadwearRMCPowerCellAPC','CMU3DMapHeadwearRMCPowerCellHyperEmpty'):
                with Image.open(folder/'o2.png') as indicator:
                    image = Image.alpha_composite(image,indicator.convert('RGBA'))
            if model['id'].startswith('CMU3DMapSteelCloset'):
                from wooden_cabinet_states import STEEL_CLOSETS
                base,door = STEEL_CLOSETS[model['id']]
                with Image.open(folder/(base+'.png')) as case:
                    housing = case.convert('RGBA')
                if state in ('locked','unlocked'):
                    with Image.open(folder/(door+'.png')) as panel:
                        housing.alpha_composite(panel.convert('RGBA'))
                image = Image.alpha_composite(housing,image)
            if model['id'].startswith(('CMU3DShipLocker','CMU3DMapStaffLocker')) or model['id'] in ('CMU3DMapSalvageLocker', 'CMU3DMapHydroResearchLocker'):
                salvage = model['id'] == 'CMU3DMapSalvageLocker'
                with Image.open(folder/('mining.png' if salvage else 'base.png')) as case:
                    housing=case.convert('RGBA')
                if state in ('locked','unlocked'):
                    with Image.open(folder/('mining_door.png' if salvage else 'closed.png')) as door:
                        housing=Image.alpha_composite(housing,door.convert('RGBA'))
                image=Image.alpha_composite(housing,image)
            if model['id'].startswith('CMU3DMapSubstation'):
                wall = state == 'screen_wall'
                with Image.open(folder/('substation_wall.png' if wall else 'substation.png')) as case:
                    index = direction if wall else 0
                    x = index % (case.width//width) * width
                    y = index // (case.width//width) * height
                    housing = case.convert('RGBA').crop((x,y,x+width,y+height))
                image = Image.alpha_composite(housing, image)
                if not wall:
                    with Image.open(folder/'full.png') as lamp:
                        image.alpha_composite(lamp.convert('RGBA'))
            if model['id'] == 'CMU3DMapSynthStation':
                if state.startswith('borgcharger'):
                    with Image.open(folder/'statn_c100.png') as charge:
                        image.alpha_composite(charge.convert('RGBA'))
                else:
                    with Image.open(folder/'borgcharger0.png') as shell:
                        image = Image.alpha_composite(shell.convert('RGBA'), image)
            if model['id'] == 'CMU3DMapEmptySurgicalTray' and state != 'surgical_tray_base':
                with Image.open(folder/'surgical_tray_base.png') as tray:
                    image = Image.alpha_composite(tray.convert('RGBA'), image)
            if model['id']=='CMU3DMapEmptySMES':
                with Image.open(folder/'smes.png') as shell:
                    if state=='smes':
                        for name in ('smes-oc0','smes-op1'):
                            with Image.open(folder/(name+'.png')) as overlay:
                                image=Image.alpha_composite(image,overlay.convert('RGBA'))
                    else:
                        image=Image.alpha_composite(shell.convert('RGBA'),image)
            if model['id'] in AID_CASES and state=='kit_empty':
                with Image.open(folder/(model['referenceState']+'.png')) as housing:
                    image=Image.alpha_composite(housing.convert('RGBA'),image)
            if (model['id']=='CMU3DMapCashSnackVendor' or model['id'].startswith(('CMU3DMapCigaretteVendor','CMU3DShopCabinet'))) and state in ('normal-unshaded','panel') or (
                    model['id']=='CMU3DShipEquipmentVendor' and state in ('normal-unshaded','deny-unshaded','eject-unshaded','panel')):
                with Image.open(folder/'off.png') as housing:
                    image = Image.alpha_composite(housing.convert('RGBA'),image)
            if model['id']=='CMU3DWallIntercom' and state!='intercom-p':
                with Image.open(folder/'intercom-p.png') as housing:
                    image = Image.alpha_composite(housing.convert('RGBA'),image)
            if (model['id'].startswith(('CMU3DMapStationTube','CMU3DMapSmallWallLight')) or
                    model['id']=='CMU3DMapSmallPostLight') and state == 'glow':
                with Image.open(folder / 'base.png') as housing:
                    image = Image.alpha_composite(housing.convert('RGBA').crop((x,y,x+width,y+height)),image)
            name = f'references/{model["id"]}-{state}-frame{frame}-dir{direction}.png'
            outputs[name] = png_bytes(image)
            references[state].append('../generated/' + name)
    return outputs, references


def frame_order(model, state):
    count = len(model['spriteStates'][state]['delays'])
    order = range(count)
    if state == 'camera' and model['id'].startswith('CMU3DMapShipCameraSweep'):
        # The mapped camera layer declares cycle, which reverses at each end.
        return (*order, *range(count - 2, 0, -1))
    return order


def timeline(model, state):
    time, changes = 0., []
    delays = model['spriteStates'][state]['delays']
    for frame in frame_order(model, state):
        changes.append({'time': time, 'frame': f'{state}:{frame}'})
        time += delays[frame]
    changes.append({'time': time, 'frame': f'{state}:0'})
    return changes


# CMU14 - compose the weight machine in all poses.
def lifter_parts(model, state, frame):
    moving = 'fitnesslifter_rest' if state == 'fitnesslifter' else state
    return [*model['parts'], *model['spriteStates'][moving]['frames'][frame]['parts']]


def model_document(model, build_document):
    from frame_animation import add_clips
    parts, groups = [], {}
    for state, definition in model['spriteStates'].items():
        for frame, composition in enumerate(definition['frames']):
            # CMU14 prior: groups[f'{state}:{frame}'] = list(range(len(parts), len(parts) + len(composition['parts'])))
            # CMU14 prior: parts.extend(composition['parts'])
            pieces = composition['parts']
            # CMU14 - keep the rack visible.
            if model['id'] == 'CMU3DShipGymLifter':
                pieces = lifter_parts(model, state, frame)
            if model['id'] == 'CMU3DMapBookcase' and state != 'book-0':
                pieces = [*model['parts'], *pieces]
            groups[f'{state}:{frame}'] = list(range(len(parts), len(parts) + len(pieces)))
            parts.extend(pieces)
    clips = [dict(name=state, changes=timeline(model, state), trigger='Source RSI sprite clock (loop)',
                  status='draft source-frame composition; native interaction unverified')
             for state, definition in model['spriteStates'].items() if len(definition['frames']) > 1]
    document, binary = build_document({**model, 'parts': parts})
    original_scales = [node['scale'][:] for node in document['nodes']]
    default = model['referenceState'] + ':0'
    binary = add_clips(document, binary, groups, clips, default)
    # A static state remains selectable without an invented animation clip. Its nodes
    # are separate from animated groups so off geometry cannot leak into a loop.
    static_scenes = {}
    for state, definition in model['spriteStates'].items():
        if len(definition['frames']) != 1:
            continue
        static_nodes = []
        for index in groups[state + ':0']:
            static_nodes.append(len(document['nodes']))
            document['nodes'].append({**document['nodes'][index], 'scale': original_scales[index]})
        static_scenes[state] = len(document['scenes'])
        document['scenes'].append({'name': state, 'nodes': static_nodes})
    for animation in document.get('animations', []):
        animation['extras'].update(loop=True, sourceState=animation['name'])
    if not clips:
        document.pop('animations', None)
    document['extras'].update(spriteFrameGroups=groups, defaultSpriteFrame=default, spriteStaticScenes=static_scenes,
                             sourceSpriteOffset=model['sourceSpriteOffset'],
                             spriteStatePeriods={state: sum(pose['delays'][i] for i in frame_order(model, state))
                                                 for state, pose in model['spriteStates'].items()},
                             statePlayback='Library clips loop the authored RSI delays. Native playback follows the original visible layer frame; saved map exports use frame zero only.')
    if model.get('sourcePinnedFacing'):
        document['extras']['sourcePinnedFacing'] = True
    return document, binary


def empty_webbing_layer(layer, default_components, saved_components):
    """Prove that the clothing owner's reserved layer has nothing to render.

    Native playback reads the actual layer. A saved map must also exclude the
    owner's attached/starting item and its container before using the bare icon.
    Other empty layer owners are deliberately not inferred here.
    """
    if (set(layer) - {'map', 'visible', 'state', 'texture'} or
            layer.get('map') != ['enum.WebbingVisualLayers.Base'] or
            layer.get('state') is not None or layer.get('texture') is not None or
            'WebbingClothing' not in default_components and 'WebbingClothing' not in saved_components):
        return False
    owner = {**default_components.get('WebbingClothing', {}), **saved_components.get('WebbingClothing', {})}
    if owner.get('webbing') is not None or owner.get('startingWebbing') is not None:
        return False
    if default_components.get('GenericVisualizer') or saved_components.get('GenericVisualizer'):
        return False
    slot = owner.get('container', 'cm_clothing_webbing_slot')
    if not isinstance(slot, str) or not slot:
        return False
    containers = {**default_components.get('ContainerContainer', {}).get('containers', {}),
                  **saved_components.get('ContainerContainer', {}).get('containers', {})}
    contents = containers.get(slot, {})
    return (isinstance(contents, dict) and contents.get('ent') is None and
            contents.get('ents') in (None, []))


FIXED_SCENERY_RSI = {
    'RMCTreeJoshua': '_RMC14/Structures/Flora/Trees/joshua.rsi',
    'RMCBoulderLarge': '_RMC14/Structures/Flora/large_boulder.rsi',
    'RMCBoulderLarge1': '_RMC14/Structures/Flora/large_boulder.rsi',
    'RMCBoulderWide': '_RMC14/Structures/Flora/wide_boulder.rsi',
}


# CMU14 - preserve saved fixture clearances.
def dropped_dialysis_pose(model, defaults, saved):
    # ItemSlotsSystem inserts a full RMCPowerCell at MapInit. Its charge
    # visual is a separate string-keyed layer above the enum battery0 layer.
    sprite = defaults.get('Sprite', {})
    slot = defaults.get('ItemSlots', {}).get('slots', {}).get('cell_slot', {})
    visual = defaults.get('GenericVisualizer', {}).get('visuals', {}).get(
        'enum.DialysisVisuals.BatteryLevel', {}).get('DialysisVisualLayers.Battery', {})
    layers = [
        dict(state='portadialysis'),
        dict(state='unhooked',map=['enum.DialysisVisualLayers.Attachment']),
        dict(state='draining',map=['enum.DialysisVisualLayers.Effect'],visible=False),
        dict(state='filtering',map=['enum.DialysisVisualLayers.Filtering'],visible=False),
        dict(state='battery0',map=['enum.DialysisVisualLayers.Battery']),
    ]
    if (model.get('referencePrototype')!='RMCPortableDialysis' or
            set(saved)-{'Transform','Sprite'} or saved.get('Sprite',{}) not in (
                {}, {'type':'Sprite','offset':'0.25,0.03125'}) or
            sprite != dict(type='Sprite',sprite='_RMC14/Objects/Medical/portable_dialysis.rsi',
                           layers=layers,drawdepth='Items',noRot=False) or
            'PortableDialysis' not in defaults or slot.get('startingItem')!='RMCPowerCell' or
            defaults.get('PowerCellSlot',{}).get('cellSlotId')!='cell_slot' or
            visual.get('Full')!={'state':'battery100'} or 'battery100' not in model['spriteStates']):
        return None, 'Portable dialysis needs its loose hoses, original cell and stock visual layers'
    return 'battery100', None


def saved_pose(model, default_components, saved_components, normalize_tint):
    """Prove a saved/default single visible layer; return an explicit fallback reason otherwise."""
    # CMU14 - the client timer defaults to the idle layer. The packet layer
    # follows storage usage, so an unmodified initial fill is required.
    if model['id'].startswith(('CMU3DTimer','CMU3DArmoryPacket')):
        sprite = dict(type='Sprite', sprite=model['referenceRsi'], drawdepth='Items', noRot=False)
        if set(saved_components) - {'Transform'} or 'Appearance' not in default_components:
            return None, 'Need the stock idle item or the untouched packet'
        state = model['referenceState']
        if model['id'].startswith('CMU3DTimer'):
            timer = default_components.get('TimerTriggerVisuals')
            sprite['layers'] = [dict(state='icon', map=['enum.TriggerVisualLayers.Base'])]
            if (not timer or timer.get('unprimedSprite','icon') != 'icon' or
                    timer.get('primingSprite','primed') != 'primed' or
                    state != 'icon' or set(model['spriteStates']) != {'icon','primed'}):
                return None, 'Unknown timer state or visualizer'
        else:
            ids = {
                'RMCPacketGrenadeFlashBang': ('flashbang','RMCGrenadeFlashBang',8),
                'RMCPacketGrenadeSmokeFilled': ('hsdp_packet','CMGrenadeSmoke',3),
                'CMUPacketGrenadeElectroshockFilled': ('sebb_packet','CMUGrenadeElectroshock',3),
                'AU14PacketGrenadeFragM12Filled': ('m15_packet','RMCGrenadeBlastM12',6),
            }
            source = ids.get(model['referencePrototype'])
            if (not source or source[0] != state or set(model['spriteStates']) != {state, state+'_e'} or
                    'Storage' not in default_components or
                    default_components.get('StorageFill', {}).get('contents') !=
                    [dict(id=source[1],amount=source[2])] or
                    default_components.get('CMStorageVisualizer') != dict(type='CMStorageVisualizer',
                        storageClosed='closedLayer',storageOpen='openLayer',storageEmpty='emptyLayer')):
                return None, 'Unknown packet layers or contents'
            if state != 'flashbang':
                sprite['state'] = 'general_packet'
            sprite['layers'] = [dict(state=state, map=['closedLayer']),
                                dict(state=state+'_e', map=['openLayer','emptyLayer'])]
        if default_components.get('Sprite') != sprite or 'GenericVisualizer' in default_components:
            return None, 'Unrecognized base item presentation'
        return state, None
    # CMU14 - only idle, stock Charon phones are inferable from a map file.
    if model['id'].startswith('CMU3DCharonFixturePhone'):
        key = 'savestation_phone'
        sprite = dict(type='Sprite', sprite=model['referenceRsi'], snapCardinals=False,
                      layers=[dict(state=key, map=['base'])], drawdepth='WallMountedItems')
        states = {name: {'state': key+suffix} for name, suffix in
                  [('Base',''), ('Ring','_ring'), ('Ear','_ear')]}
        if (default_components.get('Sprite') != sprite or 'RotaryPhone' not in default_components or
                'Appearance' not in default_components or
                default_components.get('GenericVisualizer', {}).get('visuals') !=
                {'enum.RotaryPhoneLayers.Layer': {'base': states}} or
                set(saved_components) - {'Transform','MetaData','Fixtures'}):
            return None, 'Charon phone needs the original idle handset, layer and visualizer'
        return key, None
    # CMU14 - stock rations have one fixed shell and one Openable-controlled layer.
    if model['id'].startswith('CMU3DMapRation'):
        sprite = dict(type='Sprite', sprite=model['referenceRsi'], state='closed', drawdepth='Items', noRot=False)
        visuals = default_components.get('GenericVisualizer', {}).get('visuals', {})
        branches = visuals.get('enum.OpenableVisuals.Opened', {}).get('enum.OpenableVisuals.Layer', {})
        saved = saved_components.get('Openable', {})
        opened = saved.get('opened', default_components.get('Openable', {}).get('opened', False))
        if (set(saved_components) - {'Transform', 'Openable'} or set(saved) - {'type', 'opened'} or
                'Appearance' not in default_components or 'Openable' not in default_components or
                default_components.get('Sprite') != sprite or type(opened) is not bool or
                set(visuals) != {'enum.OpenableVisuals.Opened'} or
                set(visuals['enum.OpenableVisuals.Opened']) != {'enum.OpenableVisuals.Layer'} or
                len(branches) != 2 or {str(k).lower(): v for k, v in branches.items()} !=
                {'true': {'state': 'open'}, 'false': {'state': 'closed'}}):
            return None, 'Field ration requires original shell and opening layers'
        return 'open' if opened else 'closed', None
    # CMU14 - a saved slot can override a prototype's empty pose.
    if model['id'].startswith('CMU3DMapSidearm'):
        from ground_sidearms import saved_sidearm
        return saved_sidearm(model, default_components, saved_components)
    # CMU14 - only the unpainted stock locker with hidden stored contents.
    if model['id'] == 'CMU3DMapWallFireLocker':
        sprite = dict(type='Sprite', drawdepth='WallMountedItems', noRot=False,
                      sprite='Structures/Storage/wall_locker.rsi',
                      layers=[dict(state='generic', map=['enum.StorageVisualLayers.Base']),
                              dict(state='generic_door', map=['enum.StorageVisualLayers.Door']),
                              dict(state='welded', visible=False, map=['enum.WeldableLayers.BaseWelded'])])
        visuals = dict(type='EntityStorageVisuals', stateBaseClosed='fire',
                       stateDoorOpen='fire_open', stateDoorClosed='fire_door')
        saved = saved_components.get('ContainerContainer', {}).get('containers', {})
        if (default_components.get('Sprite') != sprite or default_components.get('EntityStorageVisuals') != visuals or
                default_components.get('EntityStorage', {}).get('open', False) is not False or
                default_components.get('Weldable') != {'type':'Weldable'} or
                set(saved_components) - {'Transform', 'ContainerContainer'} or
                set(saved) - {'entity_storage'} or saved.get('entity_storage', {}).get('showEnts', False) is not False):
            return None, 'Fire locker requires original closed storage and layers'
        return 'fire_door', None
    # CMU14 - ground item startup poses and the original loaded nailgun.
    if model['id'] in GROUND_STARTUP_MODELS:
        return ground_startup(model, default_components, saved_components)
    # CMU14 - closed slot lids cover the five fill levels. Other boxes retain their stock contents.
    if model['id'].startswith('CMU3DMapModular'):
        from modular_supplies import saved_supply
        return saved_supply(model, default_components, saved_components)
    # CMU14 - the tactical lantern has a keyed, full-size light layer.
    if model['id'] == 'CMU3DMapTacticalLantern':
        base = dict(state='lantern')
        light = dict(state='lantern-on', visible=False, map=['light'])
        expected = dict(type='Sprite', sprite=model['referenceRsi'], layers=[base, light],
                        drawdepth='Items', noRot=False)
        lamp = default_components.get('HandheldLight', {})
        point = default_components.get('PointLight', {})
        if (default_components.get('Sprite') != expected or not lamp or lamp.get('activated', False) is not False or
                point.get('enabled') is not False or 'CMUStartHandheldLightOn' in default_components or
                'ItemTogglePointLight' not in default_components or
                default_components.get('ToggleableVisuals', {}).get('spriteLayer') != 'light' or
                set(saved_components) - {'Transform', 'PointLight', 'HandheldLight'}):
            return None, 'Tactical lantern requires the stock housing, toggle and light source'
        toggle = saved_components.get('HandheldLight', {})
        saved_light = saved_components.get('PointLight', {})
        if (not isinstance(toggle, dict) or not isinstance(saved_light, dict) or
                set(toggle) - {'type', 'activated'} or set(saved_light) - {'type', 'enabled'} or
                toggle.get('type', 'HandheldLight') != 'HandheldLight' or
                saved_light.get('type', 'PointLight') != 'PointLight'):
            return None, 'Unsupported tactical lantern override'
        active = toggle.get('activated', False)
        if type(active) is not bool or active is not saved_light.get('enabled', False):
            return None, 'Tactical lantern and point light disagree'
        return ('lantern-on' if active else 'lantern'), None
    # CMU14 - use the two declared magazine layers.
    # CMU14 prior: # CMU14 - any non-stock saved ammo or layer override needs its own evidence.
    # CMU14 prior: if model['id'].startswith('CMU3DMapMagazine'):
    # CMU14 prior: base = dict(state='base', map=['enum.GunVisualLayers.Base'])
    # CMU14 prior: rounds = dict(state='mag-1', map=['enum.GunVisualLayers.Mag'])
    # CMU14 prior: expected = dict(type='Sprite', sprite=model['referenceRsi'], layers=[base, rounds],
    # CMU14 prior: drawdepth='Items', noRot=False)
    # CMU14 prior: visual = dict(type='MagazineVisuals', magState='mag', steps=2, zeroVisible=False,
    # CMU14 prior: zeroOnlyOnEmpty=True)
    # CMU14 prior: if (default_components.get('Sprite') != expected or default_components.get('MagazineVisuals') != visual or
    # CMU14 prior: default_components.get('BallisticAmmoProvider', {}).get('capacity', 0) <= 0 or
    # CMU14 prior: set(saved_components) - {'Transform', 'CMULastHolder'}):
    # CMU14 prior: return None, 'Magazine requires the original load indicator and unmodified saved contents'
    # CMU14 prior: return 'mag-1', None
    # CMU14 - only these two unmodified two-layer speedloaders have a proven default pose.
    if model['id'].startswith('CMU3DMapMagazineSpeedloader'):
        sources = {'RMCSpeedLoader357Hollowpoint': ('RMCCartridgeRevolver357Hollowpoint', 6),
                   'RMCSpeedLoaderM44': ('RMCCartridgeRevolver44', 7)}
        layers = [dict(state='base', map=['enum.GunVisualLayers.Base']),
                  dict(state='base-5', map=['enum.GunVisualLayers.Mag'])]
        expected = dict(type='Sprite', sprite=model['referenceRsi'], layers=layers, drawdepth='Items', noRot=False)
        visual = dict(type='MagazineVisuals', magState='base', steps=6, zeroVisible=False)
        provider = default_components.get('BallisticAmmoProvider', {})
        if (default_components.get('Sprite') != expected or default_components.get('MagazineVisuals') != visual or
                (provider.get('proto'), provider.get('capacity')) != sources.get(model['referencePrototype']) or
                set(saved_components) - {'Transform'}):
            return None, 'Speedloader requires the original visible layers and stock contents'
        return 'base-5', None
    if model['id'].startswith('CMU3DMapMagazine'):
        indicator = model['referenceState']
        body, = set(model['spriteStates']) - {indicator}
        base = dict(state=body, map=['enum.GunVisualLayers.Base'])
        rounds = dict(state=indicator, map=['enum.GunVisualLayers.Mag'])
        expected = dict(type='Sprite', sprite=model['referenceRsi'], layers=[base, rounds],
                        drawdepth='Items', noRot=False)
        visual = dict(type='MagazineVisuals', magState=indicator.removesuffix('-1'), steps=2,
                      zeroVisible=False, zeroOnlyOnEmpty=True)
        provider = default_components.get('BallisticAmmoProvider', {})
        if (default_components.get('Sprite') != expected or default_components.get('MagazineVisuals') != visual or
                # CMU14 - the stock two-step visualizer shows a single overlay for every positive count.
                # CMU14 prior: provider.get('capacity', 0) <= 0 or not provider.get('proto') or
                # CMU14 prior: set(saved_components) - {'Transform', 'CMULastHolder'}):
                # CMU14 prior: return None, 'Magazine requires the original load indicator and unmodified saved contents'
                provider.get('capacity', 0) <= 0 or not provider.get('proto')):
            return None, 'Magazine requires the original load indicator'
        extra = set(saved_components) - {'Transform', 'CMULastHolder'}
        if extra:
            if (model['referencePrototype'] not in ('AU14MagazineRifleM20A', 'CMMagazinePistolMK80') or
                    extra != {'BallisticAmmoProvider', 'ContainerContainer'}):
                return None, 'Unsupported magazine overrides'
            saved = saved_components['BallisticAmmoProvider']
            ids = saved.get('entities')
            if (not isinstance(ids, list) or not 0 < len(ids) <= provider['capacity'] or
                    any(type(uid) is not int or uid <= 0 for uid in ids) or len(set(ids)) != len(ids) or
                    saved != dict(type='BallisticAmmoProvider', entities=ids)):
                return None, 'Unsupported magazine contents'
            slot = dict(__type_tag__='Container', ents=ids, showEnts=False, occludes=True)
            if saved_components['ContainerContainer'] != dict(type='ContainerContainer', containers={'ballistic-ammo': slot}):
                return None, 'Magazine list and storage must agree'
        return indicator, None
    # CMU14 - require the exercise visualizer.
    if model['id'] == 'CMU3DShipGymLifter':
        slot = 'enum.CMUExerciseMachineVisuals.InUse'
        sprite = dict(type='Sprite', sprite='CMU14/Structures/Gym/fitness.rsi', noRot=True,
                      layers=[dict(state='fitnesslifter', map=[slot])])
        # The YAML resolver keeps boolean keys. A JSON inventory stringifies them.
        visual = [{slot:{slot:{on:dict(state='fitnesslifter2'),off:dict(state='fitnesslifter')}}}
                  for on,off in ((True,False),('true','false'))]
        if (default_components.get('Sprite') != sprite or set(saved_components)-{'Transform'} or
                default_components.get('GenericVisualizer',{}).get('visuals') not in visual or
                default_components.get('CMUExerciseMachine',{}).get('exercise') != 'StackLifter'):
            return None, 'The weight machine needs the original exercise visualizer and idle layer'
        return 'fitnesslifter', None
    # CMU14 - decline modified paper layers.
    if model['id'] == 'CMU3DMapCorkBoard':
        stock = dict(type='Sprite', sprite='Structures/Wallmounts/noticeboard.rsi', drawdepth='WallMountedItems',
                     layers=[dict(state='noticeboard'),dict(state='notice-0',map=['enum.StorageFillLayers.Fill'])])
        if (default_components.get('Sprite') != stock or 'StorageFillVisualizer' in default_components or
                set(saved_components) - {'Transform','Sprite'} or saved_components.get('Sprite')):
            return None, 'Notice board requires the stock case and transparent notice-0 layer'
        return 'noticeboard', None
    # CMU14 - solo padded bench layers.
    if model['id'].startswith('CMU3DBenchEndBenchComfy'):
        stock = dict(type='Sprite', sprite='Structures/Furniture/Bench/comf_bench.rsi', noRot=True,
                     layers=[dict(state='bench_solo_base',color='#767e82'),dict(state='bench_solo_cover')])
        if (default_components.get('Sprite') != stock or set(saved_components)-{'Transform'} or
                model.get('referencePrototype') != 'BenchComfy' or model['referenceRsi'] != stock['sprite']):
            return None, 'Padded bench requires the original grey frame and white cushion'
        return 'bench_solo_base', None
    if model['id'] == 'CMU3DHunterGrowingTray' and (
            {'PlantTray', 'Appearance', 'PlantTrayVisuals', 'GenericVisualizer'}.intersection(saved_components) or
            default_components.get('PlantTray', {}).get('waterLevel', 100) != 100 or
            default_components.get('PlantTray', {}).get('nutritionLevel', 100) != 100):
        return None, 'Tray warning layers require the live plant visualizer'
    # CMU14 - preserve saved fixture clearances.
    if model['id']=='CMU3DMapDialysis':
        return dropped_dialysis_pose(model, default_components, saved_components)
    sprite = {**default_components.get('Sprite', {}), **saved_components.get('Sprite', {})}
    try:
        # CMU14 - preserve saved fixture clearances.
        if model['id']=='CMU3DMapSmallGoodsUnlitRoll' and (
                {'Smokable','BurnStateVisuals','Appearance'}.intersection(saved_components) or
                default_components.get('Smokable',{}).get('state','Unlit')!='Unlit'):
            return None, 'Burn state requires the live visualizer'
        if saved_barricade_override(model,saved_components):
            return None, 'Saved barricade damage or overlay requires the live sprite owner'
        stain = {**default_components.get('CMUItemStain', {}), **saved_components.get('CMUItemStain', {})}
        if stain.get('color') is not None:
            return None, 'Item stain requires the live layered sprite owner'
        if 'ToggleableVisuals' in default_components or 'ToggleableVisuals' in saved_components:
            for component in ('HandheldLight', 'ItemToggle'):
                owner = {**default_components.get(component, {}), **saved_components.get(component, {})}
                if (owner.get('activated', False) is not False and not
                        # CMU14 - preserve saved fixture clearances.
                        # CMU14 prior: (model['id']=='CMU3DMapHearingClothingMultipleHeadphones' and component=='ItemToggle')):
                        ((model['id']=='CMU3DMapHearingClothingMultipleHeadphones' and component=='ItemToggle') or
                         # CMU14 - saved map fixtures.
                         # CMU14 prior: (model['id']=='CMU3DMapWorkFloodlight' and component=='HandheldLight'))):
                         (model['id'] in ('CMU3DMapWorkFloodlight','CMU3DMapCandelabra') and component=='HandheldLight'))):
                    return None, 'Activated item requires the live toggleable sprite owner'
        normalize_tint(sprite.get('color', '#FFFFFF'))
        from slab_openings import has_opening
        opening = has_opening(model)
        rotating = model.get('sourceSpriteRotates', False)
        no_rotation = sprite.get('noRot', False)
        if model.get('sourcePinnedFacing'):
            facings = ('South','North','East','West','SouthEast','SouthWest','NorthEast','NorthWest')
            facing = sprite.get('overrideDir','East')
            if facing not in facings:
                return None, 'Pinned sprite has an invalid direction override'
            if model['sourceDirections'] == 4 and facing in facings[4:]:
                facing = 'North' if facing.startswith('North') else 'South'
            if (not no_rotation or not sprite.get('enableOverrideDir') or
                    bool(sprite.get('snapCardinals')) != (model['id'] == 'CMU3DHunterTelecomCommServer') or
                    bool(sprite.get('granularLayersRendering')) != (model['id'] in ('CMU3DHunterCoolingEast','CMU3DHunterCoolingWest')) or
                    sprite.get('postShader') or sprite.get('postShaders') or
                    model['sourceDirections'] > 1 and facing != facings[model['referenceDirection']]):
                return None, 'Pinned sprite requires its original direction override'
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: snapped_frame = model['id'] in ('CMU3DMapRMCComputerFrameUnfinished','CMU3DShipMedbayDispenser','CMU3DShipLabDispenser','CMU3DShipCellCharger','CMU3DShipMicrowave','CMU3DShipSmartFridge','CMU3DShipPrintCMPosterMissApril35','CMU3DMapSubstationFloor')
        # CMU14 - select the unoccupied ChemMaster and its screen.
        # CMU14 prior: snapped_frame = model['id'] in ('CMU3DMapRMCComputerFrameUnfinished','CMU3DShipMedbayDispenser','CMU3DShipLabDispenser','CMU3DShipCellCharger','CMU3DShipMicrowave','CMU3DShipSmartFridge','CMU3DShipPrintCMPosterMissApril35','CMU3DMapSubstationFloor','CMU3DMapMedPanelDispenser')
        # CMU14 prior: snapped_frame = model['id'] in ('CMU3DMapRMCComputerFrameUnfinished','CMU3DShipMedbayDispenser','CMU3DShipLabDispenser','CMU3DShipCellCharger','CMU3DShipMicrowave','CMU3DShipSmartFridge','CMU3DShipPrintCMPosterMissApril35','CMU3DMapSubstationFloor','CMU3DMapMedPanelDispenser','CMU3DMapMixerCase','CMU3DMapShipGrinderLarge')
        # CMU14 prior: snapped_frame = model['id'].startswith('CMU3DMapDeckStand') or model['id'] in ('CMU3DMapRMCComputerFrameUnfinished','CMU3DShipMedbayDispenser','CMU3DShipLabDispenser','CMU3DShipCellCharger','CMU3DShipMicrowave','CMU3DShipSmartFridge','CMU3DShipPrintCMPosterMissApril35','CMU3DMapSubstationFloor','CMU3DMapMedPanelDispenser','CMU3DMapMixerCase','CMU3DMapShipGrinderLarge')
        snapped_frame = model['id'].startswith('CMU3DMapDeckStand') or model['id'] in ('CMU3DMapRMCComputerFrameUnfinished','CMU3DShipMedbayDispenser','CMU3DShipLabDispenser','CMU3DShipCellCharger','CMU3DShipMicrowave','CMU3DShipSmartFridge','CMU3DShipPrintCMPosterMissApril35','CMU3DMapSubstationFloor','CMU3DMapMedPanelDispenser','CMU3DMapMixerCase','CMU3DMapShipGrinderLarge','CMU3DMapSkidGenerator')
        if (rotating and (no_rotation or opening or sprite.get('snapCardinals', False) != snapped_frame or
                          sprite.get('granularLayersRendering', False) or sprite.get('postShader') or sprite.get('postShaders'))):
            return None, 'Rotating source requires its authored cardinal snapping and ordinary sprite rendering'
        # CMU14 - dropped toy appearance and placement.
        # CMU14 if (no_rotation is not True and not opening and not rotating or sprite.get('visible') is False or vector2(sprite.get('scale', (1, 1))) != (1, 1) or
        expected_scale = (-1, 1) if model['id'] == 'CMU3DMapToyPlushieLizardMirrored' else (1, 1)
        if (no_rotation is not True and not opening and not rotating or sprite.get('visible') is False or vector2(sprite.get('scale', (1, 1))) != expected_scale or
                vector2(sprite.get('offset', (0, 0))) != vector2(model['sourceSpriteOffset'])):
            return None, 'Sprite requires its authored rotation contract, unit scale, visibility and proven source offset'
        if opening and (no_rotation != model.get('sourcePinnedFacing', False) or sprite.get('snapCardinals', False) or
                        sprite.get('granularLayersRendering', False) or sprite.get('postShader') or sprite.get('postShaders') or
                        normalize_tint(sprite.get('color', '#FFFFFF')) != '#FFFFFF' or
                        model.get('sourceDirections', 1) != 1 or len(model['spriteStates']) != 1 or
                        any(len(s['frames']) != 1 for s in model['spriteStates'].values())):
            return None, 'Opening requires the opaque, static, rotating source appearance'
        def zero_rotation(value):
            value = str(value).strip()
            return float(value[:-3] if value.endswith('rad') else value) == 0
        if not zero_rotation(sprite.get('rotation', 0)):
            return None, 'Sprite rotation differs from the authored source'
        layers = sprite.get('layers', [])
        if not isinstance(layers, list) or any(not isinstance(layer, dict) for layer in layers):
            return None, 'Sprite layers are malformed'
        # SpriteComponent.AfterDeserialization creates the top-level state/texture
        # layer when the list is empty, including an explicit `layers: []` override.
        if not layers and (sprite.get('state') is not None or sprite.get('texture') is not None):
            layers = [{'state': sprite.get('state'), 'texture': sprite.get('texture')}]
        owner = model.get('referencePrototype')
        # CMU14 - preserve saved fixture clearances.
        # CMU14 - preserve saved fixture clearances.
        # CMU14 - preserve saved fixture clearances.
        # CMU14 - check the base and the visibility rule for the lid.
        if model['id'].startswith('CMU3DMapAlleyBin'):
            from alley_bin_states import initial
            return initial(model, default_components, saved_components)
        if model['id'] == 'CMU3DMapShipGlassDropper':
            solution = default_components.get('Solution', {})
            fill = default_components.get('SolutionContainerVisuals', {})
            if (owner != 'Dropper' or set(saved_components) - {'Transform'} or
                    solution.get('id') != 'injector' or solution.get('solution') != {'maxVol': 15} or
                    fill.get('maxFillLevels') != 1 or fill.get('fillBaseName') != 'dropper' or
                    layers != [dict(state='dropper'),
                               dict(state='dropper1', map=['enum.SolutionContainerLayers.Fill'], visible=False)]):
                return None, 'Dropper requires the stock empty solution and hidden fill layer'
            return 'dropper', None
        if model['id'] == 'CMU3DMapShipGrinderLarge':
            from ship_grinder_states import initial
            return initial(model, default_components, saved_components, layers)
        if model['id'].startswith('CMU3DMapStockApc'):
            from stock_apc_states import initial_display
            screen = initial_display(sprite,default_components,saved_components)
            if screen is None:
                return None,'APC requires the stock panel and initial battery state'
            layers = [dict(state=screen)]
        if model['id']=='CMU3DMapSmallGoodsPassengerPDA':
            expected = [dict(state='pda',map=['enum.PdaVisualLayers.Base']),
                        dict(state='light_overlay',map=['enum.PdaVisualLayers.Flashlight'],shader='unshaded',visible=False),
                        dict(state='id_overlay',map=['enum.PdaVisualLayers.IdLight'],shader='unshaded',visible=False)]
            if (owner!='PassengerPDA' or layers!=expected or set(saved_components)-{'Transform'} or
                    default_components.get('Pda',{}).get('id')!='PassengerIDCard' or
                    default_components.get('UnpoweredFlashlight')!=dict(type='UnpoweredFlashlight') or
                    'PdaVisuals' not in default_components):
                return None,'Passenger PDA requires the stock ID card and switched-off flashlight'
            layers = [layers[0]]
        if model['id'] in ('CMU3DMapSmallGoodsCMHypospray','CMU3DMapSmallGoodsCMHyposprayWithVial'):
            occupied = 'enum.VialVisuals.Occupied'
            supplied = owner=='CMHyposprayWithVial'
            expected = {'vial':['RMCVial']} if supplied else None
            # CMU14 - unquoted visual keys are booleans in the source maps.
            # Keep both stock representations and reject partial or numeric pairs.
            # CMU14 prior: visuals = {occupied:{occupied:{'false':dict(state='empty'),'true':dict(state='hypospray')}}}
            visuals = default_components.get('GenericVisualizer', {}).get('visuals')
            layers_by_key = visuals.get(occupied) if isinstance(visuals, dict) else None
            states = layers_by_key.get(occupied) if isinstance(layers_by_key, dict) else None
            stock_visuals = (isinstance(states, dict) and len(visuals) == len(layers_by_key) == 1 and
                             (states == {'false': dict(state='empty'), 'true': dict(state='hypospray')} or
                              all(type(key) is bool for key in states) and
                              states == {False: dict(state='empty'), True: dict(state='hypospray')}))
            if (model['id']!='CMU3DMapSmallGoods'+owner or set(saved_components)-{'Transform'} or
                    default_components.get('ContainerFill',{}).get('containers')!=expected or
                    # CMU14 prior: default_components.get('GenericVisualizer',{}).get('visuals')!=visuals or
                    not stock_visuals or
                    default_components.get('SolutionContainerVisuals')!=dict(type='SolutionContainerVisuals',
                        maxFillLevels=6,fillBaseName='hypospray',emptySpriteName='hypospray',changeColor=True) or
                    'RMCHypospray' not in default_components or
                    layers!=[dict(state='empty',map=[occupied]),
                             dict(state='hypospray1',map=['enum.SolutionContainerLayers.Fill'],visible=False)]):
                return None,'Medical applicator requires the stock vial slot and empty solution layer'
            layers = [dict(state='hypospray' if supplied else 'empty')]
        # CMU14 - preserve saved fixture clearances.
        # CMU14 - preserve saved fixture clearances.
        if model['id'] in ('CMU3DMapTravelKitRMCSynthResetKey', 'CMU3DMapTravelKitRMCSynthResetKeySeegson'):
            base = model['referenceState']
            layer = 'enum.ToggleableVisuals.Layer'
            original = [dict(state=base),dict(state=base+'_on', map=[layer], visible=False)]
            visual = default_components.get('GenericVisualizer', {}).get('visuals', {})
            expected = {'enum.ToggleableVisuals.Enabled': {layer: {'true': {'visible': True}, 'false': {'visible': False}}}}
            active = {**default_components.get('ItemToggle', {}), **saved_components.get('ItemToggle', {})}.get('activated', False)
            # CMU14 - YAML keeps the two switch keys as booleans. JSON stores them as strings.
            # CMU14 prior: if (layers != original or visual != expected or 'ItemToggle' not in default_components or
            enabled = 'enum.ToggleableVisuals.Enabled'
            switches = {True: {'visible': True}, False: {'visible': False}}
            native = (visual == {enabled: {layer: switches}} and
                      all(type(key) is bool for key in visual[enabled][layer]))
            if (layers != original or (visual != expected and not native) or 'ItemToggle' not in default_components or
                    type(active) is not bool or default_components.get('Appearance', {}).get('data') or
                    {'Sprite','Appearance','GenericVisualizer','RandomSprite'}.intersection(saved_components)):
                return None, 'Synthetic reset key requires its original toggle and overlay'
            layers = [dict(state=base+'_on' if active else base)]
        # CMU14 - preserve saved fixture clearances.
        if model['id'] in ('CMU3DMapTravelKitRMCToolboxEmergency', 'CMU3DMapTravelKitRMCToolboxSyndicate'):
            # SharedStorageSystem starts closed. Contents do not open the UI.
            mapping = default_components.get('GenericVisualizer', {}).get('visuals', {})
            visual = {'enum.StorageVisuals.Open': {'base': {'true': {'state':'icon-open'}, 'false': {'state':'icon'}}}}
            # CMU14 - preserve the closed toolbox when the source loader returns boolean keys.
            # CMU14 prior: if (layers != [dict(state='icon', map=['base'])] or sprite.get('state') != 'icon' or mapping != visual or
            opened = 'enum.StorageVisuals.Open'
            switch = {True: {'state': 'icon-open'}, False: {'state': 'icon'}}
            native = (mapping == {opened: {'base': switch}} and
                      all(type(key) is bool for key in mapping[opened]['base']))
            if (layers != [dict(state='icon', map=['base'])] or sprite.get('state') != 'icon' or
                    (mapping != visual and not native) or
                    'Storage' not in default_components or 'Appearance' not in default_components or
                    default_components['Appearance'].get('data') or
                    {'UserInterface','GenericVisualizer','Sprite','Appearance','Storage'}.intersection(saved_components)):
                return None, 'Toolbox requires the original storage UI and base layer'
        # CMU14 - saved map fixtures.
        if model['id'] == 'CMU3DMapCandelabra':
            expected = [dict(state='candelabra'), dict(state='candelabra-on', visible=False, map=['light'])]
            if (layers != expected or default_components.get('ToggleableVisuals', {}).get('spriteLayer') != 'light'
                    or 'HandheldLight' not in default_components
                    or {'Sprite', 'Appearance', 'ToggleableVisuals', 'ItemToggle'}.intersection(saved_components)):
                return None, 'Candelabra requires its stock light layer'
            lamp = {**default_components['HandheldLight'], **saved_components.get('HandheldLight', {})}
            active = lamp.get('activated', False)
            if not isinstance(active, bool):
                return None, 'Unknown candelabra activation'
            layers = [dict(state='candelabra-on' if active else 'candelabra')]
        if model['id'] == 'CMU3DMapWorkFloodlight':
            expected = [dict(state='floodlight',map=['base']),
                        dict(state='floodlight-on',shader='unshaded',visible=False,map=['light'])]
            if (layers != expected or default_components.get('ToggleableVisuals',{}).get('spriteLayer') != 'light' or
                    {'Sprite','Appearance','ToggleableVisuals','ItemToggle'}.intersection(saved_components)):
                return None, 'Floodlight needs its original tube overlay and toggle owner'
            lamp = {**default_components.get('HandheldLight',{}), **saved_components.get('HandheldLight',{})}
            active = lamp.get('activated', False)
            if not isinstance(active,bool):
                return None, 'Unknown handheld light activation'
            layers = [dict(state='floodlight-on' if active else 'floodlight')]
        # CMU14 intact shipping cases.
        # CMU14 intact white medical supply cases share the stock one-layer shell.
        if model['id'] == 'CMU3DShipWhiteMedicalCase':
            from wooden_cabinet_states import CRATE_LAYERS
            if (layers != [CRATE_LAYERS[0]] or 'CrateOpenable' not in default_components or
                    'EntityStorageVisuals' in default_components or
                    {'Sprite', 'Appearance', 'EntityStorage', 'PaperLabel', 'ContainerContainer',
                     'GenericVisualizer', 'CrateOpenable'}.intersection(saved_components)):
                return None, 'Medical supply case requires the intact shell and original artwork'
        if model['id'].startswith('CMU3DMapSealedCase'):
            from wooden_cabinet_states import CRATE_LAYERS
            expected = [CRATE_LAYERS[0]]
            if model['id']=='CMU3DMapSealedCaseDense':
                expected.extend((CRATE_LAYERS[1],CRATE_LAYERS[3]))
            if (layers != expected or 'CrateOpenable' not in default_components or
                    'EntityStorageVisuals' in default_components or
                    {'Sprite','Appearance','EntityStorage','PaperLabel','ContainerContainer',
                     'GenericVisualizer','CrateOpenable'}.intersection(saved_components)):
                return None, 'Shipping case requires the intact shell and original artwork'
            layers = [layers[0]]
        if model['id'].startswith('CMU3DMapSignalControlBase'):
            if (layers != [dict(state='base'),dict(state='button'),dict(state='button-unshaded',shader='unshaded')] or
                    'Sprite' in saved_components or 'GenericVisualizer' in saved_components or
                    saved_components.get('Appearance',{}).get('data')):
                return None, 'Pushbutton requires its original base, cap and glow'
            layers = [layers[0]]
        if model['id'] == 'CMU3DMapOuterwearCMCoatCOBomber':
            # Folding changes only the equipped prefix of the CO bomber.
            if ('GenericVisualizer' in default_components or 'GenericVisualizer' in saved_components or
                    default_components.get('FoldableClothing',{}).get('foldedEquippedPrefix') != 'jacket' or
                    set(saved_components.get('Foldable',{}))-{'type','folded'}):
                return None, 'Unexpected dropped bomber appearance'
        # CMU14 - preserve saved fixture clearances.
        elif model['id'] in ('CMU3DMapHeadwearClothingHeadHatBluesoft',
                            'CMU3DMapHeadwearClothingHeadHatBluesoftFlipped'):
            # Map YAML has boolean keys. Inventory JSON serializes them as lowercase text.
            visual = default_components.get('GenericVisualizer', {}).get('visuals', {})
            flags = visual.get('enum.FoldedVisuals.State', {})
            folded = saved_components.get('Foldable', {}).get('folded', default_components.get('Foldable', {}).get('folded', False))
            if (type(folded) is not bool or set(saved_components) - {'Transform','Foldable'} or
                    set(saved_components.get('Foldable', {})) - {'type','folded'} or
                    set(visual) != {'enum.FoldedVisuals.State'} or set(flags) != {'foldedLayer','unfoldedLayer'} or
                    [layer.get('map') for layer in layers] != [['unfoldedLayer'],['foldedLayer']] or
                    [layer.get('state') for layer in layers] != ['icon','icon_flipped'] or
                    any(len(values) != 2 or {str(k).lower():v for k,v in values.items()} != {
                        'true':{'visible':key == 'foldedLayer'}, 'false':{'visible':key == 'unfoldedLayer'}}
                        for key,values in flags.items())):
                return None, 'Reversible cap requires its stock fold layers'
            layers = [dict(layer, visible=index == int(folded)) for index,layer in enumerate(layers)]
        elif model['id'].startswith('CMU3DMapOuterwear') and 'Foldable' in default_components:
            from author_map_outerwear import FOLDS
            folded = {**default_components['Foldable'], **saved_components.get('Foldable',{})}.get('folded', False)
            # Unquoted True/False keys in BaseFoldable are booleans in the map reader.
            visuals = default_components.get('GenericVisualizer', {}).get('visuals')
            matches_fold = any(visuals == {'enum.FoldedVisuals.State': {
                'foldedLayer': {on: {'visible': True}, off: {'visible': False}},
                'unfoldedLayer': {on: {'visible': False}, off: {'visible': True}}}}
                for on, off in ((True, False), ('true', 'false')))
            if (owner not in FOLDS or type(folded) is not bool or
                    not matches_fold or
                    {'GenericVisualizer','Sprite'}.intersection(saved_components) or
                    [l.get('map') for l in layers] != [['unfoldedLayer'],['foldedLayer']] or
                    [l.get('state') for l in layers] != ['icon',FOLDS[owner]]):
                return None, 'Coat needs the two original folded layers'
            layers = [dict(layer,visible=(index == int(folded))) for index,layer in enumerate(layers)]
        # CMU14 - preserve saved fixture clearances.
        if model['id']=='CMU3DMapSmallGoodsCrayonBox':
            from author_map_pocketgoods import COLORS
            expected = {c:dict(whitelist=dict(tags=['Crayon'+c.title()])) for c in COLORS}
            if (set(saved_components)-{'Transform'} or
                    default_components.get('ItemMapper',{}).get('mapLayers')!=expected or
                    default_components.get('StorageFill',{}).get('contents')!=[dict(id='RMCCrayon'+c.title()) for c in COLORS]):
                return None,'Crayon box requires its initialized six-color storage'
        if model['id'].startswith('CMU3DMapOfficePaper'):
            from author_map_officepaper import OWNERS, TINTS
            if (owner not in OWNERS or model['id'] != 'CMU3DMapOfficePaper'+owner or
                    sprite.get('sprite') != OWNERS[owner][0] or model['referenceRsi'] != OWNERS[owner][0] or
                    set(saved_components)-{'Transform','Sprite'} or saved_components.get('Sprite')):
                return None,'Office paper requires its original component appearance'
            if owner in TINTS:
                expected = [dict(state='folder-colormap',color=TINTS[owner]),dict(state='folder-base')]
                mapper = {'folder-overlay-paper':dict(whitelist=dict(tags=['Document']))}
                fill = default_components.get('EntityTableContainerFill',{}).get('containers',{}).get('storagebase')
                if layers != expected or default_components.get('ItemMapper',{}).get('mapLayers') != mapper:
                    return None,'Unknown folder or document layer'
                if owner == 'BoxFolderBlueThreePapers':
                    if fill != dict(id='Paper',amount=3):
                        return None,'Unknown blue folder contents'
                    layers = [dict(state='folder-overlay-paper')]
                else:
                    if not isinstance(fill,dict) or fill.get('__type_tag__') != 'AllSelector':
                        return None,'Unknown green folder contents'
                    layers = [dict(state='folder-colormap')]
            elif owner != 'CMUGalaxyMap':
                expected = [dict(state='paper'),dict(state='paper_words',map=['enum.PaperVisualLayers.Writing'],visible=False),
                            dict(state='paper_stamped',map=['enum.PaperVisualLayers.Stamp'],visible=False)]
                paper = default_components.get('Paper',{})
                if (layers != expected or 'PaperVisualizer' not in default_components or not paper.get('content') or
                        paper.get('stampState') or paper.get('stampedBy')):
                    return None,'Unknown writing or stamp'
                layers = [dict(state='paper_words')]
        if model['id'].startswith('CMU3DMapLetterhead'):
            from author_map_letterhead import HEADERS, OWNERS, TINTS
            if (owner not in OWNERS or model['id'] != 'CMU3DMapLetterhead'+owner or
                    sprite.get('sprite') != OWNERS[owner][0] or model['referenceRsi'] != OWNERS[owner][0] or
                    'PaperVisualizer' not in default_components or 'Paper' not in default_components or
                    set(saved_components)-{'Transform','Sprite','Paper'} or saved_components.get('Sprite') or
                    set(saved_components.get('Paper',{}))-{'type','content','stampState'}):
                return None,'Paper needs its known source visualizer and appearance'
            base, writing = OWNERS[owner][1]
            tint = dict(color=TINTS[owner]) if owner in TINTS else {}
            expected = [dict(state=base,**tint),
                        dict(state=writing,map=['enum.PaperVisualLayers.Writing'],visible=False,**tint)]
            if owner in HEADERS:
                expected.append(dict(state=HEADERS[owner],visible=True))
            expected.append(dict(state='paper_stamped',map=['enum.PaperVisualLayers.Stamp'],visible=False))
            paper = {**default_components['Paper'], **saved_components.get('Paper',{})}
            if (layers != expected or paper.get('stampState') or paper.get('stampedBy') or
                    not isinstance(paper.get('content',''),str)):
                return None,'Unknown paper layers or stamp'
            selected = writing if paper.get('content','').strip() else base
            layers = [dict(state=selected)]
        if model['id'].startswith('CMU3DMapStationFood'):
            from author_map_stationfood import BOX, OWNERS
            if owner not in OWNERS or model['referenceRsi']!=OWNERS[owner][0]:
                return None,'Unknown station food artwork'
            states = OWNERS[owner][1]
            if owner==BOX:
                names = list(states[2:])
                expected = [dict(state='box-closed',map=['closeLayer']),
                            dict(state='box-open',map=['openLayer'],visible=False),
                            *[dict(state=n,map=[n],visible=False) for n in names]]
                counter = dict(type='ItemCounter',count=dict(tags=['Egg']),composite=True,layerStates=names)
                storage = default_components.get('Storage',{})
                if (layers!=expected or set(saved_components)-{'Transform'} or not storage or
                        not storage.get('hideStackVisualsWhenClosed',True) or
                        default_components.get('ItemCounter')!=counter or
                        'Appearance' not in default_components):
                    return None,'Egg carton requires the stock closed container'
                layers = [dict(state='box-closed')]
            elif len(states)==2:
                overlay = dict(state=states[1])
                if owner=='FoodMeatBearCutletCooked':
                    overlay['color']='brown'
                if layers!=[dict(state=states[0]),overlay] or 'Sprite' in saved_components:
                    return None,'Prepared food requires the original layered print'
                layers = layers[:1]
            elif owner=='FoodKebabSkewer':
                if (layers!=[dict(state='skewer'),dict(map=['foodSequenceLayers'])] or
                        set(saved_components)-{'Transform'} or
                        default_components.get('FoodSequenceStartPoint',{}).get('key')!='Skewer'):
                    return None,'Food sequence needs observed contents'
                layers = layers[:1]
        if model['id']=='CMU3DMapEngineeringStockRMCEngineerKit':
            rules = {'Open':dict(visible=True),'Closed':dict(visible=False)}
            visual = {'enum.SharedBagOpenVisuals.BagState':dict(openLayer=rules)}
            if (owner!='RMCEngineerKit' or set(saved_components)-{'Transform','Sprite'} or
                    saved_components.get('Sprite') or 'Storage' not in default_components or
                    default_components.get('GenericVisualizer',{}).get('visuals')!=visual or
                    layers!=[dict(state='toolkit'),dict(state='toolkit_empty',map=['openLayer'],visible=False)]):
                return None,'Toolkit requires the closed stock storage appearance'
            layers = layers[:1]
        if model['id']=='CMU3DMapDrinkStockRMCBeerPack':
            # ItemCounterSystem displays the first N layers. Only the stock
            # six-can fill can be proven from a transform-only save.
            names = [f'6-pack-{i}' for i in range(1,7)]
            counter = dict(type='ItemCounter',composite=True,count=dict(tags=['SequoiaBeer']),layerStates=names)
            fill = dict(storagebase=dict(id='RMCDrinkCanSequoiaBeer',amount=6))
            if (owner!='RMCBeerPack' or set(saved_components)-{'Transform'} or
                    default_components.get('ItemCounter')!=counter or
                    default_components.get('EntityTableContainerFill',{}).get('containers')!=fill or
                    'Appearance' not in default_components or 'Storage' not in default_components or
                    layers!=[dict(state=n,map=[n],visible=False) for n in names]):
                return None,'Can pack needs an observed composite count'
            layers = [dict(state=names[-1])]
        if model['id'] == 'CMU3DMapAnestheticCMAnestheticTankFilled':
            # MaxPressureVisualsSystem initializes both auxiliary layers hidden.
            # Damage reveals them and must return control to that visualizer.
            if (owner != 'CMAnestheticTankFilled' or 'MaxPressureVisuals' not in default_components or
                    'GasTank' not in default_components or
                    {'GasTank','MaxPressureVisuals','Appearance','Sprite'}.intersection(saved_components) or
                    default_components.get('Appearance',{}).get('data') or
                    default_components['GasTank'].keys() & {'integrity', 'maxIntegrity'} or
                    layers != [dict(state='icon'),
                               dict(state='integrity-unshaded-0', sprite='Objects/Tanks/generic.rsi',
                                    map=['enum.MaxPressureVisualLayers.BaseUnshaded'], shader='unshaded', visible=False),
                               dict(state='mask', sprite='Objects/Tanks/generic.rsi',
                                    map=['enum.MaxPressureVisualLayers.Base'], visible=False)]):
                return None, 'Medical cylinder requires its intact source appearance'
        # CMU14 - IVDripSystem hides the inherited blank label on empty Hunter counter packs.
        if model['id'].startswith('CMU3DHunterShelfCounterBaseItemBloodpack'):
            if (model['referenceRsi'] != '_RMC14/Objects/Medical/blood_pack.rsi' or
                    layers != [{'state':'bloodpack'}, {'state':'blank','map':['enum.BloodPackVisuals.Label']}] or
                    'BloodPack' not in default_components or 'CMUBloodPackType' in default_components or
                    default_components.get('SolutionContainerManager', {}).get('solutions') != {'pack': {'maxVol': 300}} or
                    {'BloodPack','CMUBloodPackType','SolutionContainerManager','Solution','Sprite','Appearance'}.intersection(saved_components)):
                return None, 'Hunter pack requires the original empty, unlabelled appearance'
            layers = layers[:1]
        if model['id'] == 'CMU3DMapEmptyPackCMBloodPack':
            # IVDripSystem hides the stock label. With zero volume the fill
            # uses the body state tinted Color.Transparent (Solution.GetColor).
            if (owner != 'CMBloodPack' or model['referenceRsi'] != '_RMC14/Objects/Medical/blood_pack.rsi' or
                    default_components.get('BloodPack') != {'type':'BloodPack'} or
                    default_components.get('SolutionContainerManager',{}).get('solutions') != {'pack':{'maxVol':300}} or
                    {'CMUBloodPackType','Solution','GenericVisualizer','RandomSprite'}.intersection(default_components) or
                    {'BloodPack','SolutionContainerManager','CMUBloodPackType','Solution','Appearance','Sprite',
                     'GenericVisualizer','RandomSprite'}.intersection(saved_components) or
                    layers != [dict(state='bloodpack1',map=['enum.BloodPackVisuals.Fill'],visible=False),
                               dict(state='bloodpack'),dict(state='blank',map=['enum.BloodPackVisuals.Label'])]):
                return None, 'Medical pouch requires the original empty, unlabelled appearance'
            layers=layers[1:2]
        if model['id'].startswith('CMU3DMapSeedPack'):
            label = dict(state='paper',visible=False,map=['enum.PaperLabelVisuals.Layer'],
                         sprite='Objects/Specific/Hydroponics/seeds.rsi')
            if (layers != [dict(state='seed'),label] or 'PaperLabel' not in default_components or
                    set(saved_components)-{'Transform'}):
                return None, 'A customized or labelled packet needs its original visualizer'
        if model['id'].startswith('CMU3DMapPrintBox'):
            # Explicit layers supersede the inherited state, including BoxZiptie.
            expected = {
                'BoxCandle': ('box', 'candle'),
                'BoxFlare': ('box', 'flare'),
                'BoxInflatable': ('box', 'inflatable'),
                'BoxMousetrap': ('box', 'mousetraps'),
                'BoxMouthSwab': ('boxwide', 'swab'),
                'BoxSterileMask': ('box', 'sterile'),
                'BoxTrashbag': ('box', 'trashbag'),
                'BoxZiptie': ('box_security', 'ziptie'),
            }.get(owner)
            if (not expected or model['id'] != 'CMU3DMapPrintBox'+owner or
                    model['referenceRsi'] != 'Objects/Storage/boxes.rsi' or sprite.get('sprite') != model['referenceRsi'] or
                    model['referenceState'] != expected[0] or layers != [dict(state=k) for k in expected] or
                    normalize_tint(sprite.get('color','#FFFFFF')) != '#FFFFFF' or
                    {'Appearance','GenericVisualizer','StorageFillVisualizer','RandomSprite'}.intersection(
                        default_components.keys() | saved_components.keys())):
                return None, 'Printed carton requires the original base and label'
            layers = layers[:1]
        sack = model['id'].startswith('CMU3DMapSackCMSandbag')
        if sack:
            # An empty map key reserves a layer with no paint. A populated
            # auxiliary layer must remain with the actual sprite owner.
            stack = {**default_components.get('Stack',{}),**saved_components.get('Stack',{})}
            filled = owner in ('CMSandbagFull','CMSandbagFull25','CMSandbagFull50')
            base = 'sandbag_pile' if filled else 'sandbag_stack'
            if (not filled and owner not in ('CMSandbagEmpty','CMSandbagEmpty25') or
                    model['id']!='CMU3DMapSack'+owner or model['referenceState']!=base or
                    model['referenceRsi']!='_RMC14/Objects/Misc/sandbags.rsi' or
                    layers!=[{'state':base},{'map':['acided']}] or
                    stack.get('stackType')!=('CMSandbagFull' if filled else 'CMSandbagEmpty') or
                    type(stack.get('count')) is not int or stack['count']<=0 or
                    stack.get('layerStates') or stack.get('baseLayer') or stack.get('composite') or
                    stack.get('layerFunction','None')!='None' or
                    set(saved_components.get('Stack',{}))-{'type','count'} or
                    {'SprayAcided','GenericVisualizer','ItemCounter','StackLayerThreshold','RandomSprite',
                     'Appearance'}.intersection(default_components.keys() | saved_components.keys())):
                return None, 'Canvas sack requires its plain stack and empty auxiliary layer'
            layers=layers[:1]
        if model['id'] == 'CMU3DMapOpenVial':
            solution = default_components.get('Solution', {})
            fill = default_components.get('SolutionContainerVisuals', {})
            visual = default_components.get('GenericVisualizer', {}).get('visuals', {})
            cap = visual.get('enum.OpenableVisuals.Opened', {}).get('enum.OpenableVisuals.Layer', {})
            if (owner != 'RMCVial' or layers != [
                    dict(state='vial'), dict(state='vial1',map=['enum.SolutionContainerLayers.Fill']),
                    dict(state='vial-lid',map=['enum.OpenableVisuals.Layer'],visible=False)] or
                    solution.get('id') != 'beaker' or solution.get('solution') != {'maxVol':30} or
                    fill.get('maxFillLevels') != 6 or fill.get('fillBaseName') != 'vial' or
                    fill.get('emptySpriteName') or default_components.get('Openable',{}).get('opened') is not True or
                    {str(k).lower():v for k,v in cap.items()} != {'true':{'visible':False},'false':{'visible':True}} or
                    {'Sprite','Solution','SolutionContainerManager','SolutionContainerVisuals','Openable',
                     'Appearance','GenericVisualizer','ContainerContainer'}.intersection(saved_components)):
                return None, 'Vial requires an empty solution and an open cap'
            # The solution visualizer hides level zero. GenericVisualizer hides the open cap.
            layers = layers[:1]
        if model['id'].startswith('CMU3DMapWorkstation'):
            from workstation_states import snapshot
            state = snapshot(model, default_components, saved_components, layers)
            if not state:
                return None, 'Workstation needs its original closed panel, screen and keyboard layers'
            layers = [dict(state=state)]
        if owner in CANDLES and model['id'] == 'CMU3DMap' + owner:
            body, tint, flame = CANDLES[owner]
            if (sprite.get('sprite') != candle_rsi or sprite.get('state') or sprite.get('texture') or
                    sprite.get('snapCardinals') or sprite.get('enableOverrideDir') or
                    sprite.get('granularLayersRendering') or sprite.get('postShader') or sprite.get('postShaders') or
                    layers != [dict(state=body, color=tint), dict(state=flame, shader='unshaded')]):
                return None, 'Decorative candle requires its original tinted wax and unshaded flame'
            layers = [dict(state=flame)]
        if model['id'] == 'CMU3DMapRMCCandle' and 'Flammable' in saved_components:
            return None, 'Ignition requires the live fire visualizer'
        if (any(layer.get('map') == ['enum.WebbingVisualLayers.Base'] for layer in layers) and
                not empty_webbing_layer({'map': ['enum.WebbingVisualLayers.Base']}, default_components, saved_components)):
            return None, 'Webbing layer requires an empty source owner and container'
        for layer in layers:
            if (layer.get('map') == ['enum.WebbingVisualLayers.Base'] and
                    layer.get('state') is None and layer.get('texture') is None and
                    not empty_webbing_layer(layer, default_components, saved_components)):
                return None, 'Webbing placeholder requires an empty source owner and container'
        visible = [layer for layer in layers if layer.get('visible', True) and
                   not empty_webbing_layer(layer, default_components, saved_components) and
                   not dry_acid_placeholder(model, layer, default_components, saved_components)]
        # CMU14 - the placed lantern switches on at MapInit, after battery initialization.
        if model['id'].startswith(('CMU3DHunterShelfSupplyRMCFlashlightLanternYautjaSouth',
                                   'CMU3DMapHunterKitLantern')):
            if (layers != [dict(state='yautja'), dict(state='yautja-on', visible=False, map=['light'])] or
                    'CMUStartHandheldLightOn' not in default_components or 'HandheldLight' not in default_components or
                    default_components.get('PointLight', {}).get('enabled') is not True or
                    set(saved_components) - {'Transform'}):
                return None, 'Lantern requires the original start-on owner and an unchanged light layer'
            visible = [layers[1]]
        if model['id'].startswith(('CMU3DShipVideoBank','CMU3DShipWallTelevision','CMU3DShipWoodTelevision')):
            bank=model['id'].startswith('CMU3DShipVideoBank')
            if bank:
                expected=[dict(state='multimonitormedium_off'),dict(state='multimonitormedium_on',map=['enum.PowerDeviceVisualLayers.Powered'])]
            else:
                wall=model['id']=='CMU3DShipWallTelevision'
                expected=[dict(state='television_wall' if wall else 'television',map=['computerLayerBody']),
                          dict(state='television_wallscreen' if wall else 'detective_television',map=['computerLayerScreen'])]
            if (layers!=expected or set(saved_components)-{'Transform','ApcPowerReceiver'} or
                'ApcPowerReceiver' in saved_components and (model['id']!='CMU3DShipWoodTelevision' or
                saved_components['ApcPowerReceiver']!={'type':'ApcPowerReceiver','powerLoad':0,'needsPower':False})):
                return None,'Ship display needs the two stock layers and the saved receiver'
            # CMU14 - mirror Computer initialization before network power simulation.
            # CMU14 prior: visible=[layers[1]]
            if model['id']=='CMU3DShipWoodTelevision':
                receiver={**default_components.get('ApcPowerReceiver',{}),**saved_components.get('ApcPowerReceiver',{})}
                screen=default_components.get('GenericVisualizer',{}).get('visuals',{}).get(
                    'enum.ComputerVisuals.Powered',{}).get('computerLayerScreen',{})
                needs=receiver.get('needsPower',True)
                if ('Computer' not in default_components or 'ApcPowerReceiver' not in default_components or
                        type(needs) is not bool or set(receiver)-{'type','powerLoad','needsPower'} or
                        screen.get(True,screen.get('true'))!={'visible':True,'shader':'unshaded'} or
                        screen.get(False,screen.get('false'))!={'visible':False}):
                    return None,'Wooden television requires its stock power and screen layers'
                visible=[layers[0 if needs else 1]]
            else:
                visible=[layers[1]]
        if model['id'] in ('CMU3DShipMedbayDispenser','CMU3DShipIndustrialMixer','CMU3DShipLabDispenser','CMU3DShipLabStim'):
            powered={'CMU3DShipMedbayDispenser':'mixer_screen','CMU3DShipLabDispenser':'onlight'}.get(model['id'],'industry_mixer0_screen')
            if (layers!=[dict(state=model['referenceState']),dict(state=powered,shader='unshaded',
                    map=['enum.PowerDeviceVisualLayers.Powered'])] or set(saved_components)-{'Transform'}):
                return None,'Ship mixer requires stock case and stock powered panel'
            visible=[dict(state=powered)]
        if model['id']=='CMU3DBushGravityGenerator':
            expected=[dict(state='on',map=['base']),dict(sprite='Structures/Machines/gravity_generator_core.rsi',
                                                       state='activated',shader='unshaded',map=['core'])]
            if (layers!=expected or set(saved_components)-{'Transform'} or 'CMUShipGravityGenerator' not in default_components):
                return None,'Gravity generator requires its stock powered layers or a live owner'
            visible=[layers[0]]
        if model['id'] in ('CMU3DShipAresCabinet','CMU3DShipApolloCabinet'):
            if (layers!=[dict(state='hydra-off'),dict(state='hydra',map=['enum.PowerDeviceVisualLayers.Powered'])]
                    or set(saved_components)-{'Transform'}):
                return None,'Core needs the stock power owner and two unmodified layers'
            visible=[layers[1]]
        if model['id'].startswith('CMU3DShipAirAlarm'):
            if (layers!=[dict(state='base'),dict(state='alarm0',shader='unshaded',map=['airAlarmState']),
                         dict(state='panel',map=['enum.WiresVisualLayers.MaintenancePanel'])]
                    or set(saved_components)-{'Transform'} or default_components.get('WiresPanel',{}).get('open',False)
                    or default_components.get('AtmosAlarmableVisuals',{}).get('layerMap')!='airAlarmState'):
                return None,'Air alarm requires its normal stock indicator, housing and closed panel'
            visible=[dict(state='alarm0')]
        if model['id']=='CMU3DShipPortableGenerator':
            if (layers!=[dict(state='portgen3',map=['enum.GeneratorVisualLayers.Body']),
                         dict(state='portgen3on_unlit',map=['enum.GeneratorVisualLayers.Unlit'],shader='unshaded',visible=False)]
                    or set(saved_components)-{'Transform'}):
                return None,'Portable generator requires the stock stopped motor and independent lamp'
            visible=[layers[0]]
        if model['id']=='CMU3DShipSmartFridge':
            if (layers!=[dict(state='off'),dict(state='smartfridge',visible=False,map=['powered-base']),
                         dict(state='smartfridge_open',visible=False,shader='unshaded',map=['powered-open']),
                         dict(state='smartfridge_door',visible=False,map=['powered-closed']),
                         dict(state='panel',map=['enum.WiresVisualLayers.MaintenancePanel'])]
                    or set(saved_components)-{'Transform'}):
                return None,'Fridge requires the five stock layers and saved default appearance'
            visible=[layers[0]]
        if model['id']=='CMU3DShipMicrowave':
            if (layers!=[dict(state='mw0',map=['enum.MicrowaveVisualizerLayers.Base']),
                         dict(state='mw_unlit',shader='unshaded',map=['enum.MicrowaveVisualizerLayers.BaseUnlit']),
                         dict(state='mwbloody0',visible=False,map=['bloody']),
                         dict(state='mwbloody1',visible=False,shader='unshaded',map=['bloodyunshaded'])]
                    or set(saved_components)-{'Transform'}):
                return None,'Microwave requires the stock four layer mappings and saved default power'
            visible=[layers[0]]
        if model['id']=='CMU3DShipCellCharger':
            if (layers!=[dict(state='empty',map=['enum.PowerChargerVisualLayers.Base']),
                         dict(state='light-off',shader='unshaded',map=['enum.PowerChargerVisualLayers.Light']),
                         dict(state='open',visible=False,map=['enum.WiresVisualLayers.MaintenancePanel'])]
                    or set(saved_components)-{'Transform'}):
                return None,'Charger requires the stock empty case, unshaded lamp and closed cover'
            visible=[layers[0]]
        if model['id']=='CMU3DShipMugRack':
            key='enum.CMUMugRackVisuals.Fill'
            rules=default_components.get('GenericVisualizer',{}).get('visuals',{}).get(key,{}).get(key,{})
            expected={'Empty':{'visible':False},'Low':{'state':'mugs-3','visible':True},
                      'Half':{'state':'mugs-2','visible':True},'Full':{'state':'mugs-1','visible':True}}
            if ('CMUMugRack' not in default_components or layers!=[{'state':'mug-rack'},{'state':'mugs-1','map':[key]}]
                    or rules!=expected or {'Sprite','GenericVisualizer'}.intersection(saved_components)):
                return None,'Mug rack requires its stock shelf and fill visualizer'
            rack={**default_components['CMUMugRack'],**saved_components.get('CMUMugRack',{})}
            count,capacity=rack.get('amount',50),rack.get('capacity',50)
            if type(count)!=int or type(capacity)!=int:
                return None,'Invalid mug rack count'
            capacity=max(1,capacity)
            state='mug-rack' if count<=0 else 'mugs-3' if 3*count<capacity else 'mugs-2' if 3*count<2*capacity else 'mugs-1'
            visible=[{'state':state}]
        if model['id']=='CMU3DHunterIVStand':
            expected=[dict(state='base',color='#9bb1be',map=['enum.IVDripVisualLayers.Base']),
                      dict(state='reagent0',map=['enum.IVDripVisualLayers.Reagent'])]
            owner=default_components.get('IVDrip',{})
            if (layers!=expected or owner.get('unattachedState')!='base' or
                    owner.get('attachedState')!='hooked' or set(saved_components)-{'Transform'}):
                return None,'Hunter IV stand requires the stock unattached empty state'
            # The actual reagent0 frame is fully transparent, checked by the author.
            visible=[layers[0]]
        if model['id']=='CMU3DHunterCryoCell':
            owner=default_components.get('CryoPod',{})
            if (owner.get('openState')!='pred_cell' or set(saved_components)-{'Transform'} or
                    [v.get('state') for v in layers]!=['pred_cell','pred_cell-on-occupied','pred_cell-off-empty'] or
                    visible!=layers[:1]):
                return None,'Hunter cryo cell requires an unoccupied stock chamber'
        if model['id'] in ('CMU3DHunterBookcase','CMU3DHunterBookcaseRaisedDeck'):
            fill=default_components.get('StorageFill',{}).get('contents',[])
            visual=default_components.get('StorageFillVisualizer',{})
            if (layers!=[{'state':'book-0'},{'map':['enum.StorageFillLayers.Fill']}] or
                    len(fill)!=1 or fill[0].get('amount') not in (6,7,8) or fill[0].get('id')!='BookRandom' or
                    default_components.get('Storage',{}).get('grid')!=['0,0,15,1'] or
                    visual.get('maxFillLevels')!=5 or visual.get('fillBaseName')!='book' or
                    set(saved_components)-{'Transform'}):
                return None,'Hunter bookcase requires its unmodified BookRandom fill and 16 by 2 grid'
            # BookRandom inherits the 2 by 2 Small shape. Match ContentHelpers.RoundToLevels.
            used=4*fill[0]['amount']
            level=4 if used==32 else (used*3+31)//32
            visible=[{'state':f'book-{level}'}]
        if model['id'].startswith('CMU3DBlueHullTube'):
            power = 'enum.PowerDeviceVisualLayers.Powered'
            rules = default_components.get('GenericVisualizer', {}).get('visuals', {}).get(
                'enum.PowerDeviceVisuals.Powered', {}).get(power, {})
            if (set(saved_components) - {'Transform'} or owner != 'RMCLighttubeBlueWall' or
                    layers != [{'state': 'btube-empty'}, {'state': 'btube1', 'map': [power]}] or
                    sprite.get('enableOverrideDir') or sprite.get('snapCardinals') or
                    any(rules.get(v, rules.get(str(v).lower())) != {'visible': v} for v in (True, False))):
                return None, 'Blue hull light requires its original housing and power overlay'
            # Saved maps store the visible tube. The live sprite owns subsequent power changes.
            visible = [dict(state='btube1')]
        if model['id']=='CMU3DMapProduceProcessor':
            expected = [
                dict(state='icon',map=['enum.LatheVisualLayers.IsRunning']),
                dict(state='unlit',map=['enum.PowerDeviceVisualLayers.Powered'],shader='unshaded'),
                dict(state='inserting',map=['enum.MaterialStorageVisualLayers.Inserting']),
                dict(state='panel',map=['enum.WiresVisualLayers.MaintenancePanel']),
            ]
            if (layers!=expected or set(saved_components)-{'Transform','ContainerContainer','DisposalUnit'} or
                    not zero_rotation(saved_components.get('Transform',{}).get('rot',0)) or
                    sprite.get('enableOverrideDir') or 'GenericVisualizer' in default_components):
                return None,'Colony processor requires the stock south four-layer composition'
            visible = [layers[0]]
        if model['id'].startswith('CMU3DMapFoodCake'):
            tint = {'FoodCakeAppleSlice': '#ff4300', 'FoodCakeLemonSlice': '#ffff00',
                    'FoodCakeOrangeSlice': '#ff9900'}.get(owner)
            if saved_components.keys() - {'Transform'} or 'GenericVisualizer' in default_components:
                return None, 'Cake needs its stock sprite'
            if tint:
                if layers != [dict(state='plain-slice'), dict(state='alpha-slice-filling', color=tint)]:
                    return None, 'Cake slice requires its original filling'
                visible = [layers[0]]
        if model['id'] == 'CMU3DMapMedicalDispenser':
            if (layers != [dict(state='off'), dict(state='normal-unshaded')] or
                    'CMAutomatedVendor' not in default_components or
                    {'GenericVisualizer','VendingMachine','WiresPanel','Appearance'} & default_components.keys() or
                    saved_components.keys() - {'Transform'}):
                return None, 'Medical dispenser requires the stock cabinet and lit display'
            visible = [layers[1]]
        if model['id'] in ('CMU3DMapDropCMFlare','CMU3DMapDropRuMCFlareWhite','CMU3DMapDropRMCFlareCAS'):
            light = default_components.get('ExpendableLight', {})
            color = {'CMFlare':'#FFA7A7','RuMCFlareWhite':'#F5E6C8','RMCFlareCAS':'#A7FFA7'}[owner]
            extra = dict(sprite=model['referenceRsi']) if owner=='RMCFlareCAS' else {}
            expected = [dict(state='flare',map=['enum.ExpendableLightVisualLayers.Base']),
                        dict(state='flare_flame',map=['enum.ExpendableLightVisualLayers.Glow'],color=color,
                             visible=False,**extra),
                        dict(state='overlay',map=['enum.ExpendableLightVisualLayers.Overlay'],**extra)]
            if (layers != expected or light.get('iconStateSpent') != 'flare_spent' or
                    'Appearance' not in default_components or default_components['Appearance'].get('data') or
                    set(saved_components)-{'Transform','Sprite'} or saved_components.get('Sprite') or
                    normalize_tint(sprite.get('color','#FFFFFF')) != '#FFFFFF'):
                return None, 'Portable light requires the stock unlit appearance'
            # The stock overlay is transparent until the spent state.
            visible = [layers[0]]
        if model['id'].startswith('CMU3DMapSmallCase'):
            visual = default_components.get('GenericVisualizer', {}).get('visuals', {})
            if (set(saved_components)-{'Transform'} or 'Appearance' not in default_components or
                    default_components['Appearance'].get('data') or sprite.get('sprite') != model['referenceRsi'] or
                    normalize_tint(sprite.get('color','#FFFFFF')) != '#FFFFFF'):
                return None, 'Small case requires its unmodified map appearance'
            if owner == 'CMPackFlare':
                # OnSlotsFillMapInit inserts all eight starting items, then publishes Full.
                slots = default_components.get('CMItemSlots', {})
                flags = visual.get('enum.CMItemSlotsLayers.Fill', {})
                if (model['referenceRsi'] != '_RMC14/Objects/Storage/boxes.rsi' or
                        slots.get('startingItem') != 'CMFlare' or slots.get('count') != 8 or
                        slots.get('slot') != dict(name='Flare',whitelist=dict(tags=['RMCFlare'])) or
                        layers != [dict(state='m94_e',map=['emptyLayer']),dict(state='m94',map=['fullLayer'])] or
                        flags.get('emptyLayer',{}).get('Full') != dict(visible=False) or
                        flags.get('fullLayer',{}).get('Full') != dict(visible=True)):
                    return None, 'Flare pack requires the full stock slot layout'
                visible = [layers[1]]
            else:
                body = {'CMPillCanister':'pill_canister', 'AU14PillCanisterAlbuterol':'pill_canister5',
                        'RMCPillCanisterBicaridineNoSkill':'pill_canister11',
                        'RMCPillCanisterInaprovalineNoSkill':'pill_canister3'}.get(owner)
                bag = visual.get('enum.SharedBagOpenVisuals.BagState', {})
                # Storage initializes closed. Only the chem master supplies an alternate color.
                if (not body or model['referenceRsi'] != '_RMC14/Objects/Chemistry/pill_canister.rsi' or
                        'Storage' not in default_components or bag.get('openLayer',{}).get('Closed') != dict(visible=False) or
                        bag.get('closedLayer',{}).get('Closed') != dict(visible=True) or
                        layers != [dict(state=body,map=['bottleSurfaceLayer']),dict(state='open',map=['openLayer']),
                                   dict(state='closed',map=['closedLayer'])]):
                    return None, 'Pill bottle requires its original body and closed storage appearance'
                visible = [layers[2]]
        loose_crystal = model['id'] == 'CMU3DMapHunterAidCMUYautjaAutoInjector'
        if loose_crystal or model['id'].startswith('CMU3DMapHunterKitAutoInjectorCrystal'):
            rsi = 'CMU14/Yautja/medical.rsi' if loose_crystal else 'CMU14/HunterShip/obj/items/hunter/pred_gear.rsi'
            fill = dict(state='thwei_1', map=['enum.SolutionContainerLayers.Fill'])
            if not loose_crystal:
                fill.update(sprite=rsi, visible=False)
            elif saved_components.get('Appearance',{}).get('data'):
                return None, 'Loose crystal requires its original fill appearance'
            visuals = default_components.get('SolutionContainerVisuals', {})
            pen = default_components.get('SolutionContainerManager', {}).get('solutions', {}).get('pen')
            if (layers != [dict(state='crystal'), fill] or sprite.get('sprite') != rsi or
                    visuals != dict(type='SolutionContainerVisuals', maxFillLevels=1, fillBaseName='thwei_',
                                    emptySpriteName=None, changeColor=False) or
                    pen != dict(maxVol=30, reagents=[dict(ReagentId='thwei', Quantity=30)]) or
                    'Appearance' not in default_components or
                    {'Sprite', 'Solution', 'SolutionContainerManager', 'SolutionContainerVisuals',
                     'CMRefillableSolution', 'GenericVisualizer'}.intersection(saved_components)):
                return None, 'Hunter crystal requires its stock full solution and mapped overlay'
            # RoundToLevels(fraction, 1, 2) selects level 1 only at capacity.
            visible = [dict(state='thwei_1', sprite=rsi)]
        # CMU14 - unpowered registers and hand weights.
        till = model['id'].startswith('CMU3DMapTill')
        if till and (model.get('referencePrototype')!='RMCCashRegisterOff' or
                     set(saved_components)-{'Transform','ContainerContainer'}):
            return None, 'Register requires its stock closed UI'
        if till or model['id'] in ('CMU3DFilingCabinet', 'CMU3DMapWoodFilingChest', 'CMU3DMapTallWoodFilingCabinet'):
            base = model['referenceState']
            owner = default_components.get('GenericVisualizer', {}).get('visuals', {})
            drawer = owner.get('enum.SharedBagOpenVisuals.BagState', {}).get('openLayer')
            if (layers != [{'state':base}, {'state':base+'-open', 'map':['openLayer']}] or
                    drawer != {'Open':{'visible':True}, 'Closed':{'visible':False}} or
                    'Storage' not in default_components or 'Appearance' not in default_components or
                    {'UserInterface','GenericVisualizer','Sprite'}.intersection(saved_components)):
                # CMU14 - unpowered registers and hand weights.
                return None, 'Drawer requires its stock storage UI and drawer layers'
            # SharedStorageSystem initializes a closed UI even when the inventory contains documents.
            visible = [layers[0]]
        if model.get('id') in ('CMU3DMapCMBootsBlack', 'CMU3DMapRMCShoesJackboots',
                                'CMU3DMapCMBootsThigh', 'CMU3DMapCMBootsJungleFilled',
                                'CMU3DMapAU14BootsJungle', 'CMU3DMapRMCBootsCBRN', 'CMU3DMapRMCBootsRoyal'):
            if (layers != [{'state':'icon'}, {'state':'filled','map':['enum.CMItemSlotsLayers.Fill']}] or
                    {'CMItemSlots','ItemSlots','ContainerContainer'}.intersection(saved_components) or
                    'CMItemSlots' not in default_components):
                return None, 'Boots require their audited slot owner and source layers'
            slots = default_components.get('ItemSlots',{}).get('slots',{})
            owner = default_components['CMItemSlots']
            if set(slots) != {'item'} or owner.get('count') is not None or owner.get('slot') is not None:
                return None, 'Boot slot configuration requires the live owner'
            filled = slots['item'].get('startingItem')
            visible = [layers[1 if filled else 0]]
        if model.get('id')=='CMU3DShipSuitStorage':
            owner=default_components.get('EntityStorageVisuals',{})
            opened={**default_components.get('EntityStorage',{}),**saved_components.get('EntityStorage',{})}.get('open',False)
            welded={**default_components.get('Weldable',{}),**saved_components.get('Weldable',{})}.get('isWelded',False)
            if (layers!=[{'state':'closed','map':['enum.StorageVisualLayers.Base']},
                         {'state':'welded','visible':False,'map':['enum.WeldableLayers.BaseWelded']},
                         {'state':'locked','map':['enum.LockVisualLayers.Lock'],'shader':'unshaded'}] or
                    owner.get('stateBaseClosed')!='closed' or owner.get('stateBaseOpen')!='open' or
                    type(opened)!=bool or type(welded)!=bool or opened and welded or
                    saved_components.keys() & {'Appearance','GenericVisualizer','EntityStorageVisuals','Sprite'}):
                return None,'Suit storage requires its stock base, weld and transparent lock layers'
            visible=[{'state':'open' if opened else 'welded' if welded else 'closed'}]
        if model.get('id') in ('CMU3DMapRMCBoxPizza','CMU3DMapRMCBoxPizzaGalaxy'):
            storage = {**default_components.get('EntityStorageVisuals',{}), **saved_components.get('EntityStorageVisuals',{})}
            if (layers != [{'state':'pizzabox1','map':['enum.StorageVisualLayers.Base']},
                           {'state':'pizzabox_open','map':['enum.StorageVisualLayers.Door']}] or
                    storage.get('stateDoorClosed') != 'pizzabox1' or storage.get('stateDoorOpen') != 'pizzabox_open' or
                    set(storage)-{'type','stateDoorClosed','stateDoorOpen'} or
                    'Storage' not in default_components or 'UserInterface' in saved_components):
                return None, 'Pizza carton requires its stock storage layers and closed saved UI'
            # SharedStorageSystem.UpdateAppearance uses the storage UI's
            # open flag. A fresh saved map has no player with that UI open.
            visible = [layers[0]]
        # CMU14 - select the unoccupied ChemMaster and its screen.
        if model['id'] == 'CMU3DMapMixerCase':
            # Before network power changes, the stock saved screen is visible.
            # ItemMapper adds a third layer only for an occupied beaker slot.
            power = 'enum.PowerDeviceVisualLayers.Powered'
            mapper = default_components.get('ItemMapper', {})
            rules = default_components.get('GenericVisualizer',{}).get('visuals',{}).get(
                'enum.PowerDeviceVisuals.Powered',{}).get(power,{})
            if (set(saved_components)-{'Transform'} or 'ChemMaster' not in default_components or
                    'ApcPowerReceiver' not in default_components or
                    layers != [{'state':'mixer_empty'}, {'state':'mixer_screens','shader':'unshaded','map':[power]}] or
                    mapper.get('containerWhitelist') != ['beakerSlot'] or
                    mapper.get('mapLayers') != {'mixer_loaded':{'whitelist':{'components':['FitsInDispenser']}}} or
                    any(rules.get(v,rules.get(str(v).lower())) != {'visible':v} for v in (True,False))):
                return None, 'ChemMaster needs its empty holder and original powered screen'
            visible = [dict(state='mixer_screens')]
        # CMU14 - preserve saved fixture clearances.
        if model['id'] in PANELS:
            composition = med_panel_snapshot(model, default_components, saved_components, layers)
            if composition is None:
                return None, 'Medical cabinet needs its original case and power indicator'
            visible = [composition]
        if model.get('id') in TELECOM_MODELS and TELECOM_MODELS[model['id']][2]:
            composition = telecom_snapshot(model,default_components,saved_components,layers)
            if composition is None:
                return None, 'Telecom equipment needs its audited base and power layers'
            visible = [composition]
        if model.get('id') in LAYERED_VENDORS:
            rack = model['id'] in COLMARTECH_VENDORS
            base = {'state':'off','map':['enum.VendingMachineVisualLayers.Base']} if rack else {'state':'off'}
            maps = ['enum.VendingMachineVisualLayers.BaseUnshaded','rmc_flick_animation'] if rack else None
            if model['id'] in {'CMU3DShipColMarTechMedical','CMU3DShipColMarTechMedicalRaisedDeck','CMU3DShipColMarTechMedicalInset'}:
                maps = ['enum.VendingMachineVisualLayers.BaseUnshaded']
            if (len(layers) != 2 or layers[0] != base or
                    set(layers[1]) - {'state','visible','map'} or layers[1].get('map') != maps or
                    type(layers[1].get('visible',True)) is not bool or layers[1].get('state') == 'off' or
                    layers[1].get('state') not in model['spriteStates'] or
                    saved_components.get('Appearance',{}).get('data') or 'GenericVisualizer' in saved_components):
                return None, 'Vendor requires its audited housing and display layers'
            visible = [layers[1] if layers[1].get('visible',True) else layers[0]]
        if model.get('id') in AID_CASES:
            if (len(layers)!=2 or layers[0]!={'state':model['referenceState']} or
                    layers[1].get('map')!=['openLayer'] or layers[1].get('state')!='kit_empty' or
                    set(layers[1])-{'state','map','visible'} or type(layers[1].get('visible',True)) is not bool or
                    sprite.get('enableOverrideDir') or 'GenericVisualizer' in saved_components):
                return None,'First-aid case requires its source lid and mapped open overlay'
            visible=[layers[1] if layers[1].get('visible',True) else layers[0]]
        if model['id'].startswith('CMU3DHunterAppliance'):
            state=model['referenceState']
            expected={'mwo':['mw','mwo','mwbloody0','mwbloodyo'],
                      'autolathe_o':['autolathe','autolathe_o','autolathe_t'],
                      'dinnerware-vend':['dinnerware','dinnerware-vend','dinnerware-deny'],
                      'nutri':['nutri','nutri','nutri_deny'],'seeds':['seeds']*3,
                      'mixer0':['mixer0']*2,'dispenser':['dispenser']*2}
            if state in expected:
                if ([v.get('state') for v in layers]!=expected[state] or layers[1].get('shader')!='unshaded' or
                        not all(v.get('visible',True) for v in layers[:2]) or
                        (state!='autolathe_o' and any(v.get('visible',True) for v in layers[2:])) or
                        any(set(v)-{'state','map','visible','shader'} for v in layers) or
                        default_components.get('ApcPowerReceiver',{}).get('needsPower') is not False or
                        default_components.get('VendingMachineVisuals',{}).get('normalState',state)!=state or
                        set(saved_components)-{'Transform'}):
                    return None,'Hunter machine requires its saved powered front and closed panel'
                visible=[dict(state=state)]
        if model['id']=='CMU3DShipMopCart':
            fill=default_components.get('SolutionContainerVisuals',{})
            solution=default_components.get('Solution',{}).get('solution',{})
            if (layers!=[dict(state='mopbucket'),dict(state='mopbucket_water-3',map=['enum.SolutionContainerLayers.Fill'])] or
                    set(saved_components)-{'Transform'} or fill.get('fillBaseName')!='mopbucket_water-' or
                    fill.get('maxFillLevels')!=3 or not fill.get('changeColor',True) or
                    solution.get('reagents')!=[dict(ReagentId='Water',Quantity=960)]):
                return None,'Mop bucket needs its original water and no added contents'
            visible=[layers[1]]
        if model['id']=='CMU3DShipWaterCart':
            stem='highwatertank-2-'
            fill=default_components.get('SolutionContainerVisuals',{})
            solution=default_components.get('Solution',{}).get('solution',{})
            if (layers!=[dict(state='highwatertank-2'),dict(state=stem+'1',map=['enum.SolutionContainerLayers.Fill'],visible=False)] or
                    set(saved_components)-{'Transform'} or fill.get('fillBaseName')!=stem or
                    fill.get('maxFillLevels')!=7 or not fill.get('changeColor',True) or
                    solution.get('reagents')!=[dict(ReagentId='Water',Quantity=3840)]):
                return None,'Water cart requires the stock full tank and original level layer'
            visible=[layers[0]]
        if model['id'].startswith('CMU3DHunterTank'):
            water=model['referenceState']=='watertank'
            stem='watertank-2-' if water else 'fueltank-2-'
            reagent='Water' if water else 'WeldingFuel'
            fill=default_components.get('SolutionContainerVisuals',{})
            solution=default_components.get('Solution',{}).get('solution',{})
            expected=[dict(state=model['referenceState']),dict(sprite='Structures/Storage/tanks.rsi',
                      state=stem+'1',map=['enum.SolutionContainerLayers.Fill'],visible=False)]
            if (layers!=expected or set(saved_components)-{'Transform'} or fill.get('fillBaseName')!=stem or
                    fill.get('maxFillLevels')!=(5 if water else 3) or not fill.get('changeColor',True) or
                    solution.get('reagents')!=[dict(ReagentId=reagent,Quantity=960)]):
                return None,'Hunter cart requires its saved full solution and two original layers'
            visible=[layers[0]]
        if model['id'] in ('CMU3DHunterCoolingEast','CMU3DHunterCoolingWest'):
            expected = [{'state':'freezer_0'},
                        {'state':'pipe','sprite':'Structures/Piping/Atmospherics/thermomachine.rsi',
                         'map':['enum.PipeVisualLayers.Pipe'],'renderingStrategy':'Default'},
                        {'state':'freezer_0','map':['enum.WiresVisualLayers.MaintenancePanel'],'visible':False}]
            if (layers!=expected or 'GasThermoMachine' not in default_components or
                    {'Appearance','Sprite','AtmosPipeColor','WiresPanel'} & saved_components.keys() or
                    {'type':'GenericVisualizer','visuals':{}} not in
                    default_components.get('RemoveComponents',{}).get('components',[])):
                return None,'Hunter cooler requires the original case and matching pipe overlay'
            visible = [layers[0]]
        if model['id'] == 'CMU3DHunterOxygenPort':
            expected = [{'state':'pipeUnaryConnectors','sprite':'Structures/Piping/Atmospherics/pipe.rsi',
                         'map':['enum.PipeVisualLayers.Pipe']},
                        {'state':'map_connector','map':['enum.SubfloorLayers.FirstLayer'],'color':'#6b675e'}]
            if (layers != expected or sprite.get('overrideDir') != 'North' or
                    default_components.get('SubFloorHide',{}).get('visibleLayers') != ['enum.SubfloorLayers.FirstLayer'] or
                    'GasPort' not in default_components or
                    {'SubFloorHide','Sprite','Appearance','AtmosPipeLayers','PipeAppearance'} & saved_components.keys()):
                return None, 'Hunter gas port requires the stock covered pipe and exposed connector'
            visible = [layers[1]]
        crew_table = model['id'] in ('CMU3DHunterCrewTableLeft','CMU3DHunterCrewTableRight')
        if model['id'].startswith('CMU3DHunterTelecom'):
            state = model['referenceState']
            powered = dict(state=state, map=['enum.PowerDeviceVisualLayers.Powered'])
            expected = [dict(state=state+'_off'), powered]
            if state == 'comm_server':
                powered['shader'] = 'unshaded'
                expected.append(dict(state='comm_server_o', map=['enum.WiresVisualLayers.MaintenancePanel']))
            if (layers != expected or sprite.get('overrideDir') != 'South' or
                    default_components.get('ApcPowerReceiver', {}).get('needsPower') is not False or
                    set(saved_components) - {'Transform'}):
                return None, 'Hunter telecom requires its audited powered layers and closed initial panel'
            visible = [dict(state=state)]
        if model['id'].startswith('CMU3DHunterMainPowerCabinet') or model['id'] == 'CMU3DHunterLowerPowerCabinet':
            overlays = [dict(state='smes',shader='unshaded',map=['enum.SmesVisualLayers.'+key],visible=False)
                        for key in ('Charge','Input','Output')]
            expected = [dict(state='smes'),*overlays,dict(state='smes',map=['enum.WiresVisualLayers.MaintenancePanel'],visible=False)]
            if (layers!=expected or default_components.get('Smes',{}).get('staticOverlayStates') is not True or
                    set(saved_components)-{'Transform'} or sprite.get('overrideDir')!='South'):
                return None,'Hunter SMES requires its fixed case and static stock charge layers'
            visible=[{'state':'smes'}]
        if model['id']=='CMU3DHunterRefrigerator' or model['id'].startswith('CMU3DHunterStorageCloset'):
            shut = model['referenceState']
            opened = 'fridgeopen' if shut=='fridge1' else 'open'
            maps = ('StorageVisualLayers.Base','StorageVisualLayers.Door','WeldableLayers.BaseWelded',
                    'PaperLabelVisuals.Layer','LockVisualLayers.Lock')
            expected = [dict(state=opened if i==0 else shut,map=['enum.'+key]) for i,key in enumerate(maps)]
            for i in (0,2,3,4):
                expected[i]['visible']=False
            owner = default_components.get('EntityStorageVisuals',{})
            if (layers!=expected or 'EntityStorageCloseOnMapInit' not in default_components or
                    owner.get('stateBaseClosed')!=opened or owner.get('stateDoorOpen')!=opened or
                    owner.get('stateDoorClosed')!=shut or set(saved_components)-{'Transform'}):
                return None,'Hunter cabinet requires its stock closed map-initialized storage layers'
            visible=[{'state':shut}]
        crew_hull = model['id'].startswith('CMU3DHunterCrewHull')
        if model.get('referencePrototype')=='CMUYautjaHunterShuttleHealthMonitor' or crew_table or crew_hull:
            state = model['referenceState']
            expected=[dict(state=state,map=[key]) for key in ('computerLayerBody','computerLayerKeyboard',
                      'computerLayerScreen','computerLayerKeys','enum.WiresVisualLayers.MaintenancePanel')]
            expected[2]['shader']=expected[3]['shader']='unshaded'
            expected[4]['visible']=False
            if (layers!=expected or bool(sprite.get('enableOverrideDir')) != (crew_table or crew_hull) or
                    crew_table and sprite.get('overrideDir')!='North' or crew_hull and sprite.get('overrideDir')!='South' or
                    'YautjaCrewMonitoringConsole' not in default_components or
                    saved_components.get('Appearance',{}).get('data')):
                return None,'Health monitor requires its saved crew display layers'
            visible=[{'state':state}]
        if model['id'].startswith('CMU3DMapSubstation'):
            wall = model['referencePrototype'] == 'SubstationWallBasic'
            expected = [dict(state='substation_wall' if wall else 'substation'),
                        dict(state='screen_wall' if wall else 'screen', shader='unshaded')]
            if not wall:
                # The empty prototype also shows the full lamp. Its battery
                # has no sprite visualizer binding.
                expected.append(dict(state='full', shader='unshaded'))
            if (layers != expected or set(saved_components) - {'Transform','Battery'} or
                    set(saved_components.get('Battery', {})) - {'type','maxCharge'} or
                    'GenericVisualizer' in default_components):
                return None, 'Substation layers differ from the authored display'
            visible = [dict(state=expected[1]['state'])]
        if model['id'] == 'CMU3DMapSynthStation':
            # ComponentInit updates the station before the power grid ticks.
            # Fresh receivers start unpowered and the internal cell starts full.
            body_key = 'enum.RMCSyntheticMaintenanceStationLayers.Base'
            charge_key = 'enum.RMCSyntheticMaintenanceStationLayers.Charge'
            rules = default_components.get('GenericVisualizer', {}).get('visuals', {})
            if (layers != [dict(state='borgcharger0', map=[body_key]),
                           dict(state='statn_c100', shader='unshaded', map=[charge_key])] or
                    set(saved_components) - {'Transform'} or
                    default_components.get('RMCSyntheticMaintenanceStation') != dict(type='RMCSyntheticMaintenanceStation') or
                    default_components.get('ApcPowerReceiver', {}).get('needsPower') is not True or
                    default_components.get('ApcPowerReceiver', {}).get('powered', False) is not False or
                    rules.get('enum.RMCSyntheticMaintenanceStationVisuals.Status', {}).get(body_key, {}).get('Off')
                    != dict(state='borgcharger2') or
                    rules.get('enum.RMCSyntheticMaintenanceStationVisuals.Charge', {}).get(charge_key, {}).get('Full')
                    != dict(state='statn_c100')):
                return None, 'Station requires the initial receiver and cell state'
            visible = [dict(state='borgcharger2')]
        if model['id'] == 'CMU3DMapEmptySurgicalTray':
            # At zero usage CMStorageVisualizer hides both mapped overlays.
            if (layers != [dict(state='surgical_tray_base'), dict(state='surgical_tray_cover', map=['cover']),
                           dict(state='surgical_tray_empty', map=['empty'])] or
                    default_components.get('CMStorageVisualizer') != dict(type='CMStorageVisualizer',
                                                                         storageClosed='empty', storageOpen='cover') or
                    'StorageFill' in default_components or 'Storage' not in default_components or
                    set(saved_components) - {'Transform'}):
                return None, 'Tray contents or overlays require the live storage owner'
            visible = [layers[0]]
        # CMU14 - preserve saved fixture clearances.
        if model['id'] == 'CMU3DMapBundledTentStandardMedical':
            if (layers != [dict(state='base_tent'), dict(state='med_base')] or
                    'Sprite' in saved_components or 'Appearance' in saved_components):
                return None, 'Medical tent requires both original folded canvas layers'
            visible = [layers[0]]
        if model['id'] in LIT_GARMENTS:
            lamp = GARMENT_LAMP
            if (layers != [dict(state='icon'), dict(sprite=lamp, state='lamp-off'),
                           dict(sprite=lamp, state='lamp-on', visible=False, map=['light'])] or
                    default_components.get('ToggleableVisuals', {}).get('spriteLayer') != 'light' or
                    saved_components.get('Appearance', {}).get('data') or 'ToggleableVisuals' in saved_components):
                return None, 'Clothing requires stock lamp layers'
            # Activated lights already defer to the live owner above.
            visible = [layers[0]]
        # CMU14 - preserve saved fixture clearances.
        if model['id'] in ('CMU3DMapHeadwearRMCPowerCellAPC','CMU3DMapHeadwearRMCPowerCellHyperEmpty'):
            # These RMC batteries have no charge visualizer. Even an empty
            # battery displays the prototype's second layer.
            if (layers != [dict(map=['enum.PowerCellVisualLayers.Base'],state=model['referenceState']),
                           dict(map=['enum.PowerCellVisualLayers.Unshaded'],state='o2',shader='unshaded')] or
                    'GenericVisualizer' in default_components or saved_components.get('Sprite') or
                    set(saved_components) - {'Sprite','Transform','Battery'}):
                return None,'Cell needs its unchanged housing and indicator'
            visible = [layers[0]]
        # CMU14 - preserve saved fixture clearances.
        if model['id'].startswith('CMU3DMapCeramic'):
            # Saved scenes own the initial RSI composition. Powered, unlit and
            # flushing appearances after startup belong to the live layers.
            light = 'enum.DisposalUnitVisualLayers.OverlayCharging'
            body = 'enum.DisposalUnitVisualLayers.Base'
            if (layers != [dict(state='disposal',map=[body]), dict(state='dispover-ready',map=[light])] or
                    set(saved_components)-{'Transform'} or 'Toilet' not in default_components or
                    'DisposalUnit' not in default_components or 'GenericVisualizer' not in default_components or
                    saved_components.get('Transform',{}).get('anchored',True) is not True or
                    sprite.get('noRot') is not True):
                return None, 'Ceramic disposal requires its anchored stock bowl and indicator'
            visible = [layers[0]]
        if len(visible) != 1:
            return None, 'Sprite does not have exactly one visible layer'
        layer = visible[0]
        expected_layer_tint = normalize_tint(model.get('referenceTint','#FFFFFF')) if model.get('sourcePinnedFacing') else '#FFFFFF'
        if model['id'] == 'CMU3DMapHunterAidCMUYautjaRope':
            if (layers != [dict(state='coil3', map=['base'], color='#D2B48C')] or
                    default_components.get('Stack',{}).get('stackType') != 'CMUYautjaRope' or
                    saved_components.get('Appearance',{}).get('data')):
                return None, 'Rope requires its tan base layer and initialized stack'
            expected_layer_tint = '#D2B48C'
        if model.get('hunterDeckLight'):
            if (sprite.get('enableOverrideDir') is not True or sprite.get('overrideDir') != 'South' or
                    model.get('referenceState') != 'light_on-r' or 'PointLight' not in default_components):
                return None, 'Hunter floor light requires its pinned source layer and light owner'
            expected_layer_tint = normalize_tint(model['referenceTint'])
        if (layer.get('texture') or layer.get('shader') or layer.get('shaderPrototype') or layer.get('copyToShaderParameters') is not None or
                layer.get('dirOffset') not in (None, 0, 'None') or layer.get('directionOffset') not in (None, 0, 'None') or
                vector2(layer.get('scale', (1, 1))) != (1, 1) or vector2(layer.get('offset', (0, 0))) != (0, 0) or
                not zero_rotation(layer.get('rotation', 0)) or normalize_tint(layer.get('color', '#FFFFFF')) != expected_layer_tint):
            return None, 'Sprite layer has unsupported texture, transform, shader or tint'
        resource = lambda s: str(s).removeprefix('/Textures/').removeprefix('Textures/')
        if resource(layer.get('rsi', layer.get('sprite', sprite.get('sprite', '')))) != resource(model['referenceRsi']):
            return None, 'Sprite layer RSI differs from the authored source'
        state = layer.get('state')
        if model['id'].startswith('CMU3DMapTrayDevice'):
            rules = default_components.get('GenericVisualizer',{}).get('visuals',{}).get(
                'enum.TrayScannerVisual.Visual',{}).get('base')
            scanner = {**default_components.get('TrayScanner',{}), **saved_components.get('TrayScanner',{})}
            # SharedTrayScannerSystem sets the display on interaction. A saved
            # enabled flag alone cannot prove that appearance was published.
            if (not scanner or scanner.get('enabled',False) is not False or
                    {'Sprite','GenericVisualizer','Appearance'}.intersection(saved_components) or
                    layer.get('map') != ['base'] or state != 'tray-off' or
                    rules != {'On':{'state':'tray-on'},'Off':{'state':'tray-off'}}):
                return None, 'Scanner requires the stock idle display or its live visualizer'
        if model['id']=='CMU3DMapHearingClothingMultipleHeadphones':
            # ToggleableVisuals looks up a string key. The stock layer is keyed by
            # the enum, so GenericVisualizer owns its on/off state.
            key = 'enum.ToggleableVisuals.Layer'
            toggle = {**default_components.get('ItemToggle', {}), **saved_components.get('ItemToggle', {})}
            enabled = toggle.get('activated', False)
            rules = default_components.get('GenericVisualizer', {}).get('visuals', {}).get(
                'enum.ToggleableVisuals.Enabled', {}).get(key, {})
            if (layer.get('map') != [key] or state != 'icon' or type(enabled) is not bool or
                    'ItemToggle' not in default_components or
                    default_components.get('ToggleableVisuals',{}).get('spriteLayer') != key or
                    {'GenericVisualizer','ToggleableVisuals','Sprite'}.intersection(saved_components)):
                return None, 'Headphones require the mapped power layer'
            state = 'icon-on' if enabled else 'icon'
            if rules.get(enabled, rules.get(str(enabled).lower())) != {'state':state}:
                return None, 'Headphone toggle artwork differs from stock'
        if model['id'] in ('CMU3DMapMedKitCMScalpelLaserImproved', 'CMU3DMapMedKitCMScalpelLaserAdvanced'):
            toggle = {**default_components.get('ItemToggle', {}), **saved_components.get('ItemToggle', {})}
            enabled = toggle.get('activated', False)
            key = 'enum.ToggleableVisuals.Layer'
            rules = default_components.get('GenericVisualizer', {}).get('visuals', {}).get(
                'enum.ToggleableVisuals.Enabled', {}).get(key, {})
            if ('ItemToggle' not in default_components or layer.get('map') != [key] or
                    state != model['referenceState'] or 'GenericVisualizer' in saved_components or type(enabled) is not bool):
                return None, 'Instrument requires its mapped toggle layer'
            state = state+'_on' if enabled else state
            if rules.get(enabled, rules.get(str(enabled), rules.get(str(enabled).lower()))) != {'state':state}:
                return None, 'Instrument toggle differs from the authored source'
        if model['id'] in ('CMU3DMapRMCHelmetWelding', 'CMU3DMapRMCWeldingGoggles',
                           'CMU3DMapEyewearRMCWeldingGogglesSuperior','CMU3DMapEyewearRMCGlassesReagentHUDGlasses'):
            # The base icon has no map key. GenericVisualizer reserves a second layer.
            toggle = {**default_components.get('ItemToggle', {}), **saved_components.get('ItemToggle', {})}
            enabled = toggle.get('activated', False)
            rules = default_components.get('GenericVisualizer', {}).get('visuals', {}).get(
                'enum.ToggleableVisuals.Enabled', {}).get('enum.ToggleableVisuals.Layer', {})
            if (layers != [{'state':'icon', 'texture':None}] or 'ItemToggle' not in default_components or
                    'GenericVisualizer' in saved_components or type(enabled) is not bool):
                return None, 'Toggle equipment requires its stock icon and visualizer'
            state = 'icon-on' if enabled else 'icon'
            if rules.get(enabled, rules.get(str(enabled), rules.get(str(enabled).lower()))) != {'state':state}:
                return None, 'Toggle layer differs from the stock display'
        # CMU14 - preserve saved fixture clearances.
        if model['id'] == 'CMU3DMapHeadwearCMFireExtinguisherPortable':
            key = 'enum.ToggleableVisuals.Layer'
            rules = default_components.get('GenericVisualizer',{}).get('visuals',{}).get(
                'enum.ToggleableVisuals.Enabled',{}).get(key,{})
            active = {**default_components.get('ItemToggle',{}), **saved_components.get('ItemToggle',{})}.get('activated',False)
            if (type(active) is not bool or 'ItemToggle' not in default_components or
                    layer.get('map') != [key] or state != 'minife1' or saved_components.get('Sprite') or
                    set(saved_components)-{'Transform','ItemToggle','Sprite'} or
                    any(rules.get(k,rules.get(str(k).lower())) != {'state':'minife'+str(int(k))} for k in (False,True))):
                return None, 'Portable extinguisher requires its stock toggle visualizer'
            state = 'minife1' if active else 'minife0'
        # CMU14 - colony drink stock.
        if model['id'].startswith('CMU3DMapCMDrinkCan'):
            key = 'enum.OpenableVisuals.Layer'
            owner = {**default_components.get('Openable', {}), **saved_components.get('Openable', {})}
            rules = default_components.get('GenericVisualizer', {}).get('visuals', {}).get('enum.OpenableVisuals.Opened', {}).get(key, {})
            if ('Openable' not in default_components or layer.get('map') != [key] or state != 'icon' or
                    'GenericVisualizer' in saved_components or type(owner.get('opened', False)) is not bool or
                    any(rules.get(k,rules.get(str(k).lower())) != {'state':'icon'} for k in (False,True))):
                return None, 'Drink stock requires both stock opening states to show the same label'
        # This dropship RSI has a numeric name serialized as an unquoted YAML scalar.
        if model['id']=='CMU3DShipReliefCLF' and type(state) is int and state==93:
            state='93'
        if (model['id'].startswith('CMU3DMapStationDrink') and 'icon_open' in model['spriteStates'] or
                model['id'] in ('CMU3DMapPantryRice', 'CMU3DMapPantryCornmeal', 'CMU3DMapPantryOliveOil', 'CMU3DMapPantryMayo',
                          # CMU14 - preserve saved fixture clearances.
                          # CMU14 prior: 'CMU3DMapDrinkCanDrinkBeerCan','CMU3DMapDrinkCanDrinkGrapeCan')):
                          'CMU3DMapDrinkCanDrinkBeerCan','CMU3DMapDrinkCanDrinkGrapeCan',
                          'CMU3DMapHeadwearRMCDrinkWEYABugJuice')):
            base = model['referenceState']
            key = 'enum.OpenableVisuals.Layer'
            owner = {**default_components.get('Openable', {}), **saved_components.get('Openable', {})}
            rules = default_components.get('GenericVisualizer', {}).get('visuals', {}).get('enum.OpenableVisuals.Opened', {}).get(key, {})
            if ('Openable' not in default_components or layer.get('map') != [key] or state != base or
                    'GenericVisualizer' in saved_components or type(owner.get('opened', False)) is not bool):
                return None, 'Pantry package requires its mapped stock opening layer and owner'
            opened = owner.get('opened', False)
            visual = rules.get(opened, rules.get(str(opened), rules.get(str(opened).lower())))
            expected = base+'_open' if opened else base
            if visual != {'state': expected}:
                return None, 'Pantry opening visual differs from its authored source'
            state = expected
        if model['id'] in ('CMU3DCommunicationsTowerCloud', 'CMU3DCommunicationsTowerOnCloud',
                            'CMU3DMapTowersAU14CommunicationsTowerColony'):
            owner = {**default_components.get('CommunicationsTower', {}), **saved_components.get('CommunicationsTower', {})}
            visualizer = {**default_components.get('GenericVisualizer', {}), **saved_components.get('GenericVisualizer', {})}
            visual = visualizer.get('visuals', {}).get('enum.CommunicationsTowerLayers.Layer', {}).get('base', {})
            if ('CommunicationsTower' not in default_components or layer.get('map') != ['base'] or
                    owner.get('xenoControlled', False) or saved_components.get('Appearance', {}).get('data')):
                return None, 'Communications tower requires its ordinary base layer and tower owner'
            # MapInit writes the component state, then GenericVisualizer looks
            # up the enum's string name. CommunicationsTowerComponent defaults to Off.
            frame = visual.get(owner.get('state', 'Off'))
            if not isinstance(frame, dict) or set(frame) != {'state'}:
                return None, 'Communications tower state has no simple stock base-layer mapping'
            state = frame['state']
        die_owner = model.get('referencePrototype')
        if die_owner in DICE and model['id'] == 'CMU3DMap' + die_owner:
            state = dice_snapshot(die_owner, state, default_components, saved_components)
            if state is None:
                return None, 'Die requires its stock sides, prefix and a valid replicated value'
        # CMU14 - preserve saved fixture clearances.
        if (die_owner in ('d2Dice', 'TreasureCoinIron', 'TreasureCoinDiamond') and
                model['id'] == 'CMU3DMapTravelKit' + die_owner):
            # DiceSystem replaces the suffix of the original layer on every roll.
            dice = {**default_components.get('Dice', {}), **saved_components.get('Dice', {})}
            face = dice.get('currentValue')
            prefix = model['referenceState'].split('_')[0]
            if (dice.get('sides') != 2 or type(face) is not int or face not in (1, 2) or
                    dice.get('multiplier', 1) != 1 or dice.get('offset', 0) != 0 or
                    state not in (prefix + '_1', prefix + '_2')):
                return None, 'Coin requires its original two-sided roll and prefix'
            state = f'{prefix}_{face}'
        if model.get('id') == 'CMU3DPlanetTreasureCoinGold':
            dice = {**default_components.get('Dice',{}),**saved_components.get('Dice',{})}
            face = dice.get('currentValue',1)
            if dice.get('sides')!=2 or type(face) is not int or face not in (1,2) or state not in ('coinGold_1','coinGold_2'):
                return None,'Gold coin requires its original two-sided die'
            state = 'coinGold_'+str(face)
        if model.get('referencePrototype') in ('RMCComputerFrameUnfinished','ComputerFrame') and type(state) is int:
            # Robust reads a state as an RSI string, including unquoted state: 0.
            state = str(state)
        if model.get('referencePrototype') == 'ComputerFrame':
            construction = {**default_components.get('Construction', {}), **saved_components.get('Construction', {})}
            key = 'enum.ConstructionVisuals.Layer'
            visuals = default_components.get('GenericVisualizer', {}).get('visuals', {}).get('enum.ConstructionVisuals.Key', {})
            # OnConstructionStartup executes AppearanceChange for the current graph node.
            stage = visuals.get(key, {}).get(construction.get('node'), {})
            if ('GenericVisualizer' in saved_components or construction.get('graph') != 'Computer' or
                    construction.get('edge') is not None or layer.get('map') != [key] or set(stage) != {'state'}):
                return None, 'Modified computer construction requires its live stage visualizer'
            state = str(stage['state'])
        if model.get('id') == 'CMU3DRotaryPhone' and (
                {'RotaryPhoneReceiving', 'GenericVisualizer', 'ContainerContainer'}.intersection(saved_components) or
                set(saved_components.get('RotaryPhone', {})) - {'type', 'category', 'callableByAll'}):
            return None, 'Saved desk phone receiver configuration requires its live visualizer'
        if model.get('id') == 'CMU3DMapRMCSpaceHeater':
            receiver = {**default_components.get('ApcPowerReceiver', {}), **saved_components.get('ApcPowerReceiver', {})}
            if receiver.get('powerDisabled') is not True or state != 'sheater0':
                return None, 'Enabled space heater needs its live power and thermostat appearance'
        if 'Stack' in default_components or 'Stack' in saved_components:
            from stack_states import saved_threshold_state
            stack = {**default_components.get('Stack', {}), **saved_components.get('Stack', {})}
            ore_rsi = model.get('referenceRsi') == '_RMC14/Objects/Materials/ore.rsi' or (
                model.get('referenceRsi') == 'Objects/Materials/ore.rsi' and
                (model.get('referencePrototype'),stack.get('stackType'),state) in
                {('GoldOre1','GoldOre','gold'),('SilverOre1','SilverOre','silver')})
            if (model['id'].startswith('CMU3DMapHunterOre') and model.get('sourcePinnedFacing') and
                    model.get('referenceRsi') == 'CMU14/HunterShip/obj/structures/props/mining.rsi' and
                    not set(saved_components.get('Stack', {})) - {'type','count'} and not stack.get('composite') and
                    stack.get('layerFunction','None') == 'None'):
                ore_rsi = (state,stack.get('stackType')) in {
                    ('Coal_ore','Coal'), ('Diamond_ore','DiamondOre'), ('Glass_ore','SpaceQuartz'),
                    ('Gold_ore','GoldOre'), ('Iron_ore','IronOre'), ('Phoron_ore','PlasmaOre'),
                    ('Platinum_ore','PlatinumOre'), ('Silver_ore','SilverOre'), ('Uranium_ore','UraniumOre')}
            static_material = ((model['id']=='CMU3DMapCrateSheetAluminum' and stack.get('stackType')=='RMCAluminum' or
                                ore_rsi and
                                state == model.get('referenceState') and not layer.get('map') and
                                'RandomSprite' not in default_components and 'RandomSprite' not in saved_components) and
                               not stack.get('baseLayer') and not stack.get('layerStates') and
                               not {'GenericVisualizer','ItemCounter','StackLayerThreshold'}.intersection(
                                   default_components.keys() | saved_components.keys()))
            # The saved roll replaces the sprite layers completely. Its layer
            # has no stack base map for the threshold visualizer to update.
            roll = model['id'].startswith('CMU3DMapKevlonRoll') and layers==[{'state':'kevlon_roll'}]
            # Stock StackSystem returns immediately for no layer states. Each
            # mapped count on these pinned displays selects the same image.
            display = (model['id'].startswith('CMU3DMapHunterMaterial') and
                       model.get('referenceRsi') == 'CMU14/HunterShip/obj/items/stacks.rsi' and
                       state == model['referenceState'] and model.get('sourcePinnedFacing') and
                       not {'GenericVisualizer','ItemCounter','StackLayerThreshold','RandomSprite'}.intersection(
                           default_components.keys() | saved_components.keys()) and
                       not set(saved_components.get('Stack', {})) - {'type','count'} and
                       not stack.get('composite') and stack.get('layerFunction','None') == 'None' and
                       (stack.get('layerStates') == [] or
                        stack.get('layerStates') == [state]*3 and stack.get('baseLayer') == 'base' and
                        layer.get('map') == ['base']))
            # Counts on these single-layer supplies do not drive a Stack sprite.
            folded = (model['id'] == 'CMU3DMapEngineeringStock' + str(model.get('referencePrototype')) and
                      (model.get('referencePrototype'),stack.get('stackType'),state,model.get('referenceRsi')) in {
                          (f'CMUInflatable{kind}Folded{suffix}',f'CMUInflatable{kind}',f'folded_{kind.lower()}',
                           f'_RMC14/Objects/Misc/inflatable_{kind.lower()}.rsi')
                          for kind in ('Door','Wall') for suffix in ('','1')} and
                      not layer.get('map') and not stack.get('layerStates') and not stack.get('composite') and
                      not stack.get('baseLayer') and stack.get('layerFunction','None') == 'None' and
                      type(stack.get('count')) is int and stack['count'] > 0 and
                      not set(saved_components.get('Stack', {})) - {'type','count'} and
                      not {'GenericVisualizer','ItemCounter','StackLayerThreshold','RandomSprite'}.intersection(
                          default_components.keys() | saved_components.keys()))
            dressing = (model['id'] == 'CMU3DMapDressing' + str(model.get('referencePrototype')) and
                        model.get('referenceRsi') == '_RMC14/Objects/Medical/medical.rsi' and
                        (model.get('referencePrototype'),stack.get('stackType'),state) in {
                            ('CMGauze1','CMGauze','gauze'),('CMGauze10','CMGauze','gauze'),
                            ('CMOintment1','CMOintment','ointment'),('CMBurnKit1','CMBurnKit','burnkit'),
                            ('CMTraumaKit1','CMTraumaKit','traumakit')} and
                        not layer.get('map') and not stack.get('layerStates') and not stack.get('composite') and
                        not stack.get('baseLayer') and stack.get('layerFunction','None') == 'None' and
                        type(stack.get('count')) is int and stack['count'] > 0 and
                        not set(saved_components.get('Stack', {})) - {'type','count'} and
                        not {'GenericVisualizer','ItemCounter','StackLayerThreshold','RandomSprite'}.intersection(
                            default_components.keys() | saved_components.keys()))
            phoron = (model['id'] == 'CMU3DMapSheetPhoron' and state == 'phoron' and
                      model.get('referenceRsi') == '_RMC14/Objects/Materials/Sheets/phoron.rsi' and
                      stack.get('stackType') == 'CMPhoron' and type(stack.get('count')) is int and
                      0 < stack['count'] <= 50 and not layer.get('map') and not stack.get('layerStates') and
                      not stack.get('baseLayer') and not stack.get('composite') and
                      stack.get('layerFunction', 'None') == 'None' and
                      not set(saved_components.get('Stack', {})) - {'type', 'count'} and
                      not {'GenericVisualizer', 'ItemCounter', 'StackLayerThreshold', 'RandomSprite'}.intersection(
                          default_components.keys() | saved_components.keys()))
            # Every count of the pinned herbal packs selects the same base layer.
            herbs = (model['id'].startswith('CMU3DMapHunterKit') and model.get('sourcePinnedFacing') and
                     model.get('referenceRsi') == 'CMU14/HunterShip/obj/items/hunter/pred_gear.rsi' and
                     (state, stack.get('stackType')) in {('burn_herbs', 'CMBurnKit'), ('brute_herbs', 'CMTraumaKit')} and
                     layer.get('map') == ['base'] and stack.get('baseLayer') == 'base' and
                     stack.get('layerStates') == [state] * 3 and not stack.get('composite') and
                     stack.get('layerFunction', 'None') == 'None' and type(stack.get('count')) is int and
                     stack['count'] > 0 and not set(saved_components.get('Stack', {})) - {'type', 'count'} and
                     not {'GenericVisualizer', 'ItemCounter', 'StackLayerThreshold', 'RandomSprite'}.intersection(
                         default_components.keys() | saved_components.keys()))
            static_gel = (model['id']=='CMU3DMapHunterAidCMUYautjaStabilizerGel' and state=='stabilizer_gel' and
                          stack.get('stackType')=='CMUYautjaStabilizerGel' and type(stack.get('count')) is int and
                          0 < stack['count'] <= 6 and not stack.get('baseLayer') and not stack.get('layerStates') and
                          not layer.get('map') and not stack.get('composite') and
                          not set(saved_components.get('Stack',{})) - {'type','count'} and
                          not {'GenericVisualizer','ItemCounter','StackLayerThreshold','RandomSprite'}.intersection(
                              default_components.keys() | saved_components.keys()))
            # CMU14 - the display stack uses the same coil artwork at all three thresholds.
            cable_display = (model['id'] == 'CMU3DHunterShelfCable' and state == 'coil' and
                             stack.get('baseLayer') == 'base' and stack.get('stackType') == 'Cable' and
                             stack.get('layerStates') == ['coil']*3 and stack.get('count') == 10 and
                             layer.get('map') == ['base'] and set(saved_components) <= {'Transform'})
            # CMU14 prior: if not static_gel and not herbs and not phoron and not static_material and not roll and not display and not dressing and not folded and not sack:
            if not static_gel and not herbs and not phoron and not static_material and not roll and not display and not dressing and not folded and not sack and not cable_display:
                state, reason = saved_threshold_state(default_components, saved_components, layer, model['spriteStates'])
                if state is None:
                    return None, reason
        # CMU14 - saved Hunter case doors follow the storage visualizer at startup.
        if model['id'] in ('CMU3DHunterBurialCase', 'CMU3DHunterBurialCaseRaisedDeck'):
            visuals = default_components.get('EntityStorageVisuals', {})
            storage = {**default_components.get('EntityStorage', {}), **saved_components.get('EntityStorage', {})}
            opened = storage.get('open', False)
            if (type(opened) is not bool or 'EntityStorage' not in default_components or
                    set(saved_components) - {'Transform', 'EntityStorage'} or
                    set(saved_components.get('EntityStorage', {})) - {'type', 'open'} or
                    layers != [{'state': 'pred_coffin', 'map': ['enum.StorageVisualLayers.Door']}] or
                    visuals.get('stateDoorClosed') != 'pred_coffin' or visuals.get('stateDoorOpen') != 'pred_coffin_open'):
                return None, 'Hunter case needs an unmodified storage door and a known open state'
            state = visuals['stateDoorOpen' if opened else 'stateDoorClosed']
        if state not in model['spriteStates']:
            return None, 'Sprite state has no authored composition'
        # Saved appearance data can drive GenericVisualizer after map loading. Its
        # layer result is not serialized here, so do not infer a default geometry.
        if saved_components.get('Appearance', {}).get('data'):
            return None, 'Saved appearance data requires the live sprite owner'
        return state, None
    except (ValueError, TypeError, KeyError, OverflowError, AttributeError):
        return None, 'Sprite appearance cannot be matched to the authored source'


def resolve_scene_pose(instance, model, default_components, saved_components, normalize_tint):
    # CMU14 - preserve saved fixture clearances.
    from stock_apc_states import OWNERS as STOCK_APC_OWNERS
    from stack_states import MATERIAL_STACKS
    stack = {**default_components.get('Stack',{}), **saved_components.get('Stack',{})}
    material = MATERIAL_STACKS.get(stack.get('stackType'))
    offset = None
    rsi = (model.get('referenceRsi') or '').removeprefix('/Textures/')
    # Dropped pens have a client-side Sprite and no replicated visual owner
    # for the map's top-level state/offset fields. At initialization the stock
    # client creates the prototype sprite at its ordinary local pivot.
    pen = (instance.get('matchKind') == 'exact' and rsi == '_RMC14/Objects/Misc/paper.rsi' and
           instance.get('prototype') == model.get('referencePrototype') and
           model['id'] in ('CMU3DPen', 'CMU3DCMPenClickyInheritedMiscCloud', 'CMU3DCMPenFountainInheritedMiscCloud'))
    overrides = saved_components.get('Sprite', {})
    # CMU14 - preserve saved fixture clearances.
    # CMU14 - a child prototype can change the contents or the lid.
    if model['id'].startswith('CMU3DMapRation') and (
            instance.get('matchKind') != 'exact' or instance.get('prototype') != model.get('referencePrototype')):
        instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                        unsupportedState='Field ration needs its original owner')
        return False
    if model['id']=='CMU3DMapDialysis' and (
            instance.get('matchKind')!='exact' or instance.get('prototype')!='RMCPortableDialysis'):
        instance.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',
                        unsupportedState='Portable dialysis needs its exact owner')
        return False
    # CMU14 - preserve saved fixture clearances.
    if (model['id'].startswith('CMU3DMapSmallGoods') and instance.get('matchKind')=='exact' and
            instance.get('prototype') in model['sourcePrototypes'] and set(saved_components)<={'Transform','Sprite'} and
            set(overrides)=={'type','offset'} and not {'GenericVisualizer','ItemMapper','RandomSprite'}.intersection(default_components)):
        saved_components = {k:v for k,v in saved_components.items() if k!='Sprite'}
        overrides = {}
    # CMU14 - colony drink stock.
    # Stock Sprite is client-created. These raw can offsets never reach it.
    if (model['id']=='CMU3DMapCMDrinkCanBobdaClassicDiet' and instance.get('matchKind')=='exact' and
            instance.get('prototype')==model.get('referencePrototype')=='CMDrinkCanBobdaClassicDiet' and
            set(saved_components)<={'Transform','Sprite'} and set(overrides)=={'type','offset'}):
        saved_components = {k:v for k,v in saved_components.items() if k!='Sprite'}
        overrides = {}
    # CMU14 - saved pastry and candy display.
    # The stock server ignores these saved Sprite-only displacements.
    # The lemon drops have no visualizer to replicate a different pivot.
    if (model['id']=='CMU3DMapSweetCMUMREFoodTWELemonDropCandy' and instance.get('matchKind')=='exact' and
            instance.get('prototype')==model.get('referencePrototype')=='CMUMREFoodTWELemonDropCandy' and
            set(saved_components)<={'Transform','Sprite'} and set(overrides)=={'type','offset'} and
            'GenericVisualizer' not in default_components and default_components.get('Sprite',{}).get('state')=='lemondrop'):
        saved_components = {k:v for k,v in saved_components.items() if k!='Sprite'}
        overrides = {}
    # CMU14 - dropped toy appearance and placement.
    # These three raw Sprite overrides never reach a stock client. Preserve
    # the prototype state and pivot, retaining unknown overrides for fallback.
    if (model['id'].startswith('CMU3DMapToy') and instance.get('matchKind') == 'exact' and
            instance.get('prototype') == model.get('referencePrototype') and
            set(saved_components) <= {'Transform','Sprite'} and 'GenericVisualizer' not in default_components and
            overrides == {
                'CMPlushieTherapy': {'type':'Sprite','offset':'-0.25,0.0625'},
                'PlushieMoth': {'type':'Sprite','offset':'0,0.625'},
                'CMPlushieBase': {'type':'Sprite','sprite':'CMU14/Bosenmori/Exact/b9967703537ca61ee16b.rsi','state':'source'},
            }.get(instance.get('prototype'))):
        saved_components = {k:v for k,v in saved_components.items() if k != 'Sprite'}
        overrides = {}
    # CMU14 - jar shelf appearance.
    # ServerComponentFactory ignores Sprite and this anchored shelf has no
    # visualizer to reproduce the mapper's empty print or shifted pivot.
    if (model['id'] == 'CMU3DMapJarShelves' and instance.get('matchKind') == 'exact' and
            instance.get('prototype') == model.get('referencePrototype') == 'RMCResearchThingies' and
            rsi == '_RMC14/Structures/alien_autopsy.rsi' and overrides.get('state') == 'jarshelf_0' and
            set(overrides) <= {'type','state','offset'} and overrides.get('offset','0,0') in ('0,0','0,0.875') and
            set(saved_components) <= {'Transform','Sprite'} and
            default_components.get('Sprite',{}).get('state') == 'jarshelf_9' and
            'GenericVisualizer' not in default_components):
        saved_components = {k:v for k,v in saved_components.items() if k != 'Sprite'}
        overrides = {}
    if (model['id']=='CMU3DShipCatClock' and instance.get('matchKind')=='exact' and
            overrides=={'type':'Sprite','offset':'-0.8125,0.125'}):
        instance['clockLocalOffset']=[-.8125,.125]
        saved_components={k:v for k,v in saved_components.items() if k!='Sprite'}
    pen_fields = pen and set(overrides) <= {'type', 'state', 'offset'} and overrides.get('state', 'pen') == 'pen'
    # Forensics replicates scan results to its UI. Its dropped world sprite
    # is client-created and has no system that applies a saved planar offset.
    forensic_offset = (instance.get('matchKind') == 'exact' and model['id'] == 'CMU3DMapForensicHandScanner'
                       and instance.get('prototype') == model.get('referencePrototype') == 'ForensicScanner'
                       and rsi == 'Objects/Devices/forensic_scanner.rsi'
                       and set(overrides) <= {'type', 'offset'})
    # Robust.Server ignores saved Sprite fields. Storage changes the open
    # layer's visibility, leaving the dropped medical case at its prototype pivot.
    specialist_offset = (instance.get('matchKind') == 'exact' and model['id'] in SPECIALIST_AID_CASES
                         and instance.get('prototype') in model.get('sourcePrototypes', [])
                         and rsi == '_RMC14/Objects/Medical/first_aid_kits.rsi'
                         and set(overrides) <= {'type', 'offset'})
    # The server ignores Sprite. The light replacer replicates inventory counts
    # for its UI, with no visualizer that moves the dropped tool to a saved offset.
    replacer_offset = (instance.get('matchKind') == 'exact' and model['id'] == 'CMU3DEmptyLightReplacerCloud'
                       and instance.get('prototype') in model.get('sourcePrototypes', [])
                       and rsi == '_RMC14/Objects/Misc/Janitorial/light_replacer.rsi'
                       and set(overrides) <= {'type', 'offset'})
    # The colony radio changes its microphone and speaker flags in the shared
    # radio system. Its one world layer has no offset visualizer.
    radio_offset = (instance.get('matchKind') == 'exact' and model['id'] == 'CMU3DHandRMCRadioHandheldColonyOffCloud'
                    and instance.get('prototype') in ('RMCRadioHandheldColony', 'RMCRadioHandheldColonyOff')
                    and rsi == '_RMC14/Objects/Devices/radio.rsi' and set(overrides) <= {'type', 'offset'})
    # The stack visualizer changes the mapped base layer's RSI state.
    # The stock client creates the dropped Sprite at its prototype pivot.
    rod_offset = (instance.get('matchKind') == 'exact' and instance.get('prototype') in model.get('sourcePrototypes', [])
                  and model['id'] in ('CMU3DMaterialLeisureMetalRods1Cloud', 'CMU3DMapLoosePlasteelRods')
                  and rsi == '_RMC14/Objects/Materials/parts.rsi' and set(overrides) <= {'type', 'offset'})
    # Raw cuts have a single prototype layer. The connected Bosenmori
    # sprites display it at the entity pivot despite saved Sprite offsets.
    raw_cut_offset = (instance.get('matchKind') == 'exact' and model['id'].startswith('CMU3DMapRawFood')
                      and instance.get('prototype') in model.get('sourcePrototypes', [])
                      and rsi == 'Objects/Consumable/Food/meat.rsi' and set(overrides) <= {'type', 'offset'})
    # Robust.Server ignores Sprite. The individual Sequoia can's only mapped
    # visible layer uses icon for both toggle values, with no offset visual.
    sequoia_offset = (instance.get('matchKind') == 'exact' and
                      instance.get('prototype') == model.get('referencePrototype') == 'RMCDrinkCanSequoiaBeer' and
                      model['id'] == 'CMU3DMapSequoiaBeerCan' and rsi == '_RMC14/Objects/Consumable/Drinks/beer_pack.rsi' and
                      set(overrides) <= {'type', 'offset'})
    # The dropped fruitcake has no visualizer replicating map Sprite offsets.
    # ServerComponentFactory ignores Sprite and the client builds the stock layer.
    fruitcake_offset = (instance.get('matchKind') == 'exact' and
                        instance.get('prototype') == model.get('referencePrototype') == 'RMCMarinePreparedMealFruitcake' and
                        model['id'] == 'CMU3DMapRMCMarinePreparedMealFruitcake' and
                        rsi == '_RMC14/Objects/Consumable/Food/prepared.rsi' and set(overrides) <= {'type', 'offset'})
    # ItemToggle replicates the overlay, leaving the stock client Sprite pivot unchanged.
    welding_offset = (instance.get('matchKind') == 'exact' and model['id'] == 'CMU3DMapRMCHelmetWelding' and
                      instance.get('prototype') == model.get('referencePrototype') == 'RMCHelmetWelding' and
                      rsi == '_RMC14/Objects/Clothing/Head/Helmets/welding_helmet.rsi' and
                      set(overrides) <= {'type', 'offset'})
    # These static vehicle props have no appearance owner replicating a map Sprite
    # offset. The client constructs the four-way Sprite from the prototype.
    vehicle_offset = (instance.get('matchKind') == 'exact' and model['id'].startswith('CMU3DMapVehicle') and
                      instance.get('prototype') == model.get('referencePrototype') and
                      rsi == '_RMC14/Structures/Vehicles/vehicles2.rsi' and
                      model.get('sourceDirections') == 4 and default_components.get('Sprite', {}).get('noRot') is True and
                      not {'Appearance', 'GenericVisualizer'}.intersection(default_components.keys() | saved_components.keys()) and
                      set(overrides) <= {'type', 'offset'})
    # ServerComponentFactory ignores Sprite. These dropped items have no
    # appearance system that sends the mapper's offset to the client.
    # CMU14 - preserve saved fixture clearances.
    # HelmetAccessoriesSystem applies offsets to worn equipment only.
    # A loose accessory with an empty Appearance has no client pivot owner.
    loose_accessory = (instance.get('matchKind') == 'exact' and
                       instance.get('prototype') == model.get('referencePrototype') and
                       (model['id'], rsi) in (
                           ('CMU3DMapHeadwearRMCHelmetGarbIoFlair', '_RMC14/Objects/Clothing/HelmetGarb/io_flair.rsi'),
                           ('CMU3DMapHeadwearRMCHelmetGarbPeaceFlair', '_RMC14/Objects/Clothing/HelmetGarb/peace_flair.rsi'),
                           ('CMU3DMapHeadwearRMCHelmetGarbPrescription', '_RMC14/Objects/Clothing/HelmetGarb/prescription.rsi'),
                           ('CMU3DMapHeadwearRMCHelmetGarbTerraTekFlair', '_RMC14/Objects/Clothing/HelmetGarb/terratek_flair.rsi'),
                       ) and 'HelmetAccessory' in default_components and
                       not default_components.get('Appearance',{}).get('data') and
                       not {'GenericVisualizer','ItemCamouflage'}.intersection(default_components) and
                       set(saved_components) <= {'Transform','Sprite'} and set(overrides) <= {'type','offset'})
    # CMU14 - preserve saved fixture clearances.
    if (instance.get('matchKind') == 'exact' and model['id'] == 'CMU3DMapHeadwearRMCPowerCellHyperEmpty' and
            instance.get('prototype') == 'RMCPowerCellHyperEmpty' and rsi == '_RMC14/Objects/Power/cells.rsi' and
            set(saved_components) <= {'Transform','Sprite'} and 'offset' in overrides and
            set(overrides) <= {'type','offset'}):
        instance['initializedSpriteOffset'] = default_components['Sprite'].get('offset', [0,0])
        saved_components = {**saved_components, 'Sprite': {}}
        overrides = {}
    welder_pivot = (instance.get('matchKind') == 'exact' and instance.get('prototype') == 'CMWelder' and
                    model['id'] == 'CMU3DHandCMWelderCloud' and rsi == '_RMC14/Objects/Tools/welder.rsi' and
                    set(saved_components) <= {'Transform','Sprite'} and set(overrides) <= {'type','offset'})
    mini_pivot = (instance.get('matchKind') == 'exact' and instance.get('prototype') == 'CMFireExtinguisherPortable' and
                  model['id'] == 'CMU3DMapHeadwearCMFireExtinguisherPortable' and
                  rsi == '_RMC14/Objects/fire_extinguisher_mini.rsi' and set(overrides) <= {'type','offset'})
    # CMU14 - saved wall cue.
    # Three Bosenmori notice boards store a 30-pixel cue to the north
    # backing. Layout uses the actual wall face, never a second translation.
    if (model['id'] == 'CMU3DMapCorkBoard' and instance.get('matchKind') == 'exact' and
            instance.get('prototype') == 'NoticeBoard' and overrides.get('offset') == '0,0.9375' and
            set(overrides) <= {'type','offset'}):
        instance['initializedSpriteOffset'] = [0,0]
        saved_components = {**saved_components, 'Sprite': {}}
        overrides = {}
    stock_pivot = (instance.get('matchKind') == 'exact' and
                   instance.get('prototype') == model.get('referencePrototype') and
                   (model['id'], rsi) in (
                       # CMU14 - preserve the pivot used to select the backing wall.
                       ('CMU3DMapDartBoard', 'Objects/Fun/Darts/target.rsi'),
                       ('CMU3DMapSundryRMCMaintenanceJack', '_RMC14/Objects/Tools/maintenance_jack.rsi'),
                       ('CMU3DMapSundryRMCMRECLF', '_RMC14/Objects/Consumable/Food/mre_clf.rsi'),
                       ('CMU3DMapPrintBoxBoxInflatable', 'Objects/Storage/boxes.rsi'),
                       ('CMU3DMapPrintBoxBoxFlare', 'Objects/Storage/boxes.rsi'),
                       ('CMU3DMapCounterRMCFoodDonut', '_RMC14/Objects/Consumable/Food/donuts.rsi'),
                       ('CMU3DMapMusicCassetteGray', '_RMC14/Objects/Devices/cassette_player.rsi'),
                       ('CMU3DMapMedKitAU14PacketPillsEmpty', '_RMC14/Objects/Medical/pill_packets.rsi'),
                       ('CMU3DMapMedKitAU14PacketPillsTramadol', '_RMC14/Objects/Medical/pill_packets.rsi'),
                       ('CMU3DMapGardenPlantBGoneSpray', 'Objects/Tools/Hydroponics/sprays.rsi'),
                       ('CMU3DMapEngineeringStockRMCEngineerKit', '_RMC14/Objects/Misc/engineer_kit.rsi'),
                       ('CMU3DMapEngineeringStockCMAPCElectronics', '_RMC14/Objects/Misc/module.rsi'),
                       ('CMU3DMapEngineeringStockRMCFlightRecorderColonyProp', '_RMC14/Objects/Misc/flight_recorder.rsi'),
                       ('CMU3DMapStationFoodFoodMealFriesCarrot', 'Objects/Consumable/Food/meals.rsi'),
                       ('CMU3DMapDinerFoodPacketMRETrash', 'Objects/Consumable/Food/snacks.rsi'),
                       ('CMU3DMapDinerFoodPacketSyndiTrash', 'Objects/Consumable/Food/snacks.rsi'),
                       ('CMU3DMapSackCMSandbagFull50', '_RMC14/Objects/Misc/sandbags.rsi'),
                       # CMU14 - preserve saved fixture clearances.
                       # CMU14 - preserve saved fixture clearances.
                       ('CMU3DMapHeadwearRMCHeadRoyalBeanie', '_RMC14/Objects/Clothing/Head/Beanies/beanie.rsi'),
                       ('CMU3DMapHeadwearRMCHeadRoyalTurban', '_RMC14/Objects/Clothing/Head/Royal/turban.rsi'),
                       ('CMU3DMapTravelKitTravelCamera', 'Objects/Devices/travel_camera.rsi'),
                       # CMU14 - preserve saved fixture clearances.
                       ('CMU3DMapTravelKitd2Dice', 'Objects/Misc/coins.rsi'),
                       # CMU14 - preserve saved fixture clearances.
                       ('CMU3DMapHeadwearRMCMedalGoldExceptionalHeroism', '_RMC14/Objects/Medals/gold.rsi'),
                       # CMU14 - preserve saved fixture clearances.
                       ('CMU3DMapHeadwearPaperScrap', 'Objects/Misc/bureaucracy.rsi'),
                       ('CMU3DMapHeadwearRMCPamphletVulture', '_RMC14/Objects/Misc/pamphlets.rsi'),
                       ('CMU3DMapBosenScrap', 'CMU14/Bosenmori/Exact/7a1e0023eb742390ac1e.rsi'),
                       # CMU14 - saved map fixtures.
                       ('CMU3DMapWrappedPresent', 'Objects/Decoration/present.rsi'),
                       ('CMU3DMapEverydayBeachBall', 'Objects/Fun/Balls/beach_ball.rsi'),
                       ('CMU3DMapEverydayRMCBible', '_RMC14/Objects/Misc/Books/Bibles/bible.rsi')) and
                   (model['id']=='CMU3DMapEngineeringStockRMCEngineerKit' or
                    # CMU14 - preserve saved fixture clearances.
                    (model['id'] == 'CMU3DMapHeadwearPaperScrap' and
                     default_components.get('Sprite', {}).get('layers') == [{'state': 'scrap'}] and
                     not default_components.get('Appearance', {}).get('data') and
                     'GenericVisualizer' not in default_components and
                     set(saved_components) <= {'Transform', 'Sprite'}) or
                    not {'Appearance','GenericVisualizer'}.intersection(default_components.keys() | saved_components.keys())) and
                   set(overrides) <= {'type','offset'})
    # Dollar stack appearance selects the printed layer. The server ignores
    # saved Sprite offsets and StackSystem does not replicate a new pivot.
    # CMU14 - saved map fixtures.
    # CMU14 prior: dollar_pivot = (instance.get('matchKind') == 'exact' and
    # CMU14 prior: instance.get('prototype') == model.get('referencePrototype') and
    # CMU14 prior: # CMU14 - account for the saved cash stack and its draw order.
    # CMU14 prior: # CMU14 prior: instance.get('prototype') in ('RMCSpaceCash50', 'RMCSpaceCash200', 'RMCSpaceCash500') and
    # CMU14 prior: instance.get('prototype') in ('RMCSpaceCash50', 'RMCSpaceCash100', 'RMCSpaceCash200', 'RMCSpaceCash500') and
    # The Executive Select pack uses Storage for its visible contents.
    # Like the cash and gift sprites, its saved Sprite offset is client-only.
    packet_pivot = (instance.get('matchKind') == 'exact' and
                    instance.get('prototype') == model.get('referencePrototype') == 'RMCCigarettePackExecutiveSelect' and
                    model['id'] == 'CMU3DRMCCigarettePackExecutiveSelectPrintedSmallCloud' and
                    rsi == '_RMC14/Objects/Consumable/Smokeables/Cigarettes/executive_select.rsi' and
                    set(saved_components) <= {'Transform', 'Sprite'} and set(overrides) <= {'type','offset'})
    dollar_pivot = (instance.get('matchKind') == 'exact' and
                    instance.get('prototype') == model.get('referencePrototype') and
                    # CMU14 - account for the saved cash stack and its draw order.
                    # CMU14 prior: instance.get('prototype') in ('RMCSpaceCash50', 'RMCSpaceCash200', 'RMCSpaceCash500') and
                    instance.get('prototype') in ('RMCSpaceCash50', 'RMCSpaceCash100', 'RMCSpaceCash200', 'RMCSpaceCash500', 'RMCSpaceCash1000') and
                    model['id'] == 'CMU3D' + instance['prototype'] and
                    rsi == '_RMC14/Objects/Misc/spacecash.rsi' and
                    default_components.get('Stack', {}).get('stackType') == 'Dollar' and
                    set(overrides) <= {'type', 'offset'})
    # The two mapped nanopaste decorations alter only server-ignored Sprite
    # and Icon records. No stock appearance system selects this substitute RSI.
    graft_art = (instance.get('matchKind') == 'exact' and model['id'] == 'CMU3DMapDressingCMSynthGraft' and
                 instance.get('prototype') == model.get('referencePrototype') == 'CMSynthGraft' and
                 rsi == '_RMC14/Objects/Medical/medical.rsi' and
                 default_components['Sprite'].get('state') == 'line_burn' and
                 set(overrides) <= {'type','offset','sprite','layers'} and
                 overrides.get('sprite') == 'CMU14/Objects/Medical/nanopaste.rsi' and
                 overrides.get('layers') == [{'state':'icon'}] and
                 not {'Appearance','GenericVisualizer','RandomSprite'}.intersection(
                     default_components.keys() | saved_components.keys()))
    # The two Bosenmori beacon substitutions are client-only Sprite data.
    # ExpendableLight publishes a phase, never the saved RSI or offset.
    flare_beacon = (instance.get('matchKind') == 'exact' and model['id']=='CMU3DMapDropCMFlare' and
                    instance.get('prototype') == model.get('referencePrototype') == 'CMFlare' and
                    set(overrides) <= {'type','sprite','layers','offset'} and
                    overrides.get('sprite') == 'CMU14/HunterShip/obj/items/radio.rsi' and
                    overrides.get('layers') == [dict(state='beacon')] and
                    overrides.get('offset') in ('-0.25,0.15625','0.25,0'))
    # Server map loading ignores Sprite. Neither dropped webbing nor a vest
    # has a system that transfers the serialized sprite offset to the client.
    # GenericVisualizer toggles the reagent HUD icon. It does not replicate
    # mapper Sprite offsets. Held and equipped prefixes are separate visuals.
    drink_pivot = (instance.get('matchKind')=='exact' and
                   instance.get('prototype')==model.get('referencePrototype') and
                   model['id']=='CMU3DMapStationDrink'+instance['prototype'] and
                   instance['prototype'] in ('DrinkGoldenCup','DrinkShaker','DrinkFlaskBar','DrinkDetFlask') and
                   set(overrides)=={'type','offset'})
    eyewear_pivot = (instance.get('matchKind')=='exact' and
                     instance.get('prototype')==model.get('referencePrototype') and
                     model['id']=='CMU3DMapEyewear'+instance['prototype'] and
                     (instance['prototype'],rsi) in (
                         ('RMCGlassesReagentHUDGlasses','_RMC14/Objects/Clothing/Eyes/Glasses/reagenthud.rsi'),
                         ('RMCGogglesKutjevo','_RMC14/Objects/Clothing/Eyes/Glasses/kutjevo_goggles.rsi'),
                         ('RMCHippieGlassesGreen','_RMC14/Objects/Clothing/Eyes/Glasses/Hippie/hippie_green.rsi'),
                         ('RMCHippieGlassesMidnight','_RMC14/Objects/Clothing/Eyes/Glasses/Hippie/hippie_midnight.rsi')) and
                     set(overrides)<={'type','offset'})
    clothing_pivot = (instance.get('matchKind') == 'exact' and
                      model['id'] in ('CMU3DMapLockerWearCMWebbingBlack', 'CMU3DMapLockerWearRMCArmorVest',
                                       'CMU3DMapHearingRMCEarmuffs', 'CMU3DMapRefuseSackTrashBag') and
                      instance.get('prototype') in model.get('sourcePrototypes', []) and
                      set(overrides) <= {'type', 'offset'})
    # These client-only Bosenmori sprite substitutions are absent from
    # the stock server entity. Strap does not publish furniture artwork.
    sofa = (instance.get('matchKind') == 'exact' and instance.get('prototype') == 'RMCSofa' and
            model.get('referencePrototype') == 'RMCSofa' and model['id'] == 'CMU3DMapSeatRMCSofaSouth' and
            rsi == '_RMC14/Structures/Furniture/Couches/sofa.rsi' and
            overrides.get('sprite') in ('CMU14/Bosenmori/Exact/7ea37c412bf59c9538f4.rsi',
                                        'CMU14/Bosenmori/Exact/a6cfadd6386747514486.rsi',
                                        'CMU14/Bosenmori/Exact/44d73d71006c4d91079a.rsi') and
            overrides.get('state') == 'source' and set(overrides) <= {'type', 'sprite', 'state'})
    # The four saved Bosenmori manuals repeat the client prototype art
    # with a mapper offset. Intel objectives do not publish Sprite offsets.
    manual = (instance.get('matchKind') == 'exact' and instance.get('prototype') == 'RMCIntelTechnicalManual' and
              model['id'] == 'CMU3DMapPeriodicalRMCIntelTechnicalManual' and
              model.get('referencePrototype') == 'RMCIntelTechnicalManual' and
              rsi == '_RMC14/Objects/Misc/Books/Other/book.rsi' and overrides.get('sprite') == rsi and
              overrides.get('layers') == [dict(state='icon')] and set(overrides) <= {'type','sprite','offset','layers'})
    paper_pivot = (instance.get('matchKind') == 'exact' and
                   instance.get('prototype') == model.get('referencePrototype') and
                   model['id'] in ('CMU3DMapLetterheadCMUResearchGrant','CMU3DMapLetterheadCMUWYPaper') and
                   rsi == '_RMC14/Objects/Misc/paper.rsi' and set(overrides) <= {'type','offset'})
    folder_pivot = (instance.get('matchKind') == 'exact' and instance.get('prototype') == 'BoxFolderGreen' and
                    model['id'] == 'CMU3DMapOfficePaperBoxFolderGreen' and rsi == 'Objects/Misc/folders.rsi' and
                    set(overrides) <= {'type','offset'})
    clan_pivot = (instance.get('matchKind') == 'exact' and instance.get('prototype') == model.get('referencePrototype') and
                  model['id'] == 'CMU3DMapClanWear'+str(instance.get('prototype')) and
                  (instance.get('prototype'),rsi) in {
                      ('CMUYautjaHeavyClanArmor','CMU14/Yautja/armor_heavy_clan.rsi'),
                      ('CMUYautjaClanGreaves2','CMU14/Yautja/greaves_clan_2.rsi'),
                      ('CMUYautjaMaskPred01Ebony','CMU14/Yautja/masks/pred_mask1_ebony.rsi')} and
                  set(overrides) <= {'type','offset'})
    # The initialized client uses the prototype sprite for the Bosenmori stack.
    # Only this exact paired Sprite and Icon override was verified in a saved map.
    silver_rsi = 'CMU14/HunterShip/obj/items/stacks.rsi'
    silver_pair = (
        overrides == {'type': 'Sprite', 'sprite': silver_rsi, 'layers': [{'state': 'sheet-silver'}]} and
        saved_components.get('Icon') == {'type': 'Icon', 'sprite': silver_rsi, 'state': 'sheet-silver'} and
        set(saved_components) <= {'Transform', 'Sprite', 'Icon'} and
        default_components.get('Stack', {}).get('count') == 1)
    sheet_pivot = (instance.get('matchKind') == 'exact' and instance.get('prototype') == 'SheetUranium1' and
                   model['id'] == 'CMU3DMapSheetGlassSheetUranium1' and rsi == 'Objects/Materials/Sheets/other.rsi' and
                   (silver_pair or set(overrides) <= {'type','offset'}))
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if overrides and (sheet_pivot or clan_pivot or folder_pivot or paper_pivot or manual or sofa or drink_pivot or eyewear_pivot or clothing_pivot or flare_beacon or graft_art or stock_pivot or dollar_pivot or vehicle_offset or welding_offset or fruitcake_offset or pen_fields or forensic_offset or specialist_offset or replacer_offset or radio_offset or rod_offset or raw_cut_offset or sequoia_offset):
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if overrides and (sheet_pivot or clan_pivot or folder_pivot or paper_pivot or manual or sofa or drink_pivot or eyewear_pivot or clothing_pivot or flare_beacon or graft_art or loose_accessory or stock_pivot or dollar_pivot or vehicle_offset or welding_offset or fruitcake_offset or pen_fields or forensic_offset or specialist_offset or replacer_offset or radio_offset or rod_offset or raw_cut_offset or sequoia_offset):
    # CMU14 - saved map fixtures.
    # CMU14 prior: if overrides and (sheet_pivot or clan_pivot or folder_pivot or paper_pivot or manual or sofa or drink_pivot or eyewear_pivot or clothing_pivot or flare_beacon or graft_art or loose_accessory or welder_pivot or mini_pivot or stock_pivot or dollar_pivot or vehicle_offset or welding_offset or fruitcake_offset or pen_fields or forensic_offset or specialist_offset or replacer_offset or radio_offset or rod_offset or raw_cut_offset or sequoia_offset):
    if overrides and (sheet_pivot or clan_pivot or folder_pivot or paper_pivot or manual or sofa or drink_pivot or eyewear_pivot or clothing_pivot or flare_beacon or graft_art or loose_accessory or welder_pivot or mini_pivot or stock_pivot or packet_pivot or dollar_pivot or vehicle_offset or welding_offset or fruitcake_offset or pen_fields or forensic_offset or specialist_offset or replacer_offset or radio_offset or rod_offset or raw_cut_offset or sequoia_offset):
        if 'offset' in overrides:
            instance['initializedSpriteOffset'] = default_components['Sprite'].get('offset', [0, 0])
        saved_components = {**saved_components, 'Sprite': {}}
    condiment_source = (model['id'].startswith('CMU3DMapCondiment') and
                        instance.get('prototype') in model.get('sourcePrototypes',[]) and rsi in
                        ('_RMC14/Objects/Consumable/Food/condiments.rsi',
                         '_RMC14/Objects/Consumable/Food/Sauces/franks.rsi',
                         '_RMC14/Objects/Consumable/Food/Sauces/sriracha.rsi'))
    first_aid_source=(model['id']=='CMU3DMapFirstAidCase' and rsi=='_RMC14/Objects/Medical/first_aid_kits.rsi')
    loose_prop_source = (instance.get('prototype')==model.get('referencePrototype') and
        ((model['id'].startswith('CMU3DMapFurnitureKit') and rsi=='_RMC14/Objects/Materials/table_parts.rsi') or
         (model['id'].startswith('CMU3DMapSpentCaseProp') and rsi=='_RMC14/Objects/Misc/spent_casing.rsi') or
         (model['id']=='CMU3DMapRMCDiamondOre1' and rsi=='_RMC14/Objects/Materials/ore.rsi') or
         (model['id']=='CMU3DUtilityRMCBinocularsCivCloud' and rsi=='_RMC14/Objects/Devices/binoculars.rsi') or
         # CMU14 - Bosenmori's two offset garment sprites keep the saved pivot.
         (model['id']=='CMU3DColonyGarmentAU14MaskGasRMC' and instance['prototype']=='AU14MaskGasRMC' and
          rsi=='CMU14/Clothing/RMC/mask/gasmask.rsi') or
         (model['id']=='CMU3DColonyGarmentRMCJumpsuitLiaisonBlackSuitskirt' and
          instance['prototype']=='RMCJumpsuitLiaisonBlackSuitskirt' and
          rsi=='_RMC14/Objects/Clothing/Uniforms/Liaison/corporate_black_suitskirt.rsi') or
         (model['id']=='CMU3DMapFieldMonocular' and rsi=='CMU14/Objects/Devices/monocular.rsi') or
         (model['id'] in ('CMU3DPen','CMU3DCMPenClickyInheritedMiscCloud','CMU3DCMPenFountainInheritedMiscCloud')
          and rsi=='_RMC14/Objects/Misc/paper.rsi') or
         (model['id']=='CMU3DMapRMCMaskKutjevoRespirator' and rsi=='_RMC14/Objects/Clothing/Mask/kutjevo_respirator.rsi') or
         (model['id']=='CMU3DMapRMCBriefcase' and rsi=='_RMC14/Objects/Storage/Briefcases/brown.rsi')))
    pocket = (model['id'].startswith('CMU3DMapPocket') and instance.get('prototype') == model.get('referencePrototype')
              and rsi.startswith('_RMC14/Objects/Consumable/Smokeables/'))
    offset_source = (pocket or condiment_source or first_aid_source or loose_prop_source or (material and rsi == f'_RMC14/Objects/Materials/Sheets/{material[0]}.rsi') or
                     (instance.get('prototype') in ('RMCFlowerVase','RMCFlowerVaseBlue') and
                      rsi == '_RMC14/Objects/Misc/flower_vase.rsi'))
    from kevlon_roll import PREFIX, RSI
    roll = model['id'].startswith(PREFIX) and rsi==RSI and instance['prototype']=='CMSheetPlasteel1'
    if ((offset_source or roll) and instance.get('matchKind') == 'exact' and model.get('placement') == 'surface' and
            model.get('sourceSpriteRotates') and model.get('useEntityRotation') and (model.get('sourceDirections',1) == 1 or roll) and
            vector2(model['sourceSpriteOffset']) == (0,0)):
        sprite = {**default_components.get('Sprite',{}), **saved_components.get('Sprite',{})}
        try:
            offset = vector2(sprite.get('offset',(0,0)))
        except (ValueError, TypeError):
            pass
        if first_aid_source and offset and max(map(abs,offset))>.5:
            offset=None
        if offset and any(offset):
            saved_components = {**saved_components,'Sprite':{**sprite,'offset':'0,0'}}
    floor_offset = ((model['id'].startswith('CMU3DColonyRMCContainer') and rsi=='_RMC14/Structures/containers.rsi') or
                    (model['id']=='CMU3DPlanetRMCGraveCross' and instance.get('prototype')=='RMCGraveCross' and
                     rsi=='_RMC14/Structures/Furniture/cross.rsi'))
    through_ladder = (model['id']=='CMU3DArchRMCLadderThrough' and instance.get('prototype')=='RMCLadderThrough'
                      and rsi=='_RMC14/Structures/ladder.rsi' and bool(model.get('floorOpening')))
    streamer_pole = (instance.get('prototype') == model.get('referencePrototype') == 'RMCStreamerPole' and
                     rsi == '_RMC14/Structures/Furniture/bobda_streamers.rsi' and model.get('sourceDirections') == 4 and
                     model.get('sourceSpriteRotates'))
    rotating_floor = ((floor_offset or through_ladder) and model.get('useEntityRotation') and
                      (model.get('sourceSpriteRotates') or through_ladder) and model.get('sourceDirections',1) == 1)
    fixed_flora = (instance.get('prototype') == model.get('referencePrototype') and
                   rsi == FIXED_SCENERY_RSI.get(instance.get('prototype')) and not model.get('sourceSpriteRotates') and
                   model.get('sourceDirections') == 1)
    if instance.get('matchKind') == 'exact' and model.get('placement', 'floor') == 'floor' and (rotating_floor or streamer_pole or fixed_flora):
        sprite = {**default_components.get('Sprite',{}), **saved_components.get('Sprite',{})}
        try:
            actual = vector2(sprite.get('offset', (0,0)))
            original = vector2(model['sourceSpriteOffset'])
            offset = (actual[0] - original[0], actual[1] - original[1])
            saved_components = {**saved_components, 'Sprite': {**sprite, 'offset': original}}
        except (ValueError, TypeError):
            pass
    if model.get('id') == 'CMU3DMapOpenVial' and (instance.get('prototype') != 'RMCVial' or
            instance.get('matchKind') != 'exact'):
        state,reason=None,'Empty vial requires an exact source binding'
    elif model['id'] == 'CMU3DMapRefuseSackTrashBag' and (
            instance.get('matchKind') != 'exact' or instance.get('prototype') != 'TrashBag' or
            default_components.get('StorageFillVisualizer',{}).get('maxFillLevels') != 4 or
            default_components.get('StorageFillVisualizer',{}).get('fillBaseName') != 'icon' or
            default_components.get('Sprite',{}).get('layers') != [
                {'state':'icon-0','map':['enum.StorageFillLayers.Fill']}] or
            default_components.get('ContainerContainer',{}).get('containers',{}).get('storagebase',{}).get('ents') != [] or
            {'Storage','StorageFillVisualizer','Appearance','ContainerContainer','StorageFill'} & saved_components.keys() or
            saved_components.get('Sprite')):
        state,reason=None,'Refuse sack requires a proven empty storage layer'
    elif (model.get('id') in ('CMU3DMapEverydayRMCAshtrayGlass','CMU3DMapEverydayRMCAshtrayBronze') and
            (instance.get('prototype') != model.get('referencePrototype') or instance.get('matchKind') != 'exact' or
             {'Storage','StorageFillVisualizer','Appearance','ContainerContainer'} & saved_components.keys())):
        state,reason=None,'Saved tray contents require the stock storage fill visualizer'
    elif model.get('id', '').startswith('CMU3DMapSubstation') and (instance.get('matchKind') != 'exact' or
            instance.get('prototype') not in ('SubstationBasic', 'SubstationBasicEmpty', 'SubstationWallBasic')):
        state, reason = None, 'Substation requires its exact owner'
    elif model.get('id') == 'CMU3DMapSynthStation' and (instance.get('matchKind') != 'exact' or
            instance.get('prototype') != 'RMCSyntheticMaintenanceStation'):
        state, reason = None, 'Station needs the exact synthetic maintenance prototype'
    elif model.get('id') == 'CMU3DMapEmptySurgicalTray' and (instance.get('matchKind') != 'exact' or
            instance.get('prototype') != 'RMCSurgicalTrayEmpty'):
        state, reason = None, 'Tray requires an exact empty binding'
    elif model.get('id') in LIT_GARMENTS and (instance.get('matchKind') != 'exact' or
            abs(math.remainder(instance.get('yaw', 0), 2*math.pi)) > 1e-5):
        state, reason = None, 'Directional lamp requires its stock south-facing garment'
    # CMU14 - select the unoccupied ChemMaster and its screen.
    elif model['id'] == 'CMU3DMapMixerCase' and (
            instance.get('matchKind') != 'exact' or instance.get('prototype') != 'ChemMaster'):
        state, reason = None, 'ChemMaster requires its exact stock binding'
    # CMU14 - preserve saved fixture clearances.
    elif model['id'].startswith('CMU3DMapCeramic') and (
            instance.get('matchKind') != 'exact' or instance.get('prototype') not in ('ToiletEmpty','ToiletDirtyWater')):
        state, reason = None, 'Ceramic disposal requires an exact stock binding'
    # CMU14 - unpowered registers and hand weights.
    elif model['id'].startswith('CMU3DMapTill') and (
            instance.get('matchKind') != 'exact' or instance.get('prototype') != model['referencePrototype']):
        state, reason = None, 'Cash register requires an exact stock binding'
    elif model.get('id') in AID_CASES and instance.get('matchKind')!='exact':
        state,reason=None,'First-aid case requires its exact source prototype'
    # CMU14 - preserve saved fixture clearances.
    elif model['id'].startswith('CMU3DMapStockApc') and (
            instance.get('matchKind') != 'exact' or instance.get('prototype') not in STOCK_APC_OWNERS):
        state, reason = None, 'Controller requires an exact source binding'
    # CMU14 - preserve saved fixture clearances.
    elif model['id'] in PANELS and (instance.get('matchKind') != 'exact' or
            instance.get('prototype') not in PANELS[model['id']][3]):
        state, reason = None, 'Medical cabinet requires its exact source binding'
    # CMU14 - alternate item prototypes can have different indicators.
    elif model['id'] in GROUND_STARTUP_MODELS and (
            instance.get('matchKind') != 'exact' or instance.get('prototype') != model['referencePrototype']):
        state, reason = None, 'Loose item requires its exact source binding'
    elif model['id'].startswith('CMU3DMapSidearm') and (
            instance.get('matchKind') != 'exact' or instance.get('prototype') != model.get('referencePrototype')):
        state, reason = None, 'Sidearm requires an exact ground binding'
    elif model['id'] == 'CMU3DMapWallFireLocker' and (
            instance.get('matchKind') != 'exact' or instance.get('prototype') != 'ClosetWallFire'):
        state, reason = None, 'Wall fire locker requires its original owner'
    elif model['id'].startswith('CMU3DMapModular') and (
            instance.get('matchKind') != 'exact' or instance.get('prototype') != model['referencePrototype']):
        state, reason = None, 'Modular supply requires an exact source binding'
    # CMU14 - limit magazine geometry to the three original source sprites.
    elif model['id'].startswith('CMU3DMapMagazine') and (
            instance.get('matchKind') != 'exact' or instance.get('prototype') != model['referencePrototype']):
        state, reason = None, 'Magazine requires an exact source binding'
    elif model.get('id') in LAYERED_VENDORS and instance.get('matchKind') != 'exact':
        state, reason = None, 'Vendor requires an exact source binding'
    else:
        state, reason = saved_pose(model, default_components, saved_components, normalize_tint)
    if state is None:
        instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped', unsupportedState=reason)
        return False
    sprite = {**default_components.get('Sprite', {}), **saved_components.get('Sprite', {})}
    instance.update(spriteState=state, spriteFrame=0, referenceState=state,
                    spriteStateTint=normalize_tint(sprite.get('color', '#FFFFFF')))
    if model['id'] == 'CMU3DMapOfficePaperBoxFolderGreen':
        instance['folderPreview'] = 'Pre-fill folder. Random document contents resolve at runtime.'
    if offset and any(offset):
        yaw = 0 if fixed_flora else instance['yaw']
        c,s = math.cos(yaw),math.sin(yaw)
        instance['materialOffset'] = [c*offset[0]-s*offset[1], s*offset[0]+c*offset[1]]
    return True


def scene_variants(instances, library, variants):
    for entity in instances:
        model = library.get(entity.get('modelId'))
        if not model or 'spriteState' not in entity:
            continue
        if is_cabinet(model) and entity.get('geometryKey') in variants:
            # A cabinet pose has one frame. Wall layout already transformed that frame.
            continue
        state = entity['spriteState']
        tint = entity.get('spriteStateTint', '#FFFFFF')
        key = f"{model['id']}:sprite:{state}:0:{tint}"
        parts = model['spriteStates'][state]['frames'][0]['parts']
        # CMU14 - include resting arms.
        if model['id'] == 'CMU3DShipGymLifter':
            parts = lifter_parts(model, state, 0)
        if model['id']=='CMU3DShipSmartFridge' and state=='off':
            parts=[*parts,*model['spriteStates']['panel']['frames'][0]['parts']]
            key+=':panel'
        if model['id']=='CMU3DShipMicrowave' and state=='mw0':
            parts=[*parts,*model['spriteStates']['mw_unlit']['frames'][0]['parts']]
            key+=':mw_unlit'
        if entity.get('arcadePanel'):
            parts=[*parts,*(p for p in model['spriteStates']['panel']['frames'][0]['parts'] if p['label']=='service panel')]
            key+=':panel'
        if 'gasPipeSleeves' in entity:
            sleeves = entity['gasPipeSleeves']
            parts = [*parts, *(part for sleeve in sleeves for part in library[sleeve]['parts'])]
            key += ':' + ','.join(sleeves)
            if rank:=entity.get('gasPipeRank'):
                from gas_pipe_network import crossing_parts
                parts=crossing_parts(parts,rank)
                key+=f':crossing:{rank}'
        if body := entity.get('lighterBody'):
            parts = [*model['spriteStates'][body]['frames'][0]['parts'], *(p for p in parts if p['label']=='Flame')]
            key += ':' + body
        if 'binaryPipe' in entity:
            from binary_pump_states import compose as compose_binary
            parts, key = compose_binary(entity, parts, key, library)
        if model['id'] in ('CMU3DMapAirScrubber','CMU3DShipFreezer') or model.get('referencePrototype') in ('CMVentPump','GasPassiveVent','GasVentPump','CMUOutletInjector','GasFilter','GasMixer','CMUGasMixerFlipped'):
            from air_scrubber_states import compose
            parts,key=compose(entity,parts,key,library)
        if model['id']=='CMU3DShipEquipmentVendor' or model['id'].startswith('CMU3DMapCigaretteVendor'):
            from cigarette_vendor_states import compose
            parts,key = compose(entity,model,parts,key)
        if model['id']=='CMU3DMapRegulationTape' and entity.get('unspooledRibbon'):
            parts=[*parts,*model['spriteStates']['ribbon_overlay']['frames'][0]['parts']]
            key+=':ribbon'
        if model['id'].startswith('CMU3DMapColonyCamera') and entity.get('layoutAlignment') in (
                'camera against wall ahead','camera at source mounting foot','camera against modeled backing ahead'):
            from ship_camera_states import reverse_camera_depth
            parts = reverse_camera_depth(parts,model['referenceDirection'])
            key += ':forward-wall'
        if model['id']=='CMU3DWallIntercom':
            for indicator in entity['intercomIndicators']:
                parts = [*parts,*[p for p in model['spriteStates'][indicator]['frames'][0]['parts'] if p['label']==indicator]]
                key += ':'+indicator
        # CMU14 - preserve button relief on the nine-row navigation grille.
        if 'consoleMount' in entity:
            from placement import vector
            def grille(point):
                x, y, z = vector(point)
                return [x, y + .499, .5325 + (z - 1.14375) * (2 / 3)]
            parts = [dict(p, min=grille(p['min']), max=grille(p['max'])) for p in parts]
            key += ':grille'
        if entity.get('looseSignalControl'):
            from placement import vector
            # CMU14 - preserve saved fixture clearances.
            # CMU14 prior: center = 1.55 + (0,6,4,4)[model['referenceDirection']]/32
            is_apc = model['id'].startswith('CMU3DMapStockApc')
            center = (1.85 if is_apc else 1.55) + (0,6,4,4)[model['referenceDirection']]/32
            base = -.353 if is_apc else -.499
            flat = []
            for part in parts:
                a,b = vector(part['min']),vector(part['max'])
                # CMU14 - preserve saved fixture clearances.
                # CMU14 prior: box = dict(part,min=[a[0],a[2]-center,-.499-b[1]],max=[b[0],b[2]-center,-.499-a[1]])
                box = dict(part,min=[a[0],a[2]-center,base-b[1]],max=[b[0],b[2]-center,base-a[1]])
                if part.get('surface'):
                    box['surfaceAxis'] = 'XY'
                flat.append(box)
            # CMU14 - preserve saved fixture clearances.
            if is_apc:
                # A wall-less anchored unit sits face up on two rails over its
                # floor cables. Keep the source center and the original yaw.
                body=[p for p in flat if p['label'].startswith(('Steel case','Case flange','Access seam'))]
                left=min(p['min'][0] for p in body)+.032
                right=max(p['max'][0] for p in body)-.052
                near=min(p['min'][1] for p in body)+.025
                far=max(p['max'][1] for p in body)-.025
                for x in (left,right):
                    flat.append(dict(label='Controller foot',min=[x,near,0],max=[x+.02,far,.125],
                                     color=body[0]['color'],shape='Box'))
            parts = flat
            key += ':loose'
        if ((model['id'] in ('CMU3DMapNanoMed','CMU3DWallIntercom') or
             # CMU14 - preserve saved fixture clearances.
             # CMU14 prior: model['id'].startswith('CMU3DMapSignalControl')) and entity.get('geometryKey') == model['id'] + ':inside-wall'):
             model['id'].startswith(('CMU3DMapSignalControl','CMU3DMapStockApc'))) and entity.get('geometryKey') == model['id'] + ':inside-wall'):
            from layout import inside_wall_parts
            parts = inside_wall_parts(parts)
            key += ':inside-wall'
        if tint != '#FFFFFF':
            def channels(color):
                color = color.lstrip('#')
                return [int(color[i:i+2], 16) for i in (0, 2, 4)] + [int(color[6:8], 16) if len(color) == 8 else 255]
            multiplier = channels(tint)
            parts = [{**p, 'color': '#' + ''.join(f'{round(a*b/255):02X}' for a, b in zip(channels(p.get('color', '#FFFFFF')), multiplier))}
                     for p in parts]
        if model['id']=='CMU3DMapCashSnackVendor' and entity.get('backWallMount') is not None:
            from cash_vendor_contact import inset_front
            parts = inset_front(parts)
            key += ':recessed'
        variants[key] = parts
        entity['geometryKey'] = key
