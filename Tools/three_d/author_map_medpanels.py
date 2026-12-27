# CMU14 - saved fixture artwork and contact validation.
"""Medical and industrial countertop controls, dispenser recesses and cabinet shells."""
import argparse
from copy import deepcopy
import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from med_panel_states import ROOT, PANELS

MODEL = bm.WORLD_SOURCE/'cmu_map_medpanels.yml'
WHITE = 'CMU3DMapBottledfill4X15Y17'


def geometry(name, image, lit):
    # A continuous metal control plate behind the keys, and three continuous
    # well bands behind the ribs, keep the original five outlet highlights.
    blocks = runs(image)
    rear = .29
    if name == 'dispenser' and not lit:
        for x,y,u,v in [(5,8,28,16), (7,20,26,21), (7,21,26,22), (7,22,26,23)]:
            paint = image.getpixel((x,y))
            front = -.255 if y == 8 else -.16
            blocks = [(l,t,r,b,c) for l,t,r,b,c in blocks
                      if not (x<=l<r<=u and y<=t<b<=v and c==paint)]
            yield part('Control plate' if y==8 else f'Outlet recess {y}',
                       [(x-16)/32,front,(32-v)/32], [(u-16)/32,rear,(32-y)/32],
                       '#%02X%02X%02X'%paint[:3])
    for x,y,u,v,c in blocks:
        assert c[3] == 255
        back = rear
        extra = {}
        label, front = 'Cabinet', -.29
        if name == 'dispenser':
            if 5<=x<u<=28 and 8<=y<v<=16:
                label,front,back = 'Selector', -.285 if y<13 else -.31, -.255
            elif 7<=x<u<=26 and 20<=y<v<=23:
                label,front,back = 'Outlet rib', -.207, -.16
            elif y==19 or y==24:
                label,front = 'Tray lip', -.324
        else:
            industrial = name=='industry_dispenser'
            if (x>=14 and u<=26 and 10<=y<v<=18 if industrial else x>=16 and u<=26 and 14<=y<v<=20):
                label,front = 'Display glass', -.266
            elif x<=(10 if industrial else 12) and y>=9 and v<=21:
                label,front = 'Vent', -.306 if x%2 else -.278
            elif y>=(24 if industrial else 25):
                label,front = 'Plinth', -.32
        if lit:
            label = 'Illuminated screen'
            back = -.285 if name=='dispenser' else -.266
            front = -.294
            extra = dict(surface=WHITE, surfaceAxis='XZ', unshaded=True)
        yield part(f'{label} {x}.{y}', [(x-16)/32,front,(32-v)/32],
                   [(u-16)/32,back,(32-y)/32], '#%02X%02X%02X'%c[:3], **extra)


def author(check):
    source = Sources()
    entries = []
    for uid,(name,case,light,owners) in PANELS.items():
        art = ROOT+name+'.rsi'
        base = list(geometry(name,source.frame(art,case,0),False))
        poses = {}
        for state in (case,light):
            parts = deepcopy(base)
            if state == light:
                parts.extend(geometry(name,source.frame(art,light,0),True))
            assert len(parts)<=128, (name,len(parts))
            poses[state] = dict(frames=[dict(parts=parts)],delays=[1])
        entries.append(dict(type='cmu3DModel', id=uid, label='Medical controls '+name,
            status='draft', sourcePrototypes=list(owners), referencePrototype=owners[0],
            referenceRsi=art, referenceState=case, sourceDirections=1, referenceDirection=0,
            sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
            parts=base, spriteStates=poses,
            description='See SOURCES_MAP_MEDPANELS.md for cabinet and power display layers.'))
    export_batch(MODEL,'author_map_medpanels.py',entries,check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
