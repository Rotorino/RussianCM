# CMU14 - saved fixture artwork and contact validation.
import unittest
from PIL import Image, ImageColor, ImageDraw
from author_map_medpanels import geometry, Sources
from med_panel_states import ROOT, PANELS, snapshot


class MedicalPanelTest(unittest.TestCase):
    def test_elevations_and_contacts(self):
        source = Sources()
        for name, case, screen, _ in PANELS.values():
            art = ROOT + name + '.rsi'
            body = source.frame(art,case,0)
            parts = list(geometry(name,body,False))
            for state in (case,screen):
                expected = body.copy()
                if state == screen:
                    lamp = source.frame(art,screen,0)
                    expected.alpha_composite(lamp)
                    parts.extend(geometry(name,lamp,True))
                self.assertLessEqual(len(parts),128)
                actual = Image.new('RGBA',(32,32))
                draw = ImageDraw.Draw(actual)
                for i,p in enumerate(parts):
                    x,y,z = p['min']
                    u,v,w = p['max']
                    draw.rectangle((16+x*32,32-w*32,15+u*32,31-z*32),fill=ImageColor.getrgb(p['color']))
                    for q in parts[:i]:
                        overlap = [min(p['max'][k],q['max'][k])-max(p['min'][k],q['min'][k]) for k in range(3)]
                        self.assertLessEqual(min(overlap),0,(name,p,q))
                self.assertEqual(actual.tobytes(),expected.tobytes())

    def test_stock_and_overrides(self):
        power = 'enum.PowerDeviceVisualLayers.Powered'
        for uid,(name,case,screen,_) in PANELS.items():
            model = dict(id=uid,referenceRsi=ROOT+name+'.rsi')
            layers = [dict(state=case),dict(state=screen,shader='unshaded',map=[power])]
            states = {True:dict(visible=True)}
            if name!='chem_master':
                states[False] = dict(visible=False)
            defaults = dict(ApcPowerReceiver=dict(needsPower=False),
                            GenericVisualizer=dict(visuals={'enum.PowerDeviceVisuals.Powered':{power:states}}))
            self.assertEqual(snapshot(model,defaults,{},layers),dict(state=screen))
            self.assertIsNone(snapshot(model,defaults,{'Sprite':{}},layers))
            self.assertIsNone(snapshot(model,defaults,{},layers[::-1]))
            table=defaults['GenericVisualizer']['visuals']['enum.PowerDeviceVisuals.Powered']
            for invalid in ({1:dict(visible=True),0:dict(visible=False)}, {True:dict(visible=1),False:dict(visible=0)}):
                table[power]=invalid
                self.assertIsNone(snapshot(model,defaults,{},layers))
            table[power]={'true':dict(visible=True),'false':dict(visible=False)}
            self.assertEqual(snapshot(model,defaults,{},layers),dict(state=screen))
            table[power]=states
            defaults['ApcPowerReceiver']['needsPower'] = True
            self.assertIsNone(snapshot(model,defaults,{},layers))
