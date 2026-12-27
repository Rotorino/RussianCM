"""The stock client uses the RSI prefix and replicated Dice.currentValue."""
RSI = 'Objects/Fun/dice.rsi'
DICE = {f'd{n}Dice':n for n in (4, 6, 8, 10, 12, 20)}


def faces(n):
    return {f'd{n}_{k}' for k in (range(10) if n == 10 else range(1, n+1))}


def snapshot(owner, state, defaults, saved):
    n = DICE[owner]
    die = {**defaults.get('Dice', {}), **saved.get('Dice', {})}
    value = die.get('currentValue', 20)
    result = f'd{n}_{value}'
    if (type(value) is not int or die.get('sides', 20) != n or die.get('multiplier', 1) != 1 or
            die.get('offset', 0) != int(n == 10) or state not in faces(n) or result not in faces(n)):
        return None
    return result
