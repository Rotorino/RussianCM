# TrashBag

The four dropped states icon-0 through icon-3 come from Resources/Textures/Objects/Specific/Janitorial/trashbag.rsi. SharedStorageSystem supplies a fill level and StorageFillVisualizerSystem selects the corresponding sprite. Saved export accepts only proven empty sacks. Worn and held art stays with the clothing and item systems.

The silhouette and folds use the original artwork. The inferred depth increases with fill. Five saved offsets have no replicated visual owner, so these placements use the initialized prototype pivot. On the cart occupied by a light replacer the empty sack shifts 0.4375 tiles left onto the free basket lip. The saved transform remains intact.

CC-BY-SA-3.0. Taken from tgstation at https://github.com/tgstation/tgstation/commit/f8f4aeda930fcd0805ca4cc76d9bc9412a5b3428
