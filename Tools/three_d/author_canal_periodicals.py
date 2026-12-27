"""Additional saved issues that reuse the original Boots and Orrery covers."""
import copy
from pathlib import Path

import yaml


ISSUES = {
    'RMCMagazineBootsN07': ('RMCMagazineBootsN117', 'icon-1'),
    'RMCMagazineWeYaOrreryN217': ('RMCMagazineWeYaOrreryN175', 'icon-2'),
    'RMCMagazineWeYaOrreryN258': ('RMCMagazineWeYaOrreryN175', 'icon-2'),
}


def author(world, output):
    models = yaml.safe_load((world / 'cmu_map_periodicals.yml').read_bytes())
    entries = []
    for issue, (prototype, state) in ISSUES.items():
        reference, = [m for m in models if m['referencePrototype'] == prototype]
        if (reference['referenceState'] != state or set(reference['spriteStates']) != {state}
                or reference['referenceRsi'] != '_RMC14/Objects/Misc/boots_magazine.rsi'):
            raise ValueError('Review the original periodical art before adding an issue.')
        draft = copy.deepcopy(reference)
        draft.update(id='CMU3DMapPeriodical' + issue, label=issue,
                     referencePrototype=issue, sourcePrototypes=[issue])
        entries.append(draft)
    output.mkdir(parents=True, exist_ok=True)
    file = output / 'cmu_canal_periodicals.yml'
    file.write_bytes(yaml.safe_dump(entries, sort_keys=False).encode())
    return entries


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[2]
    world = root / 'Content.CMU/Resources/ThreeD/Prototypes/World'
    author(world, world)
