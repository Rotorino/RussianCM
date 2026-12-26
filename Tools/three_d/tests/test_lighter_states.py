"""Saved and seeded lighter finish groups, source controls and override fallbacks."""
from pathlib import Path
import unittest

from inventory import component_map, load_yaml
from author_map_lighters import MODEL
from lighter_states import COLORS, preview_matches, resolve
from scene import normalize_tint
from sprite_states import scene_variants


class LighterStatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        family = Path(__file__).resolve().parents[3] / 'Resources/Prototypes/_RMC14/Entities/Objects/Tools/lighters.yml'
        cls.sources = {v['id']:component_map(v) for v in load_yaml(family.read_bytes())}
        parent = family.parents[4] / 'Entities/Objects/Tools/lighters.yml'
        base = next(v for v in load_yaml(parent.read_bytes()) if v['id']=='BaseBrandedLighter')
        cls.sources['RMCZippo']['GenericVisualizer'] = component_map(base)['GenericVisualizer']

    def pose(self, saved, preview=None, owner='RMCLighter'):
        model = self.models[owner]
        entity = dict(id=13, prototype=owner, modelId=model['id'], matchKind='exact', yaw=0)
        record = dict(components=saved)
        result = resolve(entity, model, self.sources[owner], record, normalize_tint, preview)
        self.assertEqual(result, entity['modelId'] is not None, entity)
        return entity

    def test_no_unsaved_color_in_strict_export(self):
        self.assertIsNone(self.pose({})['modelId'])
        e = self.pose({}, (97,'example.yml'))
        self.assertEqual(e['matchKind'], 'scenery-preview')
        self.assertTrue(preview_matches(e, self.models['RMCLighter']))
        self.assertFalse(preview_matches(dict(e, spriteState='lighter_flame'), self.models['RMCLighter']))
        self.assertEqual(e, self.pose({}, (97,'example.yml')))
        self.assertIsNone(self.pose({'Sprite':{'offset':'0,1'}}, (97,'example.yml'))['modelId'])

    def test_linked_color_survives_activation(self):
        model = self.models['RMCLighter']
        for state in COLORS:
            selected = {'base':[state,None], 'top':[state+'_on',None], 'open':[state+'_on',None]}
            for active in (False,True):
                e = self.pose(dict(RandomSprite=dict(selected=selected), ItemToggle=dict(activated=active)))
                self.assertEqual(e['matchKind'], 'exact', e)
                self.assertEqual(e['spriteState'], 'lighter_flame' if active else state)
                variants = {}
                scene_variants([e], {model['id']:model}, variants)
                parts = variants[e['geometryKey']]
                self.assertEqual([p for p in parts if p['label'] != 'Flame'], model['spriteStates'][state]['frames'][0]['parts'])
                self.assertEqual(any(p.get('unshaded') for p in parts), active)
            selected['top'] = ['unknown',None]
            self.assertIsNone(self.pose(dict(RandomSprite=dict(selected=selected)))['modelId'])

    def test_metal_shell_uses_one_open_pose(self):
        self.assertEqual(self.pose({}, owner='RMCZippo')['spriteState'], 'closed')
        active = self.pose({'ItemToggle':{'activated':True}}, owner='RMCZippo')
        self.assertEqual(active['lighterBody'], 'open')
        self.assertEqual(active['spriteState'], 'lighter_flame')
        self.assertIsNone(self.pose({'Appearance':{'data':{'test':True}}}, owner='RMCZippo')['modelId'])

    def test_solaris_identical_lighters_keep_two_independent_supports(self):
        from sheet_pile_placement import apply
        model = self.models['RMCZippo']
        items = [dict(id=u, prototype='RMCZippo', modelId=model['id'], matchKind='exact',
                      position=[80.5,-120.5,0], renderOffset=[0,0,.862], yaw=0) for u in (29331,29335)]
        records = {e['id']:dict(prototype='RMCZippo', components={'Transform':{'parent':1}}) for e in items}
        apply(items, {model['id']:model}, {}, records, {'RMCZippo':{'Sprite':{'drawdepth':'Items'}}})
        self.assertEqual([e['position'] for e in items], [[80.5,-120.5,0]]*2)
        self.assertEqual(sorted(e['renderOffset'][2] for e in items), [.862,1.3015])
