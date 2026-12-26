"""Hydroponic bottles retain their stock dropped states after initialization."""
import unittest
from pathlib import Path

from author_map_sprays import MODEL
from inventory import component_map, load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose, saved_pose


class HydroponicSprayTest(unittest.TestCase):
    def test_stock_states_and_editor_offsets(self):
        path = Path('Resources/Prototypes/Entities/Objects/Specific/Hydroponics/sprays.yml')
        entries = {p['id']: component_map(p) for p in load_yaml(path.read_bytes()) if p['type'] == 'entity'}
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(models), 2)
        for model in models:
            owner, = model['sourcePrototypes']
            sprite = entries[owner]['Sprite']
            defaults = dict(Sprite=sprite)
            self.assertEqual(saved_pose(model, defaults, {}, normalize_tint), (sprite['state'], None))
            if owner != 'PlantBGoneSpray':
                continue
            for offset in ('-0.09375,0.40625', '-0.09375,0.375', '-0.21875,0.0625'):
                item = dict(prototype=owner, modelId=model['id'], matchKind='exact', position=[0,0,0], yaw=0)
                saved = dict(Sprite=dict(type='Sprite', offset=offset))
                self.assertTrue(resolve_scene_pose(item, model, defaults, saved, normalize_tint))
                self.assertEqual(item['initializedSpriteOffset'], [0,0])
                saved['Sprite']['state'] = 'weedspray'
                self.assertFalse(resolve_scene_pose(dict(item), model, defaults, saved, normalize_tint))

    def test_rack_layout_is_grid_local(self):
        from sheet_pile_placement import separate_sprays
        bottle = 'CMU3DMapGardenPlantBGoneSpray'
        def item(uid, model, x=.5, y=.5):
            return dict(id=uid, modelId=model, matchKind='exact', position=[x,y,0], yaw=0)
        rack = item(1, 'CMU3DStorageRack')
        pumps = [item(i + 2, bottle, x, y) for i, (x, y) in enumerate(
            [(.405, .328), (.47, .444), (.447, .606), (.646, .675)])]
        box = item(6, 'CMU3DRMCBoxFlashlights')
        group = [rack, *pumps, box]
        records = {e['id']: dict(components=dict(Transform=dict(parent=3))) for e in group}
        records[6]['components']['Transform']['parent'] = 4
        separate_sprays(group, records, {bottle})
        row = sorted((e['position'][0] + e['renderOffset'][0], e['position'][1] + e['renderOffset'][1])
                     for e in pumps)
        self.assertGreater(row[0][0] - 5/32, .018)
        self.assertTrue(all(y > .58 for x, y in row))
        self.assertTrue(all(b[0] - a[0] > 7/32 for a, b in zip(row, row[1:])))
        for e in pumps:
            e.pop('renderOffset')
        records[6]['components']['Transform']['parent'] = 3
        separate_sprays(group, records, {bottle})
        self.assertTrue(all(e['position'][1] + e['renderOffset'][1] < .56 for e in pumps))
