# Human-like bot AI for Overwatch 2 Custom Games (Workshop)

This project generates Overwatch 2 Workshop code that spawns script-controlled
bots ("dummy bots") on both teams: enemy bots on Team 2 and friendly bots on
Team 1. The bots fight with human-like habits: reaction
delay, aim sway, strafing, range control, retreat at low health, ability and
ultimate use, reloading, jumping, heals for support heroes, and navmesh
pathfinding on 42 maps.

Every hero in the Workshop `All Heroes` list gets its own profile (55 heroes,
December 2026 roster). The same shared logic drives all of them.

## Status

- The script is generated and passes the built-in static checks (`gen.py --check`).
- **It has not been run inside Overwatch.** I cannot launch the game here. Treat
  version 0.1 as a starting script: paste it, test it, then tune.
- The Workshop text format follows the documented "copy code" syntax from
  workshop.codes and Blizzard forum examples.

## Files

| File | Purpose |
| --- | --- |
| `gen.py` | Generator. Builds the Workshop script. Also holds global tunables. |
| `check_sources.py` | Compares recorded source URLs, dates, and versions with current online source data. Writes `dist/source_status.json`. |
| `refresh_navmesh.py` | Compares a new `pathGraphs` release with the local navmeshes and previews node, edge, and door changes before applying. |
| `gui.py` | Small local browser GUI. Pick a map and team size, then build and save one `.txt` script. |
| `web/` | PHP website for other people. Pick a map and team size, then download one `.txt` script. It serves the prebuilt files in `dist/`. |
| `profiles.py` | One row per hero: role, range band, ability ranges, ult range, retreat health, projectile speed, turn rate, aim error, heal button, heal range. |
| `abilities.py` | Per-hero ability modes for Ability 1, Ability 2, and Ultimate, the per-hero ultimate check table `ULT_CHECKS`, plus shield/barrier button settings and the attack button table for healers. |
| `navmeshes/` | Prebuilt waypoint graphs, one JSON file per map (42 maps). Source: [WallerTrevor/pathGraphs](https://github.com/WallerTrevor/pathGraphs). |
| `dist/human_ai.txt` | Generated 5v5 Workshop code (4 Team 1 bots + player vs 5 Team 2 bots) for King's Row. Copy this whole file into the game for a 5v5 test. |
| `dist/maps/<map>.txt` | Generated 5v5 Workshop code for a named map, with that map's navmesh. |
| `dist/6v6/human_ai.txt` | Generated 6v6 Workshop code (5 Team 1 bots + player vs 6 Team 2 bots) for King's Row. Copy this whole file into the game for a 6v6 test. |
| `dist/6v6/maps/<map>.txt` | Generated 6v6 Workshop code for a named map, with that map's navmesh. |

Regenerate after editing:

```
python3 gen.py --check
```

This writes both standard sizes:

- `dist/human_ai.txt` (5v5: 4 Team 1 bots + player vs 5 Team 2 bots, King's Row navmesh) and one 5v5 script per map in `dist/maps/`.
- `dist/6v6/human_ai.txt` (6v6: 5 Team 1 bots + player vs 6 Team 2 bots, King's Row navmesh) and one 6v6 script per map in `dist/6v6/maps/`.

To build only one size, add `--team-size 5` or `--team-size 6`. To pick another
navmesh for the main `dist/human_ai.txt` files, add `--map <slug>`, for example:

```
python3 gen.py --check --map ayutthaya
```

This writes both sizes with the Ayutthaya navmesh.

To add spawn debug messages without touching the normal `dist/` files, write
one debug script to a path you choose:

```
python3 gen.py --debug-spawn --map kingsrow --team-size 5 --output human_ai_kingsrow_5v5_debug.txt
```

The debug build shows a small in-game message when the spawn rule runs and
another message with the actual Team 1 and Team 2 dummy-bot counts.

To add the optional in-game route check without touching normal `dist/` files,
add `--debug-route` to a one-file build:

```
python3 gen.py --debug-route --map kingsrow --team-size 5 --output human_ai_kingsrow_5v5_route_debug.txt
```

The route check prints one message for each stored route target with its
nearest nav node and distance. It also adds a per-player debug rule for the
human tester that repeats every few seconds and shows the player's live
position with its nearest node, each team's live spawn point with its nearest
node, and the current objective or payload position. It needs `--output`, adds
only two debug player variables, and does not change normal builds. You can combine it with
`--debug-spawn`. Use `--map` or the GUI map picker to check each map.

## GUI script builder

To build one script without the command line:

```
python3 gui.py
```

The program starts a local web page and opens it in your browser. Pick a map
and a team size (5v5 or 6v6), then click **Build and save .txt**. The browser
saves a file such as `human_ai_kingsrow_6v6.txt` in your downloads folder. The
file holds the full custom game code: map, mode, team limits, and Workshop
rules. Import it into a new Custom Game with Settings -> Import. Use **Copy
code** to copy the same text directly.

Tick **Add spawn debug messages** to add two small in-game messages: one when
the spawn rule runs, and one after all bots are created with the Team 1 and
Team 2 dummy-bot counts. Tick **Add route target and nearest node debug check**
to add the route target, live spawn point, and nearest node messages. The file
name ends with `_debug.txt` when either box is ticked. With both boxes clear,
the script is the normal build.

The GUI reads `dist/validation.json` (written by `python3 gen.py --check`), so
run that check before you start the GUI. The GUI lists only maps that are valid
for both 5v5 and 6v6 and shows the check status and source notice in the footer.
Maps with partial route data have a `(partial route data)` note in the map list
and a warning under the map choice. Each build rechecks the chosen script,
reports its estimated element count, and shows any warnings, including the
partial route warning and source warnings.

The page runs on your computer and works offline. It needs no extra Python
packages. Use `python3 gui.py --no-browser` to print the local address without
opening a browser. Use `--port 8765` to pick a port.

## PHP website

The `web/` folder holds a small PHP website with the same map and team-size
choices. It serves the prebuilt files in `dist/`, so the web host does not
need Python. It needs PHP 8 or newer, with no database and no extra PHP
packages.

To run it on your computer:

```
php -S 127.0.0.1:8080 -t web
```

Open `http://127.0.0.1:8080/` in your browser.

To host it, upload `web/`, `dist/`, and `navmeshes/` with the same parent
folder (for example, put all three folders in `public_html/`). Then open
`https://your-site.example/web/`. To serve the site at the domain root, set
the web root to the `web/` folder.

After you change the generator or hero data, run `python3 gen.py --check`
before you upload. The website serves the files in `dist/` directly and reads
`dist/validation.json` (written by `--check`) to validate all 5v5 and 6v6 map
scripts. Only valid maps are listed, and warnings appear on the page. Maps with
partial route data have a `(partial route data)` note in the map list and a
warning under the map choice. The footer notice lists the partial maps and the
source check status from `dist/source_status.json`. Each download reports its
estimated elements and warning state in response headers, including the partial
route warning.

## Setup in Overwatch

1. Pick a team size and map. For 5v5 open `dist/human_ai.txt` (King's Row)
   or `dist/maps/<map>.txt`. For 6v6 open `dist/6v6/human_ai.txt` or
   `dist/6v6/maps/<map>.txt`. Copy all of the file.
2. Start Overwatch 2 → Play → Custom Game → Create.
3. In the lobby, open Settings and use **Import** (the paste icon in the top
   right) to paste the whole file into a new custom game. The file sets the
   map (one exact map or variant), its main mode (Control, Escort, Hybrid,
   Push, Clash, Assault, Capture the Flag, or Team Deathmatch), the team
   limits, and the Workshop rules. Skirmish is not used. Import into a new
   game, not on top of a game that already has Workshop code.
4. Start the custom game as host on Team 1 and pick a hero. After the match
   starts, the script creates friendly bots on Team 1 and enemy bots on Team
   2 with random heroes. You do not need to add AI teammates in the lobby.
   Team 1 gets one fewer bot because you take one slot. For a 2-2-2 lineup,
   pick support in 5v5 (Team 1 bots: 1 tank, 2 damage, 1 support) or tank in
   6v6 (Team 1 bots: 1 tank, 2 damage, 2 support). Other heroes also work;
   the script does not control your hero.

## What the bots do

| Rule | Behavior |
| --- | --- |
| Spawn bots | Stores the Team 1 and Team 2 spawn points as a two-entry array `Global.spawnPos`, sets the fallback goal at the midpoint between the two team spawn areas, starts the shared goal `goalPos` at that point, and sets up the two-team arrays for `frontTank`, `frontPos`, `backDir`, `teamFocus`, `allyCount`, and `enemyCount`. Builds three hero pools from `profiles.py` by role (tank, damage, support), then creates Team 1 bots and Team 2 bots at their team spawns after the match starts. 5v5 creates 4 Team 1 bots (1 tank, 2 damage, 1 support) and 5 Team 2 bots (1 tank, 2 damage, 2 support). 6v6 creates 5 Team 1 bots (1 tank, 2 damage, 2 support) and 6 Team 2 bots (2 tanks, 2 damage, 2 support). The pools are rebuilt before each team, so no hero repeats on one team; both teams can pick the same hero. Each bot picks a random hero for its role, and a random pick still happens every match. |
| Profiles | Sets the hero's numbers once, on first spawn (range band, ability ranges, ult range, retreat health, lead speed, turn rate, aim error, heal button, heal range, strafe direction) and marks the profile as set. One shared default block sets common values, then one `If` branch per hero sets only the values that differ. The final `Else` branch waits 0.5 s and sets the remaining fallback values for any hero without a row in `profiles.py` (for example a hero added after February 2026). |
| Navmesh | Loads the map's waypoint nodes and neighbor lists into global arrays when `Current Map` matches the map in the file. It also stores the graph node nearest each team spawn in `Global.spawnPos`. Otherwise the arrays stay empty and steering falls back to rays. |
| Nav init | Sets up each bot's empty pathfinding arrays once. |
| Spawn exit | Runs every 0.4 s while a bot is inside the spawn room. It finds the nearest graph node more than 1.5 m away by distance only and checks that one node for a clear ray. If that node is not visible, it walks toward a saved visible exit point or the team's nearest graph node. A 16-ray fan steers around walls and drops toward that target, keeps a heading at corners, and turns around only at a dead end. It tracks progress from its last anchor. If it moves less than 2 m in 2 s, it clears the saved exit and turns 90° to try a new direction. If it stalls again for 2 s, it teleports to the team's nearest graph node. While inside the spawn room, Move uses this exit direction, not the objective. Once the bot leaves the spawn room, `Nav path` takes over. |
| Team focus | Every 0.2 s sets the shared goal position `goalPos` for both teams: on Hybrid it uses the capture point `Objective Position(0)` until `Is Objective Complete(0)` is true, then uses the payload; if either position is zero it keeps the last goal. On Push it uses `Payload Position` (the robot) with `Objective Position(Objective Index)` as backup; on Flashpoint and Clash it uses `Objective Position(Objective Index)` (the active point); other modes use the payload, then the objective. The fallback goal (spawn midpoint, set by Spawn bots) is used only when the mode gives no objective position. Short zero gaps keep the last known goal. It also fills two-entry arrays for both teams (index 0 = Team 1, index 1 = Team 2): the shared focus enemy `Global.teamFocus` is the living enemy with the best mix of nearness to `frontPos` and low health (`distance + health * HEALTH_WEIGHT`, so a lower health enemy scores lower and ranks first); `frontTank` is the living tank nearest the goal and `frontPos` is its position (or the goal when no tank is alive); `backDir` is the unit direction from the goal back toward that team's spawn; `allyCount` and `enemyCount` are the living player counts on that team and the enemy team. Bots read their own team's entry with `teamIdx` (0 on Team 1, 1 on Team 2, set once in Difficulty). Bots prefer teamFocus when it is alive, in line of sight, inside their view cone, and inside their `maxRange` (see Pick targets). |
| Nav path | Every 0.5 s per bot: picks the navigation destination (most injured ally to follow, including an ally behind cover, last seen enemy position when the bot has no target, nearest teammate for a support that is alone, goal, or enemy out of sight) and finds the nearest start and goal node. It runs A* on the node graph only when the destination node changes or the bot reaches its waypoint, then stores the next waypoint position. The A* loop is capped at 200 steps. If A* cannot reach the goal node, for example because the graph has separate parts, it picks the reachable node closest to the destination and walks there. When retreating, it paths to the nearest living support hero first, or the nearest living teammate when no support is alive; otherwise it skips the search and uses direct steering away from the enemy. When outnumbered (`outnumbered` is 1), it paths to its nearest living teammate, or to its own team spawn point when no teammate is alive, instead of chasing or holding its role point. It also skips the search when the bot has line of sight to its enemy, except that a tank heads to the goal when its enemy is beyond max range. Target and last-seen destinations are used only when the enemy position is within `OBJECTIVE_LEASH` of the goal; otherwise the bot paths to its role point or the goal. When the bot has no target and a tank is alive, damage paths to a point `maxRange` behind the front tank along `Global.backDir`, and supports path to a point `SUPPORT_STANDOFF` (10 m) behind the front tank, each with the bot's sideways slot offset (see Move); when no tank is alive, or for a tank, the destination is the goal. |
| Difficulty | On first spawn, sets `teamIdx` to 0 on Team 1 or 1 on Team 2, assigns each bot its entry from `BOT_DIFFICULTY` by spawn order within its own team, and sets that bot's `reactionDelay`, `fovHalf`, and scaled hero `aimError`. Spawn bots stores the preset values in global arrays. It also stores the spawn-order index in `slot` for the role-point formation offset. |
| Pick targets | Every 0.3 s: bots see only enemies inside a front cone of `fovHalf` from their facing direction (Easy 35°, Normal 50°, Hard 70°). Enemies behind the bot are ignored until the bot turns. It picks the best visible enemy in the cone by a simple score (lower is better): distance + missing health * 10 (`HEALTH_WEIGHT`), minus 15 (`THREAT_BONUS`) when the enemy is within 25 m (`THREAT_RADIUS`), is firing its primary or secondary weapon, and its aim points within 25° (`THREAT_AIM_ANGLE`) of the bot or of the nearest living teammate when that teammate is within 15 m (`THREAT_ALLY_RADIUS`). This makes bots prefer nearby enemies that are shooting them or their allies over a far weak enemy. If no enemy is visible, it falls back to the nearest living enemy in the cone. After that, it sets `nextTarget` to the shared focus enemy `Global.teamFocus` when that enemy is alive, in line of sight, inside the view cone, and within the bot's `maxRange`, in place of the scored choice. The damage reaction attacker still replaces `nextTarget` last when that attacker is valid. A new or different enemy does not become the target at once: the bot waits its `reactionDelay` (Easy 0.8 s, Normal 0.3 s, Hard 0.15 s) before it locks on. It keeps the same target for about 0.9 s while that target stays alive, visible, and in the cone. When the target leaves the cone or is lost, the bot remembers its last seen position (`lastSeen`) for 3 s (`SEEN_MEMORY`) and walks there instead of the goal; the memory clears when the enemy dies. It also picks the nearest living teammate, the nearest living support hero, and the most injured living teammate (`healTarget`), whether or not the bot has line of sight to that ally. `healVisible` is the most injured living teammate in line of sight; ally abilities, secondary heals, and ally ultimates use `healVisible` so a hidden `healTarget` does not stop them. It stores the nearest living enemy within 25 m (`LOOK_RADIUS`) that is in line of sight as `lookTarget`, even when that enemy is behind the bot or outside the view cone. Enemies behind walls are ignored. If the bot was hurt, `hurtEnemy` is its attacker. Otherwise it picks the nearest living teammate within `DAMAGE_ALLY_RADIUS` with `hurtTimer` above 0 and a living attacker, and sets `hurtEnemy` to that attacker. Several hurt allies are tracked at the same time because each hurt bot keeps its own `hurtBy` and `hurtTimer`. With no current target, or when the attacker is in line of sight and within the bot's `maxRange`, `hurtEnemy` overrides `lookTarget`, so the bot reacts to the shooter even from outside the cone. The bot replaces `nextTarget` with `hurtEnemy` only when the attacker is in line of sight and within `maxRange`; a valid current target is kept when the attacker is behind a wall or out of weapon range. Tanks (`role` 1) ignore `hurtEnemy` when the attacker is farther than their `maxRange`, so they keep leading toward the goal instead of stopping to turn toward a far shooter; they still react when the shooter is inside their weapon range. |
| Damage reaction | Fires on the `Player Took Damage` event. When a dummy bot takes damage from an enemy team player (not Null, and not itself because the team must differ), it stores the attacker in `hurtBy` and starts `hurtTimer` (2 s, `DAMAGE_MEMORY`). It does not use a global list. Other bots within 15 m (`DAMAGE_ALLY_RADIUS`) each scan their living teammates and read the nearest hurt ally's `hurtTimer` and `hurtBy` while its timer is above 0, so two allies hurt at the same time both stay visible to nearby bots. There is no separate global timer or timer countdown in `Team focus`. Damage from self, teammates, or the environment is ignored. |
| Aim and fire | Every 0.1 s: support heroes heal the most injured living ally when it is below 75% health, inside the hero's heal range, and in line of sight. If the most injured ally is behind cover, the support moves to regain line of sight first (see Move). The bot stops attack buttons, turns fast toward the ally, then holds, presses, or charge-and-releases the heal button (per the hero profile). Otherwise it aims at the enemy (with aim sway and projectile lead) and holds its attack button when in line of sight and inside max range, unless the bot is retreating (the `retreating` flag stays on until the bot is safe) or outnumbered (fewer living allies than living enemies). The attack button is Primary Fire for most heroes. For Kiriko (Kunai), Lifeweaver (Thorn Volley), and Moira (Biotic Grasp damage) it is Secondary Fire, so these supports stop healing and fight with their damage weapon when no ally needs healing. Otherwise release buttons and look at the enemy. While outnumbered, the bot faces its movement direction instead and does not shoot. When the bot has no target and is not retreating, it turns toward `lookTarget` if one exists, even an enemy behind it. With no target and no nearby enemy, it scans left and right: it faces 55° (`SCAN_ANGLE`) to the side of its movement direction and flips sides when `strafeDir` flips. If `hurtEnemy` is set (the bot or a nearby ally just took damage), it turns toward that attacker first when the bot has no target, or when the attacker is in line of sight and within `maxRange`, even if the attacker is outside the view cone or behind the bot. Otherwise it keeps facing and fighting its current valid target. Tanks do not get `hurtEnemy` at all when the attacker is beyond their `maxRange`. |
| Move | Every 0.25 s: take the shared goal from `Global.goalPos` (set in Team focus). Healers first step toward the most injured living ally when that ally is below 75% health and either is more than 8 m away or has no line of sight. The support follows the navmesh when a waypoint is active. Otherwise it walks straight at the ally; when a ray at 2 m above the feet toward the ally hits a wall, it stores the hit in `peekPos` and moves sideways along the wall (using `Ray Cast Hit Normal` crossed with `Up`, flipped when the side step is blocked) to reach a nearby corner. Each Move tick checks again until line of sight returns and normal healing starts. Supports farther than 8 m from their nearest teammate move toward that teammate when no tank is alive. Tanks move to the goal when their enemy is beyond max range. If health drops to `retreatAt` or below, the bot sets `retreating` to 1 and moves to safety: it walks toward its nearest living support hero (using the navmesh when available), or its nearest living teammate when no support is alive, or backs away from its enemy when alone. While retreating it does not attack, faces its retreat direction (unless a shield is active), and uses escape abilities when the enemy is visible. It leaves retreat when health is at least 0.25 above `retreatAt` and the enemy is gone or more than 15 m away. A retreating bot near a support hero can be healed by the normal heal rule, then it returns to the fight. Every 0.25 s the bot also sets `outnumbered` to 1 when `Global.allyCount[teamIdx] < Global.enemyCount[teamIdx]`, else 0. When outnumbered and not retreating, the bot falls back toward its nearest living teammate (using the navmesh when available), or toward its own team spawn point when no teammate is alive, instead of chasing, fighting, or holding its role point. In a fight: close in when out of range, back off when too close, or strafe. It chases a target only while the enemy is within `OBJECTIVE_LEASH` (20 m) of `Global.goalPos`; when the target is farther from the goal, the bot holds its role point or walks to the goal instead, but it still aims and fires at the enemy when it is in line of sight and inside max range. Healer follow and support follow-ally movement run first, before the leash check, so a support still steps toward a hurt ally or a nearby teammate when its target is outside the leash. The walk to `lastSeen` also runs only when that position is inside the leash. When the bot has no target but remembers a last seen enemy position (`seenTimer` > 0), it walks there instead. Otherwise walk to the bot's role point: tanks go to the goal, damage go to a point `maxRange` behind the front tank along `Global.backDir` (weapon range), and supports go to `SUPPORT_STANDOFF` (10 m, inside the 8–12 m band) behind the front tank. Each bot also adds a sideways slot offset along `Cross Product(Global.backDir, Up)` (the line across the direction behind the tank): `(slot - team center) * SLOT_SPACING` (3 m). The team center is the middle of that team's bot slots (1.5 for Team 1 and 2 for Team 2 in 5v5; 2 for Team 1 and 2.5 for Team 2 in 6v6), so slots spread evenly around the role point and bots do not stack. Tanks ignore the offset and go straight to the goal. When no tank is alive, all roles use the goal. Slow down near the role point. Within 2 m of the goal, the bot moves slowly around it instead of stopping. When the navmesh gives a next waypoint, the bot walks toward that waypoint (to the goal, to an enemy out of sight, to an injured ally, or to a teammate) instead of straight at the destination. Steering still checks 5 directions (straight, ±40°, ±80°) with 6 m ray casts and picks the most open one weighted toward the wanted direction. Before it steps, it casts one ray straight down 2 m ahead on the flat (horizontal) move direction, from 1 m above its feet to `LEDGE_DROP` (2 m) below its feet. The ray checks world ground only and ignores enemy barriers. If the ray hits no ground, it turns the move direction 90° toward its strafe side and checks again; if that also has no ground, it sets throttle to 0, sets `ledgeStop` to 1, and stops at the edge. If the bot does not move 1.2 m in about 1 s, it turns 90° for 1.25 s to escape the corner. When it is not stopped at a ledge (`ledgeStop` is 0), it also presses Jump and a ready mobility ability (Ability 1 or 2 with mode mobility and range above 0). |
| Lucio heal song | Checks every 0.5 s. Switches Lúcio to Healing Boost (Ability 1) when a teammate within 12 m has below 65% health. Switches back to Speed Boost when no teammate within 12 m has below 75% health. |
| Strafe | Flips strafe direction every 0.4–1.4 s. |
| Aim sway | Picks a new random aim offset every 0.35–0.9 s inside the hero's aim error multiplied by the difficulty aim scale (Easy ×1.8, Normal ×1.0, Hard ×0.5). |
| Ability 1 / 2 | Uses the per-hero mode from `abilities.py`: attack at a visible enemy in range; close distance with mobility (enemy visible beyond max range, within ability range); barrier or self use only when hurt; ally targeting aims at `healVisible` (the most injured ally in line of sight) when that ally is below 75% health before pressing; `ally_first` does that when an ally needs help and otherwise attacks; area use triggers when the bot or a nearby ally is hurt. When retreating with a visible enemy, a `mobility`, `barrier`, or `self` ability is used to escape on cooldown: mobility turns toward the retreat direction before pressing, barrier turns toward the enemy to block damage, and self abilities press at once. Ally casts pause Aim and fire while the bot turns and presses. The `toggle` mode is handled by the Movement toggle rule, and the ability rules skip a bot whose mode is `toggle` (only Ability 1 uses it). While the bot is outnumbered, the attack and mobility branches, the barrier branch, and the `ally_first` attack branch do not press; ally heals, self uses, area uses, and escape uses still work. |
| Shield | For heroes with a shield or barrier on Secondary Fire (Reinhardt, Brigitte, D.Va, Sigma, Hazard, Vendetta, Domina, D.Mon, Hudson, Ramattra): while health is below 95% and an enemy is visible inside the shield range, hold the button (or press once for Ramattra). Releases the shield when the threat is gone or health is back above 95%. This also covers retreat, because the bot keeps facing the enemy while the shield is active. |
| Secondary | For heroes with a combat ability on Secondary Fire: press on cooldown at a visible enemy in range (Soldier: 76 Helix Rockets, Orisa Energy Javelin, Bastion A-36 Tactical Grenade, Echo Sticky Bombs, Junker Queen Jagged Blade, Lúcio Soundwave). For Doctrine, hold Secondary Fire (Infuse) while attacking an enemy in range or healing an injured visible ally (`healVisible`). Attack presses pause while the bot is outnumbered; ally healing still works. |
| Illari pylon | Every 0.5 s: picks the nearest visible teammate. If no pylon was placed near a teammate, ray casts past the teammate to find a wall, aims at the wall point, and presses Ability 2. Stays skipped while any teammate is within 13 m of the tracked pylon position. |
| Ultimate | Holds the ultimate until a fight is worth it. The bot must not be retreating or outnumbered, must be above its `ultMinHp` (own health fraction, 0 for most heroes), and must see at least one enemy within 15 m (`ULT_FIGHT_RADIUS`) with either at least 2 nearby enemies (`ULT_MIN_ENEMIES`) or the bot or a visible ally below 60% health (`ULT_ALLY_HEALTH`). It also counts visible enemies inside `ultRange` (`ultTargets`) and needs at least `ultMinEnemies` of them (1 for most heroes, 2 for selected close and area ultimates). Then it uses the per-hero ult mode: attack (enemy visible in ult range), barrier (only while hurt), area (self or nearby ally hurt), or ally (aim at `healVisible`, the most injured ally in line of sight, in ult range, then press). The per-hero values come from `ULT_CHECKS` in `abilities.py`. |
| Reload | Presses Reload when clip 0 is empty and the bot is not reloading. |
| Movement toggle | For heroes with Ability 1 set to the `toggle` mode (Soldier: 76 Sprint, Wrecking Ball Roll), runs every 0.5 s. Presses Ability 1 once to turn the toggle on when the bot has no target, is not in an ally cast, and its goal is farther than `ability1Range`, then sets `toggleOn = 1`. Presses Ability 1 once to turn it off when the bot has a target or its goal is within `ability1Range`, then sets `toggleOn = 0`. It does not press again while the wanted state matches `toggleOn`, so it does not flip the toggle on and off. Release inputs sets `toggleOn` back to 0. |
| Jump | Jumps at a random moment during close combat. |
| Release inputs | Stops held buttons, throttle, and facing when the bot dies or the match ends. |

## Tuning

Global tunables at the top of `gen.py`:

- `TEAM_SIZES` (standard team sizes: `(5, 6)` for 5v5 and 6v6; each script creates size - 1 bots on Team 1 and size bots on Team 2; the game caps dummy bots at 6 per team)
- `ROLE_PLAN` (role per bot in spawn order; 1 = tank, 2 = damage, 3 = support; Team 2 uses the first size entries and Team 1 uses the first size - 1 entries; first 5 entries give 1 tank, 2 damage, 2 support, all 6 give 2 tanks, 2 damage, 2 support)
- `FOV_HALF` (normal front vision half-angle in degrees, default 50)
- `REACTION_DELAY` (normal seconds before a new enemy becomes the target, default 0.3)
- `BOT_DIFFICULTY` (one entry per bot in spawn order: `"easy"`, `"normal"`, or `"hard"`; default six `"normal"` entries)

The `DIFFICULTY_PRESETS` table in `gen.py` sets the values for each name:

| Name | Reaction delay | View cone | Aim error scale |
| --- | --- | --- | --- |
| `easy` | 0.8 s | ±35° | ×1.8 |
| `normal` | `REACTION_DELAY` (0.3 s) | `FOV_HALF` (±50°) | ×1.0 |
| `hard` | 0.15 s | ±70° | ×0.5 |
- `THREAT_RADIUS` (meters: a firing enemy this close can count as a threat, default 25)
- `THREAT_AIM_ANGLE` (degrees: enemy aim within this angle points at the bot or ally, default 25)
- `THREAT_ALLY_RADIUS` (meters: nearest living teammate this close counts as a nearby ally, default 15)
- `THREAT_BONUS` (score reduction for a nearby aimed threat, default 15)
- `HEALTH_WEIGHT` (score weight for missing enemy health, also used to pick the shared focus enemy, default 10)
- `ULT_FIGHT_RADIUS` (meters: visible enemies this close count for an ultimate, default 15)
- `ULT_MIN_ENEMIES` (nearby enemies that make a fight real for an ultimate, default 2)
- `ULT_ALLY_HEALTH` (self or ally health below this makes an ultimate useful, default 0.60)
- `SEEN_MEMORY` (seconds a bot remembers the last seen enemy position, default 3)
- `DAMAGE_MEMORY` (seconds a bot remembers who hurt it or a nearby ally, default 2)
- `DAMAGE_ALLY_RADIUS` (meters: an ally this close that takes damage alerts the bot, default 15)
- `LEDGE_DROP` (meters: the downward ledge ray reaches this far below the bot's feet; a bigger drop counts as a ledge, default 2)
- `OBJECTIVE_LEASH` (meters from the goal: bots chase an enemy only while the enemy is inside this radius, default 20)
- `SLOT_SPACING` (meters sideways between neighbouring bot slots on the role line behind the tank, default 3)
- `SUPPORT_STANDOFF` (meters behind the front tank where supports hold when they have no target, default 10; damage hold at their `maxRange`)
- `LOOK_RADIUS` (meters: nearest enemy within this distance makes a bot with no target turn toward it, default 25)
- `SCAN_ANGLE` (degrees each side of the travel direction that a bot scans when it has no target and no nearby enemy, default 55)
- `SPAWN_DELAY`, `SPAWN_GAP`

Per-hero tuning in `profiles.py`:

- `min_r` / `max_r`: preferred distance band. Snipers use 18–40 m, tanks 2–8 m.
- `a1_r` / `a2_r`: distance at which Ability 1 / Ability 2 is pressed. Set 0 to disable. For the `toggle` mode (Soldier: 76 Sprint, Wrecking Ball Roll), `a1_r` is the distance from the bot's goal above which it turns the toggle on.
- `ult_r`: distance at which the Ultimate is pressed.
- `retreat`: health fraction (0–1) at which the bot starts to retreat. It returns to the fight when health is at least 0.25 above this value and no enemy is within 15 m.
- `lead`: assumed projectile speed. High values (3000) mean "no lead" for hitscan.
- `turn`: turn rate in degrees per second. Lower feels slower and more human.
- `aim_err`: aim offset in meters. Bigger is less accurate.
- `heal`: `None`, or a button, mode, and optional heal range in meters, for example `("Secondary Fire", "hold", 20)`. Modes are `hold`, `press`, and `charge` (hold, then release).

To add a hero released after December 2026:

1. Check the hero's exact name in the in-game Workshop hero list.
2. Add the hero to `ALL_HEROES` and add a row to `HEROES` in the same position.
3. Run `python3 gen.py --check`.

Do not guess a hero name that the Workshop does not know yet: a wrong
`Hero(...)` name makes the script fail to paste.

## Navmesh pathfinding

Each map script has a prebuilt waypoint graph in `navmeshes/<slug>.json`: node
positions and connections. The script loads it into the global variables
`navNodes` and `navAdj` when the match starts, and only when `Current Map`
matches the map name in that file. The path graphs do not include spawn
rooms. Bots spawn at the game spawn points inside the spawn room, after the
match enters the main phase. While `Is In Spawn Room(Event Player)` is true,
the `Spawn exit` rule checks the nearest graph node to the bot. If that node is
visible, the bot walks toward it and saves it as an exit point. If no node is
visible, the bot walks toward the saved exit point or the `Global.spawnPos`
node nearest its team spawn. A 16-ray fan steers around walls and drops toward
that target, keeps its heading at corners, and turns around only at a dead
end. The rule also tracks progress from its last anchor. If the bot moves less
than 2 m in 2 s, it clears the saved exit point and turns 90° for a new
direction. If it stalls again for 2 s, it teleports to the team's nearest graph
node so it cannot stay in the spawn room forever. `Move` uses this exit
direction while the bot is in the spawn room, so it does not walk at the
objective. Once the bot leaves the spawn room, normal `Nav path` takes over. The Navmesh rule also stores the graph node
nearest each team spawn in `Global.spawnPos` for the fallback goal midpoint and
retreat point.

How a bot moves with the graph:

1. Every 0.5 s the `Nav path` rule chooses a navigation destination. It is the
   injured ally to follow, the nearest support hero (or nearest teammate) when
   retreating, the enemy out of sight, or the shared map goal `Global.goalPos`
   (payload, active objective, or spawn midpoint fallback). It skips the search
   when the enemy is in sight or when the bot is retreating with no living
   teammate.
2. It finds the nearest graph node to the bot and to the destination.
3. It runs A* on the node graph only when the destination node changes or
   the bot comes within 1.5 m of its current waypoint. The A* loop is capped
   at 200 steps. It stores the next node on the route.
4. The `Move` rule walks toward that node. When the bot reaches the goal
   area, or the route has no path, it uses the direct direction as before.

The ray steering and stuck escape still run, so the bot can handle small
obstacles between nodes. The navmesh code does not change hero profiles,
combat ranges, heals, or ability rules.

Map scripts with guards: `dist/maps/` has 42 map files. `eichenwalde_halloween`
targets `Eichenwalde Halloween`; `eichenwalde_rework_2026` targets the current
`Eichenwalde` map. Each script selects one exact map variant ID in its settings
block, based on current OverPy map data. `Neon Junction` has no variant ID in
that data, so its settings block uses the plain map name. The Busan file had
no map name in the source data; its `map` value (`Busan`) was filled in by
hand. To add or update a map, add its entry to `MAP_SETTINGS` in `gen.py`,
put a JSON file with `map`, `slug`, `nodes`, `adj`, `spawnDoors`,
`navmeshSource`, and `routeTargets` in `navmeshes/`, and run `gen.py --check`.

`gen.py --check` validates each navmesh before it prints `CHECK OK`. It checks
that the node list is not empty, each node is a finite `[x, y, z]` position,
the `adj` row count matches the node count, the graph has at least one edge,
and all neighbor indexes are valid, unique, not self-links, and symmetric. It
also checks that each `spawnDoors` entry is a finite `[x, y, z, node, team]`
record with an in-range linked node, a position within 2 m of that node, and a
label of `team1`, `team2`, or `both`. An old four-field entry with no label is
reported as a warning and treated as `both`. It also checks that `navmeshSource`
has a non-empty name, an http(s) URL, a YYYY-MM-DD date, and a non-empty
version. It checks that `routeTargets` has a valid kind that matches the map
mode, a non-empty `source`, valid `missingPublicSource` field names, and finite
`[x, y, z]` lists for `objectiveTargets` and `payloadRoute`. A `none` kind must
have empty lists. Each target field with points needs a `sources` entry, and
each `sources` entry needs a name, an http(s) URL, a YYYY-MM-DD date, a version,
and a valid `usedFor` list. A map with missing markers needs a non-empty
`checkedSources` list with a note in each entry and a valid YYYY-MM-DD
`checkedOn` date. A map without missing markers must keep `checkedSources`
empty and omit `checkedOn`. It checks that each map script has the matching
`If(Current Map == Map(...))` guard around its node and edge arrays, that the
settings block enables exactly one expected map/variant line, and that the
selected main mode is supported by that map. Finally, it makes a rough estimate
of the Workshop element count and prints a warning at 15,000 elements, below
the limit of about 20,000. Warnings do not fail the check.

`dist/validation.json` stores each map's route status under `route_data`:
`partial` is true when `routeTargets.missingPublicSource` is not empty, and
`missing_public_source` lists those field names. Each map also has a
`navmesh_source` block with the recorded date, version, and URL, and the report
has a top-level `map_settings_source` block and a `partial_maps` list. Partial
maps stay valid when their existing targets pass all checks. `gen.py --check`
also adds a warning when a target is more than 4 m above or below its nearest
node, so a possible wrong floor is easy to review.

## Navmesh metadata and source checks

Each navmesh file also records `navmeshSource` (the source name, URL, date,
and version for the graph) and `routeTargets` (real offline objective and
payload points plus their exact public sources). `spawnDoors` is audit
metadata for the offline route audit; the runtime uses the newer spawn-room
exit logic described in Navmesh pathfinding.

Some route-target source values are centers of objective volumes, not floor
positions. The OWBastion `controlCenterPosition` values for Busan and Oasis are
objective-volume centers; the target y is snapped to the floor nav node
(Busan target 1 uses y 10.0, Oasis target 0 uses y 7.54). Numbani objective
target 0 now uses the floor y value (0.07) instead of the OWTools objective
box center.

To review a new `pathGraphs` release without changing files:

```
python3 refresh_navmesh.py
python3 refresh_navmesh.py --ref <commit-or-branch> kingsrow black_forest
python3 refresh_navmesh.py --source ../pathGraphs
```

The preview parses the release files, removes isolated stray nodes, adds short
bridge edges like `gen.py --fix-nav`, rebuilds spawn-door candidates from graph
leaves, and prints node, edge, door, and source metadata changes per map. Use
`--full` to show every changed line. A proposed update must pass
`gen.validate_navmesh`; if it fails, the preview reports the errors and refuses
to write. Add `--apply` to rewrite the changed `navmeshes/*.json` files, then run
`python3 gen.py --check` to regenerate `dist/`. For a local checkout without
Git metadata, pass `--version` and `--date YYYY-MM-DD`.

Run this online check to compare each map's recorded source URL, date, and
version with the current source data:

```
python3 check_sources.py
python3 check_sources.py kingsrow runasapi
```

The check covers three kinds of metadata: `navmeshSource` for each navmesh,
`sources` and `checkedSources` for route targets, and `MAP_SETTINGS_SOURCE` for
the map settings. It compares `MAP_SETTINGS` with the current OverPy
`src/data/maps.ts` names, modes, and variant IDs.

For GitHub URLs, the script reads the recorded commit and the latest commit
for the repository, then for the same file when the repository head is newer.
It reports `OK`, `STALE` when the source has a newer commit, `MISMATCH` when
the recorded date or version does not match the commit or when map settings no
longer match OverPy, and `ERROR` for failed reads. Live pages such as
workshop.codes searches and wiki pages have no version data and show `LIVE`.
The command exits with code 1 when it finds a stale source, mismatch, or error.
It needs internet access. Set `GITHUB_TOKEN` in the environment to raise the
GitHub API rate limit; do not save a token in the project.

A full run writes `dist/source_status.json`, which the GUI and web pages read
to show the check date, source notices, and warnings for affected maps. Use
`--no-report` to skip that file, `--report PATH` to write it elsewhere, and
`--json` to print the report. Use `--cache PATH` to keep verified commit dates
in a local JSON cache. A map check (`python3 check_sources.py kingsrow`) prints
results only.

CI runs the tests, generator check, route audit, PHP lint, web page smoke check,
and source check on each push and every Monday. The workflow file is at the
repository root (`.github/workflows/checks.yml`). The smoke check
(`tests/smoke_web.sh`) starts the PHP built-in server, loads the index page,
builds one King's Row 5v5 script, and checks that an unknown map returns
HTTP 400.

## Offline route audit

Run the offline route audit on all 42 maps:

```
python3 gen.py --audit-routes
```

The audit reads only `navmeshes/*.json`; it does not need Overwatch. Each map
must have `routeTargets` with a non-empty `source`. Escort and Push need at
least two ordered `payloadRoute` targets. Hybrid needs both `payloadRoute`
targets and an `objectiveTargets` point. Assault, Control, Clash, and Capture
the Flag need at least one `objectiveTargets` point. Control maps also need one
objective target in each sub-map part. Team Deathmatch must have kind `none`
and no objective or payload targets. If `missingPublicSource` lists a field,
the usual minimum count for that field is not required; every point that is
present is still audited, and the map prints `[PARTIAL]`.

The audit maps each target to its nearest nav node, checks the distance limit
(`ROUTE_TARGET_MAX_DIST`, 12 m), and checks that the node is in a main graph
part. If the closest node in 3-D is on another floor, the audit compares the
target with the closest node on the target floor in a main graph part within
the distance limit. It
warns only when no floor-level node is available and the selected node is more
than `ROUTE_TARGET_MAX_Y_DIFF` (4 m) above or below the target. Each pair of neighboring payload targets must be in the
same graph part. The audit checks Team 1 and Team 2 spawn-door groups
separately, and each group must reach every route target in its scope.
`gen.py --check` also runs this audit for every navmesh.

Focused tests live in `tests/`. Run them from the project folder:

```
python3 -m unittest discover -s tests
```

## Hero ability tuning

Ability ranges (`a1_r`, `a2_r`) set the maximum distance for the ability mode in
`abilities.py`. A value of 0 means the bot never presses that button. Ult range
(`ult_r`) works the same way. Values come from December 2026 ability data
(Liquipedia and the Overwatch Wiki ability tables).

Mode codes in `abilities.py`: `off` (never), `attack` (visible enemy in range),
`mobility` (enemy visible farther than `max_r` and inside the ability range;
when retreating, turns to the retreat direction and presses to escape),
`barrier` (visible enemy in range while health < 95%; when retreating, turns to
the enemy and presses on cooldown), `self` (health < 60%; when retreating,
presses on cooldown),
`ally` (aim at injured visible ally < 75%, then press), `ally_first` (ally first,
else attack), `area` (self health < 85% or injured ally inside range), `pylon`
(Illari wall placement, handled by the Illari pylon rule), `toggle` (press once
to turn a movement toggle on while walking to a goal farther than `a1_r` with
no target, and once to turn it off in a fight or near the goal; state is tracked
in `toggleOn`; handled by the Movement toggle rule). The same modes apply
to Ability 1, Ability 2, and Ultimate. Shield/barrier Secondary Fire settings
are in the `SHIELDS` table with button, hold, and range.

Pure movement or ally-only abilities that the bot does not use are disabled with
range 0 (`off`). Mobility and ally abilities with a useful mode keep a range.

The Ultimate rule also reads `ULT_CHECKS` in `abilities.py`. `min_hp` is the own
health fraction the bot must be above to press its ultimate (for channelled
ultimates: Pharah 0.50, Cassidy 0.50, Bastion 0.50, Roadhog 0.40, Junkrat 0.40,
Reaper 0.35). `min_enemies` is the number of visible enemies inside `ult_r`
needed before pressing; it is 2 for Reaper, Pharah, Reinhardt, Junkrat, Zarya,
D.Va, Mei, Bastion, Doomfist, Sigma, Wrecking Ball, Junker Queen, and Sombra,
and 1 for all other attack, barrier, and area ultimates. Ally ultimates (Ana,
Lifeweaver, Wuyang) do not use `ultMinEnemies`. Missing values use `min_hp` 0
and `min_enemies` 1.

| Hero | Ability 1 | Ability 2 | Ultimate |
| --- | --- | --- | --- |
| Reaper | Wraith Form (self): 8 m | Shadow Step (movement): off | Death Blossom: 6 m |
| Tracer | Blink (mobility): 8 m | Recall (self): 8 m | Pulse Bomb: 6 m |
| Mercy | Guardian Angel (ally): 30 m | Resurrect (ally): off | Valkyrie (area): 12 m |
| Hanzo | Storm Arrows (attack): 20 m | Sonic Arrow (attack): 25 m | Dragonstrike: 18 m |
| Torbjörn | Deploy Turret (attack): 15 m | Overload (self): 10 m | Molten Core: 10 m |
| Reinhardt | Charge (mobility): 10 m | Fire Strike (attack): 25 m | Earthshatter: 6 m |
| Pharah | Jump Jet (movement): off | Concussive Blast (attack): 8 m | Barrage: 14 m |
| Winston | Jump Pack (mobility): 15 m | Barrier Projector (barrier): 10 m | Primal Rage: 6 m |
| Widowmaker | Grappling Hook (movement): off | Venom Mine (attack): 15 m | Infra-Sight: 20 m |
| Bastion | Reconfigure (movement): off | none: off | Configuration: Artillery: 16 m |
| Symmetra | Sentry Turret (attack): 10 m | Teleporter (ally): off | Photon Barrier (barrier): 25 m |
| Zenyatta | Orb of Harmony (heal): 40 m | Orb of Discord (attack): 25 m | Transcendence (area): 12 m |
| Genji | Swift Strike (mobility): 15 m | Deflect (barrier): 8 m | Dragonblade: 6 m |
| Roadhog | Chain Hook (attack): 20 m | Take a Breather (self): 10 m | Whole Hog: 8 m |
| Cassidy | Combat Roll (self): 8 m | Flashbang (attack): 7 m | Deadeye: 20 m |
| Junkrat | Concussion Mine (attack): 10 m | Steel Trap (attack): 6 m | RIP-Tire: 12 m |
| Zarya | Particle Barrier (barrier): 12 m | Projected Barrier (ally): 30 m | Graviton Surge: 10 m |
| Soldier: 76 | Sprint (toggle): 10 m | Biotic Field (area): 6 m | Tactical Visor: 14 m |
| Lúcio | Crossfade (heal song): off | Amp It Up (heal): 12 m | Sound Barrier (area): 15 m |
| D.Va | Boosters (mobility): 20 m | Micro Missiles (attack): 12 m | Self-Destruct: 15 m |
| Mei | Cryo-Freeze (self): 8 m | Ice Wall (barrier): 15 m | Blizzard: 9 m |
| Sombra | Cyberspace (ally first): 20 m | Translocator (movement): off | EMP: 10 m |
| Doomfist | Seismic Slam (mobility): 12 m | Power Block (barrier): 8 m | Meteor Strike: 10 m |
| Ana | Sleep Dart (attack): 30 m | Biotic Grenade (ally first): 25 m | Nano Boost (ally): 30 m |
| Orisa | Fortify (barrier): 12 m | Javelin Spin (barrier): 6 m | Supercharger: 10 m |
| Brigitte | Whip Shot (attack): 20 m | Repair Pack (heal): 25 m | Rally (area): 10 m |
| Moira | Fade (self): 10 m | Biotic Orb (attack): 10 m | Coalescence: 20 m |
| Wrecking Ball | Roll (toggle): 10 m | Adaptive Shield (barrier): 10 m | Minefield: 10 m |
| Sojourn | Power Slide (self): 12 m | Disruptor Shot (attack): 20 m | Overclock: 25 m |
| Ashe | Coach Gun (self): 10 m | Dynamite (attack): 15 m | B.O.B.: 20 m |
| Echo | Flight (movement): off | Focusing Beam (attack): 15 m | Duplicate: 12 m |
| Baptiste | Regenerative Burst (area): 10 m | Immortality Field (ally): 15 m | Amplification Matrix: 16 m |
| Kiriko | Swift Step (ally movement): off | Protection Suzu (ally): 20 m | Kitsune Rush (area): 15 m |
| Junker Queen | Commanding Shout (area): 15 m | Carnage (attack): 5 m | Rampage: 8 m |
| Sigma | Kinetic Grasp (barrier): 6 m | Accretion (attack): 20 m | Gravitic Flux: 12 m |
| Ramattra | Nemesis Form (attack): 8 m | Ravenous Vortex (attack): 15 m | Annihilation: 8 m |
| Lifeweaver | Petal Platform (ally movement): off | Life Grip (ally): 30 m | Tree of Life (ally): 30 m |
| Mauga | Overrun (attack): 15 m | Cardiac Overdrive (barrier): 10 m | Cage Fight: 12 m |
| Illari | Outburst (self): 10 m | Healing Pylon (wall, near ally): 15 m | Captive Sun: 16 m |
| Freja | Quick Dash (movement): off | Updraft (movement): off | Bola Shot: 20 m |
| Venture | Drill Dash (mobility): 10 m | Burrow (self): 10 m | Tectonic Shock: 9 m |
| Hazard | Violent Leap (mobility): 10 m | Jagged Wall (barrier): 10 m | Downpour: 10 m |
| Juno | Glide Boost (movement): off | Hyper Ring (attack): 12 m | Orbital Ray (area): 14 m |
| Wuyang | Rushing Torrent (movement): off | Guardian Wave (ally first): 18 m | Tidal Blast (ally): 12 m |
| Vendetta | Whirlwind Dash (attack): 6 m | Soaring Slice (mobility): 15 m | Sundering Blade: 8 m |
| Domina | Sonic Repulsors (8.5 m): 7 m | Crystal Charge: 12 m | Panopticon: 18 m |
| Emre | Siphon Blaster: 12 m | Cyber Frag: 15 m | Override Protocol: 15 m |
| Anran | Inferno Rush (mobility): 12 m | Dancing Blaze (8 m): 7 m | Vermillion Ascent (up to 40 m): 20 m |
| Mizuki | Katashiro Return (dash): off | Binding Chain: 15 m | Kekkai Sanctuary: 12 m |
| Jetpack Cat | Lifeline (ally toggle): off | Purr (10 m): 8 m | Catnapper: 10 m |
| Sierra | Anchor Drone (grapple): off | Tremor Charge (12 m): 12 m | Trailblazer: 18 m |
| Shion | Evade (dash): off | Joyride (bike): off | Satsuriku Spree (12 m): 10 m |
| D.Mon | Propulsors (movement): off | Fusion Repeater: 15 m | Limit Break (slash): 7 m |
| Doctrine | Shrouded Momentum (dash): off | Invigorating Drones (ally): 30 m | Deliverance: 12 m |
| Hudson | High Line (grapple): off | Roughhouse (3.5 m dash): 5 m | Lights Out (12 m): 12 m |

Secondary Fire combat abilities use `SECONDARY` in `abilities.py`:

- Press at a visible enemy in range: Soldier: 76 Helix Rockets 20 m, Orisa Energy Javelin 18 m, Bastion A-36 Tactical Grenade 12 m, Echo Sticky Bombs 12 m, Junker Queen Jagged Blade 20 m, Lúcio Soundwave 7 m.
- Hold: Doctrine Infuse 24 m. The bot holds Secondary Fire while it attacks or heals an injured visible ally (`healVisible`). This assumes the default hero option "Toggle Infuse: Off".
- Hold while hurt: the Shield rule already covers D.Mon Power Barrier, Vendetta Warding Stance, Reinhardt Barrier Field, Brigitte Barrier Shield, D.Va Defense Matrix, Sigma Experimental Barrier, Hazard Spike Guard, Domina Barrier Array, Hudson Weatherproof, and Ramattra Void Barrier (press).

`ATTACK_BUTTON` in `abilities.py` sets the button for a healer's damage weapon
when it is not Primary Fire: Kiriko (Kunai), Lifeweaver (Thorn Volley), and
Moira (Biotic Grasp damage) use Secondary Fire when no ally needs healing.

Why buttons are turned off: a repeating press on an ally toggle or movement gift
can send the bot to the wrong place, and some ally-only abilities do nothing useful
when aimed at an enemy (for example Resurrect, Teleporter, Petal Platform,
Translocator, Swift Step).

## Known limits

These come from the Workshop itself, not from the script:

- **Navmesh pathfinding needs the map script.** The graph is prebuilt per map.
  The graph does not include spawn rooms, so bots walk toward a visible graph
  node, a saved exit point, or the team's nearest graph node before normal
  pathfinding starts.
  If you paste a map script on a different map, the `Current Map` check
  fails, the graph stays empty, and the bot uses the old ray steering. If the
  graph has no route between the start node and goal node (for example a
  payload doorway not in the graph, or a ledge with no edge), the bot also falls
  back to ray steering and the stuck escape.
  - The graphs do not include spawn rooms. Bots spawn on the game spawn points,
    check the nearest graph node while inside the spawn room, or walk toward a
    saved exit point or the team's nearest graph node when that node is not
    visible, and then use the graph. The Navmesh rule uses the graph node nearest
    each team spawn for the fallback goal and retreat point. The community
    graphs still leave out some payload doorways, and the six stray single nodes
    were removed from the map JSON files.
    Control maps hold all sub-maps in one graph, so some graphs have more than
    one connected part. When A* cannot reach the goal part, the bot walks to the
    reachable node closest to the destination, then uses direct steering for the
    last part.
  - A* runs only when the destination node changes or the bot reaches its
    waypoint (within 1.5 m), with a cap of 200 steps, on graphs of 61 to 464
    nodes. The nearest-node scan still runs every 0.5 s. If a route needs more
    than 200 steps, the bot walks to the reachable visited node closest to the
    destination, then plans again from there. If the game warns about load,
    raise the `Wait(0.5, ...)` value in the `Nav path` rule to 0.8 or use the
    5v5 script with fewer bots.
  - Bots chase an enemy only while the enemy is within `OBJECTIVE_LEASH`
    (20 m) of the goal. A target outside that radius still counts for aim and
    fire, but the bot holds its role point or walks to the goal instead of
    chasing it. Healer follow and support follow-ally steps run first, even
    when the target is outside the radius. The walk to a last seen enemy
    position also stops when that
    position is outside the radius. If the goal point jumps (for example
    between objectives), the new goal is used on the next Team focus tick.
  - Bots do not see targets behind them at once. Target choice uses the front
    cone (`fovHalf`: ±35° easy, ±50° normal, ±70° hard), and bots wait their
    reaction delay (`reactionDelay`: 0.8 s easy, 0.3 s normal, 0.15 s hard)
    before they lock on to a new enemy. When a bot has no target and is not
    retreating, it turns toward the nearest living enemy within `LOOK_RADIUS`
    (default 25 m, even behind it), then scans `SCAN_ANGLE` to each side of its
    movement direction. The look check also needs line of sight, so enemies
    behind walls do not make the bot turn. Enemies farther away or behind walls
    still go unnoticed until the bot turns toward them or they come closer.
  - Goal choice is set every 0.2 s in Team focus and shared by all bots. Spawn
    bots sets the fallback goal and the starting goal.
    Hybrid uses `Objective Position(0)` while `Is Objective Complete(0)` is
    false (the capture point), then `Payload Position` after the point is
    captured. A zero position keeps the last goal; Hybrid does not use another
    objective index, because after capture that index can point at a payload
    checkpoint or the destination, not the moving payload. Push uses
    `Payload Position` (the TS-1 robot) with
    `Objective Position(Objective Index)` as backup. Flashpoint and Clash use
    `Objective Position(Objective Index)` (the active point). Other modes use
    `Payload Position` when it is not zero (escort), then `Objective Position(Objective Index)`
    for assault, escort, and control. If the mode gives no objective position (for
    example Team Deathmatch or Capture the Flag), the goal is the midpoint between the two team spawn
    areas. If the objective position is zero for a short time (for example
    between Flashpoint points), bots keep the last known goal instead of walking
    back to the spawn midpoint. Clash support uses the same Workshop values as
    Flashpoint; test it in game if you play Clash.
  - When a bot comes within 2 m of the goal, it moves slowly around the goal
    instead of standing still. It still fights when it sees an enemy.
  - The 5 ray casts per bot every 0.25 s plus the downward ledge ray cast add
    server load. If the game warns about load, raise the `Wait(0.25, ...)` value
    in the Move rule to 0.35 or use the 5v5 script with fewer bots.
- **Team focus picks one enemy for the whole team.** `Global.teamFocus` is the living enemy with the lowest `distance to frontPos + health * HEALTH_WEIGHT` (lower health ranks lower), updated every 0.2 s in Team focus. The choice has no wall check, so the focus enemy can be behind a wall. Bots only prefer it when they can see it in their view cone and it is inside their `maxRange`. Bots still wait their reaction delay and keep a valid current target for about 0.9 s before switching, and the damage reaction attacker still wins over the focus enemy when it is valid. Focus does not make bots chase an enemy that is out of range or outside the cone.
- **Ultimate gating is a simple fight check.** A bot uses its ultimate only when it is charged, not retreating, above its `ultMinHp`, and can see at least one enemy within 15 m with either a second nearby enemy or the bot or a visible ally below 60% health. It does not count enemies behind walls. The per-hero checks in `ULT_CHECKS` are also simple: `ultTargets` counts visible enemies inside `ultRange`, and it needs `ultMinEnemies` of them for attack, barrier, and area ultimates. It does not check enemy shields, enemy health, or whether an enemy can leave the area, and it does not tune channelled ultimates by whether enemies are aiming at the bot.
- **Support cover approach is simple.** `healTarget` is the most injured living teammate, including an ally without line of sight. `healVisible` is the most injured living teammate in line of sight; ally abilities, secondary heals, and ally ultimates use `healVisible`, so a hidden `healTarget` does not stop them from using the most injured visible ally. When a support with `heals` = 1 has a hurt `healTarget` below 75% health that is farther than 8 m away or not in line of sight, it steps or paths toward that ally. With an active navmesh waypoint it follows the graph. Without one, it walks straight at the ally, or slides sideways along a blocking wall toward a corner when a ray at 2 m hits the wall. Healing still needs line of sight and heal range in Aim and fire; the most injured ally may be behind cover while a less hurt ally is visible, so the visible ally is not healed until the hidden one is reached or another ally becomes the most injured. The corner step does not search for a true peek point or choose the shorter side of a wall: the wall-slide side comes from `strafeDir` and only flips when the first 2 m side step is blocked. Low cover, slopes, or walls with an unusual hit normal can make the slide fail, and then it falls back to direct steering, ray steering, and stuck escape. If the hidden ally is more hurt than a visible ally, the support approaches the hidden ally first; there is no visible-first exception. Non-healing supports (`heals` = 0) do not use this step.
- **Team-size awareness uses raw living counts.** Every 0.2 s Team focus counts all living players on each team (index 0 = Team 1, index 1 = Team 2). A bot is outnumbered when its team has fewer living players than the enemy team (`allyCount[teamIdx] < enemyCount[teamIdx]`). It then falls back toward its nearest living teammate, or toward its own team spawn point when it is the last ally alive. It does not check how many enemies are near the bot, so one death anywhere makes all bots fall back until a kill or respawn makes the counts equal again. Bots can crowd around the same teammate, and there is no regroup timer. While outnumbered the bot holds primary and secondary fire, offensive, mobility, and barrier ability presses, ultimate presses, and jumps, but heals, self and area abilities, shields, and low-health retreat still work. Low-health retreat takes priority over the outnumbered fallback. Counts include human players on Team 2 and the enemy team.
- **Damage reaction reads the nearest hurt ally.** Each bot keeps its own `hurtBy` and `hurtTimer` (2 s) and clears the timer on death. Nearby bots scan their living teammates within `DAMAGE_ALLY_RADIUS` for a hurt timer above 0 and a living attacker, and take the nearest one. If several allies are hurt at the same time, each bot still reacts to the nearest hurt ally only. Damage with no attacker player (for example falling off the map) is ignored, and a dead attacker is ignored when bots read `hurtBy`. The shooter does not need to be in line of sight for the alert, but the bot still needs line of sight to shoot once it turns. When the bot has no target, it turns toward the attacker direction even through a wall, but it does not set the attacker as the target unless the attacker is visible and within `maxRange`. A valid current target is not replaced by an attacker behind a wall or out of weapon range. Tanks ignore the hurt alert from an attacker farther than their `maxRange` (by design, so a tank keeps leading the push).
- **Threat detection uses firing inputs and aim direction.** The target score treats an enemy within 25 m as a threat when `Is Firing Primary` or `Is Firing Secondary` is true and its facing aim is within 25° of the bot or of the nearest living teammate when that ally is within 15 m. It does not read who the shots hit, and it does not check farther allies. Some weapons (for example D.Va's mech cannons) may not report primary fire correctly.
- **Ability modes are estimates.** Each hero uses the policy in `abilities.py`,
  but some abilities are multi-purpose (for example Moira Biotic Orb, Sigma
  Experimental Barrier, Doomfist Power Block, hazard walls) or have hero-specific
  input options. Watch them in game and adjust the mode or range if a hero looks
  wrong.
- **Toggle movement abilities expect the default Toggle input.** For Soldier: 76 Sprint and Wrecking Ball Roll, the bot presses Ability 1 once when it wants the toggle on or off and tracks the assumed state in `toggleOn`. This assumes the hero option for Sprint / Roll is set to Toggle (the default). If it is set to Hold, one press gives only a short burst and the tracked state is wrong. The bot still presses only once per change, so it does not flip the toggle on and off. If the game turns the toggle off on its own (for example when the bot is stunned), `toggleOn` can be out of sync until the next wanted change or until Release inputs resets it on death or match end. Sprint and Roll are assumed off at spawn.
- **Some Secondary Fire inputs are still unused.** The Shield and Secondary
  rules cover the listed shields and combat abilities. Doomfist Rocket Punch
  (hold to charge, release to fire), Wrecking Ball Grappling Claw, Sombra Hack,
  Pharah Jet Dash, and aim-down-sights buttons are not used. Alternate-fire
  weapons are not used (for example Zarya Energy Grenade); the bot uses
  Primary Fire for damage, except the healers in `ATTACK_BUTTON` (Kiriko
  Kunai, Lifeweaver Thorn Volley, Moira Biotic Grasp damage), which use
  Secondary Fire to fight when no ally needs healing.
- **Doctrine Infuse needs the default option.** The hold logic assumes
  "Toggle Infuse: Off" in the hero options. With Toggle On, releasing the button
  does not turn Infuse off, so the bot can hold it for too long.
- **Illari pylon status is approximate.** The Workshop cannot read Illari's
  pylon object directly. The script tracks where it placed the pylon and skips
  a new placement while a teammate is near that point. If the pylon is destroyed
  while teammates stay near the old point, the bot may wait until they move
  before it places a new one. The wall point is found with a ray cast past the
  nearest teammate; if no wall is hit, the pylon may land in the open.
- **Healing has limits the Workshop cannot solve:**
  - Lúcio: the script cannot read the current Crossfade song. It tracks the
    assumed song in `songSet`: 0 = Speed Boost, 1 = Healing Boost. Lúcio spawns
    on Speed Boost. The rule switches to healing when a teammate within 12 m
    has below 65% health, and switches back to speed when no teammate within
    12 m has below 75% health. This assumes the default hero option "Hold to
    Crossfade: Off". If you change that option, the song will be wrong. Amp It
    Up (Ability 2) is pressed near injured allies within 12 m.
  - Brigitte: Repair Pack (Ability 2) is thrown at injured allies within 25 m.
    Her Inspire heal comes from hitting enemies, so the attack logic covers it.
  - Illari: the healing beam (Secondary Fire, 20 m) drains her solar energy.
    The bot holds it until the ally is above 75% health. Healing Pylon
    (Ability 2) is placed on a wall near the nearest visible teammate within
    15 m, not at an enemy. The bot skips a new pylon while any teammate is
    within 13 m of its tracked pylon position.
  - Lifeweaver: the bot charges Healing Blossom (Primary Fire) for 0.7 s and
    releases it at the ally. When no ally needs healing, it holds Thorn Volley
    (Secondary Fire) to attack.
  - Moira: Biotic Grasp on Primary Fire heals an injured ally. When no ally
    needs healing, the bot holds Secondary Fire for Biotic Grasp damage. This
    assumes the default bindings (Primary Fire heals, Secondary Fire damages).
  - Mizuki: Healing Kasa (Secondary Fire) is thrown at injured allies within
    30 m. Remedy Aura is passive and heals while he stands near allies.
  - Wuyang: Restorative Stream (Secondary Fire) is held on injured allies
    within 20 m. Holding it consumes his healing resource.
  - Sombra: Hotfix (Secondary Fire, right click) is a held ability. The bot
    keeps holding it while an ally below 75% health is within 17 m, and
    releases it when it attacks or no ally needs healing. Cyberspace
    (Ability 1) aims at an injured ally within 20 m first, else attacks.
  - Jetpack Cat: Biotic Pawjectiles (Primary Fire) heal allies on hit. The
    pellets have spread and travel time, and the bot has no flight logic, so
    it stays on the ground.
  - Kiriko: Healing Ofuda (Primary Fire) heals allies. When no ally needs
    healing, she holds Kunai (Secondary Fire) to attack.
- **Newer heroes use estimates.** Freja, Hazard, Juno, Wuyang, Vendetta,
  Domina, Emre, Anran, Mizuki, Jetpack Cat, Sierra, Shion, D.Mon, Doctrine,
  and Hudson have approximate values based on public ability descriptions.
- **Hero names must match the game.** A `Hero(...)` name the Workshop does not
  accept makes the whole script fail to paste. The five 2026 names follow the
  in-game roster; if a paste fails, check the spelling (for example `D.Mon`)
  against the hero list in the Workshop editor.
- **Ledge check is one point ahead.** The ledge check casts a downward ray from 1 m above the bot's feet, 2 m ahead on the flat (horizontal) move direction, to 2 m below its feet, plus one retry 90° to the side. It checks world ground only, so enemy barriers do not count as ground. It does not check the whole path or small steps. If a ledge blocks both directions, the bot stops at the edge and sets `ledgeStop` to 1. The stuck escape still turns 90°, but it does not press Jump or a mobility ability while `ledgeStop` is 1. It reads the value from the previous tick, which is safe because the stuck check needs 4 ticks to trigger. On ledges or platforms with gaps, the bot can still fall if it is pushed. The downward ray adds a small amount of server load per bot every 0.25 s.
- **Role positions are a simple line behind the tank.** `Global.frontPos` is the living tank nearest the goal, and `Global.backDir` points from the goal back toward the team spawn. Damage hold `maxRange` behind the tank and supports hold `SUPPORT_STANDOFF` behind it only when they have no target and are not retreating. Each bot spreads sideways along that line by `(slot - team center) * SLOT_SPACING` so bots at the same depth do not stack. `slot` comes from the spawn order index within its team, set once in the Difficulty rule (Team 1: 0 to 3 in 5v5 and 0 to 4 in 6v6; Team 2: 0 to 4 in 5v5 and 0 to 5 in 6v6); bots that spawn out of order can get a different slot than expected. The offset is sideways only, not along the path, so the bot can still need a few steps to reach a slot on the far side of the tank. Tanks and bots with no living tank walk straight to the goal. `Global.backDir` is a 3-D direction, so when the goal and the team spawn are at very different heights, the role line tilts and the sideways slot spacing gets a little smaller. If the game mode has no clear goal point (for example Team Deathmatch or Capture the Flag), the anchor uses the spawn midpoint fallback.
- **Both teams have bots, but your hero is not a bot.** Each script creates
  enemy bots on Team 2 and friendly bots on Team 1. Team 1 gets one fewer bot
  because you take one team slot. The script does not control your hero, and
  the Team 1 role plan does not change to match your hero: pick support in 5v5
  or tank in 6v6 if you want a 2-2-2 lineup. Both teams can pick the same
  hero; only duplicates within one team are blocked.
- **Host client.** The script runs on the custom game server; no mod or
  injection is used. This works only in Custom Games and does not touch
  matchmade games.
- **Server load.** 9 bots (5v5) or 11 bots (6v6) with loops at 0.1–0.5 s plus
  ray casts and filters is moderate to high. If the game warns about server
  load, raise the waits or use the 5v5 script.

## Test checklist

1. Import the whole file into a new Custom Game with Settings -> Import. For
   example, `dist/maps/kingsrow.txt` sets Map = King's Row, Mode = Hybrid,
   and Max Team 1/2 Players = 5. Check that the lobby shows King's Row and
   Hybrid, then start the game as host on Team 1.
2. Check that the correct bots spawn on both teams and walk out toward the
   objective. The 5v5 file should create 4 Team 1 bots and 5 Team 2 bots
   (9 bots plus you). The 6v6 file should create 5 Team 1 bots and 6 Team 2
   bots (11 bots plus you). Bots spawn at the game spawn points inside the
   spawn room and walk toward a visible graph node or their team's nearest
   graph node to leave the spawn room. If a bot stalls, it turns to a new
   direction after 2 s, then teleports to the team's nearest graph node after
   another 2 s.
   If none spawn, check the lobby map, mode, team size, and that the match is
   in progress. Build the debug copy in the GUI to see the two spawn messages.
3. Check that each restart gives role-balanced teams. Team 2 has 1 tank, 2
   damage, 2 support in 5v5 and 2 tanks, 2 damage, 2 support in 6v6. Team 1
   has one fewer bot and fills the last slot with your hero. No hero should
   repeat on the same team. Every restart should pick new random heroes per
   role.
4. Watch one bot: it should chase you, strafe, aim with small wobble, shoot in
   range, use abilities, and at low health retreat toward a support hero (or a
   teammate), stop shooting until healed, then return when safe.
5. Pick a support enemy and damage an ally to see if the bot heals.
6. Watch a shield tank (for example Reinhardt) take damage: it should raise the
   shield while hurt and lower it when safe. Watch an ally-targeted ability
   (for example Zarya Projected Barrier or Ana Biotic Grenade) aim at an ally,
   not at an enemy.
6. On Push, Flashpoint, and Clash, check that bots walk to the robot or the
   active point, not the spawn midpoint.
7. Put a weak, far enemy and a nearby enemy in front of a bot. Make the nearby
   enemy fire at the bot or a nearby ally. The bot should target the nearby
   enemy first.
8. Let a bot charge its ultimate with no real fight nearby (for example one far
   enemy and no hurt ally). It should hold the ultimate. Add a second nearby
   enemy or hurt the bot or an ally. It should use the ultimate. For a per-hero
   check, use Reinhardt (Earthshatter): it should wait for two visible enemies
   inside 6 m. Use Cassidy (Deadeye) or Pharah (Barrage) below half health: the
   bot should hold its ultimate until its health is above the `min_hp` value.
9. Put a low-health bot near a support hero and another teammate. It should
   retreat toward the support hero and use escape or defensive abilities when
   the enemy is visible. If no support is alive, it should retreat toward the
   nearest teammate.
10. Let an enemy leave the bot's view around a corner. The bot should walk to
    the spot where it last saw the enemy for about 3 seconds, then return to
    the goal.
11. Put an enemy behind or to the side of a bot that has no target (for example
    while the bot walks to the goal), about 10–20 m away, in the open. The bot
    should turn toward that enemy, lock on after its reaction delay, and fight.
    Then put an enemy behind a wall within 25 m: the bot should not turn toward
    it. With no visible enemy within 25 m, the bot should look left and right
    while it walks.
12. Watch bots walk to the objective with no enemies in sight: the tank should
    reach the goal first, damage heroes should stop at their weapon range behind
    the tank, and supports should hold about 8–12 m behind the tank. Bots at the
    same depth should stand about `SLOT_SPACING` (3 m) apart across a sideways
    line, not piled on one spot.
13. Shoot a bot from behind or from far outside its view cone. It should turn
    toward you within about half a second, lock on, and shoot back. Shoot one
    bot while another bot stands within 15 m: the nearby bot should also turn
    toward you. Shoot two bots near a third bot at about the same time: the
    third bot should turn toward the attacker of the nearer hurt ally. Then let
    a bot fight a visible enemy in front of it and shoot it
    from behind a wall or from far outside its weapon range: it should keep its
    current target and not turn away. With no target, it should still turn
    toward the shot direction, but not lock on through the wall. Shoot a tank
    from beyond its weapon range while it walks to the goal: it should keep
    walking to the goal and not stop to turn toward you.
14. Stand at the top of a ledge (for example a roof or high platform) and let
    bots walk toward the goal. Bots should not walk off the edge; they should
    turn aside, or stop at the edge. While a bot is stopped at the edge, it
    should not jump or use a mobility ability. Walk a bot into a wall or
    corner: after about 1 s stuck, it should jump and use a ready mobility
    ability if its hero has one (for example Tracer Blink, Winston Jump Pack,
    D.Va Boosters).
15. Set `BOT_DIFFICULTY` to mix `easy`, `normal`, and `hard` bots. Easy bots
    should react slower, see less to the side, and aim with more error than
    hard bots.
16. If a bot stands still: its hero may have no profile (check the hero) or it
    may be stuck on a wall.
17. Put two enemies in front of two bots: one nearby at full health and one
    with lower health or nearer to the front tank. Both bots should prefer the
    shared focus enemy when it is visible and inside their weapon range. If a
    bot is shot by the other enemy, it should still turn to its attacker first.
18. Put a bot near the goal and an enemy in the open about 30 m from the goal.
    The bot may shoot the enemy when it is inside weapon range, but it should
    stay near its role point or the goal and not chase. Move the enemy inside
    about 20 m of the goal: the bot should now chase and fight.
19. Pick Soldier: 76 or Wrecking Ball and let the bot walk to the goal from
    more than `a1_r` (10 m) away. It should press Ability 1 once to turn Sprint
    or Roll on and keep it on while it walks. When an enemy appears and it
    locks on, it should press Ability 1 once to turn the toggle off and fight.
    It should not flip the toggle on and off every tick while it travels.
20. Make one bot die while enemies stay alive (so living allies are fewer
    than living enemies). The remaining bots should stop shooting, face where
    they run, and move toward their nearest living teammate, or toward the
    spawn point when only one bot is left. They should not chase enemies or
    use attack, mobility, barrier, or ultimate presses. When the team counts
    are equal again (a kill or a respawn), they should return to normal
    fighting.
21. Pick a support bot (for example Ana or Mercy), hurt one teammate behind a
    wall, and hurt another visible teammate less. The support should pick the
    most injured ally even without line of sight, move toward them (or slide
    along the blocking wall to a nearby corner), and heal once line of sight
    and heal range return. With the most injured ally visible, healing should
    work as before. With no navmesh waypoint, the support should slide along
    the wall instead of only pushing straight into it. With a more injured ally
    behind cover and another hurt ally in sight, check that ally abilities,
    Doctrine secondary heal, and ally ultimates still act on the most injured
    visible ally instead of doing nothing.
