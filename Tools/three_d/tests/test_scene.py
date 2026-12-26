import base64
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
SPEC = importlib.util.spec_from_file_location("scene", TOOLS / "scene.py")
scene = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scene)

def entity(uid, prototype="Chair", parent=1, pos="0,0", rotation=0, extra=None):
    return {"id": uid, "prototype": prototype, "components": {
        "Transform": {"parent": parent, "pos": pos, "rot": rotation}, **(extra or {})},
        "componentTypes": ["Transform", *(extra or {})]}

def fixture_inventory():
    return {"prototypes": [
        {"id": "Chair", "ancestors": ["Seat"], "classification": "visual"},
        {"id": "Marker", "ancestors": [], "classification": "helper"},
    ], "tiles": [{"id": "Floor", "sprite": "/Textures/floor.png", "variants": 3}], "resources": {}}

class SceneTests(unittest.TestCase):
    def test_loadout_region_keeps_owner_and_requires_matching_grates(self):
        from hunter_loadout_placement import GRATE, PREFIX, SOURCE

        inventory = fixture_inventory()
        inventory['prototypes'].extend([
            dict(id='Rack', classification='visual', components=['YautjaGearRack'], sprite={'sprite': SOURCE}),
            dict(id=GRATE, classification='visual')])
        records = {1: entity(1, '', 0, extra={'Map': {}})}
        for index in range(4):
            records[10+index] = entity(10+index, 'Rack', pos=f'{index},0')
        for index in (1, 2):
            records[20+index] = entity(20+index, GRATE, pos=f'{index},0')
        case = dict(id=PREFIX+'4Grate', sourcePrototypes=[], referenceState='pred_vendor_merged',
                    status='draft', groundOffset='1.5,0', parts=[])
        def cropped():
            result = scene.build_scene({'maps': [1]}, records, inventory, [case], region=(2.9,-.1,3.1,.1))
            return [(e['id'], e['modelId']) for e in result['instances']]

        self.assertEqual(cropped(), [(10, case['id'])])
        del records[21]
        self.assertEqual(cropped(), [(13, None)])

    def test_body_bag_fold_door_and_unmodeled_storage_layers(self):
        import build_models as bm
        from inventory import load_yaml
        models = load_yaml((bm.WORLD_SOURCE / 'cmu_map_medical_bags.yml').read_bytes())
        def pose(proto, folded=False, opened=False, saved=None):
            registry = {'prototypes':[dict(id=proto, ancestors=[], classification='visual')]}
            defaults = {proto:{'Foldable':{'folded':folded}, 'EntityStorage':{'open':opened}, 'Sprite':{}}}
            records = {1:entity(1, '', 0, extra={'Map':{}}), 8902:entity(8902, proto, extra=saved)}
            result = scene.build_scene({}, records, registry, models, defaults)
            return result['instances'][0]['modelId']
        self.assertEqual(pose('RMCBodyBagOpen', opened=True), 'CMU3DMapBodyBagOpen')
        self.assertEqual(pose('RMCBodyBagOpen', opened=True, saved={'EntityStorage':{'open':False}}),
                         'CMU3DMapBodyBag')
        self.assertEqual(pose('CMBodyBag', saved={'Foldable':{'folded':True}}), 'CMU3DMapBodyBagFolded')
        self.assertEqual(pose('CMBodyBagFolded', folded=True, saved={'Foldable':{'folded':False}}),
                         'CMU3DMapBodyBag')
        self.assertIsNone(pose('CMBodyBag', saved={'PaperLabel':{'text':'label'}}))
        self.assertIsNone(pose('CMBodyBag', saved={'ContainerContainer':{'containers':{'bag':{'ents':[123]}}}}))
        self.assertIsNone(pose('CMBodyBagFolded', folded=True, opened=True))
        self.assertEqual(pose('RMCThermalTarpV2Folded', folded=True), 'CMU3DMapThermalTarpFolded')
        self.assertIsNone(pose('RMCThermalTarpV2Folded', folded=False))

    def test_ambulance_open_bag_rests_on_buckled_bed(self):
        import build_models as bm
        from inventory import load_yaml

        path = TOOLS.parents[1] / 'Content.CMU/Resources/Maps/CMU14/Vehicles/Interiors/Ambulance.yml'
        header, records = scene.read_map(path)
        bed, bag = records[29]['prototype'], records[30]['prototype']
        ids = {'CMU3DPortableSurgicalBedCloud', 'CMU3DInteriorCMStasisBag',
               'CMU3DMapOccupiedSurgicalBed', 'CMU3DMapStasisBagOpen'}
        models = []
        for name in ('garrison_machinery_extra_cloud', 'garrison_vehicle_interiors',
                     'cmu_map_occupied_surgical_bed', 'cmu_map_open_stasis_bag'):
            models.extend(m for m in load_yaml((bm.WORLD_SOURCE / (name + '.yml')).read_bytes()) if m['id'] in ids)
        inventory = {'prototypes': [dict(id=p, ancestors=[], classification='visual') for p in (bed, bag)]}
        defaults = {p: {'Foldable': {}, 'Sprite': {}} for p in (bed, bag)}
        def placed():
            result = scene.build_scene(header, records, inventory, models, defaults)
            return {e['id']: e for e in result['instances']}
        items = placed()
        self.assertEqual(items[29]['modelId'], 'CMU3DMapOccupiedSurgicalBed')
        self.assertEqual(items[30]['modelId'], 'CMU3DMapStasisBagOpen')
        self.assertEqual(items[30]['support']['entity'], 29)
        self.assertAlmostEqual(items[30]['renderOffset'][2], .337)
        records[30]['components']['Buckle'].clear()
        self.assertIsNone(placed()[29]['modelId'])

    def test_plain_stasis_bag_requires_empty_closed_cover(self):
        defaults = {'EntityStorage': {}, 'ContainerContainer': {'containers': {
            'entity_storage': '', 'paper_label': ''}}}
        self.assertTrue(scene.plain_stasis_bag({'components': {}}, defaults))
        self.assertTrue(scene.plain_stasis_bag({'components': {'EntityStorage': {'open': True}}},
                                             defaults, opened=True))
        for saved in ({'EntityStorage': {'open': True}},
                      {'ContainerContainer': {'containers': {'entity_storage': {'ents': [10]}}}},
                      {'ContainerContainer': {'containers': {'paper_label': {'ent': 11}}}},
                      {'Appearance': {'data': {'enum.HolocardContainerVisuals.State': 'Emergency'}}},
                      {'Sprite': {'layers': [{'state': 'bodybag_used'}]}}):
            with self.subTest(saved=saved):
                self.assertFalse(scene.plain_stasis_bag({'components': saved}, defaults))


    def test_round_start_storage_preserves_grid_transform_and_hides_descendants(self):
        from hashlib import sha256
        from export_scene import export_region
        from multiz import stack_scenes
        from test_models import sample as sample_model, unpack

        records = {1: entity(1, '', 0, '8,4', 90, {'Map': {}, 'MapGrid': {}}),
                   2: entity(2, 'Cabinet', extra={'ContainerContainer': {'containers': {
                       'entity_storage': {'ents': [3]}}}}),
                   3: entity(3, parent=2, extra={'InsideEntityStorage': {}}),
                   4: entity(4), 5: entity(5, parent=4)}
        member = dict(uid=3, prototype='Chair', host=2, hostPrototype='Cabinet')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'deck.yml'
            path.write_bytes(b'captured map')
            sample = dict(sha256=sha256(path.read_bytes()).hexdigest(), stored=[dict(member, uid=4)],
                          released=[dict(member, position=[2, 1], rotation=.25, world=[7, 6], clientUid=42)])
            capture = {'maps': {path.name: sample}}
            self.assertEqual(scene.hidden_container_entities(records), {3})
            scene.apply_round_start_storage(path, path.name, records, capture)
            self.assertEqual(records[3]['observedClientUid'], 42)
            self.assertEqual(scene.hidden_container_entities(records), {4, 5})
            self.assertNotIn('InsideEntityStorage', records[3]['components'])
            x, y, yaw, _ = scene.WorldTransforms(records).resolve(3)
            self.assertAlmostEqual(x, 7)
            self.assertAlmostEqual(y, 6)
            self.assertAlmostEqual(yaw, math.pi / 2 + .25)
            sample['released'][0]['prototype'] = 'Other'
            with self.assertRaisesRegex(ValueError, 'owner mismatch'):
                scene.apply_round_start_storage(path, path.name, records, capture)
            path.write_bytes(b'updated map')
            with self.assertRaisesRegex(ValueError, 'differs from'):
                scene.apply_round_start_storage(path, path.name, records, capture)

        models = [dict(sample_model(), sourcePrototypes=['Chair'])]
        deck = scene.build_scene({'maps': [1]}, records, fixture_inventory(), models)
        stats = {'stored': 1, 'released': 1, 'mapSha256': sample['sha256']}
        deck['map']['path'] = 'deck.yml'
        deck['map']['levels'][0].update(path='deck.yml', roundStartStorage=stats)
        for source in (deck, stack_scenes([deck])):
            for whole in (False, True):
                blob, report = export_region(source, models, [0, 0, 0], whole_scene=whole)
                self.assertEqual(report['roundStartStorage'], {'deck.yml': stats})
                doc, _ = unpack(blob)
                self.assertEqual(doc['scenes'][0]['extras']['roundStartStorage'], report['roundStartStorage'])
                if whole:
                    self.assertTrue(any(n.get('extras', {}).get('roundStartStorage') == stats for n in doc['nodes']))

    def test_unmodeled_subfloor_appearance_is_counted_only_when_relevant(self):
        from export_scene import export_region
        from test_models import sample

        inventory = fixture_inventory()
        inventory['tiles'][0]['isSubfloor'] = False
        proto = 'PendingFixture'
        inventory['prototypes'].append(dict(id=proto, classification='hidden', components=['Sprite', 'SubFloorHide']))
        defaults = {proto: {'Sprite': {'visible': False}, 'SubFloorHide': {}, 'Transform': {'anchored': True}}}
        records = {1: entity(1, '', 0, extra={'Map': {}, 'MapGrid': {}}), 2: entity(2),
                   3: entity(3, proto), 4: entity(4, proto, extra={'Sprite': {'visible': False}}),
                   5: entity(5, proto, extra={'SubFloorHide': {'visibleLayers': ['intake']}}),
                   6: dict(entity(6, proto), missingComponents=['Sprite'])}
        records[4]['components']['Transform']['anchored'] = False
        models = [dict(sample(), sourcePrototypes=['Chair', proto])]
        result = scene.build_scene({'maps': [1], 'tilemap': {0: 'Floor'}}, records, inventory, models, defaults)
        result['map']['path'] = 'fixture.yml'
        entities = {row['id']: row for row in result['instances']}
        self.assertEqual(set(entities), {2, 4, 5})
        self.assertIsNone(entities[4]['modelId'])
        self.assertIn('Exposed fixture', entities[4]['unsupportedState'])
        self.assertIn('independently controlled', entities[5]['unsupportedState'])
        for whole in (False, True):
            _, report = export_region(result, models, [0, 0, 0], floors=False, whole_scene=whole)
            self.assertEqual((report['exportedEntities'], report['omittedEntities']), (1, 2))

    def test_scenery_preview_uses_complete_source_pools_and_preserves_saved_choices(self):
        from export_scene import export_region
        from test_models import sample, unpack

        proto = 'CMUFloraTree'
        models = [dict(sample(), id='Tree' + state, sourcePrototypes=[], randomSpritePrototypes=[proto],
                       randomSpriteLayer='random', referenceRsi='trees.rsi', referenceState=state)
                  for state in ('oak', 'ash')]
        defaults = {proto: {'RandomSprite': {'available': [{'random': {'oak': None, 'ash': None}}]},
                            'Sprite': {'sprite': 'trees.rsi'}}}
        inventory = fixture_inventory()
        inventory['prototypes'][0]['id'] = proto
        records = {1: entity(1, '', 0, extra={'Map': {}, 'MapGrid': {}}),
                   2: entity(2, proto), 3: entity(3, proto, extra={'RandomSprite': {'selected': {'random': ['oak', None]}}}),
                   4: entity(4, proto, extra={'RandomSprite': {'selected': {'random': ['unknown', None]}}}),
                   5: dict(entity(5, proto), missingComponents=['RandomSprite']),
                   6: entity(6, proto, extra={'Sprite': {'state': 'custom'}})}
        def build(library, preview=None):
            return scene.build_scene({'maps': [1]}, records, inventory, library, defaults, scenery_preview=preview)
        preview = (42, 'source.yml')
        strict, seeded, reversed_models, incomplete = (build(models), build(models, preview),
                                                      build(models[::-1], preview), build(models[:1], preview))
        for data in (strict, incomplete):
            self.assertIsNone(next(e for e in data['instances'] if e['id'] == 2)['modelId'])
        self.assertEqual(seeded['instances'], reversed_models['instances'])
        by_id = {e['id']: e for e in seeded['instances']}
        self.assertEqual(by_id[2]['matchKind'], 'scenery-preview')
        self.assertEqual(by_id[3]['modelId'], 'Treeoak')
        self.assertEqual(by_id[3]['matchKind'], 'exact')
        for uid in (4, 5, 6):
            self.assertIsNone(by_id[uid]['modelId'])
        seeded['map']['path'] = 'source.yml'
        blob, report = export_region(seeded, models, [0, 0, 0], whole_scene=True)
        doc, _ = unpack(blob)
        node = next(n for n in doc['nodes'] if n.get('extras', {}).get('savedUid') == 2)
        self.assertEqual(node['extras']['sceneryPreviewSeed'], 42)
        self.assertEqual(report['seededSceneryPlacements'], {proto: 1})

    def test_scenery_pool_accepts_rooted_sprite_paths_and_rejects_malformed_inventories(self):
        from planet_outdoor_appearance import complete_scenery_variants

        source = {'id': 'CMUFloraTree', 'sprite': {'sprite': '/Textures/trees.rsi'},
                  'randomSpriteChoices': [{'random': {'oak': None}}]}
        model = {'referenceRsi': 'trees.rsi', 'randomSpriteLayer': 'random', 'referenceState': 'oak'}
        self.assertTrue(complete_scenery_variants(source, iter([model])))
        self.assertFalse(complete_scenery_variants(source, [dict(model, referenceRsi='other.rsi')]))
        for malformed in (None, 'random', {'random': {'oak': None}}):
            with self.subTest(choices=malformed):
                self.assertFalse(complete_scenery_variants(dict(source, randomSpriteChoices=malformed), [model]))

    def test_salvage_preview_requires_the_complete_matching_body_pool(self):
        from planet_outdoor_appearance import complete_scenery_variants, salvage_litter_variants

        rsi = 'CMU14/N14content/world.rsi'
        models = [dict(referencePrototype=f'DecorFloorBookPile{i}', sourcePrototypes=[f'DecorFloorBookPile{i}'],
                       referenceRsi=rsi, referenceState=f'bookpile_{i}') for i in range(1, 7)]
        proto = 'SalvageSpawnerBookpile'
        sprite = dict(sprite=rsi, layers=[dict(map=['body'])])
        source = dict(id=proto, sprite=sprite, randomSpriteChoices=[{'body': {m['referenceState']: '' for m in models}}])
        self.assertTrue(complete_scenery_variants(source, salvage_litter_variants(models)[proto].values()))
        for invalid in (models[:-1], [*models, models[0]],
                        [*models[:-1], dict(models[-1], referencePrototype='DecorFloorFood6')]):
            self.assertFalse(complete_scenery_variants(source, salvage_litter_variants(invalid)[proto].values()))
        self.assertFalse(complete_scenery_variants(dict(source, sprite=dict(sprite, layers=[])), models))

    def test_airlock_scene_normalizes_raw_layer_bounds_before_spacing_the_panel(self):
        from layered_airlocks import saved_parts

        part = {'label': 'leaf', 'min': '-.5, -.05, 0', 'max': '.5, .05, 2', 'surfaceAxis': 'XZ'}
        layer = {'frames': [{'parts': [part]}]}
        model = {'referenceRsi': 'door.rsi', 'airlockLayers': {'closed': layer, 'panel_open': layer}}
        defaults = {'Sprite': {'sprite': 'door.rsi', 'layers': [
            {'map': ['enum.DoorVisualLayers.Base']},
            {'map': ['enum.WiresVisualLayers.MaintenancePanel'], 'state': 'panel_open'}]}}
        parts = saved_parts({'doorState': 'Closed', 'referenceState': 'closed'}, model, defaults,
                            {'WiresPanel': {'open': True}})
        self.assertEqual(parts[0]['min'], [-.5, -.05, 0])
        self.assertAlmostEqual(parts[1]['max'][1], -.054)
        self.assertAlmostEqual(parts[2]['min'][1], .054)
        self.assertIsInstance(part['min'], str)

    def test_missing_draw_depth_registry_does_not_silently_hide_posters(self):
        from unittest.mock import patch
        import wall_paper

        wall_paper.draw_depths.cache_clear()
        with tempfile.TemporaryDirectory() as empty, patch.object(wall_paper, "ROOT", Path(empty)):
            with self.assertRaisesRegex(RuntimeError, "draw-depth definitions"):
                wall_paper.draw_depths()
        self.assertIn("WallTops", wall_paper.draw_depths())

    def test_stair_projection_requires_an_anchored_unit_grid_on_single_and_stacked_decks(self):
        from multiz import stack_scenes

        records = {1: entity(1, "", 0, extra={"Map": {}, "MapGrid": {}}),
                   2: entity(2), 3: entity(3), 4: entity(4, parent=5),
                   5: entity(5, "", parent=1, extra={"MapGrid": {"tileSize": 2}})}
        records[3]["components"]["Transform"]["anchored"] = False
        defaults = {"Chair": {"CMUZLevelHighGround": {"stick": True, "heightCurve": [0, 1]},
                              "Transform": {"anchored": True}}}
        model = {"id": "LooseModel", "status": "draft", "sourcePrototypes": ["Chair"], "parts": []}
        deck = scene.build_scene({"maps": [1]}, records, fixture_inventory(), [model], defaults)
        for view in (deck, stack_scenes([deck])):
            by_id = {row["id"]: row for row in view["instances"]}
            self.assertEqual(view["diagnostics"]["multiZStairs"], 1)
            self.assertEqual(by_id[2]["modelId"], "CMU3DTopologyStairsFlightStudyCloud")
            self.assertIn(by_id[2]["geometryKey"], view["geometryVariants"])
            self.assertEqual([by_id[i]["modelId"] for i in (3, 4)], ["LooseModel", "LooseModel"])

    def test_nested_parent_translation_rotation_and_prototype_defaults(self):
        records = {1: entity(1, "", 0, "10,20", 90), 2: entity(2, parent=1, pos="2,0", rotation="0.5 rad"),
                   3: entity(3, parent=2, pos="1,0", rotation=0)}
        transform = scene.WorldTransforms(records)
        x, y, yaw, root = transform.resolve(3)
        self.assertAlmostEqual(x, 10 - math.sin(.5))
        self.assertAlmostEqual(y, 22 + math.cos(.5))
        self.assertAlmostEqual(yaw, math.pi / 2 + .5)
        self.assertEqual(root, 1)
        records[4] = {"id": 4, "prototype": "DefaultOffset", "components": {"Transform": {"parent": 1}}, "componentTypes": []}
        transform = scene.WorldTransforms(records, {"DefaultOffset": {"Transform": {"pos": "3,0", "rot": 90}}})
        self.assertEqual(tuple(round(value, 6) for value in transform.resolve(4)[:2]), (10, 23))
        self.assertAlmostEqual(transform.resolve(4)[2], math.pi)

    def test_missing_parent_cycles_and_nonfinite_transforms_fail(self):
        records = {1: entity(1, parent=2), 2: entity(2, parent=1), 3: entity(3, parent=88),
                   4: entity(4, parent=0, pos="nan,0")}
        resolver = scene.WorldTransforms(records)
        with self.assertRaisesRegex(scene.TransformError, "cycle"):
            resolver.resolve(1)
        with self.assertRaisesRegex(scene.TransformError, "Missing transform parent"):
            resolver.resolve(3)
        with self.assertRaisesRegex(scene.TransformError, "finite"):
            resolver.resolve(4)

    def test_tile_decoder_is_little_endian_y_major_and_keeps_flags_variant(self):
        values = [(2, 1, 3, 4), (9, 5, 6, 7), (11, 8, 9, 10), (0, 0, 0, 0)]
        blob = b"".join(struct.pack("<iBBB", *value) for value in values)
        chunk = {"ind": "-1,2", "size": 2, "version": 7, "tiles": base64.b64encode(blob).decode()}
        tiles = scene.decode_chunk(chunk)
        self.assertEqual([(tile["x"], tile["y"], tile["palette"]) for tile in tiles],
                         [(-2, 4, 2), (-1, 4, 9), (-2, 5, 11), (-1, 5, 0)])
        self.assertEqual((tiles[1]["flags"], tiles[1]["variant"], tiles[1]["rotationMirroring"]), (5, 6, 7))
        with self.assertRaisesRegex(ValueError, "length"):
            scene.decode_chunk({**chunk, "tiles": base64.b64encode(blob[:-1]).decode()})

    def test_stream_reader_skips_unneeded_component_and_keeps_nested_data(self):
        text = ("meta:\n  format: 7\n  entityCount: 2\nmaps: [1]\ntilemap: {0: Space}\nentities:\n"
                '- proto: ""\n  entities:\n  - uid: 1\n    components:\n    - type: Map\n'
                "    - type: Transform\n- proto: Chair\n  entities:\n  - uid: 2\n    components:\n"
                "    - type: Irrelevant\n      deep: {do: not_read}\n    - type: Transform\n"
                "      parent: 1\n      pos: 2,3\n    - type: ContainerContainer\n      containers:\n"
                "        slot: !type:ContainerSlot\n          ent: 8\n          showEnts: false\n...\n")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "map.yml"
            path.write_text(text, encoding="utf-8")
            header, records = scene.read_map(path)
        self.assertEqual(header["maps"], [1])
        self.assertEqual(records[2]["components"]["Transform"]["pos"], "2,3")
        self.assertNotIn("Irrelevant", records[2]["components"])
        self.assertIn("Irrelevant", records[2]["componentTypes"])
        self.assertEqual(scene.hidden_container_entities(records), {8})

    def test_map_reader_applies_one_rename_and_removes_deleted_entity_subtrees(self):
        saved = """meta:
  format: 7
entities:
- proto: OldHull
  entities:
  - uid: 1
- proto: Obsolete
  entities:
  - uid: 2
- proto: Child
  entities:
  - uid: 3
    components:
    - type: Transform
      parent: 2
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "map.yml"
            path.write_text(saved, encoding="utf-8")
            _, records = scene.read_map(path, {"OldHull": "Hull", "Hull": "Other", "Obsolete": None})
        self.assertEqual(set(records), {1})
        self.assertEqual((records[1]["savedPrototype"], records[1]["prototype"]), ("OldHull", "Hull"))

    def test_export_filters_helpers_containers_orphans_and_regions(self):
        records = {1: entity(1, "", 0, extra={"Map": {}}), 2: entity(2, pos="4,5"),
                   3: entity(3, "Marker"), 4: entity(4, parent=0),
                   5: entity(5, extra={"ContainerContainer": {"containers": {"slot": {"ent": 6}}}}),
                   6: entity(6, parent=5), 7: entity(7, parent=6), 8: entity(8, pos="90,90")}
        header = {"maps": [1], "tilemap": {}, "meta": {"entityCount": 8}}
        result = scene.build_scene(header, records, fixture_inventory(), [], region=(-1, -1, 10, 10))
        self.assertEqual([instance["id"] for instance in result["instances"]], [2, 5])
        excluded = result["diagnostics"]["excluded"]
        self.assertEqual(excluded["hidden_container"], 2)
        self.assertEqual(excluded["nullspace_or_orphan"], 1)
        self.assertEqual(excluded["helper"], 1)
        self.assertEqual(excluded["outside_region"], 1)

    def test_standalone_grid_exports_its_children_and_excludes_other_orphans(self):
        records = {1: entity(1, "", 0, extra={"MapGrid": {}}), 2: entity(2, parent=1),
                   3: entity(3, parent=0)}
        header = {"meta": {"category": "Grid"}, "maps": [], "grids": [1], "orphans": [1, 3], "tilemap": {}}
        result = scene.build_scene(header, records, fixture_inventory(), [])
        self.assertEqual([instance["id"] for instance in result["instances"]], [2])
        self.assertEqual(result["diagnostics"]["excluded"]["nullspace_or_orphan"], 1)

    def test_rotated_grid_tiles_keep_correct_origin_and_space_is_omitted(self):
        blob = b"".join(struct.pack("<iBBB", tile, 0, 0, 0) for tile in [1, 0, 0, 0])
        grid = {"chunks": {"0,0": {"ind": "0,0", "size": 2, "version": 7,
                                     "tiles": base64.b64encode(blob).decode()}}}
        records = {1: entity(1, "", 0, "10,20", 90, {"Map": {}, "MapGrid": grid})}
        inventory = fixture_inventory()
        inventory["mapTileMigrations"] = {"OldFloor": "Floor"}
        result = scene.build_scene({"maps": [1], "tilemap": {0: "Space", 1: "OldFloor"}}, records, inventory, [])
        self.assertEqual(result["tilePalette"]["1"]["savedPrototype"], "OldFloor")
        self.assertEqual(result["tilePalette"]["1"]["prototype"], "Floor")
        self.assertEqual(len(result["tiles"]), 1)
        self.assertEqual((result["tiles"][0]["x"], result["tiles"][0]["y"]), (10, 20))
        self.assertAlmostEqual(result["tiles"][0]["yaw"], math.pi / 2)
        self.assertEqual(result["map"]["bounds"], [9, 20, 10, 21])

    def test_generated_scene_contract_feeds_region_glb_exporter(self):
        import export_scene

        blob = struct.pack("<iBBB", 1, 0, 1, 0)
        grid = {"chunks": {"0,0": {"ind": "0,0", "size": 1, "version": 7,
                                     "tiles": base64.b64encode(blob).decode()}}}
        records = {1: entity(1, "", 0, "10,20", 90, {"Map": {}, "MapGrid": grid}),
                   2: entity(2, pos="2,0")}
        model = {"id": "ChairModel", "label": "Test chair", "status": "draft", "sourcePrototypes": ["Chair"],
                 "parts": [{"min": [-.2, -.2, 0], "max": [.2, .2, .5], "color": "#FF0000", "label": "seat"}]}
        exported = scene.build_scene({"maps": [1], "tilemap": {1: "Floor"}}, records, fixture_inventory(), [model])
        exported["map"]["path"] = "synthetic-map.yml"
        exported["tilePalette"]["1"].update({"color": "#0000FF", "variantColors": ["#0000FF", "#00FF00"]})
        glb, report = export_scene.export_region(exported, [model], [10, 21, 0], radius=4)
        self.assertEqual((report["exportedEntities"], report["floorTiles"]), (1, 1))
        json_length = struct.unpack_from("<I", glb, 12)[0]
        document = json.loads(glb[20:20 + json_length])
        root = document["nodes"][document["scenes"][0]["nodes"][0]]
        self.assertEqual(root["translation"], [10, 0, -22])
        self.assertEqual(root["extras"]["savedUid"], 2)
        colors = [material["pbrMetallicRoughness"]["baseColorFactor"] for material in document["materials"]]
        self.assertIn([0, 1, 0, 1], colors)

if __name__ == "__main__":
    unittest.main()
