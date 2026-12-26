"""Both dropped T-ray scanners have their own pulse timing."""
import unittest

import build_models as bm
from author_map_trayscanners import MODEL, OWNERS
from inventory import component_map, load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class TrayScannerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        paths = ['Resources/Prototypes/Entities/Objects/Tools/t-ray.yml',
                 'Content.CMU/Resources/Prototypes/CMU14/Entities/Objects/Items/Devices/atmos_tools.yml']
        cls.defaults = {p['id']:component_map(p) for path in paths for p in load_yaml((bm.ROOT/path).read_bytes())
                        if p.get('id') in OWNERS}

    def test_display_timing(self):
        for owner,delays in [('trayScanner',[.1,1]),('CMTRayScanner',[.3]*4)]:
            model = self.models[owner]
            self.assertEqual(model['referenceRsi'],OWNERS[owner][0])
            self.assertEqual(model['spriteStates']['tray-on']['delays'],delays)
            self.assertEqual(len(model['spriteStates']['tray-on']['frames']),len(delays))

    def test_idle_and_unverified_toggle(self):
        for owner,model in self.models.items():
            defaults = {**self.defaults['trayScanner'],**self.defaults[owner]}
            self.assertEqual(saved_pose(model,defaults,{},normalize_tint),('tray-off',None))
            for override in [dict(TrayScanner=dict(enabled=True)),dict(GenericVisualizer={}),
                             dict(Appearance={}),dict(Sprite=dict(state='tray-on'))]:
                self.assertIsNone(saved_pose(model,defaults,override,normalize_tint)[0])
