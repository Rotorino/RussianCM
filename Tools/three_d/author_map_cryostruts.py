"""Bosenmori cryogenic pipe supports, including the opposed east and west returns."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from painted_panels import painted_panels

MODEL = bm.WORLD_SOURCE / 'cmu_map_cryostruts.yml'
SOURCE = 'CMU14/Bosenmori/Exact/'
PAIRS = (('95966b148e5683b3', 'e64a009c73769e9a0b03', 'Right'),
         ('a4b214a3f36178a0', 'b121a38b372d34812f4a', 'Left'))
TINT = '#3D3D29FF'


def frame(art):
    return bm.stock_sprite_modulation(Sources().frame(art, 'source'), bm.rgba(TINT))


def merged(image):
    """Bridge matching panels only where the final coating hides every added pixel."""
    source = np.array(image)
    palette = sorted(c for _, c in image.getcolors() if c[3])
    pixels = np.zeros((32, 32), int)
    for n, color in enumerate(palette, 1):
        pixels[(source == color).all(2)] = n
    panels = [(x,y,x+w,y+h,palette.index(color)+1) for x,y,w,h,color,_ in painted_panels(image)]
    while True:
        visible = np.full((32, 32), -1, int)
        for idx, (a,b,c,d,k) in enumerate(panels):
            visible[b:d, a:c] = idx
        # A panel must come after any earlier panels covering pixels it owns.
        covered = {}
        for idx, (a,b,c,d,k) in enumerate(panels):
            for owner in np.unique(visible[b:d, a:c]):
                if panels[owner][4] != k:
                    covered[owner] = idx
        best = None
        for m, (a,b,c,d,k) in enumerate(panels):
            for n, (e,f,g,h,l) in enumerate(panels[:m]):
                if l != k:
                    continue
                x,y,r,s = min(a,e), min(b,f), max(c,g), max(d,h)
                w = visible[y:s, x:r]
                p = pixels[y:s, x:r]
                if not p.all():
                    continue
                before = w[p != k].min(initial=len(panels))
                if max(covered.get(n,-1), covered.get(m,-1)) >= before:
                    continue
                entry = ((s-y)*(r-x), n, m, before, (x,y,r,s,k))
                if best is None or entry < best:
                    best = entry
        if not best:
            break
        _, n, m, index, rect = best
        panels.insert(index, rect)
        del panels[m+(index <= m)]
        del panels[n+(index <= n)]
    return [(a,b,c,d,palette[k-1]) for a,b,c,d,k in panels]


def geometry(panels, mirror):
    # The two stems form a continuous north-south spine. Branches run out
    # to the surrounding hull. Keep the underside clear of the .39 rail lip.
    heights = np.full((32, 32), .40625)
    for l,t,r,b,color in panels:
        field = heights[t:b, l:r]
        bottom = field.max()
        x, y = (l+r)/2, (t+b)/2
        if x >= 24:
            label = 'Longitudinal pipe'
            top = .58 + .078 * max(0, 1-((x-28)/4)**2)
        elif x < 12:
            label = 'Outboard return'
            top = .54 + .108 * max(0, 1-((y-26.5)/5.5)**2)
        else:
            label = 'Clamped joint'
            top = .682 if x >= 15 else .655
        field[:] = max(top, bottom+.002)
        if mirror:
            l, r = 32-r, 32-l
        yield part(label, [(l-16)/32, (16-b)/32, float(bottom)],
                   [(r-16)/32, (16-t)/32, float(field.max())], '#%02X%02X%02X' % color[:3])
    for l, r in ((13, 16), (20, 23)):
        if mirror:
            l, r = 32-r, 32-l
        yield part('Support leg', [(l-16)/32, -.25, 0], [(r-16)/32, -.09375, .40625], '#17170F')


def models():
    right = frame(SOURCE+PAIRS[0][1]+'.rsi')
    panels = merged(right)
    for key, resource, side in PAIRS:
        owner = 'CMUBosenmoriExact'+key
        art = SOURCE+resource+'.rsi'
        mirror = side == 'Left'
        if mirror:
            assert frame(art).tobytes() == right.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes()
        parts = list(geometry(panels, mirror))
        assert len(parts) <= 128
        yield dict(type='cmu3DModel', id='CMU3DMapCryoStrut'+side, status='draft',
                   label='Cryogenic pipe support '+side, sourcePrototypes=[owner],
                   referencePrototype=owner, referenceRsi=art, referenceState='source',
                   referenceTint=TINT, bakedSpriteTint=TINT, sourceDirections=1,
                   useEntityRotation=False, placement='floor', parts=parts,
                   description='See SOURCES_MAP_CRYOSTRUTS.md.')


def author(check):
    export_batch(MODEL, 'author_map_cryostruts.py', list(models()), check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
