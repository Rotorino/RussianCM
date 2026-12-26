"""CMU14. Keep native Vector3 values scalar in exported model prototypes."""
from math import isfinite


def native_part_bounds(value):
    """Convert part bounds for Robust without mutating the geometry used by the author."""
    if isinstance(value, list):
        return [native_part_bounds(item) for item in value]
    if not isinstance(value, dict):
        return value

    result = {}
    for key, item in value.items():
        if key in ('min', 'max') and isinstance(item, (tuple, list)):
            if len(item) != 3 or not all(isfinite(n) for n in item):
                raise ValueError(f'Invalid part {key} {item!r}')
            result[key] = ', '.join(map(str, item))
        else:
            result[key] = native_part_bounds(item)
    return result
