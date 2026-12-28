# Human-like bot AI for Overwatch 2 Custom Games (Workshop)

This project generates Overwatch 2 Workshop code that spawns script-controlled
bots ("dummy bots") on Team 2. The bots fight with human-like habits: reaction
delay, aim sway, strafing, range control, retreat at low health, ability and
ultimate use, reloading, jumping, heals for support heroes, and navmesh
pathfinding on 43 maps.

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
| `profiles.py` | One row per hero: role, range band, ability ranges, ult range, retreat health, projectile speed, turn rate, aim error, heal button, heal range. |
| `abilities.py` | Per-hero ability modes for Ability 1, Ability 2, and Ultimate, plus shield/barrier button settings. |
| `navmeshes/` | Prebuilt waypoint graphs, one JSON file per map (43 maps). Source: [WallerTrevor/pathGraphs](https://github.com/WallerTrevor/pathGraphs). |
| `dist/human_ai.txt` | Generated Workshop code for the default map (Practice Range navmesh). Copy this whole file into the game. |
| `dist/maps/<map>.txt` | Generated Workshop code for a named map, with that map's navmesh. Copy the file for the map you play. |

Regenerate after editing:

```
cd overwatch-human-ai
python3 gen.py --check
```

This writes `dist/human_ai.txt` (Practice Range navmesh) and one script per
map in `dist/maps/`. To build `dist/human_ai.txt` for one map instead:

```
python3 gen.py --check --map ayutthaya
```

## Setup in Overwatch

1. Open `dist/human_ai.txt` (Practice Range) or `dist/maps/<map>.txt` for your
   map, and copy all of it.
2. Start Overwatch 2 → Play → Custom Game → Create.
3. Open the Workshop editor (the pencil/code icon) and paste the code into it
   (Import from clipboard). Apply.
4. Keep your map and mode settings. Lobby settings must allow at least 6
   players per team for 5 bots.
5. Start the custom game as host and pick a hero on Team 1. After the match
   starts, 5 bots spawn on Team 2 with random heroes.

## What the bots do

| Rule | Behavior |
| --- | --- |
| Spawn bots | Creates 5 dummy bots on Team 2 at team spawn points after the match starts. |
| Profile `<hero>` | Sets the hero's numbers once, on first spawn (range band, ability ranges, ult range, retreat health, lead speed, turn rate, aim error, heal button, heal range, strafe direction) and marks the profile as set. |
| Navmesh | Loads the map's waypoint nodes and neighbor lists into two global arrays when `Current Map` matches the map in the file. Otherwise the arrays stay empty and steering falls back to rays. |
| Nav init | Sets up each bot's empty pathfinding arrays once. |
| Nav path | Every 0.5 s per bot: picks the navigation destination (injured ally to follow, goal, or enemy out of sight), finds the nearest start and goal node, runs A* on the node graph, and stores the next waypoint position. It skips the search when the bot has line of sight to its enemy or is retreating. |
| Default profile | Fallback for any hero without a row in `profiles.py` (for example a hero added after February 2026). |
| Pick targets | Every 0.3 s: nearest living enemy, and the most injured visible ally. |
| Aim and fire | Every 0.1 s: support heroes heal the most injured visible ally below 75% health when the ally is inside the hero's heal range. The bot stops attack buttons, turns fast toward the ally, then holds, presses, or charge-and-releases the heal button (per the hero profile). Otherwise it aims at the enemy (with aim sway and projectile lead) and holds Primary Fire when in line of sight and inside max range, unless retreating. Otherwise release buttons and look at the enemy. |
| Move | Every 0.25 s: pick a goal (the payload if it exists, else the active objective, else the nearest enemy). Healers first step toward an injured ally more than 8 m away. In a fight: retreat at low health, close in when out of range, back off when too close, or strafe. Otherwise walk to the goal and slow down near it. When the navmesh gives a next waypoint, the bot walks toward that waypoint (to the goal, to an enemy out of sight, or to an injured ally) instead of straight at the destination. Steering still checks 5 directions (straight, ±40°, ±80°) with 6 m ray casts and picks the most open one weighted toward the wanted direction. If the bot does not move 1.2 m in about 1 s, it turns 90° for 1.25 s to escape the corner. |
| Lucio heal song | Switches Lúcio to Healing Boost (Ability 1) once after each spawn, because he spawns on Speed Boost. |
| Strafe | Flips strafe direction every 0.4–1.4 s. |
| Aim sway | Picks a new random aim offset every 0.35–0.9 s inside the hero's aim error. |
| Ability 1 / 2 | Uses the per-hero mode from `abilities.py`: attack at a visible enemy in range; close distance with mobility (enemy visible beyond max range, within ability range); barrier or self use only when hurt; ally targeting aims at the most injured visible ally below 75% health before pressing; `ally_first` does that when an ally needs help and otherwise attacks; area use triggers when the bot or a nearby ally is hurt. Ally casts pause Aim and fire while the bot turns and presses. |
| Shield | For heroes with a shield or barrier on Secondary Fire (Reinhardt, Brigitte, D.Va, Sigma, Hazard, Vendetta, Domina, D.Mon, Hudson, Ramattra): while health is below 95% and an enemy is visible inside the shield range, hold the button (or press once for Ramattra). Releases the shield when the threat is gone or health is back above 95%. |
| Secondary | For heroes with a combat ability on Secondary Fire: press on cooldown at a visible enemy in range (Soldier: 76 Helix Rockets, Orisa Energy Javelin, Bastion A-36 Tactical Grenade, Echo Sticky Bombs, Junker Queen Jagged Blade, Lúcio Soundwave). For Doctrine, hold Secondary Fire (Infuse) while attacking an enemy in range or healing an injured ally. |
| Ultimate | Uses the per-hero ult mode: attack (enemy visible in ult range), barrier (only while hurt), area (self or nearby ally hurt), or ally (aim at an injured ally in ult range, then press). |
| Reload | Presses Reload when clip 0 is empty and the bot is not reloading. |
| Jump | Jumps at a random moment during close combat. |
| Release inputs | Stops held buttons, throttle, and facing when the bot dies or the match ends. |

## Tuning

Global tunables at the top of `gen.py`:

- `BOTS_PER_TEAM` (1–6, default 5)
- `BOT_TEAM` (default `Team 2`)
- `SPAWN_DELAY`, `SPAWN_GAP`

Per-hero tuning in `profiles.py`:

- `min_r` / `max_r`: preferred distance band. Snipers use 18–40 m, tanks 2–8 m.
- `a1_r` / `a2_r`: distance at which Ability 1 / Ability 2 is pressed. Set 0 to disable.
- `ult_r`: distance at which the Ultimate is pressed.
- `retreat`: health fraction (0–1) at which the bot backs away.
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
matches the map name in that file.

How a bot moves with the graph:

1. Every 0.5 s the `Nav path` rule chooses a navigation destination. It is the
   injured ally to follow, the enemy out of sight, or the map goal (payload,
   objective, or nearest enemy). It skips the search when the enemy is in sight
   or when the bot is retreating.
2. It finds the nearest graph node to the bot and to the destination.
3. It runs A* on the node graph (up to 500 steps) and stores the next node on
   the route.
4. The `Move` rule walks toward that node. When the bot reaches the goal
   area, or the route has no path, it uses the direct direction as before.

The ray steering and stuck escape still run, so the bot can handle small
obstacles between nodes. The navmesh code does not change hero profiles,
combat ranges, heals, or ability rules.

Map scripts with guards: `dist/maps/` has 43 map files. Some source names
differ from the in-game label. `eichenwalde_halloween` and
`eichenwalde_rework_2026` both target Eichenwalde. The Busan file had no map
name in the source data; its `map` value (`Busan`) was filled in by hand. To
add or update a map, put a JSON file with `map`, `slug`, `nodes`, `adj` in
`navmeshes/` and run `gen.py --check`.

## Hero ability tuning

Ability ranges (`a1_r`, `a2_r`) set the maximum distance for the ability mode in
`abilities.py`. A value of 0 means the bot never presses that button. Ult range
(`ult_r`) works the same way. Values come from December 2026 ability data
(Liquipedia and the Overwatch Wiki ability tables).

Mode codes in `abilities.py`: `off` (never), `attack` (visible enemy in range),
`mobility` (enemy visible farther than `max_r` and inside the ability range),
`barrier` (visible enemy in range while health < 95%), `self` (health < 60%),
`ally` (aim at injured visible ally < 75%, then press), `ally_first` (ally first,
else attack), `area` (self health < 85% or injured ally inside range). The same
modes apply to Ability 1, Ability 2, and Ultimate. Shield/barrier Secondary Fire
settings are in the `SHIELDS` table with button, hold, and range.

Pure movement or ally-only abilities that the bot does not use are disabled with
range 0 (`off`). Mobility and ally abilities with a useful mode keep a range.

| Hero | Ability 1 | Ability 2 | Ultimate |
| --- | --- | --- | --- |
| Reaper | Wraith Form (self): 8 m | Shadow Step (movement): off | Death Blossom: 6 m |
| Tracer | Blink (mobility): 8 m | Recall (self): 8 m | Pulse Bomb: 6 m |
| Mercy | Guardian Angel (ally): 30 m | Resurrect (ally): off | Valkyrie (area): 12 m |
| Hanzo | Storm Arrows (attack): 20 m | Sonic Arrow (attack): 25 m | Dragonstrike: 18 m |
| Torbjörn | Deploy Turret (attack): 10 m | Overload (self): 10 m | Molten Core: 10 m |
| Reinhardt | Charge (mobility): 10 m | Fire Strike (attack): 25 m | Earthshatter: 6 m |
| Pharah | Jump Jet (movement): off | Concussive Blast (attack): 8 m | Barrage: 14 m |
| Winston | Jump Pack (mobility): 15 m | Barrier Projector (barrier): 12 m | Primal Rage: 6 m |
| Widowmaker | Grappling Hook (movement): off | Venom Mine (attack): 15 m | Infra-Sight: 20 m |
| Bastion | Reconfigure (movement): off | none: off | Configuration: Artillery: 16 m |
| Symmetra | Sentry Turret (attack): 10 m | Teleporter (ally): off | Photon Barrier (barrier): 25 m |
| Zenyatta | Orb of Harmony (heal): 40 m | Orb of Discord (attack): 25 m | Transcendence (area): 12 m |
| Genji | Swift Strike (mobility): 15 m | Deflect (barrier): 8 m | Dragonblade: 6 m |
| Roadhog | Chain Hook (attack): 20 m | Take a Breather (self): 10 m | Whole Hog: 8 m |
| Cassidy | Combat Roll (attack): 8 m | Flashbang (attack): 7 m | Deadeye: 20 m |
| Junkrat | Concussion Mine (attack): 10 m | Steel Trap (attack): 6 m | RIP-Tire: 12 m |
| Zarya | Particle Barrier (barrier): 12 m | Projected Barrier (ally): 30 m | Graviton Surge: 10 m |
| Soldier: 76 | Sprint (mobility): 40 m | Biotic Field (area): 6 m | Tactical Visor: 14 m |
| Lúcio | Crossfade (heal song): off | Amp It Up (heal): 12 m | Sound Barrier (area): 15 m |
| D.Va | Boosters (mobility): 20 m | Micro Missiles (attack): 12 m | Self-Destruct: 15 m |
| Mei | Cryo-Freeze (self): 8 m | Ice Wall (barrier): 12 m | Blizzard: 9 m |
| Sombra | Cyberspace (ally first): 20 m | Translocator (movement): off | EMP: 10 m |
| Doomfist | Seismic Slam (mobility): 12 m | Power Block (barrier): 8 m | Meteor Strike: 10 m |
| Ana | Sleep Dart (attack): 30 m | Biotic Grenade (ally first): 25 m | Nano Boost (ally): 30 m |
| Orisa | Fortify (barrier): 12 m | Javelin Spin (barrier): 10 m | Supercharger: 10 m |
| Brigitte | Whip Shot (attack): 20 m | Repair Pack (heal): 25 m | Rally (area): 10 m |
| Moira | Fade (self): 10 m | Biotic Orb (attack): 10 m | Coalescence: 20 m |
| Wrecking Ball | Roll (mobility): 24 m | Adaptive Shield (barrier): 10 m | Minefield: 10 m |
| Sojourn | Power Slide (self): 12 m | Disruptor Shot (attack): 20 m | Overclock: 25 m |
| Ashe | Coach Gun (self): 10 m | Dynamite (attack): 15 m | B.O.B.: 20 m |
| Echo | Flight (movement): off | Focusing Beam (attack): 15 m | Duplicate: 12 m |
| Baptiste | Regenerative Burst (area): 10 m | Immortality Field (ally): 15 m | Amplification Matrix: 16 m |
| Kiriko | Swift Step (ally movement): off | Protection Suzu (ally): 20 m | Kitsune Rush (area): 15 m |
| Junker Queen | Commanding Shout (area): 15 m | Carnage (attack): 4 m | Rampage: 8 m |
| Sigma | Kinetic Grasp (barrier): 10 m | Accretion (attack): 20 m | Gravitic Flux: 12 m |
| Ramattra | Nemesis Form (attack): 8 m | Ravenous Vortex (attack): 15 m | Annihilation: 8 m |
| Lifeweaver | Petal Platform (ally movement): off | Life Grip (ally): 30 m | Tree of Life (ally): 30 m |
| Mauga | Overrun (attack): 15 m | Cardiac Overdrive (barrier): 10 m | Cage Fight: 12 m |
| Illari | Outburst (self): 10 m | Healing Pylon (ally): 15 m | Captive Sun: 16 m |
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
- Hold: Doctrine Infuse 24 m. The bot holds Secondary Fire while it attacks or heals an injured ally. This assumes the default hero option "Toggle Infuse: Off".
- Hold while hurt: the Shield rule already covers D.Mon Power Barrier, Vendetta Warding Stance, Reinhardt Barrier Field, Brigitte Barrier Shield, D.Va Defense Matrix, Sigma Experimental Barrier, Hazard Spike Guard, Domina Barrier Array, Hudson Weatherproof, and Ramattra Void Barrier (press).

Why buttons are turned off: a repeating press on a toggle or movement gift can
send the bot to the wrong place, and some ally-only abilities do nothing useful
when aimed at an enemy (for example Resurrect, Teleporter, Petal Platform,
Translocator, Swift Step).

## Known limits

These come from the Workshop itself, not from the script:

- **Navmesh pathfinding needs the map script.** The graph is prebuilt per map.
  If you paste the Practice Range file on another map, the `Current Map` check
  fails, the graph stays empty, and the bot uses the old ray steering. If the
  graph has no route between the start node and goal node (for example a spawn
  room not in the graph, or a ledge with no edge), the bot also falls back to
  ray steering and the stuck escape.
  - The community graphs leave out some spawn rooms and some payload doorways.
    Control maps hold all sub-maps in one graph, so some graphs have more than
    one connected part. A* returns no path across parts, and the bot falls back
    to direct steering there.
  - A* runs every 0.5 s per bot, up to 500 steps, on graphs of 61 to 464 nodes.
    This adds server load. If the game warns, raise the `Wait(0.5, ...)` value in
    the `Nav path` rule to 0.8 or lower `BOTS_PER_TEAM`.
  - Bots only fight away from the goal when they can see an enemy within 20 m
    or when an enemy is inside their weapon range. Otherwise they walk to the
    goal instead of chasing across the map.
  - Goal choice uses `Payload Position` when it is not zero (escort and hybrid
    maps), then `Objective Position(Objective Index)` for assault, escort,
    hybrid, and control. In modes where both are zero (for example Push), the
    goal falls back to the nearest enemy position.
  - When a bot reaches the goal it slows to a stop and waits there until it
    sees an enemy.
  - The 5 ray casts per bot every 0.25 s add server load. If the game warns
    about load, raise the `Wait(0.25, ...)` value in the Move rule to 0.35 or
    lower `BOTS_PER_TEAM`.
- **Ability modes are estimates.** Each hero uses the policy in `abilities.py`,
  but some abilities are multi-purpose (for example Moira Biotic Orb, Sigma
  Experimental Barrier, Doomfist Power Block, hazard walls) or have hero-specific
  input options. Watch them in game and adjust the mode or range if a hero looks
  wrong.
- **Some Secondary Fire inputs are still unused.** The Shield and Secondary
  rules cover the listed shields and combat abilities. Doomfist Rocket Punch
  (hold to charge, release to fire), Wrecking Ball Grappling Claw, Sombra Hack,
  Pharah Jet Dash, and aim-down-sights buttons are not used. Alternate-fire
  weapons (for example Zarya Energy Grenade, Kiriko Kunai, Lifeweaver Thorn
  Volley) are not used; the bot uses Primary Fire for damage.
- **Doctrine Infuse needs the default option.** The hold logic assumes
  "Toggle Infuse: Off" in the hero options. With Toggle On, releasing the button
  does not turn Infuse off, so the bot can hold it for too long.
- **Healing has limits the Workshop cannot solve:**
  - Lúcio: the script cannot read the current Crossfade song. It presses
    Ability 1 once after each spawn, because Lúcio spawns on Speed Boost. This
    assumes the default hero option "Hold to Crossfade: Off". If you change
    that option, the song will be wrong. Amp It Up (Ability 2) is pressed near
    injured allies within 12 m and is disabled in the enemy ability rule so it
    is kept for healing.
  - Brigitte: Repair Pack (Ability 2) is thrown at injured allies within 25 m.
    Her Inspire heal comes from hitting enemies, so the attack logic covers it.
  - Illari: the healing beam (Secondary Fire, 20 m) drains her solar energy.
    The bot holds it until the ally is above 75% health. Healing Pylon
    (Ability 2) is aimed at an injured ally within 15 m.
  - Lifeweaver: the bot charges Healing Blossom (Primary Fire) for 0.7 s and
    releases it at the ally. It does not fire Thorn Volley, so it does little
    damage.
  - Mizuki: Healing Kasa (Secondary Fire) is thrown at injured allies within
    30 m. Remedy Aura is passive and heals while he stands near allies.
  - Wuyang: Restorative Stream (Secondary Fire) is held on injured allies
    within 20 m. Holding it consumes his healing resource.
  - Sombra: Hotfix (Secondary Fire) is held on injured allies within 17 m,
    because the default input setting is hold-to-target. Cyberspace
    (Ability 1) aims at an injured ally within 20 m first, else attacks.
  - Jetpack Cat: Biotic Pawjectiles (Primary Fire) heal allies on hit. The
    pellets have spread and travel time, and the bot has no flight logic, so
    it stays on the ground.
  - Kiriko: Healing Ofuda (Primary Fire) heals allies. The bot never uses
    Kunai (Secondary Fire), so she does no damage.
- **Newer heroes use estimates.** Freja, Hazard, Juno, Wuyang, Vendetta,
  Domina, Emre, Anran, Mizuki, Jetpack Cat, Sierra, Shion, D.Mon, Doctrine,
  and Hudson have approximate values based on public ability descriptions.
- **Hero names must match the game.** A `Hero(...)` name the Workshop does not
  accept makes the whole script fail to paste. The five 2026 names follow the
  in-game roster; if a paste fails, check the spelling (for example `D.Mon`)
  against the hero list in the Workshop editor.
- **One team only.** Bots are created on Team 2 only. Change `BOT_TEAM` (and add
  another spawn rule) if you want bots on both teams.
- **Host client.** The script runs on the custom game server; no mod or
  injection is used. This works only in Custom Games and does not touch
  matchmade games.
- **Server load.** 5 bots with loops at 0.1–0.5 s plus ray casts and filters is
  moderate. If the game warns about server load, raise the waits or lower
  `BOTS_PER_TEAM`.

## Test checklist

1. Paste the script and start a Custom Game on a simple map (for example
   Workshop Expanse or Practice Range).
2. Check that 5 bots spawn on Team 2. If none spawn, check lobby team size and
   that the match has started. If they appear at an odd place, edit the position
   argument of the `Create Dummy Bot` line in `build_spawn_rule()` in `gen.py`
   (for example to a fixed `Vector(x, y, z)` for your map) and regenerate.
3. Check that different heroes appear across restarts (random hero pick).
4. Watch one bot: it should chase you, strafe, aim with small wobble, shoot in
   range, use abilities, and back off at low health.
5. Pick a support enemy and damage an ally to see if the bot heals.
6. Watch a shield tank (for example Reinhardt) take damage: it should raise the
   shield while hurt and lower it when safe. Watch an ally-targeted ability
   (for example Zarya Projected Barrier or Ana Biotic Grenade) aim at an ally,
   not at an enemy.
6. If a bot stands still: its hero may have no profile (check the hero) or it
   may be stuck on a wall.
