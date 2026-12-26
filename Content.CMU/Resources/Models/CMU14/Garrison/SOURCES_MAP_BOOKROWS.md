# Library bookcase

Bookshelf and BookshelfFilled share the wood case, fixed book-0 layer and StorageFillLayers.Fill. The static book-0 pixel matches the back panel. The fill visualizer selects book-0 through book-20 from the actual storage usage. The model stores the empty case once and overlays the current spines for the live renderer and each exported library pose.

The two random shelves in Gixens Caverns show the original pre-fill state in saved previews. The map file has no rolled contents. The live renderer follows the client fill layer after initialization. Overridden or unknown saved contents stay on the native path.

Case depth, recessed shelves and spine thickness are inferred. The pair in Tartarus Prison renders 0.042 tile east as a unit to clear the 0.04-tile Hybrisa wall trim. This placement correction requires an adjacent case on the same grid and space at the opposite end.

Structures/Furniture/bookshelf.rsi. CC-BY-SA-3.0. Taken from cev-eris at commit https://github.com/discordia-space/CEV-Eris/commit/f777c8ddf7a529b002df17909566d5d93b8ad201 and edited by Kit0vras (github)
