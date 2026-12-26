"""Author the dropped and placed small medical case from the closed stock print."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, FIXTURE_OUTPUT
from planet_placed_glb_check import placed_meshes

PROTO = 'RMCSecureCaseMedicalSmall'
ID = 'CMU3DMapSmallMedicalCase'
RSI = '_RMC14/Structures/Storage/Crates/minimedcase.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_small_medical_case.yml'


def case(source):
    left, top, right, bottom = source.getbbox()
    assert (left, top, right, bottom) == (8, 7, 24, 26)
    seam = 16
    front = (16-bottom)/32
    height = (bottom-seam)/32
    rear = (16-top-1)/32-height
    shell = '#706F68'
    parts = [
        part('Bottom pan', [-.25, front, 0], [.25, rear, .022], shell),
        part('Left shell', [-.25, front, .022], [-.23, rear, height-.015], shell),
        part('Right shell', [.23, front, .022], [.25, rear, height-.015], shell),
        part('Rear shell', [-.23, rear-.02, .022], [.23, rear, height-.015], '#98958E'),
        part('Lid underside', [-.25, front, height-.017], [.25, rear, height-.007], shell),
    ]
    pixels = np.asarray(source)
    palette = {}
    field = np.zeros((32,32), int)
    for y, x in zip(*np.where(pixels[:,:,3] > 0)):
        rgb = tuple(map(int, pixels[y,x,:3]))
        green = rgb[1] > rgb[0] + 12
        clasp = y in (21,22) and x in (10,11,12,19,20,21)
        label = ('Rear lip' if y == top else 'Lid strap' if green else 'Lid') if y < seam else (
            'Strap clasp' if clasp else 'Front strap' if green else 'Metal front')
        key = (label, '#%02X%02X%02X' % rgb)
        field[y,x] = palette.setdefault(key, len(palette)+1)
    by_index = {i:k for k,i in palette.items()}
    for (x,y,r,b), i in rectangles(field):
        label, color = by_index[i]
        x0, x1 = (x-16)/32, (r-16)/32
        if y < seam:
            z = height + (.007 if label == 'Lid strap' else 0)
            # The source shows the lid from above and the front face head-on.
            lo, hi = [x0,(16-b)/32-height,height-.008], [x1,(16-y)/32-height,z]
        else:
            fy = front - (.005 if label == 'Strap clasp' else .003 if label == 'Front strap' else .001)
            lo, hi = [x0,fy,(bottom-b)/32], [x1,front+.012,(bottom-y)/32]
        parts.append(part(label, lo, hi, color))
    return dict(type='cmu3DModel', id=ID, label='Small medical case', status='draft', sourcePrototypes=[PROTO],
                referencePrototype=PROTO, referenceRsi=RSI, referenceState='base', sourceDirections=1,
                sourceSpriteOffset='0,0', placement='floor', parts=parts,
                spriteStates={'base':dict(frames=[dict(parts=parts)],delays=[1])},
                description='Closed medical supply case. See SOURCES_MAP_SMALL_MEDICAL_CASE.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    source = Sources().frame(RSI,'base')
    export_batch(MODEL,'author_map_small_medical_case.py',[case(source)],parser.parse_args().check)
    y,x = np.indices((32,32))
    probes = np.c_[(x.ravel()-15.5)/32,(y.ravel()-15.5)/32]
    roots, trace = placed_meshes(FIXTURE_OUTPUT/(ID+'.glb'),standalone=True)
    rgba = trace(roots[None],probes,oblique=True,highest=True,srgb_factors=True)[1].reshape(32,32,4)
    assert np.array_equal(rgba,np.asarray(source)), np.count_nonzero((rgba!=np.asarray(source)).any(axis=2))
    print(f'Matched the original case at {int((rgba[:,:,3]>0).sum())} painted pixels.')
