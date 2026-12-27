"""Regression tests for the offline count selection and the corresponding map report."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import inventory
import scene
import shotgun_handfuls
import sprite_states

ROOT = TOOLS.parents[1]


class HandfulTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        name = 'Content.CMU/Resources/ThreeD/Prototypes/World/cmu_shotgun_handfuls.yml'
        cls.models = inventory.load_yaml((ROOT / name).read_text(encoding='utf-8'))
        entries = inventory.load_yaml((ROOT / shotgun_handfuls.SOURCE).read_text(encoding='utf-8'))
        cls.sources = {r['id']: r for r in entries if r['type'] == 'entity'}

    def defaults(self, owner):
        source = self.sources[owner]
        if owner == 'CMShellShotgunBuckshot1':
            self.assertEqual(source['parent'], 'CMShellShotgunBuckshot')
            source = self.sources[source['parent']]
        data = {v['type']: v for v in deepcopy(source['components'])}
        data['Appearance'] = dict(type='Appearance')
        return data

    def test_all_counts(self):
        self.assertEqual(len(self.models), 7)
        for model in self.models:
            default = self.defaults(model['referencePrototype'])
            levels = default['Stack']['layerStates']
            self.assertEqual(levels[0], levels[1])
            for count in range(1, 6):
                self.assertEqual(sprite_states.saved_pose(model, default, {'Stack': dict(count=count)}, str),
                                 (levels[count], None))
            for change in [dict(count=0), dict(count=True), dict(count=6), dict(count='2'),
                           dict(layerStates=levels), dict(composite=True)]:
                self.assertIsNone(sprite_states.saved_pose(model, default, {'Stack': change}, str)[0])

    def test_saved_pair(self):
        owner = 'CMShellShotgunBuckshot1'
        default = self.defaults(owner)
        inventory_data = dict(tiles=[], prototypes=[dict(id=owner, parents=['CMShellShotgunBuckshot'],
                                                      classification='visual', sprite=default['Sprite'],
                                                      components=list(default))])
        header = dict(maps=[1], grids=[1], orphans=[], nullspace=[])
        grid = dict(id=1, uid=1, prototype='', componentTypes=['Transform'],
                    components=dict(Transform=dict(type='Transform', parent=0)))
        item = dict(id=27719, uid=27719, prototype=owner, componentTypes=['Transform', 'Stack'],
                    components=dict(Transform=dict(type='Transform', parent=1, pos='132.26538,7.339823'),
                                    Stack=dict(type='Stack', count=2)))

        def saved():
            preview = scene.build_scene(header, {1: grid, 27719: item}, inventory_data, self.models, {owner: default})
            return next(row for row in preview['instances'] if row['id'] == 27719)

        pair = saved()
        self.assertEqual(pair['spriteState'], 'buckshot_shell_2')
        self.assertEqual(pair['stateOverrideComponents'], ['Stack'])
        self.assertFalse(pair.get('unappliedStateComponents'))
        item['components']['Stack']['count'] = 7
        invalid = saved()
        self.assertFalse(invalid.get('modelId'))
        self.assertIn('Stack', invalid['unappliedStateComponents'])
