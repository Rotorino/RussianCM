"""Dropped eyewear uses the prototype pivot and current toggle artwork."""
import unittest

from author_map_eyewear import MODEL, OWNERS, ROOT, TOGGLED
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose, saved_pose


class EyewearTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_dropped_icons(self):
        self.assertEqual(set(self.models),set(OWNERS))
        for owner,m in self.models.items():
            with self.subTest(owner=owner):
                sprite = dict(sprite=ROOT+OWNERS[owner],state='icon',noRot=False)
                defaults = dict(Sprite=sprite)
                if owner in TOGGLED:
                    defaults['ItemToggle'] = dict(activated=True)
                    rules = {'true':dict(state='icon-on'),'false':dict(state='icon')}
                    visual = {'enum.ToggleableVisuals.Enabled':{'enum.ToggleableVisuals.Layer':rules}}
                    defaults['GenericVisualizer'] = dict(visuals=visual)
                    delays = [1.2,.2,.2,.2] if owner=='RMCGlassesReagentHUDGlasses' else [1]
                    self.assertEqual(m['spriteStates']['icon-on']['delays'],delays)
                    for enabled in (False,True):
                        saved = dict(ItemToggle=dict(activated=enabled))
                        self.assertEqual(saved_pose(m,defaults,saved,normalize_tint),
                                         ('icon-on' if enabled else 'icon',None))
                saved = {}
                if owner in ('RMCGlassesReagentHUDGlasses','RMCGogglesKutjevo',
                             'RMCHippieGlassesGreen','RMCHippieGlassesMidnight'):
                    saved = dict(Sprite=dict(type='Sprite',offset='-0.125,0.1875'))
                item = dict(prototype=owner,matchKind='exact',yaw=.6)
                self.assertTrue(resolve_scene_pose(item,m,defaults,saved,normalize_tint))
                self.assertEqual(item['spriteState'],'icon-on' if owner in TOGGLED else 'icon')
                if saved:
                    self.assertEqual(item['initializedSpriteOffset'],[0,0])
                custom = dict(Sprite=dict(offset='0.1,0',state='custom'))
                self.assertIsNone(saved_pose(m,defaults,custom,normalize_tint)[0])

    def test_lenses(self):
        for owner,m in self.models.items():
            lenses = [p for p in m['parts'] if p['label']=='Lens']
            self.assertEqual(bool(lenses),owner in ('RMCGlassesAviators','RMCGlassesAviatorsSilver',
                                                    'RMCGlassesMarineRpg','RMCGlassesMonocle'))
            for part in lenses:
                self.assertTrue(part['singleSided'])
                self.assertLess(int(part['color'][-2:],16),255)

    def test_hybrisa_caster_clearance_is_local_to_the_grid(self):
        from sheet_pile_placement import clear_eyewear_casters
        model = self.models['RMCGlassesReagentHUDGlasses']
        chair = 'CMU3DOfficeChairDark'
        host = dict(parts=[dict(min=[-.04,-.32,.06],max=[.04,.32,.13])])
        glasses = dict(id=19697,modelId=model['id'],matchKind='exact',yaw=0,
                       position=[-201.8999,-179.34557,0],geometryKey='on')
        office = dict(id=4087,modelId=chair,matchKind='exact',yaw=-1.57079632679,
                      position=[-201.5,-179.5,0])
        records = {uid:dict(components=dict(Transform=dict(parent=uid))) for uid in (19697,4087)}
        args = ([glasses,office],{model['id']:model,chair:host},
                {'on':model['spriteStates']['icon-on']['frames'][0]['parts']},records)
        clear_eyewear_casters(*args)
        self.assertNotIn('renderOffset',glasses)
        records[4087]['components']['Transform']['parent'] = 19697
        clear_eyewear_casters(*args)
        self.assertEqual(glasses['renderOffset'],[0,1/64,0])
        clear_eyewear_casters(*args)
        self.assertEqual(glasses['renderOffset'],[0,1/64,0])
        self.assertEqual(glasses['position'],[-201.8999,-179.34557,0])
