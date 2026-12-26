# Dropped pill canisters and flare cartons

The generated surfaces and geometry retain CC BY-SA 3.0. The source PNGs are
from CMSS13 and are preserved in the following RSI directories under Resources/Textures.

* _RMC14/Objects/Chemistry/pill_canister.rsi credits
  [chemistry.dmi](https://github.com/cmss13-devs/cmss13/blob/311e8f06c0eae7c6a0ab71ba04943c93c55850eb/icons/obj/items/chemistry.dmi).
* _RMC14/Objects/Storage/boxes.rsi credits
  [storage.dmi](https://github.com/cmss13-devs/cmss13/blob/71d46ee8057d19b12e1495419cb299d2fedef6cc/icons/obj/items/storage.dmi),
  [the second storage revision](https://github.com/cmss13-devs/cmss13/blob/c648dca374ddee1c80f61ab88678c287356fa66f/icons/obj/items/storage.dmi)
  and [boxes.dmi](https://github.com/cmss13-devs/cmss13/blob/b6f4841b5768599c0fcf58a21fd88536a9959c2c/icons/obj/items/storage/boxes.dmi).

Tools/three_d/author_map_smallcases.py maps four original bottle colors to the
open and closed stock caps. Three prototypes share the plain orange body.
A body recolored by the chem master remains under the original sprite system.
Storage initializes closed. The default carton starts with eight occupied
slots and its empty layer takes over only when all slots are vacant.
Unproven saved overrides are excluded. Curvature, folds and thickness are inferred.

The portable replay covers saved defaults and a separate simulated pose with
all caps open and cartons empty. The latter checks placement and exported
triangles independently of the live visualizer. In Hybrisa the four bottles
are displayed as two pairs with the front pair on top, retaining individual
identities and unmodified transforms. Narrow edge adjustments clear rack trim,
a lamp and a roller bed. Canister 5916 retains its original anchor above a pen.
See smallcases-placement-review.json for supports, offsets and sampled contacts.
