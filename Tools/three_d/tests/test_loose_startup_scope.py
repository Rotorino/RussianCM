import unittest
from unittest.mock import patch

import sprite_states as poses


class GroundStartupScope(unittest.TestCase):
    def test_only_original_owners_take_the_special_pose(self):
        owners = {'WeaponNailgun', 'RMCExplosivePlastic', 'CMUYautjaHuntingTrap', 'RMCGrenadeMolotov'}
        self.assertEqual(poses.GROUND_STARTUP_MODELS, {'CMU3DLoose' + k for k in owners})
        for owner in owners:
            model = dict(id='CMU3DLoose' + owner, referencePrototype=owner)
            with self.subTest(owner=owner), patch.object(poses, 'ground_startup', return_value=('icon', None)) as startup:
                self.assertEqual(poses.saved_pose(model, {}, {}, str), ('icon', None))
                startup.assert_called_once_with(model, {}, {})

    def test_legacy_kitchen_knife_keeps_its_chef_binding(self):
        model = dict(id='CMU3DLooseKitchenKnife', referencePrototype='RMCKitchenKnife')
        instance = dict(prototype='RMCKitchenKnifeChef', matchKind='exact')
        with patch.object(poses, 'saved_pose', return_value=(None, 'original binding')) as ordinary:
            poses.resolve_scene_pose(instance, model, {}, {}, str)
            ordinary.assert_called_once()

    def test_disallow_alternate_charge_owner(self):
        model = dict(id='CMU3DLooseRMCExplosivePlastic', referencePrototype='RMCExplosivePlastic')
        instance = dict(prototype='OtherCharge', matchKind='inherited')
        with patch.object(poses, 'saved_pose') as ordinary:
            poses.resolve_scene_pose(instance, model, {}, {}, str)
            ordinary.assert_not_called()


if __name__ == '__main__':
    unittest.main()
