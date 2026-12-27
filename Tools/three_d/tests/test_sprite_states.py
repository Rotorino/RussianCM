from copy import deepcopy
from pathlib import Path
import struct
import sys
import unittest

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import build_models as bm
import sprite_states as ss

def model(direction=0, directions=1):
    def frame(color):
        return {'parts': [{'min': [-.4, -.3, .1], 'max': [.4, .3, 1.2], 'color': color}]}
    frames = [frame('#A04020'), frame('#20A040')]
    value = dict(id=f'States{direction}', label='State test', type='cmu3DModel', sourcePrototypes=['Machine'] if direction == 0 else [],
                 sourceDirections=directions, referenceRsi='test.rsi', referenceState='active', sourceSpriteOffset='.25,.5',
                 parts=deepcopy(frames[0]['parts']), spriteStates={'active': {'frames': frames, 'delays': [.1, .2]},
                                                                 'off': {'frames': [frame('#2040A0')], 'delays': [1]}})
    if directions == 4:
        value.update(referenceDirection=direction, directionalModels=[f'States{i}' for i in range(4)])
    return value

class SpriteStateTests(unittest.TestCase):
    def test_ai_equipment_power_and_unknown_overlays(self):
        from inventory import load_yaml
        from scene import normalize_tint
        from telecom_states import AI_CABINETS, POWER_LAYER
        models = {m['id']:m for m in load_yaml((bm.WORLD_SOURCE / 'cmu_map_ai_equipment.yml').read_bytes())}
        for key, (rsi, dark, lit) in AI_CABINETS.items():
            machine = models['CMU3DMapAI' + key]
            for visible in (True, False):
                top = dict(state=lit, map=[POWER_LAYER], visible=visible)
                sprite = dict(sprite=rsi, layers=[dict(state=dark), top])
                rules = {POWER_LAYER:{flag:dict(visible=flag) for flag in (False, True)}}
                defaults = dict(Sprite=sprite, GenericVisualizer=dict(visuals={'enum.PowerDeviceVisuals.Powered':rules}))
                self.assertEqual(ss.saved_pose(machine, defaults, {}, normalize_tint), (lit if visible else dark, None))
                for override in ({'GenericVisualizer':{}}, {'Appearance':{'data':{'changed':True}}}):
                    self.assertIsNone(ss.saved_pose(machine, defaults, override, normalize_tint)[0])
                top['color'] = '#ff0000'
                self.assertIsNone(ss.saved_pose(machine, defaults, {}, normalize_tint)[0])

    def test_colony_vehicle_source_directions_and_map_pivot(self):
        import math
        from inventory import load_yaml
        from scene import normalize_tint, resolve_direction
        library = {m['id']:m for m in load_yaml((bm.WORLD_SOURCE / 'cmu_map_colony_vehicles.yml').read_bytes())}
        owners = [m for m in library.values() if m['sourcePrototypes']]
        self.assertEqual(len(owners), 19)
        for root in owners:
            proto = root['referencePrototype']
            sprite = dict(sprite=root['referenceRsi'], state=root['referenceState'], noRot=True, offset='0, 0')
            for turn, direction in enumerate((0, 2, 1, 3)):
                instance = dict(prototype=proto, matchKind='exact', modelId=root['id'], yaw=turn*math.pi/2)
                self.assertTrue(resolve_direction(instance, library))
                model = library[instance['modelId']]
                self.assertEqual(model['referenceDirection'], direction)
                self.assertTrue(ss.resolve_scene_pose(instance, model, {'Sprite':sprite},
                                                       {'Sprite':{'offset':'0.5,0.75'}}, normalize_tint))
                self.assertEqual(instance['initializedSpriteOffset'], '0, 0')
                self.assertEqual(instance['spriteState'], root['referenceState'])
                self.assertIsNone(ss.saved_pose(model, {'Sprite':sprite}, {'Sprite':{'state':'other'}}, normalize_tint)[0])

    def test_field_boot_slot_defaults_and_saved_overrides(self):
        from inventory import load_yaml
        from scene import normalize_tint
        for pair in load_yaml((bm.WORLD_SOURCE / 'cmu_map_field_boots.yml').read_bytes()):
            if 'filled' not in pair['spriteStates']:
                continue
            slot = {}
            sprite = dict(state='icon', sprite=pair['referenceRsi'],
                          layers=[dict(state='icon'), dict(state='filled', map=['enum.CMItemSlotsLayers.Fill'])])
            defaults = {'Sprite':sprite, 'CMItemSlots':{}, 'ItemSlots':{'slots':{'item':slot}}}
            self.assertEqual(ss.saved_pose(pair, defaults, {}, normalize_tint), ('icon', None))
            slot['startingItem'] = 'TestItem'
            self.assertEqual(ss.saved_pose(pair, defaults, {}, normalize_tint), ('filled', None))
            for owner in ('ItemSlots', 'CMItemSlots', 'ContainerContainer'):
                self.assertIsNone(ss.saved_pose(pair, defaults, {owner:{}}, normalize_tint)[0])

    def test_display_boot_requires_pinned_source(self):
        from inventory import load_yaml
        from scene import normalize_tint
        pairs = load_yaml((bm.WORLD_SOURCE / 'cmu_map_loose_shoes.yml').read_bytes())
        pair, = [m for m in pairs if m.get('sourcePinnedFacing')]
        sprite = dict(sprite=pair['referenceRsi'], layers=[dict(state='swat')], noRot=True,
                      enableOverrideDir=True, overrideDir='South', offset='-0.2813,0')
        self.assertEqual(ss.saved_pose(pair, {'Sprite':sprite}, {}, normalize_tint), ('swat', None))
        self.assertEqual(pair['groundOffset'], sprite['offset'])
        for key, value in [('offset', '0,0'), ('noRot', False), ('enableOverrideDir', False)]:
            self.assertIsNone(ss.saved_pose(pair, {'Sprite':{**sprite, key:value}}, {}, normalize_tint)[0])

    def test_dropped_welding_equipment_tracks_appearance(self):
        from inventory import load_yaml
        from scene import normalize_tint
        workwear = load_yaml((bm.WORLD_SOURCE / 'cmu_map_workwear.yml').read_bytes())
        for name in ('RMCHelmetWelding', 'RMCWeldingGoggles'):
            gear = next(m for m in workwear if m['referencePrototype'] == name)
            defaults = {'Sprite':dict(sprite=gear['referenceRsi'], state='icon'),
                        'ItemToggle':{'activated':True},
                        'GenericVisualizer':{'visuals':{'enum.ToggleableVisuals.Enabled':{
                            'enum.ToggleableVisuals.Layer':{'True':{'state':'icon-on'}, 'False':{'state':'icon'}}}}}}
            self.assertEqual(ss.saved_pose(gear, defaults, {}, normalize_tint), ('icon-on', None))
            self.assertEqual(ss.saved_pose(gear, defaults, {'ItemToggle':{'activated':False}}, normalize_tint),
                             ('icon', None))
            for override in ({'GenericVisualizer':{}}, {'ItemToggle':{'activated':'true'}},
                             {'Appearance':{'data':{'unexpected':1}}}):
                self.assertIsNone(ss.saved_pose(gear, defaults, override, normalize_tint)[0])
            if name == 'RMCHelmetWelding':
                instance = dict(id=116773, prototype=name, matchKind='exact', modelId=gear['id'], yaw=0)
                ss.resolve_scene_pose(instance, gear, defaults, {'Sprite':{'offset':'0.6875,-0.3125'}}, normalize_tint)
                self.assertEqual(instance['initializedSpriteOffset'], [0, 0])
                self.assertEqual(instance['spriteState'], 'icon-on')

    def test_uniform_machines_keep_single_layer_wardrobes_separate(self):
        from inventory import load_yaml
        from scene import normalize_tint
        machines = load_yaml((bm.WORLD_SOURCE / 'cmu_map_uniform_machines.yml').read_bytes())
        for cabinet in machines:
            switched = 'off' in cabinet['spriteStates']
            self.assertEqual(cabinet['id'] in ss.COLMARTECH_VENDORS, switched)
            base = 'enum.VendingMachineVisualLayers.Base'
            display = base + 'Unshaded'
            layers = ([dict(state='off', map=[base]), dict(state='base', map=[display, 'rmc_flick_animation'])]
                      if switched else [dict(state='base', map=[display, base])])
            defaults = {'Sprite':dict(sprite=cabinet['referenceRsi'], layers=layers)}
            self.assertEqual(ss.saved_pose(cabinet, defaults, {}, normalize_tint), ('base', None))
            if switched:
                layers[1]['visible'] = False
                self.assertEqual(ss.saved_pose(cabinet, defaults, {}, normalize_tint), ('off', None))
                layers[1]['visible'] = True
            layers[-1]['state'] = 'damaged'
            self.assertIsNone(ss.saved_pose(cabinet, defaults, {}, normalize_tint)[0])

    def test_paper_tray_uses_map_initialization_and_qualifying_saved_contents(self):
        from inventory import component_map, load_yaml
        from paper_tray_states import resolve
        from scene import normalize_tint

        tray, = load_yaml((bm.WORLD_SOURCE / 'cmu_map_paper_trays.yml').read_bytes())
        source = bm.ROOT / 'Resources/Prototypes/_RMC14/Entities/Structures/Storage/paper_bin.yml'
        definitions = {p['id']: component_map(p) for p in load_yaml(source.read_bytes())}
        defaults = {**definitions['CMPaperBin'], 'Bin': definitions['CMPaperBin5']['Bin']}
        record = {'components': {'Sprite': {'offset': '0,0.125'}}}
        item = dict(id=1, prototype='CMPaperBin5', matchKind='exact', modelId=tray['id'], yaw=0)
        self.assertTrue(resolve(item, tray, defaults, record, {}, {}, normalize_tint))
        self.assertEqual((item['spriteState'], item['initializedSpriteOffset']), ('paper_bin1', [0, 0]))
        record['postMapInit'] = True
        self.assertTrue(resolve(item, tray, defaults, record, {}, {}, normalize_tint))
        self.assertEqual(item['spriteState'], 'paper_bin0')
        record['components']['ContainerContainer'] = {'containers': {'bin-container': {'ents': [2]}}}
        children = {2: {'prototype': 'CMPaper', 'components': {}}}
        self.assertTrue(resolve(item, tray, defaults, record, children, {}, normalize_tint))
        self.assertEqual(item['spriteState'], 'paper_bin1')
        children[2]['missingComponents'] = ['Tag']
        self.assertTrue(resolve(item, tray, defaults, record, children, {}, normalize_tint))
        self.assertEqual(item['spriteState'], 'paper_bin0')
        self.assertFalse(resolve(item, tray, defaults, record, {}, {}, normalize_tint))

    def test_tc5f_initializes_its_base_from_the_tower_state(self):
        from inventory import component_map, load_yaml
        from scene import normalize_tint

        path = bm.ROOT / 'Resources/Prototypes/_RMC14/Entities/Structures/communications_tower.yml'
        stock = component_map(next(p for p in load_yaml(path.read_bytes()) if p.get('id') == 'RMCCommunicationsTower'))
        entries = load_yaml((bm.WORLD_SOURCE / 'garrison_outdoor_cloud.yml').read_bytes())
        tower = next(m for m in entries if m['id'] == 'CMU3DCommunicationsTowerCloud')
        for owner, expected in (({}, 'static1_off'), ({'state': 'On'}, 'static1'),
                                ({'state': 'Broken'}, 'static1_broken')):
            self.assertEqual(ss.saved_pose(tower, stock, {'CommunicationsTower': owner}, normalize_tint),
                             (expected, None))
        for saved in ({'CommunicationsTower': {'state': 'Unknown'}},
                      {'CommunicationsTower': {'xenoControlled': True}},
                      {'Appearance': {'data': {'enum.WeededEntityLayers.Layer': True}}}):
            self.assertIsNone(ss.saved_pose(tower, stock, saved, normalize_tint)[0])

    def test_pinned_tabletop_animation_requires_stable_feet(self):
        sample = model()
        sample.update(sourcePinnedFacing=True, referenceDirection=0, placement='surface')
        bm.validate_model(sample)
        sample['spriteStates']['active']['frames'][1]['parts'][0]['min'][2] = .2
        with self.assertRaisesRegex(ValueError, 'fixed contact footprint'):
            bm.validate_model(sample)

    def test_rod_stack_states_follow_alloy_and_half_full_boundary(self):
        from inventory import component_map, load_yaml
        from scene import normalize_tint

        root = Path(__file__).resolve().parents[3]
        entries = load_yaml((root / 'Resources/Prototypes/_RMC14/Entities/Objects/Materials/parts.yml').read_bytes())
        owners = {e['id']: component_map(e) for e in entries}
        models = load_yaml((bm.WORLD_SOURCE / 'cmu_map_loose_rods.yml').read_bytes())
        for model in models:
            base = model['referenceState']
            alloy = 'CMRodPlasteel' if base == 'rods_plasteel' else 'CMRodMetal'
            defaults = dict(Sprite={'sprite': model['referenceRsi'], 'layers': [{'state':'rods_5', 'map':['base']}]},
                            Stack=owners[alloy]['Stack'], Appearance={})
            for count, expected in ((1, base), (29, base), (30, base + '_5'), (60, base + '_5')):
                with self.subTest(alloy=alloy, count=count):
                    self.assertEqual(ss.saved_pose(model, defaults, {'Stack': {'count':count}}, normalize_tint),
                                     (expected, None))

    def test_infinite_candles_require_tinted_body_and_unshaded_flame(self):
        from inventory import component_map, load_yaml, Resolver
        from scene import normalize_tint

        paths = ['Entities/Objects/Misc/candles.yml', 'Entities/Objects/base_item.yml',
                 '_RMC14/Entities/Structures/Base/base_structure.yml']
        registry = {p['id']:p for f in paths for p in load_yaml((bm.ROOT / 'Resources/Prototypes' / f).read_bytes())
                    if p['type'] == 'entity'}
        resolver = Resolver(registry)
        candles = load_yaml((bm.WORLD_SOURCE / 'cmu_map_candles.yml').read_bytes())
        for candle in candles:
            proto = candle['referencePrototype']
            if not proto.endswith('Infinite'):
                continue
            defaults = component_map(resolver.resolve(proto))
            expected = candle['referenceState']
            self.assertEqual(ss.saved_pose(candle, defaults, {}, normalize_tint), (expected, None))
            self.assertEqual(candle['spriteStates'][expected]['delays'], [.15] * 4)
            for i, attr, value in ((0,'color','#FFFFFF'), (1,'shader',None), (1,'visible',False)):
                layers = deepcopy(defaults['Sprite']['layers'])
                layers[i][attr] = value
                self.assertIsNone(ss.saved_pose(candle, defaults, {'Sprite':{'layers':layers}}, normalize_tint)[0])

    def test_bosenmori_fruitcake_keeps_prototype_pivot(self):
        from inventory import load_yaml
        from scene import normalize_tint

        proto = 'RMCMarinePreparedMealFruitcake'
        meals = load_yaml((bm.WORLD_SOURCE / 'cmu_map_prepared_meals.yml').read_bytes())
        meal = next(m for m in meals if m['referencePrototype'] == proto)
        defaults = {'Sprite': {'sprite': '_RMC14/Objects/Consumable/Food/prepared.rsi',
                               'state': 'fruit_cake', 'noRot': False}}
        item = dict(id=128056, prototype=proto, matchKind='exact', yaw=0)
        sprite = dict(type='Sprite', offset='-0.15625,0.125')
        self.assertTrue(ss.resolve_scene_pose(item, meal, defaults, {'Sprite': sprite}, normalize_tint))
        self.assertEqual(item['initializedSpriteOffset'], [0,0])
        self.assertEqual(item['spriteState'], 'fruit_cake')
        self.assertNotIn('materialOffset', item)
        for change in ({'state':'gingerbread'}, {'color':'#FF0000'}):
            other = dict(id=128056, prototype=proto, matchKind='exact', yaw=0)
            self.assertFalse(ss.resolve_scene_pose(other, meal, defaults, {'Sprite':sprite | change}, normalize_tint))

    def test_pantry_packages_resolve_the_stock_openable_layer(self):
        from inventory import component_map, load_yaml
        from scene import normalize_tint

        definitions = load_yaml((bm.WORLD_SOURCE / 'cmu_map_pantry_packages.yml').read_bytes())
        source = bm.ROOT / 'Resources/Prototypes/Entities/Objects/Consumable/Food/ingredients.yml'
        prototypes = {p['id']: component_map(p) for p in load_yaml(source.read_bytes()) if 'id' in p}
        for model in definitions:
            proto = model['referencePrototype']
            defaults = {**prototypes['ReagentPacketBase'], **prototypes[proto]}
            defaults['Sprite'] = {**prototypes['ReagentContainerBase']['Sprite'], **defaults['Sprite']}
            for is_open in (False, True):
                saved = {'Openable': {'opened':is_open}}
                state = model['referenceState'] + ('_open' if is_open else '')
                self.assertEqual(ss.saved_pose(model, defaults, saved, normalize_tint), (state, None))
            for unexpected in ({'Openable':{'opened':'maybe'}}, {'GenericVisualizer':{}}):
                self.assertIsNone(ss.saved_pose(model, defaults, unexpected, normalize_tint)[0])

    def test_bosenmori_pens_use_initialized_state_and_offset(self):
        from inventory import component_map, load_yaml
        from scene import normalize_tint

        models = load_yaml((bm.WORLD_SOURCE / 'cmu_map_desk_pens.yml').read_bytes())
        source = Path(__file__).resolve().parents[3] / 'Resources/Prototypes/_RMC14/Entities/Objects/Misc/pen.yml'
        defaults = {p['id']: component_map(p) for p in load_yaml(source.read_bytes())}
        for model in models:
            proto = model['referencePrototype']
            for saved in ({'offset': '-0.03125,0.0625'}, {'state': 'pen'},
                          {'state': 'pen', 'offset': '-0.03125,0.0625'}):
                with self.subTest(proto=proto, saved=saved):
                    item = dict(modelId=model['id'], prototype=proto, matchKind='exact',
                                yaw=0, position=[0, 0, 0])
                    self.assertTrue(ss.resolve_scene_pose(item, model, defaults[proto],
                                                          {'Sprite': saved}, normalize_tint))
                    self.assertEqual(item['spriteState'], defaults[proto]['Sprite']['state'])
                    if 'offset' in saved:
                        self.assertEqual(item['initializedSpriteOffset'], [0, 0])

    def test_sequoia_can_uses_its_initialized_toggle_layer_at_the_entity_pivot(self):
        from inventory import load_yaml
        from scene import normalize_tint

        model, = load_yaml((bm.WORLD_SOURCE / 'cmu_map_sequoia_can.yml').read_bytes())
        proto = model['referencePrototype']
        layer = {'state': 'icon', 'map': ['enum.ToggleableVisuals.Layer']}
        stock = {'Sprite': {'sprite': model['referenceRsi'], 'layers': [layer], 'noRot': False}}
        item = dict(modelId=model['id'], prototype=proto, matchKind='exact', position=[0,0,0], yaw=0)
        self.assertTrue(ss.resolve_scene_pose(item, model, stock, {'Sprite': {'offset': '0.40625,0.5'}}, normalize_tint))
        self.assertEqual((item['spriteState'], item['initializedSpriteOffset']), ('icon', [0,0]))
        self.assertFalse(ss.resolve_scene_pose(dict(item), model, stock,
                         {'Sprite': {'layers': [dict(layer, state='6-pack-6')]}}, normalize_tint))

    def test_bosenmori_raw_cut_offset_uses_initialized_single_layer(self):
        from inventory import load_yaml
        from scene import normalize_tint

        entries = load_yaml((bm.WORLD_SOURCE / 'cmu_map_raw_food.yml').read_bytes())
        model = next(m for m in entries if m['referenceState'] == 'plain')
        stock = {'Sprite': {'sprite': model['referenceRsi'], 'state': 'plain', 'noRot': False}}
        for proto in ('FoodMeat', 'FoodMeatHuman'):
            item = dict(prototype=proto, modelId=model['id'], matchKind='exact', position=[95.5,90.5,0], yaw=0)
            saved = {'Sprite': {'type': 'Sprite', 'offset': '0.21875,0'}}
            self.assertTrue(ss.resolve_scene_pose(item, model, stock, saved, normalize_tint))
            self.assertEqual((item['spriteState'], item['initializedSpriteOffset']), ('plain', [0,0]))
            saved['Sprite']['state'] = 'cooked'
            self.assertFalse(ss.resolve_scene_pose(item, model, stock, saved, normalize_tint))

    def test_bosenmori_light_replacer_uses_initialized_sprite_offset(self):
        from inventory import load_yaml
        from scene import normalize_tint

        entries = load_yaml((bm.WORLD_SOURCE / 'garrison_tools_cloud.yml').read_bytes())
        model = next(m for m in entries if m['id'] == 'CMU3DEmptyLightReplacerCloud')
        item = dict(id=47531, modelId=model['id'], prototype='RMCLightReplacer',
                    position=[82.5, 7.5, 0], yaw=0, matchKind='exact')
        defaults = {'Sprite': {'sprite': model['referenceRsi'], 'state': 'lightreplacer0'}}
        saved = {'Sprite': {'type': 'Sprite', 'offset': '-0.25,0.03125'}}
        self.assertTrue(ss.resolve_scene_pose(item, model, defaults, saved, normalize_tint))
        self.assertEqual(item['initializedSpriteOffset'], [0, 0])
        self.assertEqual(item['spriteState'], 'lightreplacer0')
        scaled = {**saved['Sprite'], 'scale': '2,2'}
        self.assertFalse(ss.resolve_scene_pose(dict(item), model, defaults, {'Sprite': scaled}, normalize_tint))

    def test_bosenmori_radio_uses_prototype_layer_and_pivot(self):
        from inventory import load_yaml
        from scene import normalize_tint

        entries = load_yaml((bm.WORLD_SOURCE / 'garrison_hand_tools_cloud.yml').read_bytes())
        radio = next(m for m in entries if m['id'] == 'CMU3DHandRMCRadioHandheldColonyOffCloud')
        defaults = {'Sprite': {'sprite': '_RMC14/Objects/Devices/radio.rsi', 'state': 'walkietalkie', 'layers': []}}
        item = dict(id=48893, modelId=radio['id'], prototype='RMCRadioHandheldColony',
                    position=[124.5, 47.5, 0], yaw=0, matchKind='exact')
        saved = {'Sprite': {'offset': '0.5625,0.4375'}}
        self.assertTrue(ss.resolve_scene_pose(item, radio, defaults, saved, normalize_tint))
        self.assertEqual(item['spriteState'], 'walkietalkie')
        self.assertEqual(item['initializedSpriteOffset'], [0, 0])
        self.assertFalse(ss.resolve_scene_pose(dict(item), radio, defaults,
                                               {'Sprite': {'scale': '2,2'}}, normalize_tint))

    def test_bosenmori_pens_use_connected_prototype_state_and_pivot(self):
        from inventory import load_yaml
        from scene import normalize_tint
        pens = load_yaml((bm.WORLD_SOURCE / 'cmu_map_desk_pens.yml').read_bytes())
        for model in pens:
            for override in ({'offset': '-0.03125,0.0625'}, {'state': 'pen'},
                             {'offset': '0.15625,-0.0625', 'state': 'pen'}):
                with self.subTest(model=model['id'], override=override):
                    item = dict(id=1, modelId=model['id'], prototype=model['referencePrototype'],
                                position=[0,0,0], yaw=0, matchKind='exact')
                    defaults = {'Sprite': {'sprite': model['referenceRsi'], 'state': model['referenceState']}}
                    saved = {'Sprite': {'type':'Sprite', **override}}
                    self.assertTrue(ss.resolve_scene_pose(item, model, defaults, saved, normalize_tint))
                    self.assertEqual(item['spriteState'], model['referenceState'])
                    self.assertNotIn('materialOffset', item)


    def test_gold_display_uses_stack_count_and_die_face(self):
        from inventory import load_yaml
        from scene import normalize_tint

        models = {m['referencePrototype']:m for m in load_yaml((bm.WORLD_SOURCE/'planet_gold_display.yml').read_bytes())}
        bars = models['IngotGold']
        defaults = {'Sprite':{'sprite':bars['referenceRsi'],'layers':[{'state':'gold_3','map':['base']}]},
                    'Stack':{'stackType':'Gold','baseLayer':'base','layerStates':['gold','gold_2','gold_3']},
                    'Appearance':{}}
        for count, expected in ((1,'gold'),(9,'gold'),(10,'gold_2'),(19,'gold_2'),(20,'gold_3'),(30,'gold_3')):
            self.assertEqual(ss.saved_pose(bars,defaults,{'Stack':{'count':count}},normalize_tint),(expected,None))
        coin = models['TreasureCoinGold']
        defaults = {'Sprite':{'sprite':coin['referenceRsi'],'state':'coinGold_1'},
                    'Dice':{'sides':2,'currentValue':1}}
        for face in (1,2):
            self.assertEqual(ss.saved_pose(coin,defaults,{'Dice':{'currentValue':face}},normalize_tint),
                             (f'coinGold_{face}',None))
        self.assertIsNone(ss.saved_pose(coin,defaults,{'Dice':{'currentValue':3}},normalize_tint)[0])

    def test_fixed_scenery_offset_uses_source_axes(self):
        import math
        from scene import normalize_tint

        proto = 'RMCTreeJoshua'
        tree = model()
        tree.update(referencePrototype=proto, referenceRsi=ss.FIXED_SCENERY_RSI[proto],
                    sourceSpriteOffset='0,.9', sourcePrototypes=[proto])
        defaults = {'Sprite': {'sprite': tree['referenceRsi'], 'state': 'active', 'noRot': True}}
        for yaw in (0, math.pi/2):
            instance = dict(prototype=proto, matchKind='exact', yaw=yaw, modelId=tree['id'])
            self.assertTrue(ss.resolve_scene_pose(instance, tree, defaults, {'Sprite': {'offset': '.5,.5'}}, normalize_tint))
            self.assertEqual(instance['materialOffset'], [.5, -.4])

    def test_material_offset_rotates_before_support_lookup(self):
        import math
        from inventory import load_yaml
        from placement import resolve_placements
        from scene import normalize_tint

        plank = next(m for m in load_yaml((bm.WORLD_SOURCE/'cmu_map_material_stacks.yml').read_bytes())
                     if m['id']=='CMU3DMapPlankSingles')
        states = ['wood','wood_2','wood_3','wood_4']
        defaults = {'Sprite':{'sprite':plank['referenceRsi'],'layers':[{'state':'wood_4','map':['base']}]},
                    'Stack':{'stackType':'RMCWood','baseLayer':'base','layerStates':states,'count':10},
                    'Appearance':{}}
        stack = dict(id=1,modelId=plank['id'],position=[0,0,0],yaw=math.pi/2,matchKind='exact')
        saved = {'Sprite':{'offset':'0.125,0.46875'}}
        self.assertTrue(ss.resolve_scene_pose(stack,plank,defaults,saved,normalize_tint))
        self.assertEqual(stack['spriteState'],'wood')
        support = dict(id='table',parts=[dict(label='top',min=[-.05,-.05,.5],max=[.05,.05,.75])],supportSurface='top')
        table = dict(id=2,modelId='table',position=[-.46875,.125,0],yaw=0,matchKind='exact')
        resolve_placements([stack,table],[plank,support])
        self.assertEqual(stack['renderOffset'],[-.46875,.125,.752])
        self.assertEqual(stack['support']['entity'],2)
        inherited = dict(stack,matchKind='inherited')
        self.assertFalse(ss.resolve_scene_pose(inherited,plank,defaults,saved,normalize_tint))

    def test_wood_count_selects_source_layer_after_stack_initialization(self):
        from stack_states import saved_threshold_state
        states = ['wood', 'wood_2', 'wood_3', 'wood_4']
        layer = {'state': 'wood_4', 'map': ['base']}
        defaults = {'Appearance': {}, 'Stack': {'stackType': 'RMCWood', 'baseLayer': 'base',
                                                'count': 50, 'layerStates': states}}
        for count, expected in ((1, 'wood'), (12, 'wood'), (13, 'wood_2'), (25, 'wood_3'),
                                (37, 'wood_3'), (38, 'wood_4'), (50, 'wood_4')):
            with self.subTest(count=count):
                self.assertEqual(saved_threshold_state(defaults, {'Stack': {'count': count}}, layer, states),
                                 (expected, None))

    def test_portable_step_loop_and_static_off_scene_are_separate(self):
        value = bm.validate_model(model())
        doc, binary = ss.model_document(value, bm.glb_document)
        self.assertEqual([a['name'] for a in doc['animations']], ['active'])
        self.assertTrue(doc['animations'][0]['extras']['loop'])
        self.assertAlmostEqual(doc['animations'][0]['extras']['durationSeconds'], .3)
        def read(index):
            a = doc['accessors'][index]; view = doc['bufferViews'][a['bufferView']]
            width = 1 if a['type'] == 'SCALAR' else 3
            return struct.unpack_from('<' + 'f' * a['count'] * width, binary, view['byteOffset'])
        for time, expected in [(0, 'active:0'), (.1001, 'active:1'), (.299, 'active:1'), (.3001, 'active:0')]:
            active = []
            for channel in doc['animations'][0]['channels']:
                sampler = doc['animations'][0]['samplers'][channel['sampler']]
                self.assertEqual(sampler['interpolation'], 'STEP')
                times, values = read(sampler['input']), read(sampler['output'])
                frame = max(i for i, t in enumerate(times) if t <= time)
                if any(values[frame * 3:frame * 3 + 3]): active.append(channel['target']['node'])
            self.assertEqual(active, doc['extras']['spriteFrameGroups'][expected])
        static = doc['scenes'][doc['extras']['spriteStaticScenes']['off']]['nodes']
        self.assertTrue(all(any(doc['nodes'][i]['scale']) for i in static))
        self.assertFalse(set(static) & set(doc['scenes'][0]['nodes']))
        value['spriteStates'] = {'off': value['spriteStates']['off']}
        value['referenceState'] = 'off'; value['parts'] = value['spriteStates']['off']['frames'][0]['parts']
        self.assertNotIn('animations', ss.model_document(value, bm.glb_document)[0])

if __name__ == '__main__': unittest.main()
