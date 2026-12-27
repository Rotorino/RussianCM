# Gun Game

Run `setgamepreset CMUGunGame` with round admin permissions in the lobby before the normal map preloads. This selects Gun Game for one round and leaves time for players to customize their look and ready up. Have at least two players ready. The server rolls a planet from the Colony Fall and Distress Signal pools. Gun Game is hidden from regular votes. Use `forcepreset CMUGunGame` only to start immediately.

## Lobby customization

The Gun Game armory replaces the lobby lineup while this preset is selected. If the match has already started, choose your look and press **Join Gun Game** to enter at stage one. The server still enforces the round's late-join setting.

If you chose **Observe**, press **Join Gun Game** on the ghost toolbar to enter at stage one with your selected look. If you ghosted during a fight, the same button returns you to your fighter at your current stage with your health and gear intact. If your body is gone, the usual respawn rules apply.

Choose a slot along the top, then pick a thumbnail. The slashed circle clears optional gear. Uniforms, jackets, headwear, masks and eyewear each have 63 choices. Gloves have 42 and footwear has 56. The Hair tab offers 62 hairstyles and a bald option. Older saved outfits open with no hair selected.

Each slot remembers its own tint. Drag on the wheel and use the brightness strip, enter a hex color and press Enter, or choose one of 28 swatches. Switch to Xeno to tint the xeno independently. Xeno brightness stays at or above 70% and saturation at or below 75% for visibility. Shuffle rolls a complete look and Reset restores the defaults.

Click an empty `+` slot, name the current outfit and save. Click a saved name to wear it. Use `...` to replace the slot with your current look or delete it. The six slots live on this computer. Only the equipped appearance goes to the server.

Use the arrows beside the rotation button to turn the marine, or pause automatic rotation to inspect a side. Automatic rotation starts paused when reduced motion is enabled.

The server remembers each player's choices for the round. Human stages draw clothing directly on the character sprite. These visuals grant no armor, inventory space or item effects. All gun stages get the same functional ammo pouch. Xeno stages keep their caste and strain sprites with the selected color tint. Other creatures keep their usual appearance. Choices survive respawns and stage changes without changing saved characters.

## Soundtrack

Open **Soundtrack** from the armory or below the radar in the upper right of the match HUD. Enable **Play in match** to hear music during Gun Game. Search the jukebox catalog and check the tracks you want. **Clear** empties the playlist and **All** restores the whole catalog. **Shuffle** plays the selection in random order. During play, press **Skip** to advance to the next song.

Music starts off. Your playlist, volume, shuffle and playback preferences are saved locally. Only you hear your music.

## Playing

OOC stays available during Gun Game. Admins can still toggle it for the round.

Everyone follows the same 32-stage ladder, including late joiners. The server picks 24 guns, four creature threats and four xenos. Each round starts with a random pistol and ends as one of the four randomly selected xenos. Ravagers and their strains are excluded. No stage repeats. At least one gun separates every pair of nonhuman stages.

The six possible threats are the ape, invasive carp, spider biomorph, grunt biomorph, Wendigo and Lesser Wendigo. Arena biomorphs cannot spread infection, and creatures can attack others of their own kind.

Bringing another contestant from alive to critical or directly to dead advances you one stage and restores full health at your current position. A death following a crit gives no extra credit. The downed player respawns outside the border at their current stage. Self-inflicted and environmental downs give no credit. A down on the last stage wins the round.

The HUD shows your stage at the top. A translucent feed on the left shows up to three recent advances for six seconds each. The leader stays above the feed from the first advance onward. A tie goes to whoever reached that stage first.

The upper-right radar shows you in mint and nearby opponents in amber, including through walls. The inner ring marks 10 tiles and the outer ring marks 20. It updates every 0.4 seconds. Spawning, respawning or being relocated hides you from other players' radar for four seconds. You can still take damage. Advancing in place does not reset that timer.

The mint border marks the safe area in the world and on the tactical map. During a move, the old border turns dashed coral and a yellow ring travels to the mint border. An arrow points toward the destination when you're outside it. New spawns use the new area immediately. Get inside before the countdown ends to keep your position. Anyone still outside teleports to a spawn point beyond the new border with their current body, damage and equipment.

Gun Game players see warm daylight outdoors, indoors and in caves. Walls still block sight.

## Tuning the round

Edit the four lists in [gun_game.yml](../../Resources/Prototypes/CMU14/RoundSetup/GameModes/gun_game.yml). Keep each weapon or creature unique across the lists.

- `pistols` supplies the opener. Unused pistols join `weapons` for the remaining 23 gun stages. Keep at least one pistol and at least 24 guns in total.
- `threats` needs at least four playable creatures.
- `xenos` needs at least four castes or strains. Any of them can be the finale.

Use a playable entity prototype for `body`, including a direct strain prototype for a specialized xeno. The optional `label` is a Fluent key for the stage name. Gun stages use a loaded `weapon` prototype and a matching `magazine`. The pouch holds two spare magazines, speedloaders or handfuls of shells.

The default `radius` is 32 tiles. Each `moveInterval` of 90 seconds starts a new rotation with a `moveWarning` of 30 seconds. Keep the warning shorter than the interval. The centers come from area labels and spawn markers on the primary map level.

Joins, respawns and forced teleports use the same connected, walkable ground. The search starts `spawnOffset` tiles beyond the border and spans three times `spawnSpacing`. Both settings default to 6, so players land at least 38 and less than 56 tiles from the center.

The server searches outward for a spot at least six tiles from other fighters and out of sight within the game's 16-tile examine range. If all available spots are exposed, it picks the one visible to the fewest opponents. It rechecks the floor before placing each player, excluding blocked tiles, space, empty or void floors, lava, chasms and tile fires.

When no spot has six tiles of clearance, the server picks the spot farthest from its nearest fighter, keeping at least one tile of clearance. If the entire rim is full, incoming players and fighters waiting to respawn get an observer view. The server retries every half second and puts them into the fight automatically when a spot opens.

## Playtest

Compare stage two for a round-start player and a late joiner. Check that another player sees the chosen outfit and tint after each body change and the old weapon disappears. Test a delayed crit, a direct kill, and xeno against xeno. During a move, keep one player inside and another outside. Check their positions, health and stage after the countdown. Verify the final crit announces the correct winner and ends the round. Start a second round to check that the middle stages shuffle again.
