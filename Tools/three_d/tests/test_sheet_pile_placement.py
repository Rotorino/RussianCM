"""Replay the coincident, differently numbered sheet stacks on Fort McNeil."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

import build_models as bm
from export_scene import export_region
from inventory import load_yaml
from planet_placed_glb_check import placed_meshes
from sheet_pile_placement import apply


class SheetPilePlacementTest(unittest.TestCase):
    def test_flight_candle_bears_on_seat_in_every_flame_frame(self):
        candles = load_yaml((bm.WORLD_SOURCE / 'cmu_map_candles.yml').read_bytes())
        candle = next(m for m in candles if m['referencePrototype'] == 'CandleBlackInfinite')
        storage = load_yaml((bm.WORLD_SOURCE / 'garrison_storage.yml').read_bytes())
        bench = next(m for m in storage if m['id'] == 'CMU3DSlattedWoodenBench')
        records = {u:dict(prototype=p, components={'Transform':{'parent':1}})
                   for u,p in [(2201,'CandleBlackInfinite'), (47832,'WoodenBench')]}
        defaults = {r['prototype']:{'Sprite':{}} for r in records.values()}
        for frame in candle['spriteStates']['fire-big']['frames']:
            items = [dict(id=2201, prototype='CandleBlackInfinite', modelId=candle['id'], matchKind='exact',
                          position=[-3.5,334.,0], geometryKey='live', yaw=0),
                     dict(id=47832, prototype='WoodenBench', modelId=bench['id'], matchKind='exact',
                          position=[-3.5,334.5,0], yaw=-np.pi/2)]
            apply(items, {m['id']:m for m in (candle,bench)}, {'live':frame['parts']}, records, defaults)
            self.assertEqual(items[0]['renderOffset'], [0,0,.442])
            self.assertEqual(items[0]['support']['entity'], 47832)

    def test_uss_bush_empty_trays_follow_world_y_order(self):
        from sheet_pile_placement import MEAL_TRAYS
        meals = load_yaml((bm.WORLD_SOURCE / 'cmu_map_prepared_meals.yml').read_bytes())
        self.assertEqual(MEAL_TRAYS, {m['id'] for m in meals})
        tray = next(m for m in meals if m['referencePrototype'] == 'RMCTrayEmpty')
        pivots = [(5644,-8.02593,-21.470251), (5645,-7.9799814,-21.31499), (5646,-7.967244,-21.15815)]
        items = [dict(id=u, prototype='RMCTrayEmpty', modelId=tray['id'], matchKind='exact',
                      position=[x,y,0], renderOffset=[0,0,.837], yaw=0) for u,x,y in pivots]
        records = {u:dict(prototype='RMCTrayEmpty', components={'Transform':{'parent':1}}) for u,_,_ in pivots}
        apply(items, {tray['id']:tray}, {}, records, {'RMCTrayEmpty':{'Sprite':{'drawdepth':'Items'}}})
        self.assertEqual([v['renderOffset'] for v in items], [[0,0,.977], [0,0,.907], [0,0,.837]])
        self.assertEqual([v['support']['entity'] for v in items[:2]], [5645,5646])

    def test_bosenmori_cartons_keep_separate_identity_at_one_pivot(self):
        cartons = load_yaml((bm.WORLD_SOURCE / 'cmu_map_stock_cartons.yml').read_bytes())
        proto = 'RMCBoxPaperCups'
        model = next(m for m in cartons if proto in m['sourcePrototypes'])
        items = [dict(id=u, prototype=proto, modelId=model['id'], matchKind='exact',
                      position=[79.5,144.5,0], renderOffset=[0,0,.862], yaw=0) for u in (47454,47455)]
        records = {v['id']:dict(prototype=proto, components={'Transform':{'parent':1}}) for v in items}
        apply(items, {model['id']:model}, {}, records, {proto:{'Sprite':{'drawdepth':'Items'}}})
        self.assertEqual([v['renderOffset'] for v in items], [[0,0,.862],[0,0,1.3015]])
        self.assertEqual(items[1]['support']['entity'], 47454)

    def test_port_nereid_cheese_wheels_keep_both_rack_pivots(self):
        foods = load_yaml((bm.WORLD_SOURCE / 'cmu_map_baking_ingredients.yml').read_bytes())
        wheel = next(m for m in foods if m['referencePrototype'] == 'FoodCheese')
        pivots = [(13993,31.507906,109.76082), (13994,31.539179,109.44832)]
        items = [dict(id=u, prototype='FoodCheese', modelId=wheel['id'], matchKind='exact',
                      position=[x,y,0], renderOffset=[0,0,.95], yaw=0) for u,x,y in pivots]
        records = {u:dict(prototype='FoodCheese', components={'Transform':{'parent':1}}) for u,_,_ in pivots}
        apply(items, {wheel['id']:wheel}, {}, records, {'FoodCheese':{'Sprite':{'drawdepth':'Items'}}})
        self.assertEqual([item['renderOffset'] for item in items], [[0,0,.95], [0,0,1.172]])
        self.assertEqual(items[1]['support']['entity'], 13993)

    def test_barkers_pantry_packages_clear_stacked_neighbors(self):
        packages = load_yaml((bm.WORLD_SOURCE / 'cmu_map_pantry_packages.yml').read_bytes())
        bag = next(m for m in packages if m['referenceState'] == 'cornmeal-big')
        pivots = [(83017,78.12412,-42.297825), (83018,78.413185,-42.274387), (83019,78.694435,-42.25095)]
        items = [dict(id=u, prototype=bag['referencePrototype'], modelId=bag['id'], matchKind='exact',
                      position=[x,y,0], renderOffset=[0,0,.95], yaw=0) for u,x,y in pivots]
        records = {u:dict(prototype=bag['referencePrototype'], components={'Transform':{'parent':1}})
                   for u,_,_ in pivots}
        apply(items, {bag['id']:bag}, {}, records, {bag['referencePrototype']:{'Sprite':{'drawdepth':'Items'}}})
        self.assertEqual([item['renderOffset'] for item in items], [[0,0,1.954], [0,0,1.452], [0,0,.95]])
        self.assertEqual([item['support']['entity'] for item in items[:2]], [83018,83019])

    def test_bosenmori_forensic_scanners_keep_their_client_pivots(self):
        scanners = load_yaml((bm.WORLD_SOURCE / 'cmu_map_hand_scanners.yml').read_bytes())
        scanner = next(m for m in scanners if m['referencePrototype'] == 'ForensicScanner')
        items = [dict(id=u, prototype='ForensicScanner', modelId=scanner['id'], matchKind='exact',
                      initializedSpriteOffset=[0,0], position=[108.5,28.5,0], yaw=0,
                      renderOffset=[0,0,.862]) for u in (48233,48234)]
        records = {u:dict(prototype='ForensicScanner', components={
            'Transform':{'parent':1}, 'Sprite':{'offset':offset}})
            for u,offset in ((48233,'0.09375,0.34375'), (48234,'-0.125,0.21875'))}
        apply(items, {scanner['id']:scanner}, {}, records, {'ForensicScanner':{'Sprite':{'drawdepth':'Items'}}})
        self.assertEqual(items[0]['renderOffset'], [0,0,.862])
        self.assertEqual(items[1]['renderOffset'], [0,0,1.014])
        self.assertEqual(items[1]['support']['entity'], 48233)

    def test_chances_mini_crate_preserves_print_across_two_catwalks(self):
        library = {m['id']: m for file in ('cmu_map_storage_boxes.yml', 'garrison_environment.yml')
                   for m in load_yaml((bm.WORLD_SOURCE / file).read_bytes())
                   if m['id'] in ('CMU3DMapRMCCrateMini', 'CMU3DPrisonCatwalk')}
        defaults = {'RMCCrateMini': {'Sprite': {'drawdepth': 0}}, 'CMCatwalkPrison': {'Sprite': {'drawdepth': -14}}}
        for y, parent, lift in ((-.7, 1, .035), (-.9231739, 1, .035), (0, 1, 0), (-.7, 2, 0)):
            items = [dict(id=uid, prototype='CMCatwalkPrison', modelId='CMU3DPrisonCatwalk', matchKind='exact',
                          position=[x,-1.5,0], yaw=0) for uid,x in ((1293,30.5), (1301,31.5))]
            crate = dict(id=7373, prototype='RMCCrateMini', modelId='CMU3DMapRMCCrateMini', matchKind='exact',
                         position=[30.8,y,0], yaw=0)
            items.append(crate)
            records = {e['id']: dict(prototype=e['prototype'], components={'Transform': {'parent': parent if e is crate else 1}})
                       for e in items}
            apply(items, library, {}, records, defaults)
            self.assertEqual(crate['position'], [30.8,y,0])
            self.assertEqual(crate.get('renderOffset', [0,0,0]), [0,-lift,lift])
            self.assertFalse(any('renderOffset' in e for e in items[:-1]))

    def test_chances_overlapping_burn_kits_keep_their_table_pivots(self):
        kits = load_yaml((bm.WORLD_SOURCE / 'cmu_map_specialist_aid_cases.yml').read_bytes())
        kit = next(m for m in kits if m['id'] == 'CMU3DMapBurnAidCase')
        pivots = [(527, 42.71875, -14.21875), (528, 42.5, -14.5)]
        items = [dict(id=u, prototype='CMBurnAidKitFilled', modelId=kit['id'], matchKind='exact',
                      position=[x,y,0], renderOffset=[0,0,.867], yaw=0) for u,x,y in pivots]
        records = {u: dict(prototype='CMBurnAidKitFilled', components={'Transform': {'parent': 1}})
                   for u, _, _ in pivots}
        apply(items, {kit['id']:kit}, {}, records, {'CMBurnAidKitFilled': {'Sprite': {'drawdepth':'Items'}}})
        self.assertEqual(items[0]['renderOffset'], [0,0,.867])
        self.assertEqual(items[1]['renderOffset'], [0,0,1.043])
        self.assertEqual(items[1]['support']['entity'], 527)

    def test_paper_tray_supports_tabletop_pen_and_clears_pen_below_table(self):
        tray, = load_yaml((bm.WORLD_SOURCE / 'cmu_map_paper_trays.yml').read_bytes())
        pens = load_yaml((bm.WORLD_SOURCE / 'cmu_map_desk_pens.yml').read_bytes())
        pen = next(m for m in pens if m['id'] == 'CMU3DPen')
        sites = [(1, tray, .862, .5), (2, pen, .862, .54), (3, pen, 0, .52)]
        items = [dict(id=u, prototype=m['referencePrototype'], modelId=m['id'], matchKind='exact',
                      position=[x, .5, 0], renderOffset=[0, 0, height], yaw=0) for u, m, height, x in sites]
        records = {e['id']: dict(prototype=e['prototype'], components={'Transform': {'parent': 1}}) for e in items}
        defaults = {'CMPaperBin': {'Sprite': {'drawdepth': 'SmallObjects'}}, 'CMPen': {'Sprite': {'drawdepth': 'Items'}}}
        apply(items, {m['id']: m for m in (tray, pen)}, {}, records, defaults)
        self.assertEqual(items[1]['renderOffset'], [0, 0, .974])
        self.assertEqual(items[1]['support']['entity'], 1)
        self.assertEqual(items[2]['renderOffset'], [0, 0, 0])

    def test_hopes_retreat_west_television_rests_on_the_beige_table_finish(self):
        def model(filename, uid):
            return next(m for m in load_yaml((bm.WORLD_SOURCE / filename).read_bytes()) if m['id'] == uid)

        table = model('garrison_inherited_structure_cloud.yml', 'CMU3DInheritedStructureRMCTablePrisonBeigeCloud')
        tv = model('cmu_map_crt_televisions.yml', 'CMU3DBlueSignalCRTTVWest')
        position = [105.5, -23.5, 0]
        items = [dict(id=uid, prototype=m['referencePrototype'], modelId=m['id'], position=position,
                      yaw=yaw, renderYaw=0, renderOffset=[0, 0, height], matchKind='exact')
                 for uid, m, yaw, height in [(52741, table, 0, 0), (72612, tv, 1.5*np.pi, .862)]]
        records = {e['id']: dict(prototype=e['prototype'], components={'Transform': {'parent': 1}}) for e in items}
        defaults = {e['prototype']: {'Sprite': {}} for e in items}
        apply(items, {m['id']: m for m in (tv, table)}, {}, records, defaults)
        self.assertEqual(items[1]['renderOffset'], [0, 0, .866])
        self.assertEqual(items[1]['support']['entity'], 52741)

    def test_bosenmori_can_stack_uses_initialized_offsets_before_draw_order(self):
        from scene import normalize_tint
        from sprite_states import resolve_scene_pose

        model, = load_yaml((bm.WORLD_SOURCE / 'cmu_map_sequoia_can.yml').read_bytes())
        proto = model['referencePrototype']
        sprite = dict(type='Sprite', sprite=model['referenceRsi'], state='icon', drawdepth='Items',
                      layers=[dict(state='icon', map=['enum.ToggleableVisuals.Layer'])])
        defaults = {proto: {'Sprite': sprite}}
        # The upper saved sprite offset would put 124701 underneath 124700.
        # Both are centered when the client initializes their visible layer.
        records = {}
        items = []
        for uid, offset in ((124700, '0.25,0.375'), (124701, '0.0625,0.4375')):
            components = {'Transform': {'parent': 1}, 'Sprite': {'type': 'Sprite', 'offset': offset}}
            records[uid] = dict(prototype=proto, components=components)
            item = dict(id=uid, prototype=proto, modelId=model['id'], matchKind='exact',
                        position=[55.5,72.5,0], renderOffset=[0,0,.869], yaw=0)
            self.assertTrue(resolve_scene_pose(item, model, defaults[proto], components, normalize_tint))
            self.assertEqual(item['initializedSpriteOffset'], [0, 0])
            items.append(item)
        apply(items[::-1], {model['id']:model}, {}, records, defaults)
        self.assertEqual([v['renderOffset'] for v in items], [[0,0,.869], [0,0,1.52765]])
        self.assertEqual(items[1]['support']['entity'], 124700)

    def test_port_nereid_can_clears_table_trim_and_another_stays_under_the_edge(self):
        can, = load_yaml((bm.WORLD_SOURCE / 'cmu_map_sequoia_can.yml').read_bytes())
        table = next(m for m in load_yaml((bm.WORLD_SOURCE / 'garrison_models.yml').read_bytes())
                     if m['id'] == 'CMU3DSteelTable')
        proto = can['referencePrototype']
        sites = [(19017, proto, can, [42.404984,114.69151,0], .862),
                 (6386, 'CMTable', table, [42.5,114.5,0], 0),
                 (19019, proto, can, [-.34931874,96.08964,0], 0),
                 (6405, 'CMTable', table, [-.5,95.5,0], 0)]
        records = {uid: dict(prototype=p, components={'Transform': {'parent': 1}}) for uid,p,*_ in sites}
        items = [dict(id=uid, prototype=p, modelId=m['id'], matchKind='exact', position=pos, yaw=0,
                      renderOffset=[0,0,height]) for uid,p,m,pos,height in sites]
        defaults = {proto: {'Sprite': {'drawdepth':'Items'}}, 'CMTable': {'Sprite': {}}}
        apply(items, {m['id']:m for m in (can, table)}, {}, records, defaults)
        self.assertEqual([items[i]['renderOffset'][2] for i in (0,2)], [.867, 0])

    def test_corporate_caps_nest_without_filling_the_lower_crown(self):
        forward, flipped = load_yaml((bm.WORLD_SOURCE / 'cmu_map_corporate_cap.yml').read_bytes())
        proto = 'RMCHeadCapWestonYamadaDark'
        for model in (forward, flipped):
            records = {uid: dict(prototype=proto, components={'Transform': {'parent': 1}}) for uid in (1, 2)}
            caps = [dict(id=uid, prototype=proto, modelId=model['id'], matchKind='exact',
                         position=[.5,.5,0], yaw=0) for uid in records]
            apply(caps, {model['id']: model}, {}, records, {proto: {'Sprite': {'drawdepth': 'Items'}}})
            self.assertEqual(sorted(e.get('renderOffset', [0,0,0])[2] for e in caps), [0, .081])

    def test_metro_ramen_cups_keep_their_pivots_and_clear_the_lid(self):
        model, = load_yaml((bm.WORLD_SOURCE / 'cmu_map_ramen_cups.yml').read_bytes())
        positions = {8060: [-156.46004, -103.18251, 0], 8061: [-156.36218, -103.204254, 0],
                     8071: [-141.35, -64.125, 0]}
        records = {uid: dict(prototype='DrinkRamen', components={'Transform': {'parent': 1}}) for uid in positions}
        items = [dict(id=uid, prototype='DrinkRamen', modelId=model['id'], matchKind='exact',
                      position=pos.copy(), yaw=0) for uid, pos in positions.items()]
        apply(items, {model['id']: model}, {}, records, {'DrinkRamen': {'Sprite': {'drawdepth': 'Items'}}})
        self.assertEqual([item['position'] for item in items], list(positions.values()))
        self.assertEqual([item.get('renderOffset', [0,0,0])[2] for item in items], [0, .377, 0])

    def test_lv624_saved_render_order_precedes_screen_position(self):
        plain = 'CMU3DMapRawFoodPlain'
        model = next(m for m in load_yaml((bm.WORLD_SOURCE / 'cmu_map_raw_food.yml').read_bytes())
                     if m['id'] == plain)
        positions = {19013: [-20.68932, 108.60157, 0], 19014: [-20.68932, 108.75782, 0],
                     19015: [-20.673695, 108.492195, 0]}
        records = {uid: dict(prototype='FoodMeat', components={'Transform': {'parent': 1}})
                   for uid in positions}
        records[19013]['components']['SpriteSetRenderOrder'] = {'renderOrder': 3000}
        records[19014]['components']['SpriteSetRenderOrder'] = {'renderOrder': 3001}
        items = [dict(id=uid, prototype='FoodMeat', modelId=plain, matchKind='exact',
                      position=pos, renderOffset=[0, 0, .862], yaw=0) for uid, pos in positions.items()]
        apply(items, {plain: model}, {}, records, {'FoodMeat': {'Sprite': {'drawdepth': 'Items'}}})
        self.assertEqual({item['id']: item['renderOffset'][2] for item in items},
                         {19015: .862, 19013: 1.0, 19014: 1.138})

    def test_raw_cuts_replay_partial_observer_order_at_the_shared_pivot(self):
        plain = 'CMU3DMapRawFoodPlain'
        model = next(m for m in load_yaml((bm.WORLD_SOURCE / 'cmu_map_raw_food.yml').read_bytes())
                     if m['id'] == plain)
        records = {uid: dict(prototype='FoodMeat', components={'Transform': {'parent': 1}})
                   for uid in (48044, 48046, 48047)}
        records[48044]['observedClientUid'] = 10385
        records[48047]['observedClientUid'] = 10383
        items = [dict(id=uid, prototype='FoodMeat', modelId=plain, matchKind='exact',
                      position=[95.5,89.5,0], renderOffset=[0,0,.862], yaw=0) for uid in records]
        apply(items, {plain: model}, {}, records, {'FoodMeat': {'Sprite': {'drawdepth': 'Items'}}})
        heights = {item['id']: item['renderOffset'][2] for item in items}
        self.assertEqual(heights, {48047: .862, 48046: 1.0, 48044: 1.138})

    def test_rotated_rod_footprint_on_fractured_glass(self):
        from math import pi
        from sheet_pile_placement import vertical_range_over_box

        glass = dict(min='-1,-1,0.002', max='1,1,0.09', shape='WedgeY')
        rod = dict(min='-.1,-.2,0', max='.1,.2,.05')
        # Rotating the rod puts its narrow axis along the slope.
        pose = (0, .5, 0, pi/2)
        for shape, top in [('WedgeY', .0724), ('WedgeYReverse', .0284)]:
            glass['shape'] = shape
            low, high = vertical_range_over_box(glass, (0,0,0,0), rod, pose, exclude_touch=True)
            self.assertAlmostEqual(low, .002)
            self.assertAlmostEqual(high, top)

    def test_rod_requires_positive_area_on_sheet_edge(self):
        from sheet_pile_placement import vertical_range_over_box

        sheet = dict(min='0,0,0', max='1,1,0.02')
        rod = dict(min='0,0,0', max='0.03,0.03,0.05')
        origin = (0, 0, 0, 0)
        self.assertIsNone(vertical_range_over_box(sheet, origin, rod, (1, .5, 0, 0), exclude_touch=True))
        self.assertIsNotNone(vertical_range_over_box(sheet, origin, rod, (.99, .5, 0, 0), exclude_touch=True))

    def test_bosenmori_rod_bundles_stack_in_map_order(self):
        model, = (m for m in load_yaml((bm.WORLD_SOURCE / 'cmu_map_loose_rods.yml').read_bytes())
                  if m['referencePrototype'] == 'CMRodMetal1')
        # Same coordinates and artwork. The second bundle has the smaller saved UID.
        records = {uid: dict(prototype='CMRodMetal', components={'Transform': {'parent': parent}})
                   for uid, parent in ((49028, 1), (49023, 1), (49024, 2))}
        items = [dict(id=uid, prototype='CMRodMetal', modelId=model['id'], matchKind='exact',
                      position=[0.5, 0.5, 0], yaw=0, renderOffset=[0, 0, .867])
                 for uid in sorted(records)]
        apply(items, {model['id']: model}, {}, records, {'CMRodMetal': {'Sprite': {'drawdepth': 'Items'}}})
        heights = {e['id']:e['renderOffset'][2] for e in items}
        self.assertEqual(heights, {49028:.867, 49023:.924, 49024:.867})

    def test_radio_frames_stack_at_their_common_grid_pivot(self):
        key = 'CMU3DHandRMCRadioHandheldColonyOffCloud'
        rest = load_yaml((bm.WORLD_SOURCE / 'cmu_map_colony_radio_pose.yml').read_bytes())[0]
        radio = 'RMCRadioHandheldColony'
        models = {key: {'parts': []}, rest['id']: rest}
        uids = [116683, 116684, 116685, 200000]
        records = {}
        items = []
        for i, uid in enumerate(uids):
            records[uid] = dict(prototype=radio, components={'Transform': {'parent': 1 if i < 3 else 2}})
            items.append(dict(id=uid, prototype=radio, modelId=key, matchKind='exact',
                              position=[127.5, 8.5, 0], yaw=0, spriteState='walkietalkie', spriteFrame=i % 3))
        variants = {}
        apply(items[::-1], models, variants, records, {radio: {'Sprite': {'drawdepth': 'Items'}}})
        for i, item in enumerate(items[:3]):
            self.assertEqual(item['position'], [127.5, 8.5, 0])
            self.assertAlmostEqual(item.get('renderOffset', [0, 0, 0])[2], i * .156)
            self.assertEqual(variants[item['geometryKey']], rest['spriteStates']['walkietalkie']['frames'][i]['parts'])
        self.assertNotIn('geometryKey', items[3])
        self.assertNotIn('renderOffset', items[3])

    def test_five_light_replacers_follow_map_allocation_order(self):
        key = 'CMU3DEmptyLightReplacerCloud'
        pose = load_yaml((bm.WORLD_SOURCE / 'cmu_map_light_replacer_pose.yml').read_bytes())[0]
        proto = 'RMCSprayBottleSpaceCleaner'
        ids = list(range(5190, 5195))
        records = {uid: dict(prototype=proto, components={'Transform': {'parent': 1}}) for uid in ids}
        items = [dict(id=uid, modelId=key, prototype=proto, position=[185.30899, -66.6034, 0],
                      matchKind='exact', yaw=0) for uid in reversed(ids)]
        apply(items, {key: {'parts': []}, pose['id']: pose}, {}, records, {proto: {'Sprite': {'drawdepth': 'Items'}}})
        for item, level in zip(reversed(items), range(5)):
            self.assertEqual(item['geometryKey'], pose['id'])
            self.assertEqual(item['position'], [185.30899, -66.6034, 0])
            self.assertAlmostEqual(item.get('renderOffset', [0, 0, 0])[2], level * .168)

    def test_lv624_light_replacer_rests_only_in_anchored_foam_on_its_grid(self):
        tool = 'CMU3DEmptyLightReplacerCloud'
        foam = 'CMU3DRMCFoamedAluminiumMetal'
        pose = load_yaml((bm.WORLD_SOURCE / 'cmu_map_light_replacer_pose.yml').read_bytes())[0]
        models = {tool: {'parts': []}, pose['id']: pose, foam: {'parts': []}}
        defaults = {'RMCLightReplacer': {'Sprite': {'drawdepth': 'Items'}},
                    'RMCFoamedAluminiumMetal': {'Transform': {'anchored': True}}}
        for grid, anchored, expected in ((1, True, True), (2, True, False), (1, False, False)):
            items = [dict(id=21297, modelId=tool, prototype='RMCLightReplacer', position=[-2.5, -100.5, 0], yaw=0, matchKind='exact'),
                     dict(id=20386, modelId=foam, prototype='RMCFoamedAluminiumMetal', position=[-2.5, -100.5, 0], yaw=0, matchKind='exact')]
            records = {21297: dict(prototype='RMCLightReplacer', components={'Transform': {'parent': 1}}),
                       20386: dict(prototype='RMCFoamedAluminiumMetal', components={'Transform': {'parent': grid, 'anchored': anchored}})}
            variants = {}
            apply(items, models, variants, records, defaults)
            self.assertEqual(items[0].get('geometryKey'), pose['id'] if expected else None)
            self.assertEqual(len(variants.get(pose['id'], ())), 26 if expected else 0)

    def test_shiva_snow_coats_keep_their_planar_positions(self):
        proto = 'RMCCoatSnow'
        key = 'CMU3DRMCCoatSnowSurvivorWorldCloud'
        entries = load_yaml((bm.WORLD_SOURCE / 'garrison_clothing_final_cloud.yml').read_bytes())
        coat = next(m for m in entries if m['id'] == key)
        defaults = {proto: {'Sprite': {'drawdepth': 'Items'}}}
        for dx, dy, heights in ((0, 0, [.862, .930]), (-.095272, .104179, [.930, .862])):
            positions = [[56.5, 15.5, 0], [56.5 + dx, 15.5 + dy, 0]]
            items = [dict(id=uid, prototype=proto, modelId=key, position=xyz.copy(), yaw=0,
                          matchKind='exact', renderOffset=[0, 0, .862])
                     for uid, xyz in zip((13571, 13575), positions)]
            records = {e['id']: dict(prototype=proto, components={'Transform': {'parent': 1}}) for e in items}
            apply(items, {key: coat}, {}, records, defaults)
            self.assertEqual([e['position'] for e in items], positions)
            self.assertEqual([e['renderOffset'] for e in items], [[0, 0, h] for h in heights])

    def test_flight_released_garden_tools_share_the_crate_pivot(self):
        specs = [
            (41967, 'HydroponicsToolClippers', 'CMU3DHandHydroponicsToolClippersCloud', 'cmu_map_garden_tools.yml', .604063),
            (41969, 'RMCBucket', 'CMU3DHandRMCBucketCloud', 'cmu_map_garden_tools.yml', .619),
            (41971, 'RMCStoragePlantBag', 'CMU3DMapPlantBag', 'cmu_map_plant_bag.yml', .627),
            (41972, 'RMCStoragePlantBag', 'CMU3DMapPlantBag', 'cmu_map_plant_bag.yml', .627),
            (41973, 'RMCToolHatchet', 'CMU3DLooseHatchet', 'garrison_loose_tools.yml', .627)]
        models, records, defaults, items = {}, {}, {}, []
        for uid, proto, model, file, height in specs:
            if model not in models:
                entries = load_yaml((bm.WORLD_SOURCE / file).read_bytes())
                models[model] = next(entry for entry in entries if entry['id'] == model)
            records[uid] = dict(prototype=proto, components={'Transform': {'parent': 1}})
            defaults[proto] = {'Sprite': {'drawdepth': 'Items'}}
            items.append(dict(id=uid, prototype=proto, modelId=model, position=[-24.5,340.5,0], yaw=0,
                              matchKind='exact', renderOffset=[0,0,height]))
        apply(items, models, {}, records, defaults)
        heights = [item['renderOffset'][2] for item in items]
        self.assertEqual(heights[0], .604063)
        self.assertGreater(heights[2], heights[1])
        self.assertAlmostEqual(heights[3] - heights[2], .184)
        self.assertGreater(heights[4], heights[3])

        # An observer arriving later can receive these five sprites in a
        # different sequence. The IDs below are from the first Flight capture.
        for item, spec, observed in zip(items, specs, (1142, 1144, 1140, 1150, 1148)):
            records[item['id']]['observedClientUid'] = observed
            item['renderOffset'][2] = spec[-1]
        apply(items, models, {}, records, defaults)
        clippers, bucket, first, second, hatchet = [item['renderOffset'][2] for item in items]
        self.assertLess(first, clippers)
        self.assertLess(first, bucket)
        self.assertGreater(second, hatchet)

    def test_barkers_pen_rests_on_phone_receiver(self):
        specs = [('CMU3DRotaryPhone','cmu_map_rotary_desk_phones.yml','RMCRotaryPhone',87174,'WallMountedItems'),
                 ('CMU3DPen','cmu_map_desk_pens.yml','CMPen',2233,'Items')]
        models, records, defaults, items = {}, {}, {}, []
        for model, filename, proto, uid, depth in specs:
            models[model] = next(m for m in load_yaml((bm.WORLD_SOURCE/filename).read_bytes()) if m['id'] == model)
            records[uid] = dict(prototype=proto,components={'Transform':{'parent':1}})
            defaults[proto] = {'Sprite':{'drawdepth':depth}}
            items.append(dict(id=uid, prototype=proto, modelId=model, position=[5.5,4.5,0], yaw=0,
                              matchKind='exact', renderOffset=[0,0,.862]))
        apply(items,models,{},records,defaults)
        self.assertEqual(items[0]['renderOffset'],[0,0,.862])
        self.assertEqual(items[1]['support']['entity'],87174)
        self.assertEqual(items[1]['renderOffset'],[0,0,1.049])

    def test_bosenmori_monocular_rests_on_offset_rack_wire(self):
        specs = [('CMU3DMapStationRack','cmu_map_station_furniture.yml','Rack',33043),
                 ('CMU3DMapFieldMonocular','cmu_map_field_optics.yml','RMCBinocularsPVE',48757)]
        models, records, defaults, items = {}, {}, {}, []
        for model, filename, proto, uid in specs:
            models[model] = next(m for m in load_yaml((bm.WORLD_SOURCE/filename).read_bytes()) if m['id'] == model)
            records[uid] = dict(prototype=proto, components={'Transform':{'parent':1}})
            defaults[proto] = {'Sprite':{'drawdepth':'Items' if uid == 48757 else 'Objects'}}
            items.append(dict(id=uid, prototype=proto, modelId=model, position=[116.5,167.5,0], yaw=0,
                              matchKind='exact'))
        items[1]['renderOffset'] = [.15625,.03125,.772]
        apply(items,models,{},records,defaults)
        self.assertEqual(items[1]['support']['entity'],33043)
        self.assertEqual(items[1]['renderOffset'],[.15625,.03125,.876])

    def test_legacy_solaris_phone_clears_rotated_table_finish(self):
        models = {}
        specs = [('CMU3DSteelTable','garrison_models.yml','CMTable',2966,[67.5,-84.5,0],-np.pi/2,'Objects'),
                 ('CMU3DRotaryPhone','cmu_map_rotary_desk_phones.yml','RMCRotaryPhone',50171,
                  [67.52225,-84.49804,0],0,'WallMountedItems')]
        records, defaults, items = {}, {}, []
        for model, filename, proto, uid, pos, yaw, depth in specs:
            models[model] = next(m for m in load_yaml((bm.WORLD_SOURCE/filename).read_bytes()) if m['id'] == model)
            records[uid] = dict(prototype=proto, components={'Transform':{'parent':1}})
            defaults[proto] = {'Sprite':{'drawdepth':depth}}
            items.append(dict(id=uid, prototype=proto, modelId=model, position=pos, yaw=yaw, matchKind='exact'))
        apply(items,models,{},records,defaults)
        self.assertEqual(items[1]['support']['entity'],2966)
        self.assertAlmostEqual(items[1]['renderOffset'][2],.867)

    def test_hybrisa_briefcase_base_overlaps_desk_beyond_its_pivot(self):
        specs = [('CMU3DBlackDesk','garrison_models.yml','CMTableReinforcedBlack',8615,[-88.5,-137.5,0],np.pi),
                 ('CMU3DMapRMCBriefcase','cmu_map_briefcases.yml','RMCBriefcasePaperPen',14572,
                  [-88.46672,-138.0093,0],0)]
        models, records, defaults, items = {}, {}, {}, []
        for model, filename, prototype, uid, pos, yaw in specs:
            models[model] = next(m for m in load_yaml((bm.WORLD_SOURCE / filename).read_bytes()) if m['id'] == model)
            records[uid] = dict(prototype=prototype,components={'Transform':{'parent':1}})
            defaults[prototype] = {'Sprite':{'drawdepth':'Items' if uid==14572 else 'Objects'}}
            items.append(dict(id=uid, modelId=model, prototype=prototype, matchKind='exact', position=pos, yaw=yaw))
        apply(items, models, {}, records, defaults)
        self.assertEqual(items[1]['support']['entity'], 8615)
        self.assertAlmostEqual(items[1]['renderOffset'][2], .862, places=6)

    def test_sorokyne_off_center_mask_rests_on_the_folding_seat(self):
        sources = [('CMU3DFoldingChair','garrison_models.yml','CMChair',532,[27.5,4.5,0]),
                   ('CMU3DMapRMCMaskGasSPP','cmu_map_loose_respirators.yml','RMCMaskGasSPP',7276,
                    [27.326319,4.4024177,0])]
        models, records, defaults, items = {}, {}, {}, []
        for model, filename, prototype, uid, pos in sources:
            models[model] = next(m for m in load_yaml((bm.WORLD_SOURCE / filename).read_bytes()) if m['id'] == model)
            records[uid] = dict(prototype=prototype,components={'Transform':{'parent':1}})
            defaults[prototype] = {'Sprite':{'drawdepth':'Items' if uid==7276 else 'Objects'}}
            items.append(dict(id=uid, modelId=model, prototype=prototype, matchKind='exact', position=pos, yaw=0))
        apply(items, models, {}, records, defaults)
        self.assertEqual(items[1]['support']['entity'], 532)
        self.assertAlmostEqual(items[1]['renderOffset'][2], .548, places=6)

    def test_gixens_mining_helmets_follow_the_nonrotating_floor_skeleton(self):
        sources = [('CMU3DDecorFloorSkeleton','garrison_skeleton_books.yml'),
                   ('CMU3DMapRedHardhat','cmu_map_industrial_hardhats.yml')]
        models = {uid:next(m for m in load_yaml((bm.WORLD_SOURCE/filename).read_bytes()) if m['id']==uid)
                  for uid,filename in sources}
        defaults = {'DecorFloorSkeleton':{'Sprite':{'drawdepth':'FloorObjects','noRot':True}},
                    'RMCHardhatRed':{'Sprite':{'drawdepth':'Items'}}}
        specs = [(6103,'DecorFloorSkeleton',-12.5,52.5,-np.pi/2),(6937,'RMCHardhatRed',-12.572939,52.610554,0),
                 (6110,'DecorFloorSkeleton',94.5,138.5,0),(6938,'RMCHardhatRed',94.475296,138.5984,0)]
        records,items = {},[]
        for uid,proto,x,y,yaw in specs:
            records[uid] = dict(prototype=proto,components={'Transform':{'parent':2}})
            model = sources[0 if proto=='DecorFloorSkeleton' else 1][0]
            items.append(dict(id=uid,prototype=proto,modelId=model,matchKind='exact',yaw=yaw,renderYaw=0,
                              position=[x,y,0]))
        apply(items,models,{},records,defaults)
        for i,host in ((1,6103),(3,6110)):
            self.assertEqual(items[i]['support']['entity'],host)
            self.assertAlmostEqual(items[i]['renderOffset'][2],.146934,places=6)

    def test_vest_edges_contact_the_rounded_hat_and_pry_shaft(self):
        from sheet_pile_placement import vertical_range_over_box

        pose = (0,0,0,0)
        tool = dict(shape='Ellipsoid', min=[-1,-1,0], max=[1,1,2])
        hem = dict(min=[.8,-.1,0], max=[1.1,.1,.05])
        low, high = vertical_range_over_box(tool,pose,hem,pose)
        self.assertAlmostEqual(low,.4)
        self.assertAlmostEqual(high,1.6)
        tool.update(shape='CylinderX', yaw=90)
        low, high = vertical_range_over_box(tool,pose,hem,pose)
        self.assertAlmostEqual(low,.4)
        self.assertAlmostEqual(high,1.6)
        self.assertIsNone(vertical_range_over_box(tool,pose,hem,(0,2,0,0)))

    def test_displaced_bosenmori_roll_uses_its_own_grid_wall_crown(self):
        from placement import resolve_placements

        wall = 'CMU3DShivaFabStructuralWall'
        south, north = 'CMU3DMapKevlonRollSouth','CMU3DMapKevlonRollNorth'
        crown = dict(label='SW connected crown',min=[-.5,-.5,2.76],max=[0,.3125,2.8])
        foot = dict(label='Woven web',min=[-.2,-.3,0],max=[.2,.3,.02])
        models = [dict(id=wall,parts=[crown]),dict(id=south,parts=[foot],placement='surface'),
                  dict(id=north,parts=[foot],placement='surface')]
        specs = [(32451,wall,1,[119.5,160.5,0],None),(48827,south,1,[119.5,159.5,0],[-.25,.53125]),
                 (48828,north,1,[119.5,159.5,0],[-.09375,-.1875]),(2,south,7,[119.5,159.5,0],[-.25,.53125])]
        rows,records = [],{}
        for uid,model,parent,pos,shift in specs:
            rows.append(dict(id=uid,modelId=model,prototype=model,position=pos,yaw=0,matchKind='exact',
                             materialOffset=shift))
            records[uid] = dict(components={'Transform':{'parent':parent}})
        resolve_placements(rows,models,records=records)
        self.assertEqual(rows[1]['renderOffset'],[-.25,.53125,2.802])
        self.assertEqual(rows[1]['support']['entity'],32451)
        self.assertEqual(rows[2]['renderOffset'],[-.09375,-.1875,0])
        self.assertEqual(rows[3]['renderOffset'],[-.25,.53125,0])

    def test_coincident_vest_prints_keep_their_height_on_raised_rack_trim(self):
        def box(low, high):
            return dict(min=low, max=high, color='#FFFFFF', label='contact')
        rack = 'CMU3DStorageRack'
        vest = 'CMU3DMapRMCHazardVest'
        library = {rack:{'parts':[box([-.3,-.3,.90],[.3,.3,.948]),box([.20,-.3,.948],[.22,.3,.985])]},
                   vest:{'parts':[box([-.1,-.1,0],[.1,.1,.054])]}}
        records, instances = {}, []
        for uid,model_id,x,y in [(12,rack,0,0),(20,vest,.16,.04),(21,vest,.16,.04),(18,vest,.17,-.05)]:
            records[uid] = {'prototype':model_id,'components':{'Transform':{'parent':1}}}
            instances.append(dict(id=uid,prototype=model_id,modelId=model_id,matchKind='exact',
                                  position=[x,y,0],yaw=0))
        defaults = {rack:{'Sprite':{'drawdepth':'Objects'}},vest:{'Sprite':{'drawdepth':'Items'}}}
        apply(instances,library,{},records,defaults)
        self.assertEqual([v['renderOffset'][2] for v in instances[1:]], [.987,.987,1.043])

    def test_fort_mcneil_plasteel_is_above_metal_in_both_exports(self):
        # EntityDeserializer reads the metal prototype group first. Connected
        # stock sprites had equal depth, render order and bounds, then client
        # UIDs 484 (metal) and 485 (plasteel) in the fresh-map visibility run.
        specs = [(9819, 'CMSheetMetal30', 'CMU3DMapMetal30', 'metal_3', 'cmu_map_material_stacks.yml'),
                 (9775, 'CMSheetPlasteel15', 'CMU3DMapCrateSheetPlasteel', 'plasteel_2', 'cmu_map_crate_sheet_stacks.yml')]
        records, library, variants, defaults = {}, {}, {}, {}
        instances = []
        for uid, proto, model_id, state, filename in specs:
            model, = bm.load_models(bm.WORLD_SOURCE / filename, scene_model_ids={model_id})
            library[model_id] = model
            records[uid] = {'prototype': proto, 'components': {'Transform': {'parent': 1}}}
            defaults[proto] = {'Sprite': {'drawdepth': 'Items'}}
            key = model_id + ':' + state
            variants[key] = model['spriteStates'][state]['frames'][0]['parts']
            instances.append(dict(id=uid, prototype=proto, modelId=model_id, matchKind='exact',
                                  position=[74.5,78.5,0], yaw=0, geometryKey=key, spriteState=state, spriteFrame=0))
        instances.reverse()  # Scene instances are enumerated by saved UID.
        apply(instances, library, variants, records, defaults)
        scene = dict(map={'path':'FortMcNeilMultiZ0.yml'}, instances=instances, tiles=[], tilePalette={},
                     geometryVariants=variants)
        yy, xx = np.indices((32,32))
        pixels = np.column_stack(((xx.ravel()+.5)/32-.5, (yy.ravel()+.5)/32-.5))
        with tempfile.TemporaryDirectory() as tmp:
            for whole in (False, True):
                with self.subTest(whole=whole):
                    blob, _ = export_region(scene, list(library.values()), [74.5,78.5,0],
                                            floors=False, whole_scene=whole)
                    path = Path(tmp) / 'pile.glb'
                    path.write_bytes(blob)
                    roots, trace = placed_meshes(path)
                    def top(uid):
                        node = roots[uid]
                        height, _ = trace(node, pixels, highest=True)
                        return height + node['translation'][1]
                    steel, metal = top(9775), top(9819)
                    shared = np.isfinite(steel) & np.isfinite(metal)
                    self.assertEqual(shared.sum(), 208)
                    self.assertTrue((steel[shared] > metal[shared]).all())
