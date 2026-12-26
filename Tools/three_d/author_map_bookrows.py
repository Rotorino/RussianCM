# CMU14
"""Stock wooden bookcase and its twenty non-empty storage fill layers."""
import argparse

import build_models as bm
from author_map_stockhides import relief
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_bookrows.yml'
ART = 'Structures/Furniture/bookshelf.rsi'
OWNERS = ['Bookshelf', 'BookshelfFilled']
ID = 'CMU3DMapBookcase'


def case(src):
    image = src.frame(ART, 'base').copy()
    image.alpha_composite(src.frame(ART, 'book-0'))
    assert image.tobytes() == src.frame(ART, 'base').tobytes()
    for l,t,r,b,color in runs(image):
        backing = l == 4 and r == 28 and t in (8,11,16,19,24,27)
        label = 'Back panel' if backing else 'Shelf' if l >= 3 else 'Case'
        near = .14 if backing else -.22
        yield part(label, [(l-16)/32,near,(32-b)/18], [(r-16)/32,.19,(32-t)/18],
                   '#%02X%02X%02X'%color[:3])


def books(image):
    for strip in relief(image,.14,0):
        x1,y1,_ = strip['min']
        x2,y2,depth = strip['max']
        yield part('Spine', [x1,-depth,(16+y1*32)/18], [x2,.14,(16+y2*32)/18], strip['color'])


def models():
    src = Sources()
    body = list(case(src))
    states = {'book-0':dict(frames=[dict(parts=body)], delays=[1])}
    for i in range(1,21):
        state = 'book-'+str(i)
        states[state] = dict(frames=[dict(parts=list(books(src.frame(ART,state))))], delays=[1])
    yield dict(type='cmu3DModel', id=ID, label='Library bookcase', status='draft',
               sourcePrototypes=OWNERS, referencePrototype=OWNERS[0], referenceRsi=ART,
               referenceState='book-0', sourceDirections=1, sourceSpriteOffset='0,0',
               sourceSpriteRotates=True, useEntityRotation=True, parts=body, spriteStates=states,
               description='Bookcase and storage fill overlays. See SOURCES_MAP_BOOKROWS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    export_batch(MODEL, 'author_map_bookrows.py', models(), parser.parse_args().check)
