"""Hunter Ship equipment states, display offsets and shared pivots."""
import unittest

from author_map_hunterkit import MODEL, PROTOTYPES
from inventory import component_map, load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import saved_pose


class HunterKitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        cls.rows = {e['id']:e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type')=='entity'}

    def test_equipment_variants_keep_pinned_sprite_and_tint(self):
        self.assertEqual(len(self.models),25)
        for owner,m in self.models.items():
            with self.subTest(owner=owner):
                row = self.rows[owner]
                sprite = {**component_map(self.rows.get(row['parent'],{})).get('Sprite',{}), **component_map(row).get('Sprite',{})}
                self.assertEqual(m['sourcePrototypes'],[owner])
                self.assertEqual(m['referenceRsi'],sprite['sprite'])
                self.assertEqual(m['referenceTint'],sprite['layers'][0].get('color','#FFFFFF'))
                self.assertEqual(vector(m['groundOffset']),
                                 tuple(round(x*32)/32 for x in vector(sprite.get('offset','0,0'))))

                state = m['referenceState']
                defs = dict(Sprite=sprite)
                if state in ('brute_herbs', 'burn_herbs'):
                    defs['Stack'] = dict(count=10, baseLayer='base', layerStates=[state]*3,
                                         stackType='CMTraumaKit' if state=='brute_herbs' else 'CMBurnKit')
                    self.assertEqual(saved_pose(m,defs,dict(Stack=dict(count=1)),normalize_tint),(state,None))
                    self.assertIsNone(saved_pose(m,defs,dict(Stack=dict(layerStates=['unknown'])),normalize_tint)[0])
                if state == 'crystal':
                    defs.update(Appearance={}, SolutionContainerVisuals=dict(type='SolutionContainerVisuals',
                                maxFillLevels=1, fillBaseName='thwei_', emptySpriteName=None, changeColor=False),
                                SolutionContainerManager=dict(solutions=dict(pen=dict(maxVol=30,
                                    reagents=[dict(ReagentId='thwei',Quantity=30)]))))
                    self.assertEqual(saved_pose(m,defs,{},normalize_tint),('thwei_1',None))
                    for override in ('SolutionContainerManager','Sprite','SolutionContainerVisuals'):
                        self.assertIsNone(saved_pose(m,defs,{override:{}},normalize_tint)[0])
                    defs['SolutionContainerManager']['solutions']['pen']['reagents'][0]['Quantity'] = 29
                    self.assertIsNone(saved_pose(m,defs,{},normalize_tint)[0])
                    continue
                self.assertEqual(saved_pose(m,defs,{},normalize_tint),(state,None))
                other = dict(sprite, layers=[dict(state=state,color='#008080')])
                self.assertIsNone(saved_pose(m,dict(Sprite=other),{},normalize_tint)[0])


    def test_original_ship_owners(self):
        previous = {
            'CMUHunterShipPlacedCMUYautjaFalconDroneFalconDroneSouthOffset0x9': ('colony_architecture_hunter_freight.yml', 'CMU3DHunterFreightFalconDrone0x9'),
            'CMUHunterShipPlacedCMUYautjaFalconDroneFalconDroneSouthOffset9x0': ('colony_architecture_hunter_freight.yml', 'CMU3DHunterFreightFalconDrone9x0'),
            'CMUHunterShipPlacedCMUYautjaFalconDroneFalconDroneSouthOffsetNeg9x0': ('colony_architecture_hunter_freight.yml', 'CMU3DHunterFreightFalconDroneNeg9x0'),
            'CMUHunterShipPlacedCMUYautjaPolishingRagPolishingRagSouth': ('colony_architecture_hunter_worktop_props.yml', 'CMU3DHunterShelfCMUHunterShipPlacedCMUYautjaPolishingRagPolishingRagSouth'),
            'CMUHunterShipPlacedCMUYautjaScrewdriverScrewdriverSouthOffset0xNeg4': ('colony_architecture_hunter_terminal_props.yml', 'CMU3DHunterTerminalScrewdriver'),
            'CMUHunterShipPlacedCMUYautjaToolbeltFilledUtilitybeltPredSouthOffset0x11': ('colony_architecture_hunter_worktop_props.yml', 'CMU3DHunterShelfCMUHunterShipPlacedCMUYautjaToolbeltFilledUtilitybeltPredSouthOffset0x11'),
        }
        for owner, (filename, expected) in previous.items():
            with self.subTest(owner=owner):
                self.assertNotIn(owner, self.models)
                matches = [m['id'] for m in load_yaml((MODEL.parent / filename).read_bytes())
                           if owner in m.get('sourcePrototypes', [])]
                self.assertEqual(matches, [expected])
