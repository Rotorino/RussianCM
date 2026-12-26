# CMU14 - saved fixture artwork and contact validation.
import json
import unittest

from author_map_smallbottles import BOTTLES, MODEL
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class SmallBottlesTest(unittest.TestCase):
    def test_stock_and_changed_states(self):
        records = load_yaml(MODEL.read_bytes())
        self.assertCountEqual(BOTTLES.keys(), [m['referencePrototype'] for m in records])
        for model in records:
            owner = model['referencePrototype']
            art, off, on = BOTTLES[owner]
            mini = off == 'minife0'
            component, field, visual = (('ItemToggle', 'activated', 'ToggleableVisuals.Enabled')
                                        if mini else ('Openable', 'opened', 'OpenableVisuals.Opened'))
            key = 'enum.' + visual.split('.')[0] + '.Layer'
            rules = {False: {'state': off}, True: {'state': on}}
            defaults = {'Sprite': dict(sprite=art, layers=[dict(map=[key], state=on if mini else off)]),
                        component: {}, 'GenericVisualizer': {'visuals': {'enum.'+visual: {key: rules}}}}
            for source in (defaults, json.loads(json.dumps(defaults))):
                for flag in (None, False, True, 'false'):
                    item = dict(id=1, prototype=owner, matchKind='exact', yaw=0)
                    saved = {} if flag is None else {component: {field: flag}}
                    if mini:
                        saved['Sprite'] = dict(offset='0.25,0.40625')
                    resolve_scene_pose(item, model, source, saved, normalize_tint)
                    if isinstance(flag, str):
                        self.assertIn('unsupportedState', item)
                    else:
                        self.assertEqual(item.get('spriteState'), on if flag else off, item)

    def test_tabletop_after_pickup(self):
        from headwear_placement import apply
        tool = 'CMU3DHandCMWelderCloud'
        mini = 'CMU3DMapHeadwearCMFireExtinguisherPortable'
        for ids in ((tool,mini),(tool,),(mini,)):
            entries = [dict(id=u, modelId=m, matchKind='exact', position=[52.5,53.5,0], yaw=0)
                       for u,m in enumerate((*ids,'CMU3DPrisonTable'))]
            records = {e['id']:dict(prototype=e['modelId'], components=dict(Transform=dict(parent=1))) for e in entries}
            apply(entries, {}, {}, records, {})
            for entry in entries[:-1]:
                seat = [9/32,-4/32,.862] if entry['modelId']==tool else [-10/32,3/32,.862]
                self.assertEqual(entry['renderOffset'],seat)
                self.assertEqual(entry['support']['entity'],len(ids))
