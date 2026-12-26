# CMU14 - saved fixture artwork and contact validation.
"""World-space projections of the four remaining folded linen sprites."""
import argparse
import numpy as np
from PIL import Image
import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_loosebedding.yml'
ART = 'Objects/Misc/bedsheets.rsi'
SORO = '_RMC14/'+ART
OWNERS = {'BedsheetHOP':'sheethop', 'BedsheetCMO':'sheetcmo', 'BedsheetHOS':'sheethos',
          'RMCBedsheetSoro':'sheetwhite'}
TINT = '#798675'

# Ordered stitch masks in original pixel coordinates, left/top/right/bottom.
# Earlier rectangles reveal their ink ahead of larger underlying folds.
# All colors come from the source at authoring time.
WEAVE = {
    'sheethop': [
        (12, 25, 13, 26), (10, 26, 11, 27), (12, 27, 13, 28), (2, 20, 3, 22), (10, 27, 11, 28),
        (16, 26, 17, 27), (12, 20, 13, 21), (5, 20, 7, 21), (10, 17, 11, 18), (10, 21, 11, 22),
        (10, 19, 11, 21), (8, 20, 9, 21), (1, 15, 2, 16), (11, 19, 12, 20), (13, 21, 14, 22),
        (14, 22, 15, 23), (8, 24, 9, 25), (14, 24, 15, 25), (7, 25, 8, 26), (13, 25, 14, 26),
        (16, 25, 17, 26), (17, 27, 21, 30), (16, 16, 17, 24), (16, 30, 21, 31), (10, 28, 11, 29),
        (10, 30, 11, 31), (12, 30, 13, 31), (21, 29, 22, 30), (0, 28, 1, 29), (12, 15, 13, 19),
        (10, 24, 11, 25), (15, 17, 16, 18), (15, 23, 16, 24), (6, 26, 7, 27), (14, 14, 16, 15),
        (0, 27, 1, 28), (15, 29, 16, 30), (17, 26, 21, 27), (8, 16, 9, 17), (14, 16, 15, 17),
        (14, 18, 15, 19), (13, 19, 14, 20), (15, 26, 16, 27), (17, 15, 21, 25), (3, 20, 5, 21),
        (4, 21, 5, 22), (12, 28, 13, 29), (7, 18, 9, 19), (7, 22, 9, 23), (16, 27, 17, 28),
        (5, 16, 8, 18), (2, 25, 5, 26), (8, 15, 10, 16), (1, 16, 2, 18), (1, 22, 2, 24),
        (3, 15, 4, 16), (15, 16, 16, 17), (3, 22, 4, 23), (3, 24, 4, 25), (14, 25, 15, 26),
        (2, 26, 3, 27), (9, 18, 10, 22), (5, 28, 7, 29), (14, 28, 15, 29), (1, 27, 2, 28),
        (2, 28, 3, 29), (4, 28, 5, 29), (8, 28, 9, 29), (4, 18, 5, 19), (0, 29, 1, 30),
        (16, 28, 17, 29), (21, 26, 22, 27), (6, 25, 7, 26), (4, 16, 5, 17), (2, 18, 3, 19),
        (11, 21, 12, 22), (7, 14, 8, 15), (2, 16, 3, 17), (2, 22, 3, 23), (0, 15, 1, 26),
        (17, 13, 21, 14), (3, 29, 4, 30), (9, 29, 10, 30), (21, 27, 22, 28), (12, 19, 13, 25),
        (6, 18, 7, 23), (10, 16, 11, 23), (8, 19, 9, 22), (8, 24, 10, 26), (16, 15, 17, 25),
        (1, 30, 16, 31), (11, 16, 14, 18), (11, 15, 14, 16), (4, 26, 9, 27), (13, 19, 15, 21),
        (17, 14, 21, 26), (1, 20, 8, 21), (2, 24, 5, 25), (16, 28, 22, 30), (2, 18, 5, 22),
        (11, 23, 14, 24), (12, 14, 13, 30), (6, 15, 7, 25), (10, 15, 11, 24), (5, 22, 16, 23),
        (8, 26, 10, 28), (16, 14, 22, 26), (1, 19, 2, 22), (3, 17, 4, 24), (11, 26, 15, 27),
        (5, 23, 8, 24), (5, 15, 8, 16), (10, 14, 11, 30), (15, 15, 16, 26), (9, 17, 10, 24),
        (4, 19, 8, 23), (1, 15, 15, 25), (5, 14, 6, 28), (1, 14, 14, 15), (1, 26, 7, 28),
        (0, 26, 14, 28), (11, 27, 15, 29), (1, 28, 16, 30), (1, 25, 16, 28),
    ],
    'sheetcmo': [
        (11, 30, 15, 31), (3, 20, 4, 21), (8, 19, 11, 21), (15, 29, 16, 30), (0, 15, 1, 26),
        (2, 14, 5, 15), (8, 14, 11, 15), (6, 14, 7, 15), (12, 21, 13, 22), (12, 20, 13, 21),
        (12, 25, 13, 26), (12, 19, 13, 20), (14, 14, 15, 15), (9, 22, 10, 23), (4, 17, 5, 18),
        (5, 18, 6, 19), (4, 23, 5, 24), (5, 24, 6, 25), (5, 17, 6, 18), (5, 23, 6, 24),
        (16, 25, 17, 26), (3, 29, 4, 30), (9, 29, 10, 30), (15, 17, 16, 18), (15, 23, 16, 24),
        (11, 18, 12, 19), (5, 16, 6, 17), (6, 17, 7, 18), (5, 22, 6, 23), (6, 23, 7, 24),
        (21, 28, 22, 29), (16, 29, 17, 30), (3, 17, 4, 18), (6, 20, 7, 21), (3, 23, 4, 24),
        (21, 29, 22, 30), (0, 27, 1, 28), (15, 26, 16, 27), (3, 27, 4, 28), (9, 27, 10, 28),
        (0, 26, 1, 27), (15, 16, 16, 17), (15, 22, 16, 23), (16, 26, 17, 27), (14, 15, 15, 16),
        (3, 16, 4, 17), (9, 16, 10, 17), (14, 21, 15, 22), (3, 22, 4, 23), (0, 29, 1, 30),
        (14, 27, 15, 28), (3, 28, 4, 29), (9, 28, 10, 29), (13, 22, 14, 24), (1, 16, 2, 18),
        (1, 22, 2, 24), (7, 24, 8, 25), (16, 28, 17, 29), (15, 28, 16, 29), (21, 14, 22, 26),
        (17, 13, 21, 14), (16, 14, 17, 15), (1, 26, 6, 27), (6, 28, 7, 29), (12, 28, 13, 29),
        (21, 26, 22, 27), (6, 27, 7, 28), (12, 27, 13, 28), (1, 28, 2, 29), (13, 28, 14, 29),
        (16, 16, 17, 24), (15, 25, 16, 26), (21, 27, 22, 28), (17, 15, 21, 25), (14, 19, 15, 21),
        (14, 25, 15, 26), (17, 26, 21, 27), (1, 18, 2, 19), (1, 24, 2, 25), (6, 25, 7, 26),
        (16, 27, 17, 28), (17, 27, 21, 30), (0, 28, 1, 29), (1, 30, 21, 31), (3, 19, 4, 22),
        (2, 20, 5, 21), (9, 18, 10, 22), (7, 20, 14, 21), (12, 15, 13, 25), (6, 15, 7, 19),
        (2, 27, 5, 28), (8, 27, 11, 28), (15, 15, 16, 25), (5, 28, 8, 30), (11, 28, 13, 30),
        (17, 14, 21, 26), (2, 21, 5, 22), (3, 15, 4, 26), (2, 19, 5, 20), (1, 20, 6, 21),
        (8, 21, 11, 22), (9, 17, 10, 24), (12, 14, 13, 27), (1, 27, 14, 28), (15, 14, 17, 25),
        (2, 28, 15, 29), (2, 15, 5, 16), (2, 25, 5, 26), (7, 19, 14, 22), (10, 18, 11, 23),
        (9, 15, 10, 26), (11, 26, 14, 27), (1, 14, 14, 15), (2, 27, 16, 30), (11, 17, 12, 24),
        (6, 18, 8, 20), (10, 17, 11, 24), (8, 15, 11, 16), (8, 25, 11, 26), (7, 26, 15, 27),
        (1, 26, 7, 30), (11, 16, 14, 18), (11, 18, 14, 25), (6, 16, 8, 25), (2, 23, 15, 24),
        (2, 17, 15, 18), (1, 15, 15, 26),
    ],
    'sheethos': [
        (0, 29, 1, 30), (21, 29, 22, 30), (6, 26, 7, 27), (1, 29, 2, 30), (12, 15, 13, 19),
        (12, 21, 13, 25), (10, 19, 11, 21), (10, 15, 11, 16), (16, 30, 21, 31), (5, 18, 7, 19),
        (5, 22, 7, 23), (8, 20, 9, 21), (10, 25, 11, 26), (5, 16, 8, 18), (1, 16, 2, 18),
        (1, 22, 2, 24), (6, 15, 7, 16), (6, 28, 7, 29), (12, 28, 13, 29), (14, 26, 15, 27),
        (15, 27, 16, 28), (16, 28, 17, 29), (15, 26, 16, 27), (3, 27, 4, 28), (9, 27, 10, 28),
        (17, 15, 21, 25), (6, 27, 7, 28), (1, 28, 2, 29), (11, 29, 12, 30), (0, 27, 1, 28),
        (10, 26, 11, 27), (10, 17, 11, 18), (12, 19, 13, 20), (2, 20, 3, 21), (7, 20, 8, 21),
        (10, 21, 11, 22), (10, 23, 11, 24), (12, 25, 13, 26), (15, 15, 16, 16), (10, 29, 11, 30),
        (21, 27, 22, 28), (10, 27, 11, 28), (8, 24, 9, 25), (8, 27, 9, 28), (14, 27, 15, 28),
        (3, 28, 4, 29), (9, 28, 10, 29), (17, 26, 21, 27), (17, 27, 21, 30), (15, 16, 16, 17),
        (15, 22, 16, 23), (4, 18, 5, 19), (3, 19, 4, 20), (3, 21, 4, 22), (4, 22, 5, 23),
        (1, 14, 2, 15), (5, 14, 6, 15), (7, 14, 8, 15), (3, 17, 4, 18), (9, 17, 10, 18),
        (6, 20, 7, 21), (3, 23, 4, 24), (9, 23, 10, 24), (9, 18, 10, 22), (2, 25, 5, 26),
        (14, 19, 15, 21), (9, 15, 10, 16), (2, 19, 3, 20), (14, 25, 15, 26), (7, 18, 8, 19),
        (7, 22, 8, 23), (16, 16, 17, 24), (0, 26, 1, 27), (1, 18, 2, 19), (1, 24, 2, 25),
        (15, 23, 16, 24), (14, 21, 15, 22), (8, 15, 9, 16), (14, 15, 15, 16), (16, 26, 17, 27),
        (2, 29, 3, 30), (16, 25, 17, 26), (21, 26, 22, 27), (17, 13, 21, 14), (15, 29, 16, 30),
        (16, 27, 17, 28), (5, 26, 8, 27), (11, 16, 14, 18), (11, 18, 14, 19), (6, 21, 7, 25),
        (8, 18, 9, 23), (5, 28, 8, 30), (11, 28, 14, 29), (12, 27, 13, 30), (2, 27, 5, 28),
        (17, 14, 21, 26), (10, 14, 11, 31), (8, 24, 10, 26), (16, 28, 22, 30), (3, 18, 5, 21),
        (2, 21, 5, 22), (9, 16, 10, 23), (16, 15, 17, 25), (1, 26, 10, 27), (6, 19, 7, 26),
        (8, 17, 9, 24), (4, 29, 9, 30), (12, 14, 13, 31), (2, 28, 15, 29), (5, 24, 14, 25),
        (3, 16, 4, 23), (16, 14, 22, 26), (2, 17, 15, 18), (5, 22, 14, 24), (11, 14, 14, 15),
        (1, 20, 14, 21), (1, 30, 16, 31), (0, 28, 10, 30), (3, 15, 4, 25), (2, 23, 15, 24),
        (2, 14, 16, 15), (2, 15, 5, 16), (1, 15, 15, 26), (11, 18, 16, 27), (1, 17, 16, 29),
        (0, 15, 15, 30),
    ],
}


def frame(src, state):
    if state=='sheetwhite':
        pixels = np.asarray(src.frame(SORO,state))
        return Image.fromarray(np.rint(pixels*bm.rgba(TINT)).astype(np.uint8))
    return src.frame(ART,state)


def geometry(image, state):
    pixels = np.asarray(image)
    assert set(np.unique(pixels[:,:,3]))=={0,255}
    remaining = pixels[:,:,3]>0
    coords = WEAVE[state] if state in WEAVE else [v[:4] for v in runs(image)]
    ceiling = np.full((32,32),.098)
    for i,(l,t,r,b) in enumerate(coords):
        mask = remaining[t:b,l:r]
        inks = np.unique(pixels[t:b,l:r][mask],axis=0)
        assert len(inks)==1 and np.all(pixels[t:b,l:r,3]==255)
        mask[:] = False
        c = inks[0]
        # The end band drops below the crown. The lower edge of the source
        # shows the darker seam and the staggered second ply of the fabric.
        end = 19 if state=='sheetwhite' else 16
        seam = 23 if state=='sheetwhite' else 26
        label,top = (('Lower fold',.051) if t>=seam else
                     ('Free end',.076) if l>=end else ('Crown',.098))
        z = round(min(top, float(ceiling[t:b,l:r].min())),6)
        ceiling[t:b,l:r] = z-.001
        yield part(f'{label} {i}',[(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,z],'#%02X%02X%02X'%tuple(c[:3]))
    assert not remaining.any()


BED_ART = 'Structures/Furniture/furniture.rsi'


def medical_bed(image):
    # Keep the four feet beneath opaque fabric. The colored top elevations
    # retain the original metal trim, pillow, blanket and peripheral alpha.
    for x in (-.438,.315):
        for y in (-.395,-.085):
            yield part('Bed foot',[x,y,0],[x+.085,y+.074,.245],'#505050')
    for l,t,r,b,c in runs(image):
        label,height = (('Pillow',.454) if l>=23 and t<27 else
                        ('Steel side rail',.329) if t>=27 else ('Blanket',.386))
        yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,.245],
                   [(r-16)/32,(16-t)/32,height],'#%02X%02X%02X%02X'%c,
                   **({'singleSided':True} if c[3]!=255 else {}))


def author(check):
    src = Sources()
    entries = []
    for owner,state in OWNERS.items():
        special = state=='sheetwhite'
        extra = dict(referenceTint=TINT,bakedSpriteTint=TINT) if special else {}
        entries.append(dict(type='cmu3DModel',id='CMU3DMapLinen'+owner,status='draft',
            label=owner,sourcePrototypes=[owner],referencePrototype=owner,
            referenceRsi=SORO if special else ART,referenceState=state,sourceDirections=1,
            useEntityRotation=False,groundOffset='0, 0',placement='surface',
            description='See SOURCES_MAP_LOOSEBEDDING.md for folded linen, source ink and stock tint.',
            parts=list(geometry(frame(src,state),state)),**extra))
    entries.append(dict(type='cmu3DModel',id='CMU3DMapLinenMedicalBed',status='draft',
        label='Medical bed',sourcePrototypes=['MedicalBed'],referencePrototype='MedicalBed',
        referenceRsi=BED_ART,referenceState='bed-MED',sourceDirections=1,useEntityRotation=False,
        description='See SOURCES_MAP_LOOSEBEDDING.md for medical bed frame and blanket.',
        parts=list(medical_bed(src.frame(BED_ART,'bed-MED')))))
    export_batch(MODEL,'author_map_loosebedding.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
