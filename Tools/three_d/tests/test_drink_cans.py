"""Original can opening layers and saved tabletop rows."""
import unittest

from author_map_station_drink_cans import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sheet_pile_placement import separate_can_rows
from sprite_states import resolve_scene_pose


class DrinkCanTest(unittest.TestCase):
    def test_openable(self):
        models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        for owner,(rsi,states) in OWNERS.items():
            key = 'enum.OpenableVisuals.Layer'
            rules = {'true':{'state':'icon_open'},'false':{'state':'icon'}}
            defaults = dict(Sprite=dict(sprite=rsi, state='icon', layers=[dict(state='icon',map=[key])]),
                            Openable={}, Appearance={},
                            GenericVisualizer=dict(visuals={'enum.OpenableVisuals.Opened':{key:rules}}))
            for opened in (False,True):
                instance = dict(prototype=owner, matchKind='exact', yaw=.1)
                saved = dict(Openable=dict(opened=opened))
                self.assertTrue(resolve_scene_pose(instance, models[owner], defaults, saved, normalize_tint))
                self.assertEqual(instance['spriteState'],states[int(opened)])
            rules['true']['state'] = 'other'
            self.assertFalse(resolve_scene_pose(instance, models[owner], defaults, saved, normalize_tint))

    def test_rack_rows(self):
        model = 'CMU3DMapDrinkCanDrinkGrapeCan'
        points = [(6.302,-24.349),(6.531,-24.360),(6.792,-24.370),
                  (6.771,-24.631),(6.573,-24.631),(6.302,-24.641)]
        items = [dict(id=i, prototype='DrinkGrapeCan', position=[x,y,0], yaw=0, modelId=model,
                      renderOffset=[0,0,.95]) for i,(x,y) in enumerate(points)]
        rack = dict(id=20, position=[6.5,-24.5,0], modelId='CMU3DStorageRack')
        records = {v['id']:dict(components={'Transform':{'parent':2}}) for v in [*items,rack]}
        separate_can_rows([*items,rack],records,{model})
        for i,v in enumerate(items):
            dx,dy,h = v['renderOffset']
            self.assertEqual(h,.95)
            self.assertEqual(v['position'][:2], list(points[i]))
            self.assertAlmostEqual(points[i][1]+dy, -24.5 + (.126 if i<3 else -.126))
            self.assertAlmostEqual(points[i][0]+dx, 6.5 + (-1,0,1,1,0,-1)[i]*.28325)
