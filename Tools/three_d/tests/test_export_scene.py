import importlib.util
import math
import struct
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image

from test_models import sample, unpack

SPEC = importlib.util.spec_from_file_location("export_scene", Path(__file__).parents[1] / "export_scene.py")
exporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)

class SceneExportTests(unittest.TestCase):

    def test_foam_export_accepts_explicit_default_box_and_rejects_modified_shape(self):
        from foam_wall_states import EDGES, TINT
        model = sample()
        model['foamAppearance'] = {
            'baseParts': model['parts'], 'edgeParts': {edge: {'parts': []} for edge in EDGES}}
        scene = self.scene()
        first = dict(scene['instances'][0], foamPose={'edgeMask': 0, 'spriteTint': TINT},
                     geometryKey='saved-foam')
        scene['instances'] = [first, dict(first, id=2, geometryKey='changed-foam')]
        scene['geometryVariants'] = {
            'saved-foam': [dict(p, shape='Box', yaw=0.0, pitch=0) for p in model['parts']],
            'changed-foam': [dict(p, shape='Ellipsoid') for p in model['parts']]}
        for whole_scene in (False, True):
            with self.subTest(whole_scene=whole_scene):
                _, report = exporter.export_region(scene, [model], [10, 20, 0], floors=False,
                                                   whole_scene=whole_scene)
                self.assertEqual((report['exportedEntities'], report['omittedEntities']), (1, 1))

    def test_yaml_string_variant_bounds_export_as_numeric_geometry_without_mutation(self):
        scene = self.scene()
        scene['instances'][0]['geometryKey'] = 'TestModel:fit'
        part = {'min': '-0.125, -0.5, 0.25', 'max': '0.375, 0.5, 2.75',
                'color': '#FFFFFF', 'label': 'fitted panel'}
        scene['geometryVariants'] = {'TestModel:fit': [part]}
        blob, report = exporter.export_region(scene, [sample()], [10, 20, 0], floors=False)
        document, _ = unpack(blob)
        self.assertEqual(report['solidParts'], 1)
        self.assertEqual(document['nodes'][1]['translation'], [.125, 1.5, 0])
        self.assertEqual(document['nodes'][1]['scale'], [.5, 2.5, 1])
        self.assertEqual(part['min'], '-0.125, -0.5, 0.25')
        self.assertEqual(part['max'], '0.375, 0.5, 2.75')

    def scene(self):
        return {"map": {"path": "test.yml"}, "instances": [
            {"id": 1, "prototype": "Chair", "position": [10, 20, 0], "yaw": math.pi / 2,
             "modelId": "TestModel", "matchKind": "exact"},
            {"id": 2, "prototype": "FancyChair", "position": [11, 20, 0], "yaw": 0,
             "modelId": "TestModel", "matchKind": "inherited"},
            {"id": 3, "prototype": "Chair", "position": [10, 20, 1], "yaw": 0,
             "modelId": "TestModel", "matchKind": "exact"}], "tiles": [], "tilePalette": {}}

    def test_hierarchy_rotation_and_plane_selection_survive_glb_export(self):
        blob, report = exporter.export_region(self.scene(), [sample()], [10, 20, 0], floors=False)
        document, _ = unpack(blob)
        entity = document["nodes"][0]
        self.assertEqual(entity["translation"], [10, 0, -20])
        self.assertAlmostEqual(entity["rotation"][1], math.sqrt(.5))
        self.assertAlmostEqual(entity["rotation"][3], math.sqrt(.5))
        self.assertEqual(entity["children"], [1, 2])
        self.assertEqual(document["nodes"][1]["translation"], [1, 3, -1])
        self.assertEqual(report["exportedEntities"], 1)
        self.assertEqual(report["omittedEntities"], 1)

    def test_inherited_candidates_are_opt_in_and_meshes_are_shared(self):
        blob, report = exporter.export_region(self.scene(), [sample()], [10, 20, 0], inherited=True)
        document, _ = unpack(blob)
        self.assertEqual(report["exportedEntities"], 2)
        self.assertEqual(len(document["meshes"]), 2)
        self.assertEqual(document["nodes"][1]["mesh"], document["nodes"][4]["mesh"])
        self.assertEqual(document["nodes"][3]["extras"]["matchKind"], "inherited")
        self.assertEqual(document["nodes"][3]["extras"]["status"], "draft")

    def test_whole_scene_explains_missing_random_appearances_by_source_type(self):
        from scene import resolve_random_sprite

        scene = self.scene()
        for uid, choice in ((4, None), (5, None), (6, {'leaves': ['unknown', None]})):
            tree = dict(scene['instances'][0], id=uid, prototype='Tree')
            resolve_random_sprite(tree, choice, {('leaves', 'green'): {'id': 'GreenTree'}})
            scene['instances'].append(tree)
        _, report = exporter.export_region(scene, [sample()], [10, 20, 0], whole_scene=True)
        row = next(row for row in report['omissions'] if row['prototype'] == 'Tree')
        self.assertEqual(row['reason'], 'unsupported saved appearance')
        self.assertEqual(row['placements'], 3)
        self.assertEqual(row['details'], {'Random sprite selection is not saved': 2, 'Random sprite state has no model': 1})

    def test_stacked_export_preserves_deck_heights_and_repeated_saved_ids(self):
        from multiz import stack_scenes

        def deck(level):
            entity = dict(self.scene()['instances'][0], position=[10, 20, level])
            return {'map': {'level': level, 'path': f'deck{level}.yml', 'bounds': [9, 19, 11, 21],
                            'defaultFocus': [10, 20, level]}, 'instances': [entity],
                    'tiles': [{'x': 10, 'y': 20, 'z': level, 'grid': 1, 'palette': 1}],
                    'tilePalette': {'1': {'color': '#00FF00'}}}

        scene = stack_scenes([deck(-1), deck(0)], default_level=-1)
        center = exporter.default_export_center(scene)
        self.assertEqual(center, [10, 20, -3])
        blob, report = exporter.export_region(scene, [sample()], center)
        self.assertEqual((report['exportedEntities'], report['floorTiles']), (1, 1))
        blob, report = exporter.export_region(scene, [sample()], center, all_levels=True)
        document, _ = unpack(blob)
        self.assertEqual((report['exportedEntities'], report['floorTiles']), (2, 2))
        self.assertEqual(report['exportedLevels'], [-1, 0])
        groups = [document['nodes'][i] for i in document['scenes'][0]['nodes']]
        for level, group in zip((-1, 0), groups, strict=True):
            self.assertEqual(group['extras']['sourceMap'], f'deck{level}.yml')
            entity, slab = (document['nodes'][i] for i in group['children'])
            self.assertEqual(entity['extras']['savedUid'], 1)
            self.assertEqual(entity['translation'][1], level * 3)
            self.assertEqual(slab['translation'][1], level * 3)

    def test_whole_scene_shares_placed_meshes_across_decks_and_keeps_part_transforms(self):
        model = sample()
        model['parts'][0].update(yaw=90, shape='WedgeY')
        model['parts'][1]['pitch'] = 30
        scene = self.scene()
        scene['map']['levels'] = [{'z': 0, 'height': 0}, {'z': 1, 'height': 3}]
        scene['instances'][2].update(position=[-150, 90, 3], level=1)
        with patch.object(exporter, 'MAX_PARTS', 2):
            blob, report = exporter.export_region(scene, [model], [10, 20, 0], whole_scene=True)
        doc, binary = unpack(blob)
        self.assertEqual((report['exportedEntities'], report['omittedEntities'], report['solidParts']), (2, 1, 4))
        self.assertEqual(report['sharedMeshes'], 1)
        self.assertEqual(report['omissions'], [{'level': 0, 'prototype': 'FancyChair',
                                                'reason': 'inherited candidate', 'placements': 1}])
        self.assertEqual(report['exportedLevels'], [0, 1])
        first, second = doc['nodes'][:2]
        self.assertEqual(first['mesh'], second['mesh'])
        self.assertEqual(second['translation'], [-150, 3, -90])
        wedge, glass = doc['meshes'][first['mesh']]['primitives']
        points = doc['accessors'][wedge['attributes']['POSITION']]
        np.testing.assert_allclose(points['min'], [-2, 0, -3])
        np.testing.assert_allclose(points['max'], [4, 6, 1])
        self.assertEqual(doc['materials'][glass['material']]['alphaMode'], 'BLEND')

        def read(index, dtype, width):
            accessor = doc['accessors'][index]
            view = doc['bufferViews'][accessor['bufferView']]
            return np.frombuffer(binary, dtype, accessor['count'] * width, view['byteOffset']).reshape(-1, width)
        for primitive in (wedge, glass):
            vertices = read(primitive['attributes']['POSITION'], '<f4', 3)
            normals = read(primitive['attributes']['NORMAL'], '<f4', 3)
            np.testing.assert_allclose(np.linalg.norm(normals, axis=1), 1, atol=1e-6)
            for a, b, c in read(primitive['indices'], '<u2', 1).reshape(-1, 3):
                self.assertAlmostEqual(np.dot(vertices[b]-vertices[a], normals[a]), 0, places=5)
                self.assertAlmostEqual(np.dot(vertices[c]-vertices[a], normals[a]), 0, places=5)

    def test_existing_unlabelled_stair_geometry_exports(self):
        from multiz import stair_parts
        scene = self.scene()
        scene['instances'][0]['geometryKey'] = 'z-stair:-1:132'
        flight = stair_parts([0, 1], 0)
        scene['geometryVariants'] = {'z-stair:-1:132': flight}
        blob, _ = exporter.export_region(scene, [sample()], [10, 20, 0])
        doc, _ = unpack(blob)
        self.assertEqual(len(doc['nodes'][0]['children']), len(flight))
        self.assertTrue(all(doc['nodes'][i]['name'] for i in doc['nodes'][0]['children']))

    def test_invalid_or_empty_regions_are_reported(self):
        for center, radius in (([10, 20, 0], 0), ([math.nan, 0, 0], 10), ([100, 100, 0], 1)):
            with self.assertRaises(ValueError):
                exporter.export_region(self.scene(), [sample()], center, radius)

    def test_marked_floor_embeds_source_pixels_with_clipped_rotated_uvs(self):
        sprite = '/Textures/_RMC14/Tiles/corsat/arrow_north.png'
        scene = {"map": {"path": "test.yml"}, "instances": [], "tilePalette": {
            "1": {"sprite": sprite, "allowRotationMirror": True, "color": "#3B382F"}},
            "tiles": [{"x": 0, "y": 0, "z": 0, "palette": 1, "rotationMirroring": 5,
                       "floorFragments": [[.25, .5, 1, 1]]}]}
        blob, _ = exporter.export_region(scene, [], [.5, .5, 0])
        doc, binary = unpack(blob)
        image_view = doc['bufferViews'][doc['images'][0]['bufferView']]
        start = image_view['byteOffset']
        with Image.open(BytesIO(binary[start:start + image_view['byteLength']])) as embedded:
            with Image.open(exporter.resource_path(exporter.ROOT.parents[1], sprite)) as original:
                self.assertEqual(embedded.convert('RGBA').tobytes(), original.convert('RGBA').tobytes())
        side, top = doc['meshes'][doc['nodes'][1]['mesh']]['primitives']
        self.assertNotIn('TEXCOORD_0', side['attributes'])
        self.assertEqual(doc['accessors'][top['indices']]['count'], 6)
        view = doc['bufferViews'][doc['accessors'][top['attributes']['TEXCOORD_0']]['bufferView']]
        uvs = set(struct.iter_unpack('<2f', binary[view['byteOffset']:view['byteOffset']+view['byteLength']]))
        # For mirror + one turn (u,v) becomes (1-v,1-u).
        self.assertEqual(uvs, {(.5, 0), (1, 0), (.5, .75), (1, .75)})

    def test_lattice_openings_continue_through_slab(self):
        sprite = '/Textures/CMU14/Tiles/multizgrates/solidgrate5.png'
        scene = {"map": {"path": "lattice.yml"}, "instances": [],
                 "tiles": [{"x": 0, "y": 0, "z": 0, "palette": 1}],
                 "tilePalette": {"1": {"sprite": sprite, "color": "#FF0000"}}}
        doc, binary = unpack(exporter.export_region(scene, [], [.5, .5, 0])[0])
        side, top = doc['meshes'][doc['nodes'][1]['mesh']]['primitives']
        self.assertEqual(side['attributes']['TEXCOORD_0'], top['attributes']['TEXCOORD_0'])
        paint = doc['materials'][side['material']]
        self.assertIn(paint['alphaMode'], ('MASK', 'BLEND'))
        surface = paint['pbrMetallicRoughness']
        self.assertEqual(surface['baseColorFactor'], [1, 0, 0, 1])
        image = doc['textures'][surface['baseColorTexture']['index']]['source']
        view = doc['bufferViews'][doc['images'][image]['bufferView']]
        data = binary[view['byteOffset']:view['byteOffset'] + view['byteLength']]
        with Image.open(BytesIO(data)) as mask, Image.open(exporter.resource_path(exporter.ROOT.parents[1], sprite)) as source:
            alpha = source.convert('RGBA').getchannel('A')
            self.assertEqual(alpha.getextrema(), (0, 255))
            self.assertEqual(mask.getchannel('A').tobytes(), alpha.tobytes())
            self.assertEqual(mask.convert('RGB').getextrema(), ((255, 255),) * 3)

    def test_rotated_tile_uses_its_center_for_selection_and_actual_palette_color(self):
        scene = {"map": {"path": "test.yml"}, "instances": [],
                 "tiles": [{"x": 2, "y": 2, "z": 0, "yaw": math.pi, "palette": 1}],
                 "tilePalette": {"1": {"color": "#00FF00"}}}
        blob, report = exporter.export_region(scene, [], [1.5, 1.5, 0], radius=.1)
        document, _ = unpack(blob)
        self.assertEqual(report["floorTiles"], 1)
        self.assertEqual(document["nodes"][0]["translation"], [2, 0, -2])
        self.assertEqual(document["nodes"][1]["translation"], [.5, -.04, -.5])
        self.assertEqual(document["materials"][0]["pbrMetallicRoughness"]["baseColorFactor"], [0, 1, 0, 1])

    def test_floor_variants_keep_their_sampled_colors(self):
        scene = {"map": {"path": "test.yml"}, "instances": [],
                 "tiles": [{"x": i, "y": 0, "z": 0, "palette": 1, "variant": i} for i in range(2)],
                 "tilePalette": {"1": {"color": "#FF0000", "variantColors": ["#FF0000", "#00FF00"]}}}
        blob, _ = exporter.export_region(scene, [], [1, 0, 0])
        document, _ = unpack(blob)
        colors = [material["pbrMetallicRoughness"]["baseColorFactor"] for material in document["materials"]]
        self.assertEqual(colors, [[1, 0, 0, 1], [0, 1, 0, 1]])
        self.assertNotEqual(document["nodes"][1]["mesh"], document["nodes"][3]["mesh"])

if __name__ == "__main__":
    unittest.main()
