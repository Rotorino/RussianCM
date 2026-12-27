"""Reserve private draft slots without modifying the model tree during connected tests."""
from itertools import chain
import re

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
import build_models as bm
from surfaces import MAX_SURFACES


DRAFTS=GENERATED/'architecture-private-models'


class StagedBatch(SurfaceBatch):
    def __init__(self,name,folder,prefix):
        DRAFTS.mkdir(parents=True,exist_ok=True)
        self.output=DRAFTS/('colony_architecture_'+name+'.yml')
        self.folder=bm.ROOT/'Content.CMU/Resources/Textures/CMU14/ThreeD'/folder
        self.folder.mkdir(parents=True,exist_ok=True)
        self.prefix=prefix
        self.entries={}
        self.credits=set()
        self.bound=set()
        self.previous={}
        used=set()
        for path in sorted(chain(bm.WORLD_SOURCE.glob('*.yml'),DRAFTS.glob('*.yml'))):
            raw=path.read_bytes()
            used.update(map(int,re.findall(rb'\batlasIndex:\s*(\d+)',raw)))
            if path==self.output:
                self.previous={m['id']:m['atlasIndex'] for _,group in bm.model_files(path)
                               for m in group if m['type']=='cmu3DSurface'}
            else:
                self.bound.update(x.decode() for x in re.findall(rb'(?m)^  - (\w+)\r?$',raw))
        self.free=(i for i in chain(range(14000,20480),range(4096,14000),range(20480,MAX_SURFACES+1)) if i not in used)


def staged_build(out,source,inventory,extra):
    import surfaces
    from architecture_colmartech_context import build
    # Like the normal private context, plus the draft surfaces.
    atlas=out/'scoped'
    atlas.mkdir(exist_ok=True,parents=True)
    with (atlas/'atlas.yml').open('wb') as stream:
        for path in [*sorted(bm.WORLD_SOURCE.glob('*.yml')),source]:
            raw=path.read_bytes()
            for chunk in (b'\n'+raw).split(b'\n- type: cmu3DSurface')[1:]:
                stream.write(b'- type: cmu3DSurface'+chunk.split(b'\n- type:')[0]+b'\n')
    surfaces.SOURCE=atlas
    build(out,str(source),inventory,extra)
