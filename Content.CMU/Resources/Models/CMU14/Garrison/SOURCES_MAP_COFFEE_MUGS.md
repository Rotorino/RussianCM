# Coffee mugs

The five printed base layers use their original world artwork. All three liquid marks come from the shared coffee cup. The prototype's sprite-level icon does not select a visible layer. The model references the existing icon-0 state for the shared RSI. The separate Base and Fill layers determine the actual appearance.

The front is sampled at 32 pixels per tile. Depth, rear glaze and foot are inferred. The UN base has a single stray alpha 1/255 texel above the rim at (22, 0), excluded from the physical model. Tools/three_d/author_map_coffee_mugs.py writes the source crops and assembly.

## Original RSI credits

- _RMC14/Objects/Consumable/Drinks/coffee_cup.rsi (CC-BY-SA-3.0) — Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/icons/obj/items/drinks.dmi
- _RMC14/Objects/Consumable/Drinks/weyacup.rsi (CC-BY-SA-3.0) — Made by SharkSnake98 on Github
- _RMC14/Objects/Consumable/Drinks/tsecup.rsi (CC-BY-SA-3.0) — Made by SharkSnake98 on Github
- _RMC14/Objects/Consumable/Drinks/clfcup.rsi (CC-BY-SA-3.0) — empty
- _RMC14/Objects/Consumable/Drinks/sppcup.rsi (CC-BY-SA-3.0) — empty
- _RMC14/Objects/Consumable/Drinks/uncup.rsi (CC-BY-SA-3.0) — empty
