"""Bind the Mohawk's empty utility slots to the stock equipment grille."""
import yaml
import build_models as bm
from empty_utility_mount import MOHAWK_MODULES


def main():
    source, = [row for path in bm.WORLD_SOURCE.glob('*owl*.yml') for _,rows in bm.model_files(path)
               for row in rows if row['id']=='CMU3DMapEmptyUtilityMount']
    models = [dict(source, id='CMU3DEmpty'+p, referencePrototype=p, sourcePrototypes=[p],
                   label='Empty Mohawk internal utility mount',
                   description='The empty stock equipment grille reuses the Owl fixture surfaces. Installed equipment uses the live attachment visualizer.')
              for p in sorted(MOHAWK_MODULES)]
    (bm.WORLD_SOURCE/'colony_architecture_mohawk_utility_bases.yml').write_text(
        yaml.safe_dump(models,sort_keys=False,width=110), encoding='utf-8')


if __name__=='__main__':
    main()
