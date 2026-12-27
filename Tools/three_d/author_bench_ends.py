"""Sectional ends and bench segments for Banerjee's Canal and Solaris."""
from hashlib import sha256

from PIL import Image, ImageChops
import yaml
import build_models as bm
from author_architecture_sectional_couches import couch_parts
from author_redux_coverage import Sources
from map_fixture_batch import RSI_YAW_OFFSET

WORLD_FILE = 'cmu_map_bench_ends.yml'
BROWN = '_RMC14/Structures/Furniture/Couches/brown_couch_alt.rsi'
MODELS = (
    ('RMCCouchEndAlt', '_RMC14/Structures/Furniture/Couches/couch_alt.rsi', 'couch_end'),
    ('RMCCouchEndLowerBrownAlt', BROWN, 'couch_end_lower'),
    ('RMCCouchEndUpperBrownAlt', BROWN, 'couch_end_upper'),
    ('RMCBenchMid', '_RMC14/Structures/Furniture/bench.rsi', 'bench_mid'),
    ('BenchComfy', 'Structures/Furniture/Bench/comf_bench.rsi', 'bench_solo_base'),
)


class Finishes:
    def __init__(self):
        self.root = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/BenchEnds'
        self.root.mkdir(parents=True, exist_ok=True)
        self.entries = {}

    def surface(self, image):
        uid = 'CMU3DBenchEndArt' + sha256(bytes(image.size) + image.tobytes()).hexdigest()[:20]
        if uid not in self.entries:
            image.save(self.root / (uid + '.png'))
            self.entries[uid] = dict(type='cmu3DSurface', id=uid, atlasIndex=53701+len(self.entries),
                                     texture=f'/Textures/CMU14/ThreeD/BenchEnds/{uid}.png')
        return uid


def build():
    art = Sources()
    batch = Finishes()
    models = []
    for owner, rsi, state in MODELS:
        poses = ['CMU3DBenchEnd' + owner + suffix for suffix in ('South','North','East','West')]
        for d, uid in enumerate(poses):
            image = art.frame(rsi, state, d)
            if owner == 'BenchComfy':
                # Solaris uses a gray-blue base under a separate uncolored cover.
                tint = Image.new('RGBA', image.size, '#767e82')
                base = ImageChops.multiply(image, tint)
                image = Image.alpha_composite(base, art.frame(rsi, 'bench_solo_cover', d))
            parts = couch_parts(batch, image, d)
            models.append(dict(type='cmu3DModel', id=uid, label=owner + ' seat segment', status='draft',
                               sourcePrototypes=[owner] if d==0 else [], referencePrototype=owner,
                               referenceRsi=rsi, referenceState=state, referenceDirection=d, sourceDirections=4,
                               directionalModels=poses, yawOffset=RSI_YAW_OFFSET[d], useEntityRotation=True,
                               description='Source panels fitted to the existing sectional cushion and rail heights.',
                               parts=parts))
    # CMU14 - keep the original texture slots stable. The layered solo
    # bench poses now come from author_map_padbenches.py.
    models = [m for m in models if m['referencePrototype'] != 'BenchComfy']
    credits = [f"{path}: {meta['license']}. {meta['copyright']}" for path,meta in sorted(art.metadata.items())]
    (batch.root/'LICENSE.txt').write_text('\n'.join(credits)+'\n',encoding='utf-8')
    (bm.WORLD_SOURCE/WORLD_FILE).write_text(
        yaml.safe_dump([*models,*batch.entries.values()],sort_keys=False,width=110),encoding='utf-8')


if __name__ == '__main__':
    build()
