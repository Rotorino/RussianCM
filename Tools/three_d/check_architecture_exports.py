"""Export or compare architecture GLBs in this batch's private review directory."""
import argparse
from pathlib import Path
import tempfile

import build_models as bm

EXPORTS = Path(tempfile.gettempdir()) / 'cmu-architecture-review-glbs'


def main(names, check):
    EXPORTS.mkdir(parents=True,exist_ok=True)
    paths = [bm.WORLD_SOURCE / ('colony_architecture_' + name + '.yml') for name in names]
    count = 0
    for path in paths:
        for model in bm.load_models(path):
            payload = bm.glb_bytes(model)
            assert payload[:4] == b'glTF'
            target = EXPORTS / (model['id'] + '.glb')
            if check:
                assert target.read_bytes() == payload, target
            else:
                target.write_bytes(payload)
            count += 1
    print(f'{count} architecture GLBs {"compared" if check else "written"} in {EXPORTS}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batches',nargs='+')
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    main(args.batches,args.check)
