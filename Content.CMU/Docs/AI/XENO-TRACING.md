# Inspecting xeno AI decisions

The mixed-caste combat system keeps the latest 4,096 samples across all its NPCs for the current round. This works for admin deployments and Deep Shaft. A player controlling a body is excluded.

Admins can use these console commands.

| Command | Result |
| --- | --- |
| `xenotrace dump` | Show the last 100 samples in memory. |
| `xenotrace dump 1234` | Show the last 100 retained samples for network entity 1234. This still works after its death. |
| `xenotrace on 1234` | Write new samples for that xeno to the server log. |
| `xenotrace on` | Write new samples for all combat NPC xenos. Use for a short fight to compare packmates. |
| `xenotrace off` | Stop writing samples to the server log. Round restart also stops the stream and clears history. |

Use the number after `id=` in a dump. Each server has one active log filter. The stream starts disabled. Hosts can use `serverlogs --follow xenotrace` and `serverlogs --stop` on servers with the live log directory configured. For offline review, filter the log for `[xenotrace]` and keep the surrounding samples from the other castes.

## Reading a fight

Samples use simulation seconds. The server checks each living NPC at most four times per second and records changes, damage, ability use and a heartbeat every two seconds. The first update after incapacitation records `alive=False`. A sample describes the preceding AI update. Decisions shorter than the sample interval can be missed.

- Compare `at`, `goal` and `steer` across time. Positions are grid tiles. A blank goal can mean no movement order or steering directly at an entity. Repeated coordinates while steering toward the same tile warrant checking the route.
- `target` is a network ID. `seen` is a reported firing position or the last sighting, which can be stale. The trace never looks up a hidden enemy's current position.
- `action` and `reason` give the decision and the AI's last plan explanation. `ability` shows the latest counted ability since the previous sample. A channel start does not guarantee an impact.
- `damageIn` and `damageOut` total the combat system's marine damage events since the last sample. `wounds` measures damage relative to incapacitation.
- For a withdrawal, compare `shelter` and `at` with `rest`. `options` counts candidate endpoints examined during the last route search. `risk` is the selected endpoint penalty for nearby rifles and shallow cover. `cost` is travel cost including exposure along the route. Neither number is a probability. A temporary shelter can be dry or unsafe to rest on.
- For a possible group attack, compare `attackers` (melee fighters with overlapping arrival times), `expected` (estimated group damage), `exposure` (predicted fraction of this fighter's health spent, including existing wounds and escape) and `commit`. A commitment is permission to push. Stuns, blocked landings and an unsafe exit can still interrupt it. Zero attackers can mean the fighter never found a viable pair.
- An occupied vehicle can appear as `target`. Check the vehicle's frame or hardpoints separately for damage.

## Directing a pack

Open `cmu-xenos` as an admin and select a pack. Click the diagram to preview a destination or use the location fields. The amber ring shows the chosen radius. A click alone issues no order.

- **Set zone and resume autonomy** saves one connected area per pack on its current grid. Choose 8, 14, 22, 40, 64 or 96 tiles. The green circle shows the survey limit. Rock, lava and welded doors can leave parts of that circle inaccessible. Reissue the zone after opening a new section.
- **Patrol** sends groups to different posts. Recent sightings redirect them. **Auto-fortify** assigns Drones and Hivelords to construction. Green dots show friendly weed sources. Blue-gray tiles are planned and purple tiles are complete. The Compact layout fits small rooms.
- **Assault** gives fighters a destination. They can fight, withdraw, heal and continue. Builders keep tending the zone. **Fortify** temporarily moves construction to a different site.
- **Fall back and guard** recalls fighters to the saved center. **Resume autonomous combat** restores the saved patrol and construction settings. **Clear zone** removes the assignment and leaves existing resin in place.

## Weed coverage and construction

A crew with four or more available builders sends up to two Drones to seed separate areas. Two or three builders send one Drone. A lone builder keeps building. Look for `Seed` in the job trace. These Drones plant along their routes, check for cleared patches, and return to construction when they find no suitable ground. Hivelords stay on construction. On ordinary maps the survey follows connected floor within the construction order.

The other workers share a plan. They build supports before paired doors, link neighbouring compounds where a span fits, and extend completed defenses. A missing door can be rebuilt once both supports are in place.

## Obstacles

The pack weighs a detour against using a doorway or breaking a barricade. At the entrance, a fighter tries the door normally, then uses its own pry ability if permitted. Failed entrances receive a temporary route penalty. A barricade directly across the route can be clawed or treated with the caste's corrosive acid. Acid uses normal plasma and action checks. After a breach, workers in the construction area can replace adjacent barricades with resin where the compartment still has a usable route. Check the action reasons and the builder's assigned panel when reviewing a stalled entrance.
