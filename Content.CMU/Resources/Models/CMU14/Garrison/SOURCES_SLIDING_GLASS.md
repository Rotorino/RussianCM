# Sliding glass door

The `CMWindoor` model maps the four directional sprites onto the south-edge fixture
strip. The original door system selects the visible layer and frame. The offline
view uses the first frame for saved transitions. Pane depth, glass height, and
the concealed surfaces are inferred. Rendering uses the existing material alpha
cutoff. The generator retains the original texture alpha.

Run `python Tools/three_d/author_sliding_glass.py` to rebuild this entry.
The sprites in `_RMC14/Structures/Doors/Windoors/windoor.rsi` and the derivative
textures use [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/f7b9367cb5c083a8c052a40dece9417031e28ffe/icons/obj/structures/doors/windoor.dmi
