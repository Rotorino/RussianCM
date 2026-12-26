"""Build the two-tier metal wall shelf from its stock frame."""
import numpy as np

from author_architecture_shop_cabinets import CabinetSurfaces
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, serialize
from build_models import vector


def main():
    batch = CabinetSurfaces('shop_shelves', 'ShopWallShelves', 'CMU3DShelfPaint')
    art = Sources()
    rsi = 'Structures/Storage/Shelfs/metal.rsi'
    image = art.frame(rsi, 'base')
    y,x = np.indices((32,32))
    profiles = [
        ('Side upright', (x<6)|(x>=26), -.71,-.50),
        ('Upper cornice', y<7,-.73,-.50),
        ('Middle shelf', (y>=13)&(y<=15),-.74,-.50),
        ('Lower shelf', y>=22,-.74,-.50),
        ('Recessed back', y>=0,-.53,-.50),
    ]
    parts = assembly(batch,image,'Metal shelf','base',0,profiles=profiles,pixels_per_tile=32)
    for part in parts:
        for key in ('min','max'):
            pos = list(vector(part[key]))
            pos[2] += 1
            part[key] = pos
    model = dict(type='cmu3DModel',id='CMU3DShopWallShelfMetal',status='draft',label='Metal wall shelf',
        sourcePrototypes=['ShelfMetal'],referencePrototype='ShelfMetal',referenceRsi=rsi,referenceState='base',
        sourceDirections=1,useEntityRotation=True,wallMounted=True,fitInsideWall=True,
        backWallMountTargets=['RMCWallHybrisa'],parts=parts,
        description='Two shelf ledges, recessed back and full original frame. Installed height and depth are inferred.')
    batch.credit(rsi,art.metadata[rsi])
    batch.write(serialize([model]))


if __name__ == '__main__':
    main()
