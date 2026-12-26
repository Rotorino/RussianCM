# Exposed gas pipes and manifolds

The half pipe, straight run, elbow, tee and four-way cross use the original four directions from each of the three atmospheric pipe RSIs. The primary lane shares bindings across the SS14, CMU and RMC prototypes. Secondary and tertiary lanes share bindings across SS14 and CMU. All four manifold bindings use the six-port distribution header.

Both CMU pipe risers inherit the primary four-way body, paint layer and local connection sleeves.
The cross-deck direction affects the server's paired node. The stock client has no separate direction artwork.
Saved floors continue to control visibility through SubFloorHide.

The source RSIs `Structures/Piping/Atmospherics/pipe.rsi`, `pipe_alt1.rsi` and `pipe_alt2.rsi` credit tgstation and edits by chromiumboy under CC BY-SA 3.0. Their metadata separately credits alzore_ for in-hand art and Menshin for the trinary connector. The header and its three long branch states use `Structures/Piping/Atmospherics/manifold.rsi`, also credited to tgstation and chromiumboy under CC BY-SA 3.0. [Pipe source revision](https://github.com/tgstation/tgstation/tree/57cd1d59ca019dd0e7811ac451f295f818e573da) · [Manifold source revision](https://github.com/tgstation/tgstation/commit/662c08272acd7be79531550919f56f846726eabb)

Five-pixel ports locate the round barrels and cast junctions. The finish follows the crowns, including the open bore at the tile edge. Connection collars and manifold branches use their own directional frames. The tube cross-sections, depths and unseen undersides are inferred. Overhead triangle replay of all 88 private assets matched 12,261 painted source samples.

The saved renderer checks subfloor cover and reciprocal anchored pipe nodes on the same grid, group and lane. It reads paint from the atmospheric component and selects each connector in the local pipe direction. The native selector reads the visible body and connection layers after the original visualizers apply appearance data. Scanner and sandbox reveal use native sprite presentation.

At a crossing, the upper barrel follows the stock sprite draw order. The live renderer resolves ties using the client entity UID. The saved renderer reconstructs map-load allocation order from the migrated prototype groups and their entity lists. This changes the upper pipe at nine painted crossings across legacy station and USS Bush deck 0. A short inferred coupling inside each connected collar returns the raised pipe to its neighbor's centerline. Triangle replay of all 76 painted crossings matched all 4,418 overlapping source samples.

Run `python Tools/three_d/author_map_gas_pipes.py --check` to compare the dedicated model records, painted surfaces and private GLBs with their sources.
