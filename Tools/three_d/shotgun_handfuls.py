"""CMU14. Select the same opaque base layer as StackSystem and ItemCounterSystem."""
from functools import cache
import inventory

SOURCE = 'Resources/Prototypes/_RMC14/Entities/Objects/Weapons/Guns/Shotguns/shotgun_handfuls.yml'
RSI = '_RMC14/Objects/Weapons/Guns/Ammunition/Handfuls/shotgun_handfuls.rsi'
SHELLS = {
    'RMCShellShotgunBeanbag': 'beanbag_slug',
    'RMCShellShotgunBuckshot': 'buckshot_shell',
    'RMCShellShotgunFlechette': 'flechette_shell',
    'RMCShellShotgunIncendiary': 'incendiary_slug',
    'RMCShellShotgunIncendiaryBuckshot': 'incen_buckshot',
    'RMCShellShotgunSlug': 'slug_shell',
}


@cache
def maximum(project, stack_type):
    records = inventory.load_yaml((project / SOURCE).read_text(encoding='utf-8'))
    rows = [r for r in records if r.get('type') == 'stack' and r.get('id') == stack_type]
    if len(rows) != 1 or rows[0].get('parent'):
        return None
    return rows[0].get('maxCount')


def pose(project, defaults, saved, layer, states):
    source = defaults.get('Stack', {})
    change = saved.get('Stack', {})
    stack_type = source.get('stackType')
    if stack_type not in SHELLS:
        return None, 'Missing shotgun stack prototype'
    prefix = SHELLS[stack_type]
    levels = [prefix + '_' + str(i) for i in (1, 1, 2, 3, 4, 5)]
    base = dict(state=levels[0], map=['base'])
    count = change.get('count', source.get('count'))
    limit = maximum(project, stack_type)
    if (type(count) is not int or type(limit) is not int or limit != 5 or not 1 <= count <= limit or
            set(change) - {'count', 'type'} or source.get('layerStates') != levels or
            source.get('baseLayer') != 'base' or source.get('composite', False) or
            source.get('layerFunction', 'None') != 'None' or set(states) != set(levels) or layer != base or
            defaults.get('Sprite', {}).get('sprite') != RSI or 'Appearance' not in defaults or
            {'Sprite', 'Appearance'}.intersection(saved) or
            {'GenericVisualizer', 'StackLayerThreshold', 'ItemCounter', 'RandomSprite'}.intersection(
                defaults.keys() | saved.keys())):
        return None, 'Handful requires the stock layer order, five-shell limit and a known count'
    # RoundToEqualLevels truncates below the maximum and caps at the final level.
    return levels[min(len(levels) - 1, count * len(levels) // limit)], None
