# Portable ground items

These draft models cover 241 item prototypes in 227 distinct combinations of source art and shape. The single visible 32 by 32 ground state supplies the plan view. Every painted texel occupies its own footprint at 32 pixels per tile. Grouped rectangles form closed solids. The profiles in `author_portable_items.py` estimate thickness, raised features, side colors and unseen surfaces. The base rests on the supporting surface. Held and worn poses are outside this batch.

Each entry in `portable_items.json` gives the owners, shape profile, RSI, state and source image hash. `portable_sources.json` preserves the corresponding RSI directory, artist credits, license and metadata hash. The source licenses apply to the derived artwork. Check the noncommercial entries before distributing the collection.

Run `python Tools/three_d/author_portable_items.py` from the project root after loading the matching prototype library. Rebuilding uses atlas slots 55967 through 59090. The live scene preserves partial opacity on textures with the CMU3DPortableAlpha prefix. Unknown states and unsupported sprite overrides use the existing fallback.
