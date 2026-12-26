"""Fit the stock red glazing to the measured engine-bay envelope, retaining its source surfaces."""
import yaml

import build_models as bm
import scene
from author_ship_hulls import box


def fitted_parts(source, cable):
    south = source['referenceDirection'] == 0
    parts = []
    for part in source['hunterWindowStates']['rwindow']:
        x0, y0, _ = scene.finite_vector(part['min'], 3)
        x1, y1, _ = scene.finite_vector(part['max'], 3)
        if south:
            # The source occupies the southern 18 rows. The undercut spans the
            # central cable tracks, leaving the two outer sill ends on the deck.
            datum = .018 if cable else 0
            low = .5 + y0 + datum
            high = .5 + y1 + datum
            if cable and y0 == -.5 and (x1 <= -.3 or x0 >= .3):
                low = 0
            start, end = (x0, -.5, low), (x1, -.46875, high)
            axis = 'XZ'
        else:
            # The directional side strips end against the back of the front pane.
            start = (x0, -.46875 + (y0+.5)*.96875, 0)
            end = (x1, -.46875 + (y1+.5)*.96875, .5625)
            axis = 'XY'
        parts.append(box(part['label'], start, end, part['color'], surface=part['surface'], surfaceAxis=axis))
    return parts


def main():
    source = bm.WORLD_SOURCE/'colony_architecture_red_hunter_glazing.yml'
    models = []
    for _, entries in bm.model_files(source):
        for base in entries:
            if base['type'] != 'cmu3DModel' or base['referenceDirection'] == 1:
                continue
            for cable in ([False, True] if base['referenceDirection'] == 0 else [False]):
                parts = fitted_parts(base, cable)
                model = dict(base, id=base['id']+('CableBay' if cable else 'OxygenBay'),
                             sourcePrototypes=[], parts=parts, hunterWindowStates={'rwindow': parts},
                             description='Stock red machinery guard. The southern 18 painted rows set the inferred '
                             'height at 1/32 tile per pixel. Front depth and corner returns are inferred. '
                             'The lower-bay sill clears the measured 0.018-tile cable tracks.')
                models.append(model)
    assert len(models) == 4
    destination = bm.WORLD_SOURCE/'colony_architecture_hunter_bay_glass.yml'
    destination.write_text(yaml.safe_dump(models, sort_keys=False, width=110), encoding='utf-8')


if __name__ == '__main__':
    main()
