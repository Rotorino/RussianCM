"""Exercise all stock layer boundaries, including the 25-sheet CM stack."""
import unittest

from author_map_sheetglass import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose

SOURCES = {'CMSheetGlass1': ('CMGlass', 1),
 'CMSheetGlass25': ('CMGlass', 25),
 'CMSheetGlass30': ('CMGlass', 30),
 'SheetClockworkGlass': ('ClockworkGlass', 30),
 'SheetGlass': ('Glass', 30),
 'SheetPGlass': ('PlasmaGlass', 30),
 'SheetPaper': ('Paper', 30),
 'SheetPlasma': ('Plasma', 30),
 'SheetPlasma10': ('Plasma', 10),
 'SheetPlastic': ('Plastic', 30),
 'SheetRGlass': ('ReinforcedGlass', 30),
 'SheetRPGlass': ('ReinforcedPlasmaGlass', 30),
 'SheetRUGlass': ('ReinforcedUraniumGlass', 30),
 'SheetUGlass': ('UraniumGlass', 30),
 'SheetUranium': ('Uranium', 30),
 'SheetUranium1': ('Uranium', 1)}


class SheetGlassTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_count_boundaries(self):
        self.assertEqual(set(self.models),set(SOURCES))
        for owner,(kind,default) in SOURCES.items():
            model = self.models[owner]
            rsi,states = OWNERS[owner]
            thresholds = [13,25,38] if kind=='CMGlass' else [10,20]
            defs = dict(Appearance={},Sprite=dict(sprite=rsi,noRot=False,layers=[dict(state=states[-1],map=['base'])]),
                        Stack=dict(count=default,stackType=kind,baseLayer='base',layerStates=list(states)))
            for count in [default,1,30,50,*thresholds,*(v-1 for v in thresholds)]:
                state = states[sum(count >= n for n in thresholds)]
                item = dict(prototype=owner,matchKind='exact',yaw=1.25)
                self.assertTrue(resolve_scene_pose(item,model,defs,dict(Stack=dict(count=count)),normalize_tint),owner)
                self.assertEqual(item['spriteState'],state)
                if count == default:
                    self.assertEqual(model['referenceState'],state)
            for override in (dict(count=0),dict(layerStates=list(reversed(states))),dict(composite=True)):
                item = dict(prototype=owner,matchKind='exact',yaw=0)
                self.assertFalse(resolve_scene_pose(item,model,defs,dict(Stack=override),normalize_tint),owner)

    def test_saved_silver_pair_uses_initialized_sheet(self):
        owner = 'SheetUranium1'
        rsi, states = OWNERS[owner]
        defs = dict(Appearance={}, Sprite=dict(sprite=rsi, noRot=False,
                    layers=[dict(state=states[-1], map=['base'])]),
                    Stack=dict(count=1, stackType='Uranium', baseLayer='base', layerStates=list(states)))
        source = 'CMU14/HunterShip/obj/items/stacks.rsi'
        sprite = dict(type='Sprite', sprite=source, layers=[dict(state='sheet-silver')])
        icon = dict(type='Icon', sprite=source, state='sheet-silver')
        saved = dict(Sprite=sprite, Icon=icon)

        def pose(components):
            item = dict(prototype=owner, matchKind='exact', yaw=0)
            if resolve_scene_pose(item, self.models[owner], defs, components, normalize_tint):
                return item['spriteState']
            return None

        self.assertEqual(pose(saved), 'uranium')
        for altered in (dict(Sprite=sprite), dict(saved, Icon=dict(icon, state='other')),
                        dict(saved, Sprite=dict(sprite, layers=[dict(state='other')])),
                        dict(saved, Sprite=dict(sprite, offset='0,1')), dict(saved, Stack=dict(count=25))):
            self.assertIsNone(pose(altered))

    def test_map_reader_keeps_single_sheet_icon(self):
        from pathlib import Path
        import tempfile
        from scene import read_map

        header = 'meta: {format: 7}\nentities:\n'
        entity = ('- proto: {}\n  entities:\n  - uid: {}\n    components:\n'
                  '    - type: Sprite\n      sprite: CMU14/HunterShip/obj/items/stacks.rsi\n'
                  '      layers: [{{state: sheet-silver}}]\n'
                  '    - type: Icon\n      sprite: CMU14/HunterShip/obj/items/stacks.rsi\n'
                  '      state: sheet-silver\n')
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / 'sheets.yml'
            file.write_text(header + entity.format('SheetUranium1', 1) +
                            entity.format('SheetGlass1', 2), encoding='utf8')
            _, rows = read_map(file)
        self.assertEqual(rows[1]['components']['Icon']['state'], 'sheet-silver')
        self.assertEqual(rows[1]['components']['Sprite']['layers'], [{'state': 'sheet-silver'}])
        self.assertNotIn('Icon', rows[2]['components'])
