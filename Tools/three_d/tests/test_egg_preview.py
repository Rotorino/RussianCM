"""Keep saved egg appearance and seed-only preview selection separate."""
import unittest

from scene import random_sprite_index, resolve_random_sprite, scenery_preview_pools


class EggAppearanceTest(unittest.TestCase):
    layer = 'enum.DamageStateVisualLayers.Base'
    sheet = 'Objects/Consumable/Food/egg.rsi'

    def setUp(self):
        self.sprite = dict(sprite=self.sheet, layers=[dict(state='icon', map=[self.layer])])
        self.defaults = {'FoodEgg': dict(Sprite=self.sprite, RandomSprite=dict(
            available=[{self.layer: {'icon': '', 'white': ''}}]))}
        self.models = [dict(id='CMU3DFoodEgg' + name + 'ExtraCloud', referenceRsi='/Textures/' + self.sheet,
                            referencePrototype='FoodEgg', referenceState=state, randomSpriteLayer=self.layer,
                            randomSpritePrototypes=['FoodEgg']) for name, state in [('Cream', 'icon'), ('White', 'white')]]
        self.variants = random_sprite_index(self.models)

    def test_only_complete_choices_have_preview(self):
        self.assertEqual(scenery_preview_pools(self.defaults, self.variants),
                         {'FoodEgg': [(self.layer, 'icon'), (self.layer, 'white')]})
        self.assertFalse(scenery_preview_pools(self.defaults, random_sprite_index(self.models[:1])))
        self.sprite['layers'][0]['map'] = ['different']
        self.assertFalse(scenery_preview_pools(self.defaults, self.variants))

    def test_changed_tint_and_source_state(self):
        values = self.defaults['FoodEgg']['RandomSprite']['available'][0][self.layer]
        for extra in ({'white': '#445566'}, {'green': ''}):
            values.update(extra)
            self.assertFalse(scenery_preview_pools(self.defaults, self.variants))
            values.clear()
            values.update(icon='', white='')

    def test_strict_selection_requires_a_saved_choice(self):
        for state, mid in [(None, None), ('unknown', None), ('icon', self.models[0]['id']),
                           ('white', self.models[1]['id'])]:
            instance = dict(prototype='FoodEgg', modelId='CMU3DMapStationFoodFoodEgg')
            selection = {self.layer: [state, None]} if state else None
            self.assertEqual(resolve_random_sprite(instance, selection, self.variants['FoodEgg']), mid is not None)
            self.assertEqual(instance['modelId'], mid)
