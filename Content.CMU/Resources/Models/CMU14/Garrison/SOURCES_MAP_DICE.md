# Gaming dice and drawstring bag

`Objects/Fun/dice.rsi` is licensed under CC-BY-SA-3.0.

Taken from vgstation at https://github.com/vgstation-coders/vgstation13/commit/1cdfb0230cc96d0ba751fa002d04f8aa2f25ad7d. Edited by ElectroSR.

`Tools/three_d/author_map_dice.py` uses all 60 die faces and the dicebag state.
The relief follows the exposed pixel silhouettes, with estimated facet heights,
rim and fabric depth. Source numerals, pips and edge colors remain on the upward faces.
Each die uses the same supporting footprint for every roll.

The stock client selects the first layer by its existing prefix and replicated Dice
currentValue. The d10 uses values 0 through 9. The other five dice count from one.
Saved maps use the same value, including USS Bush d12 UID 3350 showing eight.
The drawstring bag uses its single stock sprite without rendering stored contents.
Placement follows the local support and draw order while keeping each saved planar pivot.
