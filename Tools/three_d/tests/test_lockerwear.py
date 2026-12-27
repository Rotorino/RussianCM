"""Dropped apparel and source lamp regressions."""
import unittest

from author_map_lockerwear import LAMP, LIGHT, MODEL, SPRITES
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class LockerWearTest(unittest.TestCase):
    def test_exact_and_layered(self):
        models = {m['referencePrototype']: m for m in load_yaml(MODEL.read_bytes())}
        self.assertEqual(set(models), set(SPRITES))
        for owner, model in models.items():
            self.assertEqual(model['sourcePrototypes'], [owner])
            state = 'webbing' if owner == 'CMWebbingBlack' else 'icon'
            sprite = dict(sprite=SPRITES[owner], state=state)
            source = dict(Sprite=sprite)
            if owner in LAMP:
                sprite['layers'] = [dict(state='icon'), dict(sprite=LIGHT, state='lamp-off'),
                                    dict(sprite=LIGHT, state='lamp-on', visible=False, map=['light'])]
                source['ToggleableVisuals'] = dict(spriteLayer='light')
                self.assertEqual(model['spriteStates']['lamp-on']['delays'], [.7, .4, .2, .4])
                # Runtime charge controls the visible layer on activated suits.
                self.assertIsNone(saved_pose(model, source, dict(HandheldLight=dict(activated=True)), normalize_tint)[0])
                self.assertIsNone(saved_pose(model, source, dict(Sprite=dict(layers=[dict(state=state)])),
                                             normalize_tint)[0])
            self.assertEqual(saved_pose(model, source, {}, normalize_tint), (state, None))

    def test_centered_webbing_above_tilted_shell(self):
        from sheet_pile_placement import LOCKER_WEAR, fit_piles
        models = {m['id']: m for path in [MODEL, MODEL.with_name('garrison_equipment_cloud.yml')]
                  for m in load_yaml(path.read_bytes())}
        helmet = 'CMU3DRiotHelmetCloud'
        items = [dict(id=i, prototype=owner, modelId=model, matchKind='exact', position=[.5, .5, 0], yaw=0)
                 for i, (owner, model) in enumerate([('ArmorHelmetRiot', helmet),
                                                    ('CMWebbingBlack', 'CMU3DMapLockerWearCMWebbingBlack')])]
        records = {e['id']: dict(prototype=e['prototype'], components=dict(Transform=dict(parent=3))) for e in items}
        defaults = {e['prototype']: dict(Sprite=dict(drawdepth=1)) for e in items}
        fit_piles(items, models, {}, records, defaults, LOCKER_WEAR, LOCKER_WEAR | {helmet}, set(),
                  supports_first=True)
        self.assertAlmostEqual(items[1]['renderOffset'][2], .30983, places=4)
