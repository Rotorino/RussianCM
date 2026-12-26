# Loose bread, oranges, sausages and chicken tender

These five exact bindings cover eight saved Transform-only items across five maps. Fort McNeil has a cooked sausage on the firewood and two raw sausages on the table and tray. The two bread slices have 98 joined solids each. Crust, crumb, peel, casing and breading depths are inferred. None require new atlas slots.

Both Hybrisa Metro oranges have empty Appearance data. BotanySystem.Produce sets ProduceVisuals.Potency for harvested items. PotencyVisualsSystem only changes Sprite scale when that value is present. CMU3DSpriteAppearance.TryParts rejects nonunit scale, leaving scaled fruit to the original sprite.

The cooked sausage moves one pixel on each axis to keep a four-pixel margin above the upper log. The five burning frames contain non-solid flame art above the shared bed. The matched extinguished replay isolates the log surface from the overlapping flame art. The ledger records the number of rays crossing those flames separately from solid intersections. All six poses use the same support.

The placement ledger records original positions, display adjustments and skipped neighbors. The standalone and placed replays compare each source pixel against actual mesh triangles, then check support and neighboring geometry. Connected verification remains with the coordinating run.


Objects/Consumable/Food/Baked/bread.rsi. CC-BY-SA-3.0. Taken from tgstation and modified by potato1234x at https://github.com/tgstation/tgstation/commit/0631fe5bde73a68b4c12bdfa633c30b2cee442d5. Crostini created by Github user deathride58, baguette taken from tgstation at commit https://github.com/tgstation/tgstation/commit/7ffd61b6fa6a6183daa8900f9a490f46f7a81955, cotton made by mlexf (discord 1143460554963427380). Cotton baguette and crostini variants by JuneSzalkowska. Batard by SurrealShibe (GitHub)

Objects/Specific/Hydroponics/orange.rsi. CC-BY-SA-3.0. Taken from https://github.com/vgstation-coders/vgstation13/commit/1dbcf389b0ec6b2c51b002df5fef8dd1519f8068, inhands by mubururu_ (github), seed.png modified from https://github.com/space-wizards/space-station-14/pull/23210/files#diff-1ee24e9bb4023f490a3f87c861b65e459bd3fda10e688471cdf72b8a8aab381b by Chaoticaa (github), Growth stages, harvest, dead, and produce created by Chaoticaa (GitHub), inhands modified by Prole0 (GitHub)

_RMC14/Objects/Consumable/Food/meat.rsi. CC-BY-SA-3.0. Sausage taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/92da8f20ca971cc524f39c6ea560bf08a6a16479/icons/obj/items/food/meat.dmi, modified into cooked sprite by SurfinNinja

_RMC14/Objects/Consumable/Food/mre_contents.rsi. CC-BY-SA-3.0. Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/1cc75f29838f1dd7c6772bd5512716767a86a35f/icons/obj/items/food.dmi, SPP entries taken and renamed from cmss13-pve at https://github.com/cmss13-devs/cmss13-pve/blob/c4f882d5993d839696096c8d824d774b07d211ac/icons/obj/items/food.dmi
