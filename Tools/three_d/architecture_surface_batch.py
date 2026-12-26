"""Stable atlas allocation and original-art attribution for an architecture batch."""
from hashlib import sha256
from itertools import chain
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic, sleep

import yaml

import build_models as bm
from surfaces import MAX_SURFACES


class SurfaceBatch:
    def __init__(self,name,folder,prefix):
        self.output=bm.WORLD_SOURCE/('colony_architecture_'+name+'.yml')
        self.folder=bm.ROOT/'Content.CMU/Resources/Textures/CMU14/ThreeD'/folder
        self.folder.mkdir(parents=True,exist_ok=True)
        self.prefix=prefix
        self.entries={}
        self.credits=set()
        self.previous={}
        self.bound=set()
        used=set()
        for path in bm.WORLD_SOURCE.glob('*.yml'):
            for row in yaml.load(path.read_bytes(),Loader=yaml.CSafeLoader):
                if row['type']=='cmu3DSurface':
                    if row['atlasIndex'] in used:
                        raise ValueError(f"Duplicate atlas slot {row['atlasIndex']} at {path.name}: {row['id']}")
                    used.add(row['atlasIndex'])
                    if path==self.output:
                        self.previous[row['id']]=row['atlasIndex']
                if path!=self.output:
                    self.bound.update(row.get('sourcePrototypes',[]))
        slots = chain(range(14000, 20480), range(4096, 14000), range(20480, MAX_SURFACES + 1))
        self.free = (index for index in slots if index not in used)

    def surface(self,image,*,role=''):
        digest=sha256(role.encode()+bytes(image.size)+image.tobytes()).hexdigest()[:20]
        uid=self.prefix+digest
        if uid not in self.entries:
            image.save(self.folder/(uid+'.png'))
            self.entries[uid]=dict(type='cmu3DSurface',id=uid,
                atlasIndex=self.previous[uid] if uid in self.previous else next(self.free),
                texture=f'/Textures/CMU14/ThreeD/{self.folder.name}/{uid}.png')
        return uid

    def credit(self,rsi,meta):
        self.credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")

    def write(self,models):
        refs=[ref for m in models for ref in m.get('sourcePrototypes',[])]
        assert len(set(refs))==len(refs) and self.bound.isdisjoint(refs)
        with NamedTemporaryFile('w', dir=self.output.parent, suffix='.tmp', delete=False, encoding='utf-8') as temp:
            staged=Path(temp.name)
            yaml.safe_dump([*models,*self.entries.values()],temp,sort_keys=False,width=110)
        try:
            deadline = monotonic() + 20
            while True:
                try:
                    staged.replace(self.output)
                    break
                except PermissionError as error:
                    # Concurrent Windows readers may briefly deny delete sharing.
                    if getattr(error, 'winerror', None) not in (5, 32) or monotonic() >= deadline:
                        raise
                    sleep(.1)
        finally:
            staged.unlink(missing_ok=True)
        (self.folder/'LICENSE.txt').write_text('\n\n'.join(sorted(self.credits))+'\n',encoding='utf-8')
