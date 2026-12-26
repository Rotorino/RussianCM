# CMU14 - saved fixture artwork and contact validation.
"""Packed IV stand, retaining the open spaces between folded legs."""
import argparse
import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_foldediv.yml'
ART = 'CMU14/Structures/portable_iv_drip.rsi'
STATE = 'folded'


def geometry(image):
    # The diagonal shaft and the two folded outriggers share a bearing plane.
    # Keep the shadowed sides lower and the shaft and clamps proud.
    for l,t,r,b,c in runs(image):
        x,y = (l+r)/2,(t+b)/2
        if y < 10 and x>=22:
            label = 'Suspension bracket'
        elif abs(x+y-31)<2:
            label = 'Telescoping shaft'
        elif y>=22:
            label = 'Lower hinge'
        else:
            label = 'Folded leg'
        top = .113 if sum(c[:3])>=120 else .078
        yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,top],'#%02X%02X%02X'%c[:3])


def author(check):
    entry = dict(type='cmu3DModel', id='CMU3DMapFoldedIV', status='draft',
                 label='Folded portable IV stand',sourcePrototypes=['AU14IVFoldableFolded'],
                 referencePrototype='AU14IVFoldableFolded',referenceRsi=ART,referenceState=STATE,
                 sourceDirections=1,useEntityRotation=True,folded=True,placement='surface',
                 description='See SOURCES_MAP_FOLDEDIV.md for the folded stand and deployment boundary.',
                 parts=list(geometry(Sources().frame(ART,STATE))))
    export_batch(MODEL,'author_map_foldediv.py',[entry],check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
