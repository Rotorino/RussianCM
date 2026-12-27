# CMU14 - Hunter rack lanterns begin lit only with their original MapInit owner.
import copy
import unittest

from sprite_states import saved_pose


class HunterLanternTest(unittest.TestCase):
    def setUp(self):
        source = 'CMU14/HunterShip/obj/items/lighting.rsi'
        self.model = dict(id='CMU3DHunterShelfSupplyRMCFlashlightLanternYautjaSouth',
                          referenceRsi=source, referenceState='yautja',
                          referenceDirection=0, sourcePinnedFacing=True, sourceDirections=1,
                          sourceSpriteOffset='0,0', spriteStates={'yautja': {}, 'yautja-on': {}})
        self.defaults = dict(Sprite=dict(sprite=source, noRot=True, enableOverrideDir=True,
                                         overrideDir='South', layers=[
                                             dict(state='yautja'),
                                             dict(state='yautja-on', visible=False, map=['light'])]),
                             CMUStartHandheldLightOn={}, HandheldLight={}, PointLight={'enabled': True})

    def test_initial_lit_layer(self):
        state, reason = saved_pose(self.model, self.defaults, {'Transform': {}}, str)
        self.assertIsNone(reason)
        self.assertEqual(state, 'yautja-on')

    def test_uncertain_owners_keep_fallback(self):
        for owner in ('CMUStartHandheldLightOn', 'PointLight', 'HandheldLight'):
            defaults = copy.deepcopy(self.defaults)
            del defaults[owner]
            self.assertIsNone(saved_pose(self.model, defaults, {}, str)[0], owner)
        for component in ('HandheldLight', 'Sprite', 'PointLight'):
            self.assertIsNone(saved_pose(self.model, self.defaults, {component: {}}, str)[0], component)
        self.defaults['Sprite']['layers'][1]['map'] = ['other']
        self.assertIsNone(saved_pose(self.model, self.defaults, {}, str)[0])
