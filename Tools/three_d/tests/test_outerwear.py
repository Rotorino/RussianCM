"""Exercise the dropped garment layers independently of equipped clothing."""
import unittest

from author_map_outerwear import MODEL, SPRITES, LAMP, LIGHT, FOLDS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class OuterwearTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']: m for m in load_yaml(MODEL.read_bytes())}

    def check_pose(self, owner, defaults, saved, expected):
        item = dict(prototype=owner, matchKind='exact', yaw=0 if owner in LAMP else .4)
        ok = resolve_scene_pose(item, self.models[owner], defaults, saved, normalize_tint)
        if expected is None:
            self.assertFalse(ok, owner)
        else:
            self.assertTrue(ok, (owner, item))
            self.assertEqual(item['spriteState'], expected)

    def test_exact_item_states(self):
        self.assertEqual(set(self.models), set(SPRITES))
        for owner, model in self.models.items():
            self.assertEqual(model['sourcePrototypes'], [owner])
            self.assertEqual(model['placement'], 'surface')
            self.assertTrue(model['useEntityRotation'])
            self.assertEqual(min(float(p['min'].split(',')[2]) for p in model['parts']), 0)
            if owner not in LAMP and owner not in FOLDS:
                defaults = dict(Sprite=dict(sprite=SPRITES[owner], state='icon'))
                if owner == 'CMCoatCOBomber':
                    defaults.update(FoldableClothing=dict(foldedEquippedPrefix='jacket'))
                    self.check_pose(owner, defaults, dict(Foldable=dict(folded=True)), 'icon')
                self.check_pose(owner, defaults, {}, 'icon')

    def test_lamp_art_and_overrides(self):
        for owner in LAMP:
            layers = [dict(state='icon'), dict(sprite=LIGHT, state='lamp-off'),
                      dict(sprite=LIGHT, state='lamp-on', visible=False, map=['light'])]
            defaults = dict(Sprite=dict(sprite=SPRITES[owner], layers=layers),
                            ToggleableVisuals=dict(spriteLayer='light'))
            self.check_pose(owner, defaults, {}, 'icon')
            self.assertIn('lamp-on', self.models[owner]['spriteStates'])
            self.check_pose(owner, defaults, dict(ToggleableVisuals=dict(spriteLayer='other')), None)
            layers[1]['state'] = 'lamp-on'
            self.check_pose(owner, defaults, {}, None)

    def test_both_fold_layers(self):
        visuals = {'enum.FoldedVisuals.State': {
            'foldedLayer': {'true': {'visible': True}, 'false': {'visible': False}},
            'unfoldedLayer': {'true': {'visible': False}, 'false': {'visible': True}}}}
        for owner, state in FOLDS.items():
            layers = [dict(state='icon', map=['unfoldedLayer']),
                      dict(state=state, map=['foldedLayer'], visible=False)]
            defaults = dict(Sprite=dict(sprite=SPRITES[owner], layers=layers),
                            Foldable={}, GenericVisualizer=dict(visuals=visuals))
            for folded in (True, False):
                self.check_pose(owner, defaults, dict(Foldable=dict(folded=folded)), state if folded else 'icon')
            self.check_pose(owner, defaults, dict(GenericVisualizer={}), None)


    def test_coats_use_inherited_fold_visuals(self):
        import build_models as bm
        from inventory import component_map

        path = bm.ROOT / 'Resources/Prototypes/Entities/Objects/base_foldable.yml'
        proto = next(row for row in load_yaml(path.read_bytes()) if row.get('id') == 'BaseFoldable')
        for owner, state in FOLDS.items():
            layers = [dict(state='icon', map=['unfoldedLayer']),
                      dict(state=state, map=['foldedLayer'], visible=False)]
            defaults = component_map(proto)
            defaults['Sprite'] = dict(sprite=SPRITES[owner], layers=layers)
            for folded in (True, False):
                self.check_pose(owner, defaults, dict(Foldable=dict(folded=folded)), state if folded else 'icon')
            self.check_pose(owner, defaults, dict(Sprite={}), None)
            self.check_pose(owner, defaults, dict(Foldable=dict(folded=1)), None)
            layers[1]['state'] = 'invalid'
            self.check_pose(owner, defaults, {}, None)
            layers[1]['state'] = state
            defaults['GenericVisualizer'] = dict(visuals={'enum.FoldedVisuals.State': {}})
            self.check_pose(owner, defaults, {}, None)

    def test_tartarus_gown_clears_cup_base_without_leaving_counter(self):
        from sheet_pile_placement import clear_media_edges

        gown = self.models['ClothingOuterHospitalGown']
        drinks = load_yaml(MODEL.with_name('cmu_map_stationdrinks.yml').read_bytes())
        cup = next(m for m in drinks if m['id'] == 'CMU3DMapStationDrinkDrinkTeacup')
        library = {m['id']: m for m in (cup, gown)}
        items = [dict(id=6897, modelId=gown['id'], matchKind='exact',
                      position=[-12.596675, -6.362584, 0], yaw=0),
                 dict(id=7049, modelId=cup['id'], matchKind='exact',
                      position=[-12.32243, -6.5734687, 0], yaw=0)]
        records = {e['id']: dict(components=dict(Transform=dict(parent=1))) for e in items}
        clear_media_edges(items, library, {}, records, {gown['id']}, {cup['id']})
        dx, dy, dz = items[0]['renderOffset']
        self.assertAlmostEqual(dx, -.009005)
        self.assertEqual((dy, dz), (0, 0))
        self.assertNotIn('renderOffset', items[1])
