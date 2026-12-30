#!/usr/bin/env python3
"""Generate Overwatch 2 Workshop code for human-like dummy-bot AI.

Run:
    python3 gen.py            # writes 5v5 and 6v6 dist sets
    python3 gen.py --check    # build + sanity checks
    python3 gen.py --check --team-size 5   # only 5v5
    python3 gen.py --check --team-size 6   # only 6v6

The generated text is in the Overwatch "settings as text" format. It starts
with a settings block (map, mode, team limits) and then the Workshop rules.
Paste the whole file into a new Custom Game with Settings -> Import.
"""

from __future__ import annotations

import argparse
import datetime
import heapq
import json
import math
import os
import re
import sys

from profiles import ALL_HEROES, HEROES
from abilities import (ABILITIES, ATTACK_BUTTON, MODES, SECONDARY,
                       SECONDARY_MODES, SHIELDS, ULT_CHECKS)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "dist")
OUT_FILE = os.path.join(OUT_DIR, "human_ai.txt")
MAPS_DIR = os.path.join(OUT_DIR, "maps")
NAV_DIR = os.path.join(HERE, "navmeshes")

# ---- Tunables that apply to the whole script -------------------------------

TEAM_SIZES = (5, 6)        # standard 5v5 and 6v6 sizes; Team 1 gets size - 1 bots (player takes one slot)
SPAWN_DELAY = 2            # seconds after the match starts before bots appear
SPAWN_GAP = 0.5            # seconds between bot creations
DEFAULT_MAP = "kingsrow"  # navmesh used for dist/human_ai.txt
# Exact map settings for each navmesh slug: (map name, variant ID, mode).
# Variant IDs and modes come from current OverPy map data
# (src/data/maps.ts, December 2026). Each entry selects one exact map or
# variant, so the settings block does not enable every lighting variant.
# Each map uses its main mode where one exists; arcade maps use Capture the
# Flag or Team Deathmatch. Skirmish is not used. Neon Junction has no variant
# ID in the current map data.
MAP_SETTINGS = {
    "antarctic_peninsula": ("Antarctic Peninsula", "972777519512068154", "Control"),  # morning
    "ayutthaya": ("Ayutthaya", "972777519512063901", "Capture the Flag"),  # default
    "black_forest": ("Black Forest", "972777519512063901", "Team Deathmatch"),  # default
    "blizzard_world": ("Blizzard World", "972777519512068154", "Hybrid"),  # morning
    "busan": ("Busan", "972777519512068154", "Control"),  # morning
    "castillo": ("Castillo", "972777519512063901", "Team Deathmatch"),  # default
    "chateau_guillard": ("Château Guillard", "972777519512063901", "Team Deathmatch"),  # default
    "circuit_royal": ("Circuit Royal", "972777519512068154", "Escort"),  # morning
    "colosseo": ("Colosseo", "972777519512068154", "Push"),  # morning
    "dorado": ("Dorado", "972777519512068292", "Escort"),  # evening
    "ecopoint_antarctica": ("Ecopoint: Antarctica", "972777519512068154", "Team Deathmatch"),  # default
    "eichenwalde_halloween": ("Eichenwalde Halloween", "972777519512063901", "Hybrid"),  # default
    "eichenwalde_rework_2026": ("Eichenwalde", "972777519512068154", "Hybrid"),  # morning
    "esperanca": ("Esperança", "972777519512068154", "Push"),  # default
    "hanamura": ("Hanamura", "972777519512068154", "Assault"),  # default
    "hanaoka": ("Hanaoka", "972777519512068154", "Clash"),  # default
    "havana": ("Havana", "972777519512068154", "Escort"),  # morning
    "hollywood": ("Hollywood", "972777519512068154", "Hybrid"),  # morning
    "horizon_lunar_colony": ("Horizon Lunar Colony", "972777519512068154", "Assault"),  # default
    "junkertown": ("Junkertown", "972777519512068154", "Escort"),  # default
    "kanezaka": ("Kanezaka", "972777519512063901", "Team Deathmatch"),  # default
    "kingsrow": ("King's Row", "972777519512068292", "Hybrid"),  # evening
    "lijiang_tower": ("Lijiang Tower", "972777519512068197", "Control"),  # dawn
    "malevento": ("Malevento", "972777519512063901", "Team Deathmatch"),  # default
    "midtown": ("Midtown", "972777519512068154", "Hybrid"),  # morning
    "necropolis": ("Necropolis", "972777519512068153", "Team Deathmatch"),  # default
    "neon_junction": ("Neon Junction", None, "Hybrid"),  # single variant
    "new_queen_street": ("New Queen Street", "972777519512068154", "Push"),  # morning
    "numbani": ("Numbani", "972777519512068154", "Hybrid"),  # default
    "oasis": ("Oasis", "972777519512068154", "Control"),  # morning
    "paraisio": ("Paraíso", "972777519512068154", "Hybrid"),  # morning
    "paris": ("Paris", "972777519512068292", "Assault"),  # default
    "petra": ("Petra", "972777519512068154", "Team Deathmatch"),  # default
    "rialto": ("Rialto", "972777519512068154", "Escort"),  # morning
    "route_66": ("Route 66", "972777519512068154", "Escort"),  # morning
    "runasapi": ("Runasapi", "972777519512068154", "Push"),  # default
    "samoa": ("Samoa", "972777519512068154", "Control"),  # default
    "shambali_monastery": ("Shambali Monastery", "972777519512068153", "Escort"),  # default
    "temple_of_anubis": ("Temple of Anubis", "972777519512068154", "Assault"),  # default
    "throne_of_anubis": ("Throne of Anubis", "972777519512068154", "Clash"),  # default
    "volskaya_industries": ("Volskaya Industries", "972777519512068292", "Assault"),  # default
    "watchpoint_gibraltar": ("Watchpoint: Gibraltar", "972777519512099996", "Escort"),  # default
}
GAME_MODES = ("Assault", "Control", "Escort", "Hybrid", "Push", "Flashpoint",
              "Clash", "Capture the Flag", "Team Deathmatch")
MAP_SETTINGS_SOURCE = {
    "name": "OverPy map data",
    "url": "https://github.com/Zezombye/overpy/blob/7ced4b6b1ca533ab37fa9ff7a53a7b4a536cdce7/src/data/maps.ts",
    "date": "2026-12-11",
    "version": "master@7ced4b6",
}
# One role per bot, in spawn order: 1 = tank, 2 = damage, 3 = support.
# 5v5: 1 tank, 2 damage, 2 support. 6v6: 2 tanks, 2 damage, 2 support.
ROLE_PLAN = [1, 2, 3, 2, 3, 1]
FOV_HALF = 50              # degrees: normal view cone half-angle
REACTION_DELAY = 0.3       # seconds: normal reaction delay
# Difficulty presets for each bot: (reaction delay, view cone half-angle, aim error scale).
DIFFICULTY_PRESETS = {
    "easy":   (0.8, 35, 1.8),
    "normal": (REACTION_DELAY, FOV_HALF, 1.0),
    "hard":   (0.15, 70, 0.5),
}
# One difficulty per bot in spawn order (first team-size entries are used).
BOT_DIFFICULTY = ["normal", "normal", "normal", "normal", "normal", "normal"]
THREAT_RADIUS = 25         # meters: firing enemy this close can count as a threat
THREAT_AIM_ANGLE = 25      # degrees: enemy aim within this angle points at a target
THREAT_ALLY_RADIUS = 15    # meters: nearest ally this close counts as a nearby ally
THREAT_BONUS = 15          # score reduction for a nearby aimed threat
HEALTH_WEIGHT = 10         # score weight for enemy missing health (also picks team focus)
ULT_FIGHT_RADIUS = 15      # meters: visible enemies this close count for an ultimate
ULT_MIN_ENEMIES = 2        # nearby enemies that make a fight real for an ultimate
ULT_ALLY_HEALTH = 0.60     # self or ally health below this makes an ultimate useful
SEEN_MEMORY = 3            # seconds: remember the last seen enemy position
DAMAGE_MEMORY = 2          # seconds: remember who hurt the bot or a nearby ally
DAMAGE_ALLY_RADIUS = 15    # meters: an ally this close that takes damage alerts the bot
LEDGE_DROP = 2             # meters: max drop ahead that a bot will walk down
OBJECTIVE_LEASH = 20       # meters from the goal: bots chase an enemy only inside this radius
SLOT_SPACING = 3           # meters sideways between neighbouring bot slots on the role line
SUPPORT_STANDOFF = 10      # meters: supports hold this far behind the front tank
LOOK_RADIUS = 25           # meters: nearest enemy this close makes the bot look around
SCAN_ANGLE = 55            # degrees: look angle to each side while scanning

# ---- Fixed behaviour constants ---------------------------------------------

# Player variable names in declaration order (index = array slot).
PLAYER_VARS = [
    "profileSet", "role", "minRange", "maxRange", "ability1Range",
    "ability2Range", "ultRange", "retreatAt", "leadSpeed", "turnRate",
    "aimError", "heals", "healBtn", "healHold", "target", "healTarget",
    "strafeDir", "swayX", "swayY", "moveDir", "goal", "desiredDir",
    "bestDir", "candDir", "score", "bestScore", "anchor", "stuck",
    "escape", "goalMode", "throttleMag", "healRange", "songSet",
    "navReady", "navReq", "navStart", "navGoal", "navHop", "navOpen",
    "navG", "navF", "navParent", "navInOpen", "navDone", "navIter",
    "navBestK", "navBestF", "navU", "navV", "navAlt", "navNode", "navK", "navI",
    "navDest", "navHopPos", "navActive", "navBestDist", "navBestDist2",
    "navNeed", "navLastGoal", "navCalc",
    "a1Mode", "a2Mode", "ultMode", "castAlly", "shieldBtn", "shieldHold",
    "shieldRange", "shieldActive", "secMode", "secRange",
    "healSec", "pylonPos", "pylonUp", "pylonAlly",
    "navPack", "navJ", "nearAlly", "supportAlly", "targetHold",
    "nextTarget", "reactTimer", "atkSec", "retreating", "ultEnemies",
    "lastSeen", "seenTimer", "fovHalf", "reactionDelay",
    "difficultyIdx", "difficultySet", "lookTarget",
    "hurtBy", "hurtTimer", "hurtEnemy", "ledgeStop", "slot",
    "ultMinHp", "ultMinEnemies", "ultTargets", "hurtAlly", "toggleOn",
    "outnumbered",
    "peekPos",
    "healVisible",
    "teamIdx",
    "spawnDir",
    "spawnExit",
    "spawnExitPos",
    "spawnTargetDir",
    "spawnStall",
]

GLOBAL_VARS = ["navNodes", "navAdj", "teamFocus", "fallbackGoal", "goalPos",
               "pickTank", "pickDamage", "pickSupport", "spawnHero",
               "diffReaction", "diffFov", "diffAim",
               "spawnPos", "frontTank", "frontPos", "backDir",
               "navSpawnNode", "navNearIdx", "navNearDist", "navI",
               "allyCount", "enemyCount"]

DEFAULT_PROFILE = dict(
    # hero, role, min, max, a1, a2, ult, retreat, lead, turn, aimErr, heal
    role=2, minR=8, maxR=18, a1=10, a2=10, ultR=12, retreat=0.30,
    lead=1500, turn=280, aimErr=0.40, heal=None,
)


def num(x: float) -> str:
    if float(x) == int(x):
        return str(int(x))
    return f"{x:.2f}"


# Sideways slot offset around the role points behind the tank.
def slot_offset(bots: int) -> str:
    ti = "Player Variable(Event Player, teamIdx)"
    team1_center = (bots - 2) / 2
    team2_center = (bots - 1) / 2
    return (
        f"Cross Product(Global.backDir[{ti}], Up) * (Player Variable(Event Player, slot) - "
        f"If-Then-Else({ti} == 1, {num(team2_center)}, {num(team1_center)})) * {num(SLOT_SPACING)}"
    )

# Objective leash conditions shared by Nav path and Move.
LEASH_TARGET = (
    "Distance Between(Position Of(Player Variable(Event Player, target)), "
    f"Global.goalPos) <= {num(OBJECTIVE_LEASH)}"
)
LEASH_LASTSEEN = (
    "Distance Between(Player Variable(Event Player, lastSeen), "
    f"Global.goalPos) <= {num(OBJECTIVE_LEASH)}"
)

# Ability mode code for toggle movement buttons (Ability 1 rule skips it).
TOGGLE_MODE = MODES["toggle"]


def profile_values(p) -> dict[str, str]:
    (hero, role, min_r, max_r, a1_r, a2_r, ult_r, retreat, lead, turn,
     aim_err, heal) = p
    if heal:
        btn, mode = heal[0], heal[1]
        heal_range = heal[2] if len(heal) > 2 else 50
        heals = 1
        heal_hold = {"hold": 1, "charge": 2}.get(mode, 0)
    else:
        btn, heals, heal_hold, heal_range = "Primary Fire", 0, 1, 50
    heal_sec = 1 if heals == 1 and btn == "Secondary Fire" else 0
    atk_btn = ATTACK_BUTTON.get(hero, "Primary Fire")
    atk_sec = 0 if atk_btn == "Primary Fire" else 1
    modes = ABILITIES.get(hero, ("attack", "attack", "attack"))
    ult_chk = ULT_CHECKS.get(hero, {})
    shield = SHIELDS.get(hero)
    if shield:
        sh_btn, sh_hold, sh_range = shield
    else:
        sh_btn, sh_hold, sh_range = "Primary Fire", 0, 0
    sec = SECONDARY.get(hero)
    if sec:
        sec_mode, sec_range = sec
    else:
        sec_mode, sec_range = "off", 0
    return {
        "role": str(role),
        "minRange": num(min_r),
        "maxRange": num(max_r),
        "ability1Range": num(a1_r),
        "ability2Range": num(a2_r),
        "ultRange": num(ult_r),
        "retreatAt": num(retreat),
        "leadSpeed": num(lead),
        "turnRate": num(turn),
        "aimError": num(aim_err),
        "heals": str(heals),
        "healBtn": f"Button({btn})",
        "healHold": str(heal_hold),
        "healRange": num(heal_range),
        "healSec": str(heal_sec),
        "atkSec": str(atk_sec),
        "a1Mode": str(MODES.get(modes[0], 1)),
        "a2Mode": str(MODES.get(modes[1], 1)),
        "ultMode": str(MODES.get(modes[2], 1)),
        "ultMinHp": num(ult_chk.get("min_hp", 0)),
        "ultMinEnemies": str(ult_chk.get("min_enemies", 1)),
        "castAlly": "0",
        "shieldBtn": f"Button({sh_btn})",
        "shieldHold": str(sh_hold),
        "shieldRange": num(sh_range),
        "shieldActive": "0",
        "secMode": str(SECONDARY_MODES.get(sec_mode, 0)),
        "secRange": num(sec_range),
        "pylonPos": "Up - Up",
        "pylonUp": "0",
        "pylonAlly": "Null",
        "strafeDir": "Random Integer(0, 1) * 2 - 1",
    }


def profile_defaults() -> dict[str, str]:
    """Pick the most common value per profile field to share once."""
    rows = [profile_values(p) for p in HEROES]
    defaults = {}
    for k in rows[0]:
        counts: dict[str, int] = {}
        for r in rows:
            counts[r[k]] = counts.get(r[k], 0) + 1
        defaults[k] = min(counts, key=lambda v: (-counts[v], v != "0"))
    return defaults


def map_settings(nav: dict) -> tuple[str, str | None, str]:
    slug = nav.get("slug", "")
    if slug not in MAP_SETTINGS:
        raise ValueError(f"no map settings entry for {slug!r}")
    settings_map, variant_id, mode = MAP_SETTINGS[slug]
    if mode not in GAME_MODES:
        raise ValueError(f"unknown game mode {mode!r} for {slug!r}")
    nav_map = nav.get("map") or nav.get("name")
    if not nav_map:
        raise ValueError("navmesh has no map name for the settings block")
    if nav_map != settings_map:
        raise ValueError(
            f"navmesh map {nav_map!r} does not match settings map {settings_map!r}")
    return settings_map, variant_id, mode


def build_settings(nav: dict, bots: int) -> str:
    map_name, variant_id, mode = map_settings(nav)
    map_line = f"{map_name} {variant_id}" if variant_id else map_name
    description = f"Human AI {bots}v{bots} - {map_name}"
    return (
        "settings\n{\n"
        "\tmain\n\t{\n"
        f'\t\tDescription: "{description}"\n'
        "\t}\n\n"
        "\tlobby\n\t{\n"
        f"\t\tMax Team 1 Players: {bots}\n"
        f"\t\tMax Team 2 Players: {bots}\n"
        "\t\tMax Spectators: 0\n"
        "\t\tReturn To Lobby: Never\n"
        "\t}\n\n"
        "\tmodes\n\t{\n"
        f"\t\t{mode}\n\t\t{{\n"
        "\t\t\tenabled maps\n\t\t\t{\n"
        f"\t\t\t\t{map_line}\n"
        "\t\t\t}\n"
        "\t\t}\n\n"
        "\t\tGeneral\n\t\t{\n"
        "\t\t\tGame Mode Start: Immediately\n"
        "\t\t\tHero Limit: Off\n"
        "\t\t}\n"
        "\t}\n"
        "}\n"
    )


def build_variables() -> str:
    grows = "\n".join(f"\t\t{i}: {name}" for i, name in enumerate(GLOBAL_VARS))
    rows = "\n".join(f"\t\t{i}: {name}" for i, name in enumerate(PLAYER_VARS))
    return "variables\n{\n\tglobal:\n" + grows + "\n\tplayer:\n" + rows + "\n}\n"


def hero_pools() -> dict[int, list[str]]:
    pools = {1: [], 2: [], 3: []}
    for p in HEROES:
        pools[p[1]].append(p[0])
    return pools


def spawn_role_plan(bots: int) -> list[int]:
    return ROLE_PLAN[:bots]


def spawn_difficulty_plan(bots: int) -> list[tuple[float, float, float]]:
    plan = []
    for i in range(bots):
        name = BOT_DIFFICULTY[i] if i < len(BOT_DIFFICULTY) else "normal"
        plan.append(DIFFICULTY_PRESETS[name])
    return plan


def build_spawn_rule(bots: int, debug_spawn: bool = False) -> str:
    pools = hero_pools()
    pool_vars = {1: "pickTank", 2: "pickDamage", 3: "pickSupport"}
    parts = [
        "\t\tWait(0.1, Ignore Condition);",
        "\t\tIf(Count Of(Global.navNodes) == 0);",
        "\t\t\tGlobal.spawnPos = Array(Position Of(First Of(Spawn Points(Team(Team 1)))), Position Of(First Of(Spawn Points(Team(Team 2)))));",
        "\t\tEnd;",
        "\t\tGlobal.fallbackGoal = (Global.spawnPos[0] + Global.spawnPos[1]) / 2;",
        "\t\tGlobal.goalPos = Global.fallbackGoal;",
        "\t\tGlobal.frontTank = Array(Null, Null);",
        "\t\tGlobal.frontPos = Array(Global.goalPos, Global.goalPos);",
        "\t\tGlobal.backDir = Array(Up, Up);",
        "\t\tGlobal.teamFocus = Array(Null, Null);",
        "\t\tGlobal.allyCount = Array(0, 0);",
        "\t\tGlobal.enemyCount = Array(0, 0);",
    ]
    if debug_spawn:
        parts.insert(
            0,
            '\t\tSmall Message(All Players(All Teams), Custom String("Human AI spawn: rule ran"));',
        )
    diffs = spawn_difficulty_plan(bots)
    parts.append(f"\t\tGlobal.diffReaction = Array({', '.join(num(d[0]) for d in diffs)});")
    parts.append(f"\t\tGlobal.diffFov = Array({', '.join(num(d[1]) for d in diffs)});")
    parts.append(f"\t\tGlobal.diffAim = Array({', '.join(num(d[2]) for d in diffs)});")
    parts.append(f"\t\tWait({num(SPAWN_DELAY)}, Ignore Condition);")
    first = True
    for team, count in (("Team 1", max(0, bots - 1)), ("Team 2", bots)):
        if count <= 0:
            continue
        for role in (1, 2, 3):
            heroes = ", ".join(f"Hero({h})" for h in pools[role])
            parts.append(f"\t\tGlobal.{pool_vars[role]} = Array({heroes});")
        for role in spawn_role_plan(count):
            if not first:
                parts.append(f"\t\tWait({num(SPAWN_GAP)}, Ignore Condition);")
            first = False
            pv = pool_vars[role]
            parts.append(f"\t\tGlobal.spawnHero = Random Value In Array(Global.{pv});")
            parts.append(
                f"\t\tModify Global Variable({pv}, Remove From Array By Value, "
                "Global.spawnHero);"
            )
            parts.append(
                "\t\tCreate Dummy Bot(Global.spawnHero, "
                f"Team({team}), -1, "
                f"Random Value In Array(Spawn Points(Team({team}))), "
                "Up - Up);"
            )
    if debug_spawn:
        parts.append("\t\tWait(1, Ignore Condition);")
        parts.append(
            '\t\tSmall Message(All Players(All Teams), Custom String('
            '"Human AI spawn: Team 1 bots = {0}, Team 2 bots = {1}", '
            'Count Of(Filtered Array(All Players(Team(Team 1)), '
            'Is Dummy Bot(Current Array Element) == True)), '
            'Count Of(Filtered Array(All Players(Team(Team 2)), '
            'Is Dummy Bot(Current Array Element) == True))));'
        )
    actions = "\n".join(parts)
    return f"""rule("Human AI - Spawn bots")
{{
\tevent
\t{{
\t\tOngoing - Global;
\t}}

\tconditions
\t{{
\t\tIs Game In Progress == True;
\t}}

\tactions
\t{{
{actions}
\t}}
}}
"""

def build_profiles_rule() -> str:
    defaults = profile_defaults()
    parts = [
        f"\t\tEvent Player.{k} = {v};"
        for k, v in defaults.items() if v != "0"
    ]
    for i, p in enumerate(HEROES):
        kw = "If" if i == 0 else "Else If"
        parts.append(f"\t\t{kw}(Hero Of(Event Player) == Hero({p[0]}));")
        values = profile_values(p)
        for k, v in values.items():
            if v != defaults[k]:
                parts.append(f"\t\t\tEvent Player.{k} = {v};")
        parts.append("\t\t\tEvent Player.profileSet = 1;")
    parts.append("\t\tEnd;")
    actions = "\n".join(parts)
    return f"""rule("Human AI - Profiles")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
\t\tHas Spawned(Event Player) == True;
\t\tIs Dummy Bot(Event Player) == True;
\t\tPlayer Variable(Event Player, profileSet) == 0;
\t}}

\tactions
\t{{
{actions}
\t}}
}}
"""


def build_default_profile_rule() -> str:
    d = DEFAULT_PROFILE
    lines = [
        f"Event Player.role = {d['role']};",
        f"Event Player.minRange = {num(d['minR'])};",
        f"Event Player.maxRange = {num(d['maxR'])};",
        f"Event Player.ability1Range = {num(d['a1'])};",
        f"Event Player.ability2Range = {num(d['a2'])};",
        f"Event Player.ultRange = {num(d['ultR'])};",
        f"Event Player.retreatAt = {num(d['retreat'])};",
        f"Event Player.leadSpeed = {num(d['lead'])};",
        f"Event Player.turnRate = {num(d['turn'])};",
        f"Event Player.aimError = {num(d['aimErr'])};",
        "Event Player.heals = 0;",
        "Event Player.healBtn = Button(Primary Fire);",
        "Event Player.healHold = 1;",
        "Event Player.healRange = 50;",
        "Event Player.healSec = 0;",
        "Event Player.a1Mode = 1;",
        "Event Player.a2Mode = 1;",
        "Event Player.ultMode = 1;",
        "Event Player.ultMinEnemies = 1;",
        "Event Player.castAlly = 0;",
        "Event Player.shieldBtn = Button(Primary Fire);",
        "Event Player.shieldHold = 0;",
        "Event Player.shieldRange = 0;",
        "Event Player.shieldActive = 0;",
        "Event Player.secMode = 0;",
        "Event Player.secRange = 0;",
        "Event Player.pylonPos = Up - Up;",
        "Event Player.pylonUp = 0;",
        "Event Player.pylonAlly = Null;",
        "Event Player.strafeDir = Random Integer(0, 1) * 2 - 1;",
        "Event Player.profileSet = 1;",
    ]
    # Variables start at 0, so setting a value to 0 is redundant.
    lines = [s for s in lines if not s.endswith(" = 0;")]
    body = "\n".join("\t\t\t" + s for s in lines)
    return f"""rule("Human AI - Default profile")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
\t\tHas Spawned(Event Player) == True;
\t\tIs Dummy Bot(Event Player) == True;
\t\tPlayer Variable(Event Player, profileSet) == 0;
\t}}

\tactions
\t{{
\t\tWait(0.5, Ignore Condition);
\t\tIf(Player Variable(Event Player, profileSet) == 0);
{body}
\t\tEnd;
\t}}
}}
"""


# Shared condition blocks ----------------------------------------------------

BOT_COND = (
    "\t\tIs Dummy Bot(Event Player) == True;\n"
    "\t\tPlayer Variable(Event Player, profileSet) == 1;\n"
    "\t\tIs Alive(Event Player) == True;"
)

BOT_COND_INGAME = BOT_COND + "\n\t\tIs Game In Progress == True;"


def build_difficulty_rule() -> str:
    return f"""rule("Human AI - Difficulty")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
\t\tIs Dummy Bot(Event Player) == True;
\t\tPlayer Variable(Event Player, profileSet) == 1;
\t\tPlayer Variable(Event Player, difficultySet) == 0;
\t}}

\tactions
\t{{
\t\tEvent Player.teamIdx = If-Then-Else(Team Of(Event Player) == Team(Team 2), 1, 0);
\t\tEvent Player.difficultyIdx = Min(Count Of(Filtered Array(All Living Players(Team Of(Event Player)), Is Dummy Bot(Current Array Element) == True)) - 1, Count Of(Global.diffReaction) - 1);
\t\tEvent Player.reactionDelay = Global.diffReaction[Player Variable(Event Player, difficultyIdx)];
\t\tEvent Player.fovHalf = Global.diffFov[Player Variable(Event Player, difficultyIdx)];
\t\tEvent Player.aimError = Player Variable(Event Player, aimError) * Global.diffAim[Player Variable(Event Player, difficultyIdx)];
\t\tEvent Player.slot = Player Variable(Event Player, difficultyIdx);
\t\tEvent Player.difficultySet = 1;
\t}}
}}
"""


def build_ability_rule(idx: int, rng_var: str, mode_var: str) -> str:
    btn = f"Button(Ability {idx})"
    rng = f"Player Variable(Event Player, {rng_var})"
    mode = f"Player Variable(Event Player, {mode_var})"
    tgt = "Player Variable(Event Player, target)"
    ally = "Player Variable(Event Player, healVisible)"
    los_t = f"Is In Line of Sight(Event Player, {tgt}, Barriers Do Not Block LOS) == True"
    los_a = f"Is In Line of Sight(Event Player, {ally}, Barriers Do Not Block LOS) == True"
    dist_t = f"Distance Between(Event Player, {tgt})"
    dist_a = f"Distance Between(Event Player, {ally})"
    cd = f"Ability Cooldown(Event Player, {btn}) <= 0"
    hp = "Normalized Health(Event Player)"
    ahp = f"Normalized Health({ally})"
    retreat = "Player Variable(Event Player, retreatAt)"
    out = "Player Variable(Event Player, outnumbered) == 0"
    face_ally = f"Start Facing(Event Player, Direction Towards(Eye Position(Event Player), Eye Position({ally})), 720, To World, Direction and Turn Rate);"
    lines = [
        f'rule("Human AI - Ability {idx}")',
        "{",
        "\tevent",
        "\t{",
        "\t\tOngoing - Each Player;",
        "\t\tAll;",
        "\t\tAll;",
        "\t}",
        "",
        "\tconditions",
        "\t{",
        "\t\tIs Dummy Bot(Event Player) == True;",
        "\t\tPlayer Variable(Event Player, profileSet) == 1;",
        "\t\tIs Alive(Event Player) == True;",
        "\t\tIs Game In Progress == True;",
        f"\t\tPlayer Variable(Event Player, {mode_var}) != {TOGGLE_MODE};",
        "\t}",
        "",
        "\tactions",
        "\t{",
        "\t\tWait(0.35, Ignore Condition);",
        f"\t\tIf({rng} > 0);",
        f"\t\t\tIf(And(Player Variable(Event Player, retreating) == 1, {tgt} != Null, Or({mode} == 2, {mode} == 3, {mode} == 4) == True, {cd}) == True);",
        f"\t\t\t\tIf({mode} == 2);",
        "\t\t\t\t\tEvent Player.castAlly = 1;",
        "\t\t\t\t\tStart Facing(Event Player, Player Variable(Event Player, moveDir), 720, To World, Direction and Turn Rate);",
        "\t\t\t\t\tWait(0.1, Ignore Condition);",
        f"\t\t\t\t\tPress Button(Event Player, {btn});",
        "\t\t\t\t\tWait(0.15, Ignore Condition);",
        "\t\t\t\t\tEvent Player.castAlly = 0;",
        f"\t\t\t\tElse If({mode} == 3);",
        "\t\t\t\t\tEvent Player.castAlly = 1;",
        f"\t\t\t\t\tStart Facing(Event Player, Direction Towards(Event Player, {tgt}), 720, To World, Direction and Turn Rate);",
        "\t\t\t\t\tWait(0.1, Ignore Condition);",
        f"\t\t\t\t\tPress Button(Event Player, {btn});",
        "\t\t\t\t\tWait(0.15, Ignore Condition);",
        "\t\t\t\t\tEvent Player.castAlly = 0;",
        "\t\t\t\tElse;",
        f"\t\t\t\t\tPress Button(Event Player, {btn});",
        "\t\t\t\tEnd;",
        f"\t\t\tElse If(And({mode} == 1, {tgt} != Null, {los_t}, {dist_t} <= {rng}, {cd}, {hp} > {retreat}, {out}) == True);",
        f"\t\t\t\tPress Button(Event Player, {btn});",
        f"\t\t\tElse If(And({mode} == 2, {tgt} != Null, {los_t}, {dist_t} > Player Variable(Event Player, maxRange), {dist_t} <= {rng}, {cd}, {hp} > {retreat}, {out}) == True);",
        f"\t\t\t\tPress Button(Event Player, {btn});",
        f"\t\t\tElse If(And({mode} == 3, {tgt} != Null, {los_t}, {dist_t} <= {rng}, {hp} < 0.95, {cd}, {out}) == True);",
        f"\t\t\t\tPress Button(Event Player, {btn});",
        f"\t\t\tElse If(And({mode} == 4, {hp} < 0.60, {cd}) == True);",
        f"\t\t\t\tPress Button(Event Player, {btn});",
        f"\t\t\tElse If(And({mode} == 5, {ally} != Null, {ahp} < 0.75, {los_a}, {dist_a} <= {rng}, {cd}) == True);",
        "\t\t\t\tEvent Player.castAlly = 1;",
        "\t\t\t\tStop Holding Button(Event Player, Button(Primary Fire));",
        "\t\t\t\tIf(Player Variable(Event Player, secMode) != 2);",
        "\t\t\t\t\tStop Holding Button(Event Player, Button(Secondary Fire));",
        "\t\t\t\tEnd;",
        f"\t\t\t\t{face_ally}",
        "\t\t\t\tWait(0.25, Ignore Condition);",
        f"\t\t\t\tPress Button(Event Player, {btn});",
        "\t\t\t\tWait(0.2, Ignore Condition);",
        "\t\t\t\tEvent Player.castAlly = 0;",
        f"\t\t\tElse If({mode} == 6);",
        f"\t\t\t\tIf(And({ally} != Null, {ahp} < 0.75, {los_a}, {dist_a} <= {rng}, {cd}) == True);",
        "\t\t\t\t\tEvent Player.castAlly = 1;",
        "\t\t\t\t\tStop Holding Button(Event Player, Button(Primary Fire));",
        "\t\t\t\t\tIf(Player Variable(Event Player, secMode) != 2);",
        "\t\t\t\t\t\tStop Holding Button(Event Player, Button(Secondary Fire));",
        "\t\t\t\t\tEnd;",
        f"\t\t\t\t\t{face_ally}",
        "\t\t\t\t\tWait(0.25, Ignore Condition);",
        f"\t\t\t\t\tPress Button(Event Player, {btn});",
        "\t\t\t\t\tWait(0.2, Ignore Condition);",
        "\t\t\t\t\tEvent Player.castAlly = 0;",
        f"\t\t\t\tElse If(And({tgt} != Null, {los_t}, {dist_t} <= {rng}, {cd}, {hp} > {retreat}, {out}) == True);",
        f"\t\t\t\t\tPress Button(Event Player, {btn});",
        "\t\t\t\tEnd;",
        f"\t\t\tElse If(And({mode} == 7, {cd}, Or({hp} < 0.85, And({ally} != Null, {ahp} < 0.75, {los_a}, {dist_a} <= {rng}) == True) == True) == True);",
        f"\t\t\t\tPress Button(Event Player, {btn});",
        "\t\t\tEnd;",
        "\t\tEnd;",
        "\t\tLoop If Condition Is True;",
        "\t}",
        "}",
    ]
    return "\n".join(lines) + "\n"


def build_ultimate_rule() -> str:
    tgt = "Player Variable(Event Player, target)"
    ally = "Player Variable(Event Player, healVisible)"
    los_t = f"Is In Line of Sight(Event Player, {tgt}, Barriers Do Not Block LOS) == True"
    los_a = f"Is In Line of Sight(Event Player, {ally}, Barriers Do Not Block LOS) == True"
    dist_t = f"Distance Between(Event Player, {tgt})"
    dist_a = f"Distance Between(Event Player, {ally})"
    ult_r = "Player Variable(Event Player, ultRange)"
    hp = "Normalized Health(Event Player)"
    ahp = f"Normalized Health({ally})"
    charge = "Ultimate Charge Percent(Event Player) >= 100"
    mode = "Player Variable(Event Player, ultMode)"
    face_ally = f"Start Facing(Event Player, Direction Towards(Eye Position(Event Player), Eye Position({ally})), 720, To World, Direction and Turn Rate);"
    enemy_count = (
        "Count Of(Filtered Array(All Living Players(Opposite Team Of(Team Of(Event Player))), "
        "And(Distance Between(Event Player, Current Array Element) <= "
        f"{num(ULT_FIGHT_RADIUS)}, Is In Line of Sight(Event Player, Current Array Element, "
        "Barriers Do Not Block LOS) == True) == True))"
    )
    target_count = (
        "Count Of(Filtered Array(All Living Players(Opposite Team Of(Team Of(Event Player))), "
        "And(Distance Between(Event Player, Current Array Element) <= "
        "Player Variable(Event Player, ultRange), Is In Line of Sight(Event Player, Current Array Element, "
        "Barriers Do Not Block LOS) == True) == True))"
    )
    fight = (
        f"Or(Player Variable(Event Player, ultEnemies) >= {num(ULT_MIN_ENEMIES)}, "
        f"And(Player Variable(Event Player, ultEnemies) >= 1, Or({hp} < {num(ULT_ALLY_HEALTH)}, "
        f"And({ally} != Null, {ahp} < {num(ULT_ALLY_HEALTH)}) == True) == True) == True) == True"
    )
    lines = [
        'rule("Human AI - Ultimate")',
        "{",
        "\tevent",
        "\t{",
        "\t\tOngoing - Each Player;",
        "\t\tAll;",
        "\t\tAll;",
        "\t}",
        "",
        "\tconditions",
        "\t{",
        "\t\tIs Dummy Bot(Event Player) == True;",
        "\t\tPlayer Variable(Event Player, profileSet) == 1;",
        "\t\tIs Alive(Event Player) == True;",
        "\t\tIs Game In Progress == True;",
        "\t}",
        "",
        "\tactions",
        "\t{",
        "\t\tWait(0.5, Ignore Condition);",
        f"\t\tEvent Player.ultEnemies = {enemy_count};",
        f"\t\tEvent Player.ultTargets = {target_count};",
        f"\t\tIf(And({charge}, Player Variable(Event Player, retreating) == 0, Player Variable(Event Player, outnumbered) == 0, {hp} > Player Variable(Event Player, ultMinHp), {fight}) == True);",
        f"\t\t\tIf(And({mode} == 1, {tgt} != Null, {los_t}, {dist_t} <= {ult_r}, Player Variable(Event Player, ultTargets) >= Player Variable(Event Player, ultMinEnemies)) == True);",
        "\t\t\t\tPress Button(Event Player, Button(Ultimate));",
        f"\t\t\tElse If(And({mode} == 3, {tgt} != Null, {los_t}, {dist_t} <= {ult_r}, {hp} < 0.95, Player Variable(Event Player, ultTargets) >= Player Variable(Event Player, ultMinEnemies)) == True);",
        "\t\t\t\tPress Button(Event Player, Button(Ultimate));",
        f"\t\t\tElse If(And({mode} == 7, {tgt} != Null, {los_t}, {dist_t} <= {ult_r}, Player Variable(Event Player, ultTargets) >= Player Variable(Event Player, ultMinEnemies), Or({hp} < 0.75, And({ally} != Null, {ahp} < 0.60, {los_a}, {dist_a} <= {ult_r}) == True) == True) == True);",
        "\t\t\t\tPress Button(Event Player, Button(Ultimate));",
        f"\t\t\tElse If(And({mode} == 5, {ally} != Null, {ahp} < 0.75, {los_a}, {dist_a} <= {ult_r}) == True);",
        "\t\t\t\tEvent Player.castAlly = 1;",
        "\t\t\t\tStop Holding Button(Event Player, Button(Primary Fire));",
        "\t\t\t\tIf(Player Variable(Event Player, secMode) != 2);",
        "\t\t\t\t\tStop Holding Button(Event Player, Button(Secondary Fire));",
        "\t\t\t\tEnd;",
        f"\t\t\t\t{face_ally}",
        "\t\t\t\tWait(0.25, Ignore Condition);",
        "\t\t\t\tPress Button(Event Player, Button(Ultimate));",
        "\t\t\t\tWait(0.2, Ignore Condition);",
        "\t\t\t\tEvent Player.castAlly = 0;",
        "\t\t\tEnd;",
        "\t\tEnd;",
        "\t\tLoop If Condition Is True;",
        "\t}",
        "}",
    ]
    return "\n".join(lines) + "\n"


def build_damage_reaction_rule() -> str:
    return f"""rule("Human AI - Damage reaction")
{{
\tevent
\t{{
\t\tPlayer Took Damage;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
\t\tIs Dummy Bot(Event Player) == True;
\t\tPlayer Variable(Event Player, profileSet) == 1;
\t\tIs Game In Progress == True;
\t\tAttacker != Null;
\t\tTeam Of(Attacker) != Team Of(Event Player);
\t}}

\tactions
\t{{
\t\tEvent Player.hurtBy = Attacker;
\t\tEvent Player.hurtTimer = {num(DAMAGE_MEMORY)};
\t}}
}}
"""


def build_shield_rule() -> str:
    tgt = "Player Variable(Event Player, target)"
    lines = [
        'rule("Human AI - Shield")',
        "{",
        "\tevent",
        "\t{",
        "\t\tOngoing - Each Player;",
        "\t\tAll;",
        "\t\tAll;",
        "\t}",
        "",
        "\tconditions",
        "\t{",
        "\t\tIs Dummy Bot(Event Player) == True;",
        "\t\tPlayer Variable(Event Player, profileSet) == 1;",
        "\t\tIs Alive(Event Player) == True;",
        "\t\tIs Game In Progress == True;",
        "\t\tPlayer Variable(Event Player, shieldRange) > 0;",
        "\t}",
        "",
        "\tactions",
        "\t{",
        "\t\tWait(0.25, Ignore Condition);",
        f"\t\tIf(And(Normalized Health(Event Player) < 0.95, {tgt} != Null, Is In Line of Sight(Event Player, {tgt}, Barriers Do Not Block LOS) == True, Distance Between(Event Player, {tgt}) <= Player Variable(Event Player, shieldRange)) == True);",
        "\t\t\tIf(Player Variable(Event Player, shieldHold) == 1);",
        "\t\t\t\tStop Holding Button(Event Player, Button(Primary Fire));",
        "\t\t\t\tStop Holding Button(Event Player, Player Variable(Event Player, shieldBtn));",
        "\t\t\t\tEvent Player.shieldActive = 1;",
        "\t\t\t\tStart Holding Button(Event Player, Player Variable(Event Player, shieldBtn));",
        "\t\t\tElse If(Ability Cooldown(Event Player, Player Variable(Event Player, shieldBtn)) <= 0);",
        "\t\t\t\tPress Button(Event Player, Player Variable(Event Player, shieldBtn));",
        "\t\t\tEnd;",
        "\t\tElse If(Player Variable(Event Player, shieldActive) == 1);",
        "\t\t\tStop Holding Button(Event Player, Player Variable(Event Player, shieldBtn));",
        "\t\t\tEvent Player.shieldActive = 0;",
        "\t\tEnd;",
        "\t\tLoop If Condition Is True;",
        "\t}",
        "}",
    ]
    return "\n".join(lines) + "\n"


def build_secondary_rule() -> str:
    tgt = "Player Variable(Event Player, target)"
    ally = "Player Variable(Event Player, healVisible)"
    lines = [
        'rule("Human AI - Secondary")',
        "{",
        "\tevent",
        "\t{",
        "\t\tOngoing - Each Player;",
        "\t\tAll;",
        "\t\tAll;",
        "\t}",
        "",
        "\tconditions",
        "\t{",
        "\t\tIs Dummy Bot(Event Player) == True;",
        "\t\tPlayer Variable(Event Player, profileSet) == 1;",
        "\t\tIs Alive(Event Player) == True;",
        "\t\tIs Game In Progress == True;",
        "\t\tPlayer Variable(Event Player, secMode) > 0;",
        "\t}",
        "",
        "\tactions",
        "\t{",
        "\t\tWait(0.15, Ignore Condition);",
        "\t\tIf(Player Variable(Event Player, secMode) == 2);",
        f"\t\t\tIf(And(Player Variable(Event Player, secRange) > 0, Or(And({tgt} != Null, Is In Line of Sight(Event Player, {tgt}, Barriers Do Not Block LOS) == True, Distance Between(Event Player, {tgt}) <= Player Variable(Event Player, secRange), Player Variable(Event Player, retreating) == 0, Player Variable(Event Player, outnumbered) == 0) == True, And(Player Variable(Event Player, role) == 3, Player Variable(Event Player, heals) == 1, {ally} != Null, Normalized Health({ally}) < 0.75, Is In Line of Sight(Event Player, {ally}, Barriers Do Not Block LOS) == True, Distance Between(Event Player, {ally}) <= Player Variable(Event Player, healRange)) == True) == True) == True);",
        "\t\t\t\tStart Holding Button(Event Player, Button(Secondary Fire));",
        "\t\t\tElse;",
        "\t\t\t\tStop Holding Button(Event Player, Button(Secondary Fire));",
        "\t\t\tEnd;",
        "\t\tElse If(Player Variable(Event Player, secMode) == 1);",
        f"\t\t\tIf(And(Player Variable(Event Player, secRange) > 0, {tgt} != Null, Is In Line of Sight(Event Player, {tgt}, Barriers Do Not Block LOS) == True, Distance Between(Event Player, {tgt}) <= Player Variable(Event Player, secRange), Ability Cooldown(Event Player, Button(Secondary Fire)) <= 0, Player Variable(Event Player, retreating) == 0, Player Variable(Event Player, outnumbered) == 0) == True);",
        "\t\t\t\tPress Button(Event Player, Button(Secondary Fire));",
        "\t\t\tEnd;",
        "\t\tEnd;",
        "\t\tLoop If Condition Is True;",
        "\t}",
        "}",
    ]
    return "\n".join(lines) + "\n"


def build_illari_pylon_rule() -> str:
    ally = "Player Variable(Event Player, pylonAlly)"
    pos = "Player Variable(Event Player, pylonPos)"
    lines = [
        'rule("Human AI - Illari pylon")',
        "{",
        "\tevent",
        "\t{",
        "\t\tOngoing - Each Player;",
        "\t\tAll;",
        "\t\tAll;",
        "\t}",
        "",
        "\tconditions",
        "\t{",
        "\t\tIs Dummy Bot(Event Player) == True;",
        "\t\tPlayer Variable(Event Player, profileSet) == 1;",
        "\t\tIs Alive(Event Player) == True;",
        "\t\tIs Game In Progress == True;",
        "\t\tHero Of(Event Player) == Hero(Illari);",
        "\t\tPlayer Variable(Event Player, ability2Range) > 0;",
        "\t}",
        "",
        "\tactions",
        "\t{",
        "\t\tWait(0.5, Ignore Condition);",
        f"\t\tEvent Player.pylonAlly = First Of(Sorted Array(Filtered Array(All Living Players(Team Of(Event Player)), And(Current Array Element != Event Player, Is In Line of Sight(Event Player, Current Array Element, Barriers Do Not Block LOS) == True) == True), Distance Between(Event Player, Current Array Element)));",
        "\t\tIf(Player Variable(Event Player, pylonUp) == 1);",
        f"\t\t\tIf(Count Of(Filtered Array(All Living Players(Team Of(Event Player)), Distance Between(Current Array Element, {pos}) <= 13)) == 0);",
        "\t\t\t\tEvent Player.pylonUp = 0;",
        "\t\t\tEnd;",
        "\t\tEnd;",
        f"\t\tIf(And(Player Variable(Event Player, pylonUp) == 0, {ally} != Null, Is In Line of Sight(Event Player, {ally}, Barriers Do Not Block LOS) == True, Distance Between(Event Player, {ally}) <= Player Variable(Event Player, ability2Range), Ability Cooldown(Event Player, Button(Ability 2)) <= 0) == True);",
        "\t\t\tEvent Player.castAlly = 1;",
        "\t\t\tStop Holding Button(Event Player, Button(Primary Fire));",
        "\t\t\tStop Holding Button(Event Player, Button(Secondary Fire));",
        f"\t\t\tEvent Player.pylonPos = Ray Cast Hit Position(Position Of({ally}) + Vector(0, 1.5, 0), Position Of({ally}) + Vector(0, 1.5, 0) + Direction Towards(Event Player, {ally}) * 4.5, Empty Array, Array(Event Player), True);",
        f"\t\t\tStart Facing(Event Player, Direction Towards(Eye Position(Event Player), {pos}), 720, To World, Direction and Turn Rate);",
        "\t\t\tWait(0.25, Ignore Condition);",
        "\t\t\tPress Button(Event Player, Button(Ability 2));",
        "\t\t\tWait(0.2, Ignore Condition);",
        "\t\t\tEvent Player.castAlly = 0;",
        "\t\t\tEvent Player.pylonUp = 1;",
        "\t\tEnd;",
        "\t\tLoop If Condition Is True;",
        "\t}",
        "}",
    ]
    return "\n".join(lines) + "\n"


def _nearest_node(nodes, pos):
    if not nodes:
        return None
    node_i = min(range(len(nodes)), key=lambda i: math.dist(nodes[i], pos))
    return node_i, math.dist(nodes[node_i], pos)


def _node_pos_expr(index_expr: str) -> str:
    return (f"Vector(Global.navNodes[{index_expr} * 3], "
            f"Global.navNodes[{index_expr} * 3 + 1], "
            f"Global.navNodes[{index_expr} * 3 + 2])")


def build_route_target_debug_rule(nav: dict) -> str:
    """One-shot in-game report for route targets and their nearest nodes."""
    nodes = nav.get("nodes", [])
    meta = nav.get("routeTargets")
    meta = meta if isinstance(meta, dict) else {}
    lines = [
        'rule("Human AI - Debug route targets")',
        "{",
        "\tevent",
        "\t{",
        "\t\tOngoing - Global;",
        "\t}",
        "",
        "\tconditions",
        "\t{",
        "\t\tIs Game In Progress == True;",
        "\t}",
        "",
        "\tactions",
        "\t{",
        "\t\tWait(1.5, Ignore Condition);",
    ]
    messages = []
    for field, label in (("objectiveTargets", "objective"),
                         ("payloadRoute", "payload")):
        targets = meta.get(field)
        if not isinstance(targets, list):
            continue
        for idx, pos in enumerate(targets):
            if not is_finite_xyz(pos):
                continue
            nearest = _nearest_node(nodes, pos)
            if nearest is None:
                continue
            node_i, distance = nearest
            messages.append(
                "\t\tSmall Message(All Players(All Teams), Custom String("
                f'"Route {label} {{0}}: target {{1}} | nearest node {{2}} at '
                f'{{3}} | distance {{4}} m", '
                f"{idx}, {fmt_vector(pos)}, {node_i}, "
                f"{fmt_vector(nodes[node_i])}, {num(distance)}));"
            )
    if not messages:
        messages.append(
            "\t\tSmall Message(All Players(All Teams), Custom String("
            '"Route check: no stored route targets"));'
        )
    lines.extend(messages)
    lines.extend(["\t}", "}", ""])
    return "\n".join(lines)


def build_route_live_debug_rule(nav: dict) -> str:
    """Looping in-game report for live spawns, route points, and nearest nodes."""
    meta = nav.get("routeTargets")
    meta = meta if isinstance(meta, dict) else {}
    mode = MAP_SETTINGS.get(str(nav.get("slug", "")), ("", None, ""))[2]
    spawn_exprs = [
        "Position Of(First Of(Spawn Points(Team(Team 1))))",
        "Position Of(First Of(Spawn Points(Team(Team 2))))",
    ]
    lines = [
        'rule("Human AI - Debug route live")',
        "{",
        "\tevent",
        "\t{",
        "\t\tOngoing - Each Player;",
        "\t\tAll;",
        "\t\tAll;",
        "\t}",
        "",
        "\tconditions",
        "\t{",
        "\t\tIs Game In Progress == True;",
        "\t\tIs Dummy Bot(Event Player) == False;",
        "\t\tCount Of(Global.navNodes) > 0;",
        "\t}",
        "",
        "\tactions",
        "\t{",
        "\t\tWait(1.5, Ignore Condition);",
        "\t\tEvent Player.navNearDist = 99999;",
        "\t\tEvent Player.navNearIdx = 0;",
        "\t\tFor Player Variable(Event Player, navI, 0, Count Of(Global.navNodes) / 3, 1);",
        "\t\t\tEvent Player.navAlt = Distance Between(Position Of(Event Player), "
        + _node_pos_expr("Event Player.navI") + ");",
        "\t\t\tIf(Event Player.navAlt < Event Player.navNearDist);",
        "\t\t\t\tEvent Player.navNearDist = Event Player.navAlt;",
        "\t\t\t\tEvent Player.navNearIdx = Event Player.navI;",
        "\t\t\tEnd;",
        "\t\tEnd;",
        "\t\tSmall Message(Event Player, Custom String("
        '"Check you: {0} | nearest node {1} at {2} | distance {3} m", '
        "Position Of(Event Player), Event Player.navNearIdx, "
        + _node_pos_expr("Event Player.navNearIdx") + ", Event Player.navNearDist));",
    ]
    for idx, spawn_expr in enumerate(spawn_exprs, start=1):
        nearest_expr = f"Global.spawnPos[{idx - 1}]"
        lines.append(
            "\t\tSmall Message(Event Player, Custom String("
            f'"Spawn T{idx}: live {{0}} | nearest node {{1}} | d {{2}} m", '
            f"{spawn_expr}, {nearest_expr}, "
            f"Distance Between({spawn_expr}, {nearest_expr})));"
        )
    if meta.get("objectiveTargets"):
        objective_expr = ("Objective Position(0)" if mode == "Hybrid"
                          else "Objective Position(Objective Index)")
        lines.append(
            "\t\tSmall Message(Event Player, Custom String("
            f'"Live objective: {{0}}", {objective_expr}));'
        )
    if meta.get("payloadRoute"):
        lines.append(
            "\t\tSmall Message(Event Player, Custom String("
            '"Live payload: {0}", Payload Position));'
        )
    lines.extend([
        "\t\tWait(3, Ignore Condition);",
        "\t\tLoop If Condition Is True;",
        "\t}",
        "}",
        "",
    ])
    return "\n".join(lines)


def build_core_rules(bots: int) -> str:
    slot_expr = slot_offset(bots)
    rules = []

    # 0. Shared focus target --------------------------------------------------
    team_blocks = []
    for idx, team in ((0, "Team 1"), (1, "Team 2")):
        team_blocks.append(
            f"\t\tGlobal.frontTank[{idx}] = First Of(Sorted Array(Filtered Array(All Living Players(Team({team})), And(Is Dummy Bot(Current Array Element) == True, Player Variable(Current Array Element, role) == 1) == True), Distance Between(Current Array Element, Global.goalPos)));\n"
            f"\t\tGlobal.frontPos[{idx}] = Global.goalPos;\n"
            f"\t\tIf(Global.frontTank[{idx}] != Null);\n"
            f"\t\t\tGlobal.frontPos[{idx}] = Position Of(Global.frontTank[{idx}]);\n"
            f"\t\tEnd;\n"
            f"\t\tGlobal.backDir[{idx}] = Direction Towards(Global.goalPos, Global.spawnPos[{idx}]);\n"
            f"\t\tGlobal.allyCount[{idx}] = Count Of(All Living Players(Team({team})));\n"
            f"\t\tGlobal.enemyCount[{idx}] = Count Of(All Living Players(Opposite Team Of(Team({team}))));\n"
            f"\t\tGlobal.teamFocus[{idx}] = First Of(Sorted Array(All Living Players(Opposite Team Of(Team({team}))), Distance Between(Current Array Element, Global.frontPos[{idx}]) + Normalized Health(Current Array Element) * {num(HEALTH_WEIGHT)}));\n"
        )
    team_code = "".join(team_blocks).rstrip("\n")
    rules.append(f"""rule("Human AI - Team focus")
{{
\tevent
\t{{
\t\tOngoing - Global;
\t}}

\tconditions
\t{{
\t\tIs Game In Progress == True;
\t}}

\tactions
\t{{
\t\tIf(Current Game Mode == Game Mode(Hybrid));
\t\t\tIf(Is Objective Complete(0) == False);
\t\t\t\tIf(Objective Position(0) != (Up - Up));
\t\t\t\t\tGlobal.goalPos = Objective Position(0);
\t\t\t\tEnd;
\t\t\tElse If(Payload Position != (Up - Up));
\t\t\t\tGlobal.goalPos = Payload Position;
\t\t\tEnd;
\t\tElse If(Or(Current Game Mode == Game Mode(Flashpoint), Current Game Mode == Game Mode(Clash)) == True);
\t\t\tIf(Objective Position(Objective Index) != (Up - Up));
\t\t\t\tGlobal.goalPos = Objective Position(Objective Index);
\t\t\tEnd;
\t\tElse If(Payload Position != (Up - Up));
\t\t\tGlobal.goalPos = Payload Position;
\t\tElse If(Objective Position(Objective Index) != (Up - Up));
\t\t\tGlobal.goalPos = Objective Position(Objective Index);
\t\tEnd;
{team_code}
\t\tWait(0.2, Ignore Condition);
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 1. Target selection -----------------------------------------------------
    rules.append(f"""rule("Human AI - Pick targets")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
{BOT_COND}
\t}}

\tactions
\t{{
\t\tEvent Player.nearAlly = First Of(Sorted Array(Filtered Array(All Living Players(Team Of(Event Player)), And(Current Array Element != Event Player, Is Alive(Current Array Element) == True) == True), Distance Between(Event Player, Current Array Element)));
\t\tEvent Player.supportAlly = First Of(Sorted Array(Filtered Array(All Living Players(Team Of(Event Player)), And(Current Array Element != Event Player, Is Alive(Current Array Element) == True, Player Variable(Current Array Element, role) == 3) == True), Distance Between(Event Player, Current Array Element)));
\t\tEvent Player.hurtEnemy = Null;
\t\tIf(And(Player Variable(Event Player, hurtTimer) > 0, Player Variable(Event Player, hurtBy) != Null, Is Alive(Player Variable(Event Player, hurtBy)) == True, Or(Player Variable(Event Player, role) != 1, Distance Between(Event Player, Player Variable(Event Player, hurtBy)) <= Player Variable(Event Player, maxRange)) == True) == True);
\t\t\tEvent Player.hurtEnemy = Player Variable(Event Player, hurtBy);
\t\tElse;
\t\t\tEvent Player.hurtAlly = First Of(Sorted Array(Filtered Array(All Living Players(Team Of(Event Player)), And(Current Array Element != Event Player, Distance Between(Event Player, Current Array Element) <= {num(DAMAGE_ALLY_RADIUS)}, Player Variable(Current Array Element, hurtTimer) > 0, Player Variable(Current Array Element, hurtBy) != Null, Is Alive(Player Variable(Current Array Element, hurtBy)) == True, Or(Player Variable(Event Player, role) != 1, Distance Between(Event Player, Player Variable(Current Array Element, hurtBy)) <= Player Variable(Event Player, maxRange)) == True) == True), Distance Between(Event Player, Current Array Element)));
\t\t\tIf(Player Variable(Event Player, hurtAlly) != Null);
\t\t\t\tEvent Player.hurtEnemy = Player Variable(Player Variable(Event Player, hurtAlly), hurtBy);
\t\t\tEnd;
\t\tEnd;
\t\tEvent Player.lookTarget = First Of(Sorted Array(Filtered Array(All Living Players(Opposite Team Of(Team Of(Event Player))), And(Distance Between(Event Player, Current Array Element) <= {num(LOOK_RADIUS)}, Is In Line of Sight(Event Player, Current Array Element, Barriers Do Not Block LOS) == True) == True), Distance Between(Event Player, Current Array Element)));
\t\tIf(And(Player Variable(Event Player, hurtEnemy) != Null, Or(Player Variable(Event Player, target) == Null, And(Is In Line of Sight(Event Player, Player Variable(Event Player, hurtEnemy), Barriers Do Not Block LOS) == True, Distance Between(Event Player, Player Variable(Event Player, hurtEnemy)) <= Player Variable(Event Player, maxRange)) == True) == True) == True);
\t\t\tEvent Player.lookTarget = Player Variable(Event Player, hurtEnemy);
\t\tEnd;
\t\tIf(And(Player Variable(Event Player, target) != Null, Is Alive(Player Variable(Event Player, target)) == True, Is In Line of Sight(Event Player, Player Variable(Event Player, target), Barriers Do Not Block LOS) == True, Angle Between Vectors(Facing Direction Of(Event Player), Direction Towards(Event Player, Player Variable(Event Player, target))) <= Player Variable(Event Player, fovHalf), Player Variable(Event Player, targetHold) > 0) == True);
\t\t\tEvent Player.targetHold = Player Variable(Event Player, targetHold) - 0.3;
\t\tElse;
\t\t\tIf(And(Player Variable(Event Player, target) != Null, Is Alive(Player Variable(Event Player, target)) == True) == True);
\t\t\t\tEvent Player.lastSeen = Position Of(Player Variable(Event Player, target));
\t\t\t\tEvent Player.seenTimer = {num(SEEN_MEMORY)};
\t\t\tElse If(And(Player Variable(Event Player, target) != Null, Is Alive(Player Variable(Event Player, target)) == False) == True);
\t\t\t\tEvent Player.seenTimer = 0;
\t\t\tEnd;
\t\t\tEvent Player.nextTarget = First Of(Sorted Array(Filtered Array(All Living Players(Opposite Team Of(Team Of(Event Player))), And(Current Array Element != Event Player, Is In Line of Sight(Event Player, Current Array Element, Barriers Do Not Block LOS) == True, Angle Between Vectors(Facing Direction Of(Event Player), Direction Towards(Event Player, Current Array Element)) <= Player Variable(Event Player, fovHalf)) == True), Distance Between(Event Player, Current Array Element) + Normalized Health(Current Array Element) * {num(HEALTH_WEIGHT)} - If-Then-Else(And(Or(Is Firing Primary(Current Array Element) == True, Is Firing Secondary(Current Array Element) == True) == True, Distance Between(Event Player, Current Array Element) <= {num(THREAT_RADIUS)}, Or(Angle Between Vectors(Facing Direction Of(Current Array Element), Direction Towards(Current Array Element, Event Player)) <= {num(THREAT_AIM_ANGLE)}, And(Player Variable(Event Player, nearAlly) != Null, Distance Between(Event Player, Player Variable(Event Player, nearAlly)) <= {num(THREAT_ALLY_RADIUS)}, Angle Between Vectors(Facing Direction Of(Current Array Element), Direction Towards(Current Array Element, Position Of(Player Variable(Event Player, nearAlly)))) <= {num(THREAT_AIM_ANGLE)}) == True) == True) == True, {num(THREAT_BONUS)}, 0)));
\t\t\tIf(Player Variable(Event Player, nextTarget) == Null);
\t\t\t\tEvent Player.nextTarget = First Of(Sorted Array(Filtered Array(All Living Players(Opposite Team Of(Team Of(Event Player))), Angle Between Vectors(Facing Direction Of(Event Player), Direction Towards(Event Player, Current Array Element)) <= Player Variable(Event Player, fovHalf)), Distance Between(Event Player, Current Array Element)));
\t\t\tEnd;
\t\t\tIf(And(Global.teamFocus[Player Variable(Event Player, teamIdx)] != Null, Is Alive(Global.teamFocus[Player Variable(Event Player, teamIdx)]) == True, Is In Line of Sight(Event Player, Global.teamFocus[Player Variable(Event Player, teamIdx)], Barriers Do Not Block LOS) == True, Angle Between Vectors(Facing Direction Of(Event Player), Direction Towards(Event Player, Global.teamFocus[Player Variable(Event Player, teamIdx)])) <= Player Variable(Event Player, fovHalf), Distance Between(Event Player, Global.teamFocus[Player Variable(Event Player, teamIdx)]) <= Player Variable(Event Player, maxRange)) == True);
\t\t\t\tEvent Player.nextTarget = Global.teamFocus[Player Variable(Event Player, teamIdx)];
\t\t\tEnd;
\t\t\tIf(And(Player Variable(Event Player, hurtEnemy) != Null, Is In Line of Sight(Event Player, Player Variable(Event Player, hurtEnemy), Barriers Do Not Block LOS) == True, Distance Between(Event Player, Player Variable(Event Player, hurtEnemy)) <= Player Variable(Event Player, maxRange)) == True);
\t\t\t\tEvent Player.nextTarget = Player Variable(Event Player, hurtEnemy);
\t\t\tEnd;
\t\t\tIf(Player Variable(Event Player, nextTarget) != Null);
\t\t\t\tIf(Player Variable(Event Player, nextTarget) == Player Variable(Event Player, target));
\t\t\t\t\tEvent Player.targetHold = 0.6;
\t\t\t\t\tEvent Player.reactTimer = 0;
\t\t\t\tElse If(Player Variable(Event Player, reactTimer) <= 0);
\t\t\t\t\tEvent Player.targetHold = 0;
\t\t\t\t\tEvent Player.reactTimer = Player Variable(Event Player, reactionDelay);
\t\t\t\tElse;
\t\t\t\t\tEvent Player.reactTimer = Player Variable(Event Player, reactTimer) - 0.3;
\t\t\t\t\tIf(Player Variable(Event Player, reactTimer) <= 0);
\t\t\t\t\t\tEvent Player.target = Player Variable(Event Player, nextTarget);
\t\t\t\t\t\tEvent Player.targetHold = 0.6;
\t\t\t\t\t\tEvent Player.reactTimer = 0;
\t\t\t\t\tEnd;
\t\t\t\tEnd;
\t\t\tElse;
\t\t\t\tEvent Player.target = Null;
\t\t\t\tEvent Player.targetHold = 0;
\t\t\t\tEvent Player.reactTimer = 0;
\t\t\tEnd;
\t\tEnd;
\t\tIf(And(Player Variable(Event Player, target) != Null, Is Alive(Player Variable(Event Player, target)) == True) == True);
\t\t\tEvent Player.lastSeen = Position Of(Player Variable(Event Player, target));
\t\t\tEvent Player.seenTimer = {num(SEEN_MEMORY)};
\t\tElse If(Player Variable(Event Player, seenTimer) > 0);
\t\t\tEvent Player.seenTimer = Player Variable(Event Player, seenTimer) - 0.3;
\t\tEnd;
\t\tIf(Player Variable(Event Player, hurtTimer) > 0);
\t\t\tEvent Player.hurtTimer = Player Variable(Event Player, hurtTimer) - 0.3;
\t\tEnd;
\t\tEvent Player.healTarget = First Of(Sorted Array(Filtered Array(All Living Players(Team Of(Event Player)), Current Array Element != Event Player), Normalized Health(Current Array Element)));\n\t\tEvent Player.healVisible = First Of(Sorted Array(Filtered Array(All Living Players(Team Of(Event Player)), And(Current Array Element != Event Player, Is In Line of Sight(Event Player, Current Array Element, Barriers Do Not Block LOS) == True) == True), Normalized Health(Current Array Element)));
\t\tWait(0.3, Ignore Condition);
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 2. Aim and fire ---------------------------------------------------------
    rules.append(f"""rule("Human AI - Aim and fire")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
{BOT_COND_INGAME}
\t}}

\tactions
\t{{
\t\tWait(0.1, Ignore Condition);
\t\tIf(And(Player Variable(Event Player, castAlly) == 0, Player Variable(Event Player, shieldActive) == 0) == True);
\t\tIf(And(Player Variable(Event Player, role) == 3, Player Variable(Event Player, heals) == 1, Player Variable(Event Player, healHold) <= 1, Player Variable(Event Player, healTarget) != Null, Normalized Health(Player Variable(Event Player, healTarget)) < 0.75, Distance Between(Event Player, Player Variable(Event Player, healTarget)) <= Player Variable(Event Player, healRange), Is In Line of Sight(Event Player, Player Variable(Event Player, healTarget), Barriers Do Not Block LOS) == True) == True);
\t\t\tIf(Player Variable(Event Player, healHold) == 1);
\t\t\t\tIf(Player Variable(Event Player, healSec) == 1);
\t\t\t\t\tStop Holding Button(Event Player, Button(Primary Fire));
\t\t\t\tElse If(Player Variable(Event Player, secMode) != 2);
\t\t\t\t\tStop Holding Button(Event Player, Button(Secondary Fire));
\t\t\t\tEnd;
\t\t\tElse;
\t\t\t\tStop Holding Button(Event Player, Button(Primary Fire));
\t\t\t\tIf(Player Variable(Event Player, secMode) != 2);
\t\t\t\t\tStop Holding Button(Event Player, Button(Secondary Fire));
\t\t\t\tEnd;
\t\t\tEnd;
\t\t\tStart Facing(Event Player, Direction Towards(Eye Position(Event Player), Eye Position(Player Variable(Event Player, healTarget))), 720, To World, Direction and Turn Rate);
\t\t\tWait(0.3, Ignore Condition);
\t\t\tIf(Player Variable(Event Player, healHold) == 1);
\t\t\t\tStart Holding Button(Event Player, Player Variable(Event Player, healBtn));
\t\t\tElse;
\t\t\t\tPress Button(Event Player, Player Variable(Event Player, healBtn));
\t\t\t\tWait(0.25, Ignore Condition);
\t\t\tEnd;
\t\tElse If(And(Player Variable(Event Player, role) == 3, Player Variable(Event Player, heals) == 1, Player Variable(Event Player, healHold) == 2, Player Variable(Event Player, healTarget) != Null, Normalized Health(Player Variable(Event Player, healTarget)) < 0.75, Distance Between(Event Player, Player Variable(Event Player, healTarget)) <= Player Variable(Event Player, healRange), Is In Line of Sight(Event Player, Player Variable(Event Player, healTarget), Barriers Do Not Block LOS) == True) == True);
\t\t\tStop Holding Button(Event Player, Button(Primary Fire));
\t\t\tIf(Player Variable(Event Player, secMode) != 2);
\t\t\t\tStop Holding Button(Event Player, Button(Secondary Fire));
\t\t\tEnd;
\t\t\tStart Facing(Event Player, Direction Towards(Eye Position(Event Player), Eye Position(Player Variable(Event Player, healTarget))), 720, To World, Direction and Turn Rate);
\t\t\tWait(0.3, Ignore Condition);
\t\t\tStart Holding Button(Event Player, Player Variable(Event Player, healBtn));
\t\t\tWait(0.7, Ignore Condition);
\t\t\tStop Holding Button(Event Player, Player Variable(Event Player, healBtn));
\t\t\tWait(0.2, Ignore Condition);
\t\tElse If(And(Player Variable(Event Player, target) != Null, Is In Line of Sight(Event Player, Player Variable(Event Player, target), Barriers Do Not Block LOS) == True, Distance Between(Event Player, Player Variable(Event Player, target)) <= Player Variable(Event Player, maxRange), Player Variable(Event Player, retreating) == 0, Player Variable(Event Player, outnumbered) == 0) == True);
\t\t\tStart Facing(Event Player, Direction Towards(Eye Position(Event Player), Eye Position(Player Variable(Event Player, target)) + Vector(Player Variable(Event Player, swayX), Player Variable(Event Player, swayY), 0) + Velocity Of(Player Variable(Event Player, target)) * (Distance Between(Event Player, Player Variable(Event Player, target)) / Player Variable(Event Player, leadSpeed))), Player Variable(Event Player, turnRate), To World, Direction and Turn Rate);
\t\t\tIf(Player Variable(Event Player, atkSec) == 1);
\t\t\t\tStop Holding Button(Event Player, Player Variable(Event Player, healBtn));
\t\t\tElse If(Player Variable(Event Player, healSec) == 1);
\t\t\t\tStop Holding Button(Event Player, Button(Secondary Fire));
\t\t\tEnd;
\t\t\tIf(Player Variable(Event Player, atkSec) == 1);
\t\t\t\tStart Holding Button(Event Player, Button(Secondary Fire));
\t\t\tElse;
\t\t\t\tStart Holding Button(Event Player, Button(Primary Fire));
\t\t\tEnd;
\t\tElse;
\t\t\tStop Holding Button(Event Player, Button(Primary Fire));
\t\t\tIf(Player Variable(Event Player, secMode) != 2);
\t\t\t\tStop Holding Button(Event Player, Button(Secondary Fire));
\t\t\tEnd;
\t\t\tIf(And(Or(Player Variable(Event Player, retreating) == 1, Player Variable(Event Player, outnumbered) == 1) == True, Player Variable(Event Player, moveDir) != (Up - Up)) == True);
\t\t\t\tStart Facing(Event Player, Player Variable(Event Player, moveDir), 720, To World, Direction and Turn Rate);
\t\t\tElse If(And(Player Variable(Event Player, hurtEnemy) != Null, Or(Player Variable(Event Player, target) == Null, And(Is In Line of Sight(Event Player, Player Variable(Event Player, hurtEnemy), Barriers Do Not Block LOS) == True, Distance Between(Event Player, Player Variable(Event Player, hurtEnemy)) <= Player Variable(Event Player, maxRange)) == True) == True) == True);
\t\t\t\tStart Facing(Event Player, Direction Towards(Event Player, Player Variable(Event Player, hurtEnemy)), Player Variable(Event Player, turnRate), To World, Direction and Turn Rate);
\t\t\tElse If(Player Variable(Event Player, target) != Null);
\t\t\t\tStart Facing(Event Player, Direction Towards(Event Player, Player Variable(Event Player, target)), Player Variable(Event Player, turnRate), To World, Direction and Turn Rate);
\t\t\tElse If(Player Variable(Event Player, lookTarget) != Null);
\t\t\t\tStart Facing(Event Player, Direction Towards(Event Player, Player Variable(Event Player, lookTarget)), Player Variable(Event Player, turnRate), To World, Direction and Turn Rate);
\t\t\tElse If(Player Variable(Event Player, moveDir) != (Up - Up));
\t\t\t\tStart Facing(Event Player, Direction From Angles(Horizontal Angle From Direction(Player Variable(Event Player, moveDir)) + {num(SCAN_ANGLE)} * Player Variable(Event Player, strafeDir), 0), Player Variable(Event Player, turnRate), To World, Direction and Turn Rate);
\t\t\tEnd;
\t\tEnd;
\t\tEnd;
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 2a. Navmesh init --------------------------------------------------------
    rules.append(f"""rule("Human AI - Nav init")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
{BOT_COND}
\t\tPlayer Variable(Event Player, navReady) == 0;
\t}}

\tactions
\t{{
\t\tWait(0.2, Ignore Condition);
\t\tEvent Player.navOpen = Empty Array;
\t\tEvent Player.navG = Empty Array;
\t\tEvent Player.navF = Empty Array;
\t\tEvent Player.navParent = Empty Array;
\t\tEvent Player.navInOpen = Empty Array;
\t\tEvent Player.navDone = Empty Array;
\t\tEvent Player.navHopPos = Position Of(Event Player);
\t\tEvent Player.navActive = 0;
\t\tEvent Player.navReq = 0;
\t\tEvent Player.navLastGoal = -1;
\t\tEvent Player.navCalc = 0;
\t\tEvent Player.spawnDir = Vector(0, 0, 1);
\t\tEvent Player.navReady = 1;
\t}}
}}
""")

    # 2a2. Spawn room exit: try the nearest graph node, then the team's nearest
    # graph node or a saved exit point, then a small open-direction ray fan.
    rules.append(f"""rule("Human AI - Spawn exit")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
{BOT_COND_INGAME}
\t\tIs In Spawn Room(Event Player) == True;
\t}}

\tactions
\t{{
\t\tWait(0.4, Ignore Condition);
\t\tIf(Distance Between(Event Player, Player Variable(Event Player, navHopPos)) >= 2);
\t\t\tEvent Player.navHopPos = Position Of(Event Player);
\t\t\tEvent Player.spawnStall = 0;
\t\tElse;
\t\t\tEvent Player.spawnStall = Player Variable(Event Player, spawnStall) + 1;
\t\tEnd;
\t\tIf(Player Variable(Event Player, spawnStall) == 5);
\t\t\tEvent Player.spawnExitPos = Up - Up;
\t\t\tEvent Player.spawnDir = Direction From Angles(Horizontal Angle From Direction(Player Variable(Event Player, spawnDir)) + 90 * Player Variable(Event Player, strafeDir), 0);
\t\tEnd;
\t\tIf(Player Variable(Event Player, spawnStall) >= 10);
\t\t\tTeleport(Event Player, Global.spawnPos[Player Variable(Event Player, teamIdx)]);
\t\t\tEvent Player.navHopPos = Position Of(Event Player);
\t\t\tEvent Player.spawnStall = 0;
\t\tEnd;
\t\tEvent Player.navStart = -1;
\t\tEvent Player.navBestDist = 99999;
\t\tFor Player Variable(Event Player, navI, 0, Count Of(Global.navNodes) / 3, 1);
\t\t\tEvent Player.navNode = Vector(Global.navNodes[Event Player.navI * 3], Global.navNodes[Event Player.navI * 3 + 1], Global.navNodes[Event Player.navI * 3 + 2]);
\t\t\tEvent Player.navAlt = Distance Between(Position Of(Event Player), Event Player.navNode);
\t\t\tIf(And(Player Variable(Event Player, navAlt) > 1.5, Player Variable(Event Player, navAlt) < Player Variable(Event Player, navBestDist)) == True);
\t\t\t\tEvent Player.navBestDist = Player Variable(Event Player, navAlt);
\t\t\t\tEvent Player.navStart = Player Variable(Event Player, navI);
\t\t\tEnd;
\t\tEnd;
\t\tEvent Player.navNeed = 1;
\t\tIf(And(Player Variable(Event Player, spawnStall) < 5, Player Variable(Event Player, navStart) >= 0) == True);
\t\t\tEvent Player.navNode = Vector(Global.navNodes[Player Variable(Event Player, navStart) * 3], Global.navNodes[Player Variable(Event Player, navStart) * 3 + 1], Global.navNodes[Player Variable(Event Player, navStart) * 3 + 2]);
\t\t\tEvent Player.candDir = Direction From Angles(Horizontal Angle From Direction(Direction Towards(Event Player, Player Variable(Event Player, navNode))), 0);
\t\t\tIf(Distance Between(Ray Cast Hit Position(Position Of(Event Player) + Up * 2, Player Variable(Event Player, navNode) + Up * 0.5, Empty Array, Array(Event Player), False), Player Variable(Event Player, navNode) + Up * 0.5) < 0.1);
\t\t\t\tEvent Player.spawnExitPos = Player Variable(Event Player, navNode);
\t\t\t\tEvent Player.spawnDir = Player Variable(Event Player, candDir);
\t\t\t\tEvent Player.navNeed = 0;
\t\t\tEnd;
\t\tEnd;
\t\tIf(Player Variable(Event Player, navNeed) == 1);
\t\t\tEvent Player.navDest = Up - Up;
\t\t\tIf(Player Variable(Event Player, spawnStall) < 5);
\t\t\t\tEvent Player.navDest = Global.spawnPos[Player Variable(Event Player, teamIdx)];
\t\t\t\tIf(Player Variable(Event Player, spawnExitPos) != (Up - Up));
\t\t\t\t\tEvent Player.navDest = Player Variable(Event Player, spawnExitPos);
\t\t\t\tEnd;
\t\t\tEnd;
\t\t\tEvent Player.spawnTargetDir = If-Then-Else(Distance Between(Event Player, Player Variable(Event Player, navDest)) > 1, Direction From Angles(Horizontal Angle From Direction(Direction Towards(Event Player, Event Player.navDest)), 0), Up - Up);
\t\t\tEvent Player.navNode = Player Variable(Event Player, spawnDir);
\t\t\tEvent Player.spawnExit = Up - Up;
\t\t\tEvent Player.spawnDir = Up - Up;
\t\t\tEvent Player.navBestDist = 0;
\t\t\tEvent Player.navBestDist2 = 0;
\t\t\tEvent Player.navBestK = 0;
\t\t\tFor Player Variable(Event Player, navI, 0, 16, 1);
\t\t\t\tEvent Player.candDir = Direction From Angles(Player Variable(Event Player, navI) * 22.5, 0);
\t\t\t\tEvent Player.navAlt = Distance Between(Position Of(Event Player) + Up * 2, Ray Cast Hit Position(Position Of(Event Player) + Up * 2, Position Of(Event Player) + Up * 2 + Player Variable(Event Player, candDir) * 60, Empty Array, Array(Event Player), False));
\t\t\t\tIf(Player Variable(Event Player, navAlt) > 4);
\t\t\t\t\tEvent Player.peekPos = Ray Cast Hit Position(Position Of(Event Player) + Player Variable(Event Player, candDir) * 3 + Up * 2, Position Of(Event Player) + Player Variable(Event Player, candDir) * 3 - Up * 6, Empty Array, Array(Event Player), False);
\t\t\t\t\tIf(Distance Between(Player Variable(Event Player, peekPos), Position Of(Event Player) + Player Variable(Event Player, candDir) * 3) > 3);
\t\t\t\t\t\tEvent Player.navAlt = 0;
\t\t\t\t\tEnd;
\t\t\t\tEnd;
\t\t\t\tIf(Player Variable(Event Player, navAlt) > Player Variable(Event Player, navBestDist));
\t\t\t\t\tEvent Player.navBestDist = Player Variable(Event Player, navAlt);
\t\t\t\t\tEvent Player.spawnExit = Player Variable(Event Player, candDir);
\t\t\t\tEnd;
\t\t\t\tIf(Or(Player Variable(Event Player, navNode) == (Up - Up), Dot Product(Player Variable(Event Player, candDir), Player Variable(Event Player, navNode)) >= -0.2) == True);
\t\t\t\t\tEvent Player.score = Player Variable(Event Player, navAlt) + 4 * Dot Product(Player Variable(Event Player, candDir), Player Variable(Event Player, spawnTargetDir));
\t\t\t\t\tIf(Player Variable(Event Player, score) > Player Variable(Event Player, navBestDist2));
\t\t\t\t\t\tEvent Player.navBestDist2 = Player Variable(Event Player, score);
\t\t\t\t\t\tEvent Player.spawnDir = Player Variable(Event Player, candDir);
\t\t\t\t\tEnd;
\t\t\t\t\tIf(Player Variable(Event Player, navAlt) > Player Variable(Event Player, navBestK));
\t\t\t\t\t\tEvent Player.navBestK = Player Variable(Event Player, navAlt);
\t\t\t\t\tEnd;
\t\t\t\tEnd;
\t\t\tEnd;
\t\t\tIf(And(And(Player Variable(Event Player, navNode) != (Up - Up), Player Variable(Event Player, navBestK) < 4), Player Variable(Event Player, navBestK) < Player Variable(Event Player, navBestDist) * 0.5) == True);
\t\t\t\tEvent Player.spawnDir = Player Variable(Event Player, spawnExit);
\t\t\tEnd;
\t\tEnd;
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 2b. Navmesh path (A* on waypoint graph) ---------------------------------
    rules.append(f"""rule("Human AI - Nav path")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
{BOT_COND_INGAME}
\t\tIs In Spawn Room(Event Player) == False;
\t\tCount Of(Global.navNodes) > 0;
\t}}

\tactions
\t{{
\t\tWait(0.5, Ignore Condition);
\t\tEvent Player.navDest = Global.goalPos;
\t\tEvent Player.navNeed = 0;
\t\tIf(Player Variable(Event Player, retreating) == 1);
\t\t\tIf(Player Variable(Event Player, supportAlly) != Null);
\t\t\t\tEvent Player.navDest = Position Of(Player Variable(Event Player, supportAlly));
\t\t\t\tEvent Player.navNeed = 1;
\t\t\tElse If(Player Variable(Event Player, nearAlly) != Null);
\t\t\t\tEvent Player.navDest = Position Of(Player Variable(Event Player, nearAlly));
\t\t\t\tEvent Player.navNeed = 1;
\t\t\tEnd;
\t\tElse If(Player Variable(Event Player, outnumbered) == 1);
\t\t\tEvent Player.navDest = Global.spawnPos[Player Variable(Event Player, teamIdx)];
\t\t\tIf(Player Variable(Event Player, nearAlly) != Null);
\t\t\t\tEvent Player.navDest = Position Of(Player Variable(Event Player, nearAlly));
\t\t\tEnd;
\t\t\tEvent Player.navNeed = 1;
\t\tElse If(And(Player Variable(Event Player, role) == 3, Player Variable(Event Player, heals) == 1, Player Variable(Event Player, healTarget) != Null, Normalized Health(Player Variable(Event Player, healTarget)) < 0.75, Or(Distance Between(Event Player, Player Variable(Event Player, healTarget)) > 8, Is In Line of Sight(Event Player, Player Variable(Event Player, healTarget), Barriers Do Not Block LOS) == False) == True) == True);
\t\t\tEvent Player.navDest = Position Of(Player Variable(Event Player, healTarget));
\t\t\tEvent Player.navNeed = 1;
\t\tElse If(And(Player Variable(Event Player, target) == Null, Player Variable(Event Player, seenTimer) > 0, {LEASH_LASTSEEN}) == True);
\t\t\tEvent Player.navDest = Player Variable(Event Player, lastSeen);
\t\t\tEvent Player.navNeed = 1;
\t\tElse If(And(Global.frontTank[Player Variable(Event Player, teamIdx)] == Null, Player Variable(Event Player, role) == 3, Player Variable(Event Player, nearAlly) != Null, Distance Between(Event Player, Player Variable(Event Player, nearAlly)) > 8) == True);
\t\t\tEvent Player.navDest = Position Of(Player Variable(Event Player, nearAlly));
\t\t\tEvent Player.navNeed = 1;
\t\tElse If(And(Player Variable(Event Player, target) != Null, {LEASH_TARGET}) == True);
\t\t\tIf(And(Player Variable(Event Player, role) == 1, Distance Between(Event Player, Player Variable(Event Player, target)) > Player Variable(Event Player, maxRange)) == True);
\t\t\t\tEvent Player.navNeed = 1;
\t\t\tElse If(Is In Line of Sight(Event Player, Player Variable(Event Player, target), Barriers Do Not Block LOS) == False);
\t\t\t\tEvent Player.navNeed = 1;
\t\t\t\tIf(Distance Between(Event Player, Player Variable(Event Player, target)) <= 20);
\t\t\t\t\tEvent Player.navDest = Position Of(Player Variable(Event Player, target));
\t\t\t\tEnd;
\t\t\tEnd;
\t\tElse If(And(Global.frontTank[Player Variable(Event Player, teamIdx)] != Null, Player Variable(Event Player, role) == 2) == True);
\t\t\tEvent Player.navDest = Global.frontPos[Player Variable(Event Player, teamIdx)] + Global.backDir[Player Variable(Event Player, teamIdx)] * Player Variable(Event Player, maxRange) + {slot_expr};
\t\t\tEvent Player.navNeed = 1;
\t\tElse If(And(Global.frontTank[Player Variable(Event Player, teamIdx)] != Null, Player Variable(Event Player, role) == 3) == True);
\t\t\tEvent Player.navDest = Global.frontPos[Player Variable(Event Player, teamIdx)] + Global.backDir[Player Variable(Event Player, teamIdx)] * {num(SUPPORT_STANDOFF)} + {slot_expr};
\t\t\tEvent Player.navNeed = 1;
\t\tElse;
\t\t\tEvent Player.navNeed = 1;
\t\tEnd;
\t\tIf(Player Variable(Event Player, navNeed) == 1);
\t\t\tEvent Player.navStart = 0;
\t\t\tEvent Player.navGoal = 0;
\t\t\tEvent Player.navBestDist = 99999;
\t\t\tEvent Player.navBestDist2 = 99999;
\t\t\tFor Player Variable(Event Player, navI, 0, Count Of(Global.navNodes) / 3, 1);
\t\t\t\tEvent Player.navNode = Vector(Global.navNodes[Event Player.navI * 3], Global.navNodes[Event Player.navI * 3 + 1], Global.navNodes[Event Player.navI * 3 + 2]);
\t\t\t\tEvent Player.navAlt = Distance Between(Position Of(Event Player), Player Variable(Event Player, navNode));
\t\t\t\tIf(Player Variable(Event Player, navAlt) < Player Variable(Event Player, navBestDist));
\t\t\t\t\tEvent Player.navBestDist = Player Variable(Event Player, navAlt);
\t\t\t\t\tEvent Player.navStart = Player Variable(Event Player, navI);
\t\t\t\tEnd;
\t\t\t\tEvent Player.navAlt = Distance Between(Player Variable(Event Player, navDest), Player Variable(Event Player, navNode));
\t\t\t\tIf(Player Variable(Event Player, navAlt) < Player Variable(Event Player, navBestDist2));
\t\t\t\t\tEvent Player.navBestDist2 = Player Variable(Event Player, navAlt);
\t\t\t\t\tEvent Player.navGoal = Player Variable(Event Player, navI);
\t\t\t\tEnd;
\t\t\tEnd;
\t\t\tIf(Player Variable(Event Player, navStart) == Player Variable(Event Player, navGoal));
\t\t\t\tEvent Player.navActive = 0;
\t\t\t\tEvent Player.navLastGoal = -1;
\t\t\tElse If(Player Variable(Event Player, navGoal) != Player Variable(Event Player, navLastGoal));
\t\t\t\tEvent Player.navCalc = 1;
\t\t\tElse If(And(Player Variable(Event Player, navActive) == 1, Distance Between(Position Of(Event Player), Player Variable(Event Player, navHopPos)) <= 1.5) == True);
\t\t\t\tEvent Player.navCalc = 1;
\t\t\tElse;
\t\t\t\tEvent Player.navCalc = 0;
\t\t\tEnd;
\t\t\tIf(Player Variable(Event Player, navCalc) == 1);
\t\t\t\tEvent Player.navLastGoal = Player Variable(Event Player, navGoal);
\t\t\t\tEvent Player.navActive = 0;
\t\t\t\tEvent Player.navReq = Player Variable(Event Player, navReq) + 1;
\t\t\t\tEvent Player.navOpen = Empty Array;
\t\t\t\tEvent Player.navG[Player Variable(Event Player, navStart)] = 0;
\t\t\t\tEvent Player.navF[Player Variable(Event Player, navStart)] = Distance Between(Vector(Global.navNodes[Player Variable(Event Player, navStart) * 3], Global.navNodes[Player Variable(Event Player, navStart) * 3 + 1], Global.navNodes[Player Variable(Event Player, navStart) * 3 + 2]), Vector(Global.navNodes[Player Variable(Event Player, navGoal) * 3], Global.navNodes[Player Variable(Event Player, navGoal) * 3 + 1], Global.navNodes[Player Variable(Event Player, navGoal) * 3 + 2]));
\t\t\t\tEvent Player.navParent[Player Variable(Event Player, navStart)] = -1;
\t\t\t\tEvent Player.navInOpen[Player Variable(Event Player, navStart)] = Player Variable(Event Player, navReq);
\t\t\t\tModify Player Variable(Event Player, navOpen, Append To Array, Player Variable(Event Player, navStart));
\t\t\t\tEvent Player.navU = -1;
\t\t\t\tEvent Player.navIter = 0;
\t\t\t\tWhile(And(Count Of(Event Player.navOpen) > 0, Event Player.navIter < 200, Event Player.navU != Event Player.navGoal) == True);
\t\t\t\t\tEvent Player.navBestK = 0;
\t\t\t\t\tEvent Player.navBestF = Event Player.navF[Event Player.navOpen[0]];
\t\t\t\t\tFor Player Variable(Event Player, navK, 1, Count Of(Event Player.navOpen), 1);
\t\t\t\t\t\tEvent Player.navAlt = Event Player.navF[Event Player.navOpen[Event Player.navK]];
\t\t\t\t\t\tIf(Player Variable(Event Player, navAlt) < Player Variable(Event Player, navBestF));
\t\t\t\t\t\t\tEvent Player.navBestF = Player Variable(Event Player, navAlt);
\t\t\t\t\t\t\tEvent Player.navBestK = Player Variable(Event Player, navK);
\t\t\t\t\t\tEnd;
\t\t\t\t\tEnd;
\t\t\t\t\tEvent Player.navU = Event Player.navOpen[Event Player.navBestK];
\t\t\t\t\tModify Player Variable(Event Player, navOpen, Remove From Array By Index, Event Player.navBestK);
\t\t\t\t\tEvent Player.navInOpen[Event Player.navU] = 0;
\t\t\t\t\tEvent Player.navDone[Event Player.navU] = Player Variable(Event Player, navReq);
\t\t\t\t\tIf(Event Player.navU != Event Player.navGoal);
\t\t\t\t\t\tFor Player Variable(Event Player, navK, 0, Count Of(Global.navAdj[Event Player.navU]), 1);
\t\t\t\t\t\t\tEvent Player.navPack = Global.navAdj[Event Player.navU][Event Player.navK];
\t\t\t\t\t\t\tFor Player Variable(Event Player, navJ, 0, 2, 1);
\t\t\t\t\t\t\t\tEvent Player.navV = Modulo(Event Player.navPack, 512) - 1;
\t\t\t\t\t\t\t\tEvent Player.navPack = Round To Integer(Event Player.navPack / 512, Down);
\t\t\t\t\t\t\t\tIf(Event Player.navV >= 0);
\t\t\t\t\t\t\t\t\tIf(Event Player.navDone[Event Player.navV] != Event Player.navReq);
\t\t\t\t\t\t\t\t\t\tEvent Player.navAlt = Event Player.navG[Event Player.navU] + Distance Between(Vector(Global.navNodes[Event Player.navU * 3], Global.navNodes[Event Player.navU * 3 + 1], Global.navNodes[Event Player.navU * 3 + 2]), Vector(Global.navNodes[Event Player.navV * 3], Global.navNodes[Event Player.navV * 3 + 1], Global.navNodes[Event Player.navV * 3 + 2]));
\t\t\t\t\t\t\t\t\t\tIf(Event Player.navInOpen[Event Player.navV] != Event Player.navReq);
\t\t\t\t\t\t\t\t\t\t\tEvent Player.navG[Event Player.navV] = Event Player.navAlt;
\t\t\t\t\t\t\t\t\t\t\tEvent Player.navF[Event Player.navV] = Event Player.navAlt + Distance Between(Vector(Global.navNodes[Event Player.navV * 3], Global.navNodes[Event Player.navV * 3 + 1], Global.navNodes[Event Player.navV * 3 + 2]), Vector(Global.navNodes[Event Player.navGoal * 3], Global.navNodes[Event Player.navGoal * 3 + 1], Global.navNodes[Event Player.navGoal * 3 + 2]));
\t\t\t\t\t\t\t\t\t\t\tEvent Player.navParent[Event Player.navV] = Event Player.navU;
\t\t\t\t\t\t\t\t\t\t\tEvent Player.navInOpen[Event Player.navV] = Player Variable(Event Player, navReq);
\t\t\t\t\t\t\t\t\t\t\tModify Player Variable(Event Player, navOpen, Append To Array, Event Player.navV);
\t\t\t\t\t\t\t\t\t\tElse If(Event Player.navAlt < Event Player.navG[Event Player.navV]);
\t\t\t\t\t\t\t\t\t\t\tEvent Player.navG[Event Player.navV] = Event Player.navAlt;
\t\t\t\t\t\t\t\t\t\t\tEvent Player.navF[Event Player.navV] = Event Player.navAlt + Distance Between(Vector(Global.navNodes[Event Player.navV * 3], Global.navNodes[Event Player.navV * 3 + 1], Global.navNodes[Event Player.navV * 3 + 2]), Vector(Global.navNodes[Event Player.navGoal * 3], Global.navNodes[Event Player.navGoal * 3 + 1], Global.navNodes[Event Player.navGoal * 3 + 2]));
\t\t\t\t\t\t\t\t\t\t\tEvent Player.navParent[Event Player.navV] = Event Player.navU;
\t\t\t\t\t\t\t\t\t\tEnd;
\t\t\t\t\t\t\t\t\tEnd;
\t\t\t\t\t\t\t\tEnd;
\t\t\t\t\t\t\tEnd;
\t\t\t\t\t\tEnd;
\t\t\t\t\tEnd;
\t\t\t\t\tEvent Player.navIter = Player Variable(Event Player, navIter) + 1;
\t\t\t\tEnd;
\t\t\t\tIf(Event Player.navDone[Player Variable(Event Player, navGoal)] != Player Variable(Event Player, navReq));
\t\t\t\t\tEvent Player.navU = Player Variable(Event Player, navStart);
\t\t\t\t\tEvent Player.navBestDist2 = Distance Between(Player Variable(Event Player, navDest), Vector(Global.navNodes[Player Variable(Event Player, navStart) * 3], Global.navNodes[Player Variable(Event Player, navStart) * 3 + 1], Global.navNodes[Player Variable(Event Player, navStart) * 3 + 2]));
\t\t\t\t\tFor Player Variable(Event Player, navK, 0, Count Of(Global.navNodes) / 3, 1);
\t\t\t\t\t\tIf(Event Player.navDone[Player Variable(Event Player, navK)] == Player Variable(Event Player, navReq));
\t\t\t\t\t\t\tEvent Player.navAlt = Distance Between(Player Variable(Event Player, navDest), Vector(Global.navNodes[Player Variable(Event Player, navK) * 3], Global.navNodes[Player Variable(Event Player, navK) * 3 + 1], Global.navNodes[Player Variable(Event Player, navK) * 3 + 2]));
\t\t\t\t\t\t\tIf(Player Variable(Event Player, navAlt) < Player Variable(Event Player, navBestDist2));
\t\t\t\t\t\t\t\tEvent Player.navBestDist2 = Player Variable(Event Player, navAlt);
\t\t\t\t\t\t\t\tEvent Player.navU = Player Variable(Event Player, navK);
\t\t\t\t\t\t\tEnd;
\t\t\t\t\t\tEnd;
\t\t\t\t\tEnd;
\t\t\t\t\tEvent Player.navGoal = Player Variable(Event Player, navU);
\t\t\t\tEnd;
\t\t\t\tIf(Event Player.navDone[Player Variable(Event Player, navGoal)] == Player Variable(Event Player, navReq));
\t\t\t\t\tEvent Player.navHop = Player Variable(Event Player, navGoal);
\t\t\t\t\tEvent Player.navIter = 0;
\t\t\t\t\tWhile(And(Event Player.navParent[Event Player.navHop] != Event Player.navStart, Event Player.navParent[Event Player.navHop] >= 0, Event Player.navIter < 200) == True);
\t\t\t\t\t\tEvent Player.navHop = Event Player.navParent[Event Player.navHop];
\t\t\t\t\t\tEvent Player.navIter = Player Variable(Event Player, navIter) + 1;
\t\t\t\t\tEnd;
\t\t\t\t\tIf(Event Player.navParent[Event Player.navHop] == Event Player.navStart);
\t\t\t\t\t\tEvent Player.navHopPos = Vector(Global.navNodes[Event Player.navHop * 3], Global.navNodes[Event Player.navHop * 3 + 1], Global.navNodes[Event Player.navHop * 3 + 2]);
\t\t\t\t\t\tEvent Player.navActive = 1;
\t\t\t\t\tEnd;
\t\t\t\tEnd;
\t\t\tEnd;
\t\tElse;
\t\t\tEvent Player.navActive = 0;
\t\t\tEvent Player.navLastGoal = -1;
\t\tEnd;
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 2b. Lucio heal song (Crossfade) -----------------------------------------
    rules.append(f"""rule("Human AI - Lucio heal song")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
{BOT_COND_INGAME}
\t\tHero Of(Event Player) == Hero(Lúcio);
\t}}

\tactions
\t{{
\t\tWait(1.2, Ignore Condition);
\t\tIf(Count Of(Filtered Array(All Living Players(Team Of(Event Player)), And(Current Array Element != Event Player, Distance Between(Event Player, Current Array Element) <= 12, Normalized Health(Current Array Element) < 0.65) == True)) > 0);
\t\t\tIf(Player Variable(Event Player, songSet) == 0);
\t\t\t\tPress Button(Event Player, Button(Ability 1));
\t\t\t\tEvent Player.songSet = 1;
\t\t\tEnd;
\t\tElse If(Count Of(Filtered Array(All Living Players(Team Of(Event Player)), And(Current Array Element != Event Player, Distance Between(Event Player, Current Array Element) <= 12, Normalized Health(Current Array Element) < 0.75) == True)) == 0);
\t\t\tIf(Player Variable(Event Player, songSet) == 1);
\t\t\t\tPress Button(Event Player, Button(Ability 1));
\t\t\t\tEvent Player.songSet = 0;
\t\t\tEnd;
\t\tEnd;
\t\tWait(0.5, Ignore Condition);
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 3. Movement -------------------------------------------------------------
    # Downward ray, 2 m ahead on the flat move direction: from 1 m above the
    # feet to LEDGE_DROP below them. It ignores enemy barriers (False). A ray
    # with no hit returns the end position.
    flat_dir = ("Direction From Angles(Horizontal Angle From Direction("
                "Player Variable(Event Player, moveDir)), 0)")
    ledge_end = (
        f"Position Of(Event Player) + {flat_dir} * 2 - Up * {num(LEDGE_DROP)}"
    )
    ledge_ray = (
        f"Ray Cast Hit Position(Position Of(Event Player) + {flat_dir} * 2 + Up, "
        f"{ledge_end}, Empty Array, Array(Event Player), False)"
    )
    rules.append(f"""rule("Human AI - Move")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
{BOT_COND_INGAME}
\t}}

\tactions
\t{{
\t\tWait(0.25, Ignore Condition);
\t\tIf(Normalized Health(Event Player) <= Player Variable(Event Player, retreatAt));
\t\t\tEvent Player.retreating = 1;
\t\tElse If(And(Player Variable(Event Player, retreating) == 1, Normalized Health(Event Player) >= Player Variable(Event Player, retreatAt) + 0.25, Or(Player Variable(Event Player, target) == Null, Distance Between(Event Player, Player Variable(Event Player, target)) > 15) == True) == True);
\t\t\tEvent Player.retreating = 0;
\t\tEnd;
\t\tEvent Player.outnumbered = 0;
\t\tIf(Global.allyCount[Player Variable(Event Player, teamIdx)] < Global.enemyCount[Player Variable(Event Player, teamIdx)]);
\t\t\tEvent Player.outnumbered = 1;
\t\tEnd;
\t\tEvent Player.goal = Global.goalPos;
\t\tIf(And(Global.frontTank[Player Variable(Event Player, teamIdx)] != Null, Player Variable(Event Player, role) == 2) == True);
\t\t\tEvent Player.goal = Global.frontPos[Player Variable(Event Player, teamIdx)] + Global.backDir[Player Variable(Event Player, teamIdx)] * Player Variable(Event Player, maxRange) + {slot_expr};
\t\tElse If(And(Global.frontTank[Player Variable(Event Player, teamIdx)] != Null, Player Variable(Event Player, role) == 3) == True);
\t\t\tEvent Player.goal = Global.frontPos[Player Variable(Event Player, teamIdx)] + Global.backDir[Player Variable(Event Player, teamIdx)] * {num(SUPPORT_STANDOFF)} + {slot_expr};
\t\tEnd;
\t\tEvent Player.goalMode = 0;
\t\tIf(Is In Spawn Room(Event Player) == True);
\t\t\tEvent Player.desiredDir = Player Variable(Event Player, spawnDir);
\t\t\tEvent Player.goalMode = 3;
\t\tElse If(Player Variable(Event Player, retreating) == 1);
\t\t\tIf(Or(Player Variable(Event Player, supportAlly) != Null, Player Variable(Event Player, nearAlly) != Null) == True);
\t\t\t\tIf(Player Variable(Event Player, navActive) == 1);
\t\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, navHopPos));
\t\t\t\tElse If(Player Variable(Event Player, supportAlly) != Null);
\t\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Position Of(Player Variable(Event Player, supportAlly)));
\t\t\t\tElse;
\t\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Position Of(Player Variable(Event Player, nearAlly)));
\t\t\t\tEnd;
\t\t\tElse If(Player Variable(Event Player, target) != Null);
\t\t\t\tEvent Player.desiredDir = Direction Towards(Player Variable(Event Player, target), Event Player);
\t\t\tElse;
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Event Player.goal);
\t\t\tEnd;
\t\tElse If(Player Variable(Event Player, outnumbered) == 1);
\t\t\tIf(Player Variable(Event Player, navActive) == 1);
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, navHopPos));
\t\t\tElse If(Player Variable(Event Player, nearAlly) != Null);
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Position Of(Player Variable(Event Player, nearAlly)));
\t\t\tElse;
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Global.spawnPos[Player Variable(Event Player, teamIdx)]);
\t\t\tEnd;
\t\tElse If(And(Player Variable(Event Player, role) == 3, Player Variable(Event Player, heals) == 1, Player Variable(Event Player, healTarget) != Null, Normalized Health(Player Variable(Event Player, healTarget)) < 0.75, Or(Distance Between(Event Player, Player Variable(Event Player, healTarget)) > 8, Is In Line of Sight(Event Player, Player Variable(Event Player, healTarget), Barriers Do Not Block LOS) == False) == True) == True);
\t\t\tIf(Player Variable(Event Player, navActive) == 1);
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, navHopPos));
\t\t\tElse;
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, healTarget));
\t\t\t\tEvent Player.peekPos = Ray Cast Hit Position(Position Of(Event Player) + Up * 2, Position Of(Player Variable(Event Player, healTarget)) + Up * 2, Empty Array, Array(Event Player), False);
\t\t\t\tIf(Distance Between(Event Player.peekPos, Position Of(Player Variable(Event Player, healTarget)) + Up * 2) > 0.05);
\t\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Position Of(Event Player) + Cross Product(Ray Cast Hit Normal(Position Of(Event Player) + Up * 2, Position Of(Player Variable(Event Player, healTarget)) + Up * 2, Empty Array, Array(Event Player), False), Up) * Player Variable(Event Player, strafeDir));
\t\t\t\t\tIf(Distance Between(Ray Cast Hit Position(Position Of(Event Player) + Up * 2, Position Of(Event Player) + Up * 2 + Player Variable(Event Player, desiredDir) * 2, Empty Array, Array(Event Player), False), Position Of(Event Player) + Up * 2 + Player Variable(Event Player, desiredDir) * 2) > 0.05);
\t\t\t\t\t\tEvent Player.desiredDir = -1 * Player Variable(Event Player, desiredDir);
\t\t\t\t\tEnd;
\t\t\t\tEnd;
\t\t\tEnd;
\t\tElse If(And(Global.frontTank[Player Variable(Event Player, teamIdx)] == Null, Player Variable(Event Player, role) == 3, Player Variable(Event Player, nearAlly) != Null, Distance Between(Event Player, Player Variable(Event Player, nearAlly)) > 8) == True);
\t\t\tIf(Player Variable(Event Player, navActive) == 1);
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, navHopPos));
\t\t\tElse;
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Position Of(Player Variable(Event Player, nearAlly)));
\t\t\tEnd;
\t\tElse If(And(Player Variable(Event Player, target) != Null, {LEASH_TARGET}) == True);
\t\t\tIf(And(Player Variable(Event Player, role) == 1, Distance Between(Event Player, Player Variable(Event Player, target)) > Player Variable(Event Player, maxRange)) == True);
\t\t\t\tIf(Player Variable(Event Player, navActive) == 1);
\t\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, navHopPos));
\t\t\t\tElse;
\t\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Event Player.goal);
\t\t\t\tEnd;
\t\t\t\tEvent Player.goalMode = 1;
\t\t\tElse If(And(Is In Line of Sight(Event Player, Player Variable(Event Player, target), Barriers Do Not Block LOS) == False, Distance Between(Event Player, Player Variable(Event Player, target)) > 20) == True);
\t\t\t\tIf(Player Variable(Event Player, navActive) == 1);
\t\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, navHopPos));
\t\t\t\tElse;
\t\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Event Player.goal);
\t\t\t\tEnd;
\t\t\t\tEvent Player.goalMode = 1;
\t\t\tElse If(Is In Line of Sight(Event Player, Player Variable(Event Player, target), Barriers Do Not Block LOS) == False);
\t\t\t\tIf(Player Variable(Event Player, navActive) == 1);
\t\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, navHopPos));
\t\t\t\tElse;
\t\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, target));
\t\t\t\tEnd;
\t\t\tElse If(Distance Between(Event Player, Player Variable(Event Player, target)) > Player Variable(Event Player, maxRange));
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, target));
\t\t\tElse If(Distance Between(Event Player, Player Variable(Event Player, target)) < Player Variable(Event Player, minRange));
\t\t\t\tEvent Player.desiredDir = Direction Towards(Player Variable(Event Player, target), Event Player);
\t\t\tElse;
\t\t\t\tEvent Player.desiredDir = Cross Product(Direction Towards(Event Player, Player Variable(Event Player, target)), Up) * Player Variable(Event Player, strafeDir);
\t\t\tEnd;
\t\tElse If(And(Player Variable(Event Player, seenTimer) > 0, {LEASH_LASTSEEN}) == True);
\t\t\tIf(Player Variable(Event Player, navActive) == 1);
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, navHopPos));
\t\t\tElse;
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, lastSeen));
\t\t\tEnd;
\t\t\tEvent Player.goalMode = 1;
\t\tElse;
\t\t\tIf(Player Variable(Event Player, navActive) == 1);
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, navHopPos));
\t\t\tElse;
\t\t\t\tEvent Player.desiredDir = Direction Towards(Event Player, Event Player.goal);
\t\t\tEnd;
\t\t\tEvent Player.goalMode = 1;
\t\tEnd;
\t\tIf(And(Player Variable(Event Player, goalMode) == 1, Distance Between(Event Player, Event Player.goal) < 2) == True);
\t\t\tEvent Player.desiredDir = Direction From Angles(Horizontal Angle From Direction(Direction Towards(Event Player, Event Player.goal)) + 90 * Player Variable(Event Player, strafeDir), 0);
\t\t\tEvent Player.goalMode = 2;
\t\tEnd;
\t\tIf(Distance Between(Event Player, Event Player.anchor) < 1.2);
\t\t\tEvent Player.stuck = Player Variable(Event Player, stuck) + 1;
\t\tElse;
\t\t\tEvent Player.stuck = 0;
\t\t\tEvent Player.anchor = Position Of(Event Player);
\t\tEnd;
\t\tIf(Player Variable(Event Player, stuck) >= 4);
\t\t\tEvent Player.escape = 5;
\t\t\tEvent Player.stuck = 0;
\t\t\tEvent Player.anchor = Position Of(Event Player);
\t\t\tIf(Is In Spawn Room(Event Player) == True);
\t\t\t\tEvent Player.navActive = 0;
\t\t\tEnd;
\t\t\tIf(Player Variable(Event Player, ledgeStop) == 0);
\t\t\t\tPress Button(Event Player, Button(Jump));
\t\t\t\tIf(And(Player Variable(Event Player, a1Mode) == 2, Player Variable(Event Player, ability1Range) > 0, Ability Cooldown(Event Player, Button(Ability 1)) <= 0) == True);
\t\t\t\t\tPress Button(Event Player, Button(Ability 1));
\t\t\t\tElse If(And(Player Variable(Event Player, a2Mode) == 2, Player Variable(Event Player, ability2Range) > 0, Ability Cooldown(Event Player, Button(Ability 2)) <= 0) == True);
\t\t\t\t\tPress Button(Event Player, Button(Ability 2));
\t\t\t\tEnd;
\t\t\tEnd;
\t\tEnd;
\t\tIf(Player Variable(Event Player, escape) > 0);
\t\t\tEvent Player.escape = Player Variable(Event Player, escape) - 1;
\t\t\tEvent Player.desiredDir = Direction From Angles(Horizontal Angle From Direction(Player Variable(Event Player, desiredDir)) + 90 * Player Variable(Event Player, strafeDir), 0);
\t\tEnd;
\t\tEvent Player.bestScore = 0;
\t\tEvent Player.bestDir = Player Variable(Event Player, desiredDir);
\t\tEvent Player.score = Distance Between(Position Of(Event Player) + Up, Ray Cast Hit Position(Position Of(Event Player) + Up, Position Of(Event Player) + Up + Player Variable(Event Player, desiredDir) * 6, Empty Array, Array(Event Player), True));
\t\tIf(Player Variable(Event Player, score) > Player Variable(Event Player, bestScore));
\t\t\tEvent Player.bestScore = Player Variable(Event Player, score);
\t\tEnd;
\t\tEvent Player.candDir = Direction From Angles(Horizontal Angle From Direction(Player Variable(Event Player, desiredDir)) + 40, 0);
\t\tEvent Player.score = Distance Between(Position Of(Event Player) + Up, Ray Cast Hit Position(Position Of(Event Player) + Up, Position Of(Event Player) + Up + Player Variable(Event Player, candDir) * 6, Empty Array, Array(Event Player), True)) * 0.85;
\t\tIf(Player Variable(Event Player, score) > Player Variable(Event Player, bestScore));
\t\t\tEvent Player.bestScore = Player Variable(Event Player, score);
\t\t\tEvent Player.bestDir = Player Variable(Event Player, candDir);
\t\tEnd;
\t\tEvent Player.candDir = Direction From Angles(Horizontal Angle From Direction(Player Variable(Event Player, desiredDir)) - 40, 0);
\t\tEvent Player.score = Distance Between(Position Of(Event Player) + Up, Ray Cast Hit Position(Position Of(Event Player) + Up, Position Of(Event Player) + Up + Player Variable(Event Player, candDir) * 6, Empty Array, Array(Event Player), True)) * 0.85;
\t\tIf(Player Variable(Event Player, score) > Player Variable(Event Player, bestScore));
\t\t\tEvent Player.bestScore = Player Variable(Event Player, score);
\t\t\tEvent Player.bestDir = Player Variable(Event Player, candDir);
\t\tEnd;
\t\tEvent Player.candDir = Direction From Angles(Horizontal Angle From Direction(Player Variable(Event Player, desiredDir)) + 80, 0);
\t\tEvent Player.score = Distance Between(Position Of(Event Player) + Up, Ray Cast Hit Position(Position Of(Event Player) + Up, Position Of(Event Player) + Up + Player Variable(Event Player, candDir) * 6, Empty Array, Array(Event Player), True)) * 0.60;
\t\tIf(Player Variable(Event Player, score) > Player Variable(Event Player, bestScore));
\t\t\tEvent Player.bestScore = Player Variable(Event Player, score);
\t\t\tEvent Player.bestDir = Player Variable(Event Player, candDir);
\t\tEnd;
\t\tEvent Player.candDir = Direction From Angles(Horizontal Angle From Direction(Player Variable(Event Player, desiredDir)) - 80, 0);
\t\tEvent Player.score = Distance Between(Position Of(Event Player) + Up, Ray Cast Hit Position(Position Of(Event Player) + Up, Position Of(Event Player) + Up + Player Variable(Event Player, candDir) * 6, Empty Array, Array(Event Player), True)) * 0.60;
\t\tIf(Player Variable(Event Player, score) > Player Variable(Event Player, bestScore));
\t\t\tEvent Player.bestScore = Player Variable(Event Player, score);
\t\t\tEvent Player.bestDir = Player Variable(Event Player, candDir);
\t\tEnd;
\t\tIf(Player Variable(Event Player, bestScore) < 1.2);
\t\t\tEvent Player.bestDir = Direction From Angles(Horizontal Angle From Direction(Player Variable(Event Player, desiredDir)) + 120 * Player Variable(Event Player, strafeDir), 0);
\t\tEnd;
\t\tEvent Player.moveDir = Player Variable(Event Player, bestDir);
\t\tIf(Player Variable(Event Player, goalMode) == 1);
\t\t\tEvent Player.throttleMag = Min(1, Distance Between(Event Player, Event Player.goal) / 2);
\t\tElse If(Player Variable(Event Player, goalMode) == 2);
\t\t\tEvent Player.throttleMag = 0.5;
\t\tElse;
\t\t\tEvent Player.throttleMag = 1;
\t\tEnd;
\t\tEvent Player.ledgeStop = 0;
\t\tEvent Player.candDir = {ledge_ray};
\t\tIf(Distance Between(Event Player.candDir, {ledge_end}) < 0.05);
\t\t\tEvent Player.moveDir = Direction From Angles(Horizontal Angle From Direction(Player Variable(Event Player, moveDir)) + 90 * Player Variable(Event Player, strafeDir), 0);
\t\t\tEvent Player.candDir = {ledge_ray};
\t\t\tIf(Distance Between(Event Player.candDir, {ledge_end}) < 0.05);
\t\t\t\tEvent Player.throttleMag = 0;
\t\t\t\tEvent Player.ledgeStop = 1;
\t\t\tEnd;
\t\tEnd;
\t\tStart Throttle In Direction(Event Player, Event Player.moveDir, Player Variable(Event Player, throttleMag), To World, Replace existing throttle, Direction and Magnitude);
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 4. Strafe direction flip ------------------------------------------------
    rules.append(f"""rule("Human AI - Strafe")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
{BOT_COND}
\t}}

\tactions
\t{{
\t\tWait(Random Real(0.4, 1.4), Ignore Condition);
\t\tEvent Player.strafeDir = -1 * Player Variable(Event Player, strafeDir);
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 5. Aim sway -------------------------------------------------------------
    rules.append(f"""rule("Human AI - Aim sway")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
{BOT_COND}
\t}}

\tactions
\t{{
\t\tEvent Player.swayX = Random Real(-1, 1) * Player Variable(Event Player, aimError);
\t\tEvent Player.swayY = Random Real(-1, 1) * Player Variable(Event Player, aimError);
\t\tWait(Random Real(0.35, 0.9), Ignore Condition);
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 6 / 7. Abilities --------------------------------------------------------
    rules.append(build_ability_rule(1, "ability1Range", "a1Mode"))
    rules.append(build_ability_rule(2, "ability2Range", "a2Mode"))

    # 8. Ultimate -------------------------------------------------------------
    rules.append(build_ultimate_rule())

    # 8a. Shield / barrier reaction -------------------------------------------
    rules.append(build_shield_rule())

    # 8b. Secondary Fire combat ability ---------------------------------------
    rules.append(build_secondary_rule())

    # 8c. Illari Healing Pylon (wall placement, near teammates) ---------------
    rules.append(build_illari_pylon_rule())

    # 9. Reload ---------------------------------------------------------------
    rules.append(f"""rule("Human AI - Reload")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
{BOT_COND_INGAME}
\t}}

\tactions
\t{{
\t\tWait(0.4, Ignore Condition);
\t\tIf(And(Ammo(Event Player, 0) <= 0, Is Reloading(Event Player) == False) == True);
\t\t\tPress Button(Event Player, Button(Reload));
\t\tEnd;
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 10b. Toggle movement abilities -------------------------------------------
    rules.append(f"""rule("Human AI - Movement toggle")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
\t\tIs Dummy Bot(Event Player) == True;
\t\tPlayer Variable(Event Player, profileSet) == 1;
\t\tIs Alive(Event Player) == True;
\t\tIs Game In Progress == True;
\t\tPlayer Variable(Event Player, a1Mode) == {TOGGLE_MODE};
\t\tPlayer Variable(Event Player, ability1Range) > 0;
\t}}

\tactions
\t{{
\t\tWait(0.5, Ignore Condition);
\t\tIf(And(Player Variable(Event Player, toggleOn) == 0, Player Variable(Event Player, castAlly) == 0, Player Variable(Event Player, target) == Null, Distance Between(Event Player, Event Player.goal) > Player Variable(Event Player, ability1Range)) == True);
\t\t\tPress Button(Event Player, Button(Ability 1));
\t\t\tEvent Player.toggleOn = 1;
\t\tElse If(And(Player Variable(Event Player, toggleOn) == 1, Or(Player Variable(Event Player, target) != Null, Distance Between(Event Player, Event Player.goal) <= Player Variable(Event Player, ability1Range)) == True) == True);
\t\t\tPress Button(Event Player, Button(Ability 1));
\t\t\tEvent Player.toggleOn = 0;
\t\tEnd;
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 10. Jump ----------------------------------------------------------------
    rules.append(f"""rule("Human AI - Jump")
{{
\tevent
\t{{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}}

\tconditions
\t{{
{BOT_COND_INGAME}
\t}}

\tactions
\t{{
\t\tWait(Random Real(1.2, 3), Ignore Condition);
\t\tIf(And(Player Variable(Event Player, target) != Null, Is In Line of Sight(Event Player, Player Variable(Event Player, target), Barriers Do Not Block LOS) == True, Distance Between(Event Player, Player Variable(Event Player, target)) <= 20, Is In Air(Event Player) == False, Player Variable(Event Player, retreating) == 0, Player Variable(Event Player, outnumbered) == 0) == True);
\t\t\tPress Button(Event Player, Button(Jump));
\t\tEnd;
\t\tLoop If Condition Is True;
\t}}
}}
""")

    # 10a. Damage reaction ----------------------------------------------------
    rules.append(build_damage_reaction_rule())

    # 11. Release inputs when dead or match over ------------------------------
    rules.append("""rule("Human AI - Release inputs")
{
\tevent
\t{
\t\tOngoing - Each Player;
\t\tAll;
\t\tAll;
\t}

\tconditions
\t{
\t\tIs Dummy Bot(Event Player) == True;
\t\tOr(Is Alive(Event Player) == False, Is Game In Progress == False) == True;
\t}

\tactions
\t{
\t\tStop Holding Button(Event Player, Button(Primary Fire));
\t\tStop Holding Button(Event Player, Button(Secondary Fire));
\t\tStop Throttle In Direction(Event Player);
\t\tStop Facing(Event Player);
\t\tEvent Player.songSet = 0;
\t\tEvent Player.castAlly = 0;
\t\tEvent Player.retreating = 0;
\t\tEvent Player.seenTimer = 0;
\t\tEvent Player.hurtTimer = 0;
\t\tEvent Player.hurtEnemy = Null;
\t\tEvent Player.toggleOn = 0;
\t\tEvent Player.outnumbered = 0;
\t\tIf(Player Variable(Event Player, shieldActive) == 1);
\t\t\tStop Holding Button(Event Player, Player Variable(Event Player, shieldBtn));
\t\tEnd;
\t\tEvent Player.shieldActive = 0;
\t}
}
""")

    return "\n".join(rules)


# ---- Navmesh ---------------------------------------------------------------

def slugify(name: str) -> str:
    out = "".join(ch.lower() if ch.isalnum() else "_" for ch in name)
    while "__" in out:
        out = out.replace("__", "_")
    return out.strip("_")


def load_navmeshes() -> dict:
    navs = {}
    if not os.path.isdir(NAV_DIR):
        return navs
    for fn in sorted(os.listdir(NAV_DIR)):
        if not fn.endswith(".json"):
            continue
        with open(os.path.join(NAV_DIR, fn), encoding="utf-8") as f:
            nav = json.load(f)
        navs[nav.get("slug", fn[:-5])] = nav
    return navs


def fmt_float(x: float) -> str:
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def fmt_vector(v) -> str:
    return f"Vector({fmt_float(v[0])}, {fmt_float(v[1])}, {fmt_float(v[2])})"


def fmt_adj_row(row) -> str:
    if not row:
        return "Empty Array"
    # Pack two neighbor indexes (stored as index + 1) into one number.
    # Zero marks a missing slot. Base 512 keeps each number below 2^24.
    digits = [int(x) + 1 for x in row]
    packed = []
    for j in range(0, len(digits), 2):
        a = digits[j]
        b = digits[j + 1] if j + 1 < len(digits) else 0
        packed.append(a + b * 512)
    return "Array(" + ", ".join(str(x) for x in packed) + ")"


def build_nav_rule(nav: dict) -> str:
    nodes = nav["nodes"]
    adj = nav["adj"]
    flat_nodes = [fmt_float(c) for v in nodes for c in v]
    node_lines = []
    for i in range(0, len(flat_nodes), 24):
        node_lines.append(", ".join(flat_nodes[i:i + 24]))
    adj_lines = []
    for i in range(0, len(adj), 12):
        adj_lines.append(", ".join(fmt_adj_row(row) for row in adj[i:i + 12]))
    nodes_code = ",\n\t\t\t\t".join(node_lines)
    adj_code = ",\n\t\t\t\t".join(adj_lines)
    map_token = nav.get("map")
    if map_token:
        action = (
            "\t\tGlobal.navNodes = Empty Array;\n"
            "\t\tGlobal.navAdj = Empty Array;\n"
            f"\t\tIf(Current Map == Map({map_token}));\n"
            f"\t\t\tGlobal.navNodes = Array(\n\t\t\t\t{nodes_code});\n"
            f"\t\t\tGlobal.navAdj = Array(\n\t\t\t\t{adj_code});\n"
            "\t\tEnd;"
        )
    else:
        action = (
            f"\t\tGlobal.navNodes = Array(\n\t\t\t\t{nodes_code});\n"
            f"\t\tGlobal.navAdj = Array(\n\t\t\t\t{adj_code});"
        )
    spawn_lines = [
        "\t\tGlobal.spawnPos = Array(Position Of(First Of(Spawn Points(Team(Team 1)))), Position Of(First Of(Spawn Points(Team(Team 2)))));\n",
        "\t\tIf(Count Of(Global.navNodes) > 0);\n",
    ]
    for idx in (0, 1):
        spawn_lines.extend([
            "\t\t\tGlobal.navSpawnNode = Count Of(Global.navNodes) / 3;\n",
            "\t\t\tGlobal.navNearIdx = 0;\n",
            "\t\t\tGlobal.navNearDist = 99999;\n",
            "\t\t\tFor Global Variable(navI, 0, Global.navSpawnNode, 1);\n",
            f"\t\t\t\tIf(Distance Between(Global.spawnPos[{idx}], "
            "Vector(Global.navNodes[Global.navI * 3], Global.navNodes[Global.navI * 3 + 1], "
            "Global.navNodes[Global.navI * 3 + 2])) < Global.navNearDist);\n",
            f"\t\t\t\t\tGlobal.navNearDist = Distance Between(Global.spawnPos[{idx}], "
            "Vector(Global.navNodes[Global.navI * 3], Global.navNodes[Global.navI * 3 + 1], "
            "Global.navNodes[Global.navI * 3 + 2]));\n",
            "\t\t\t\t\tGlobal.navNearIdx = Global.navI;\n",
            "\t\t\t\tEnd;\n",
            "\t\t\tEnd;\n",
            f"\t\t\tGlobal.spawnPos[{idx}] = Vector(Global.navNodes[Global.navNearIdx * 3], "
            "Global.navNodes[Global.navNearIdx * 3 + 1], Global.navNodes[Global.navNearIdx * 3 + 2]);\n",
        ])
    spawn_lines.append("\t\tEnd;")
    spawn_node = "".join(spawn_lines)
    return f"""rule("Human AI - Navmesh")
{{
\tevent
\t{{
\t\tOngoing - Global;
\t}}

\tconditions
\t{{
\t\tIs Game In Progress == True;
\t}}

\tactions
\t{{
{action}
{spawn_node}
\t}}
}}
"""


def _logic_call_at(text: str, i: int) -> str | None:
    """Return And or Or when text[i:] starts a call to it."""
    for name in ("And", "Or"):
        if text.startswith(name + "(", i):
            prev = text[i - 1] if i else ""
            if not (prev.isalnum() or prev == "_"):
                return name
    return None


def _scan_call(text: str, open_idx: int) -> tuple[int, list[str]]:
    """Return the closing parenthesis index and top-level argument strings."""
    depth = 0
    in_string = False
    start = open_idx + 1
    args = []
    for i in range(open_idx, len(text)):
        ch = text[i]
        if ch == '"':
            in_string = not in_string
        elif not in_string:
            if ch in "([":
                depth += 1
            elif ch in ")]":
                depth -= 1
                if depth == 0:
                    args.append(text[start:i].strip())
                    return i, args
            elif ch == "," and depth == 1:
                args.append(text[start:i].strip())
                start = i + 1
    raise ValueError("unbalanced parentheses in generated code")


def normalize_logic(code: str) -> str:
    """Workshop And() and Or() take two inputs. Nest calls with more inputs."""
    def fix(text: str) -> str:
        out = []
        i = 0
        while i < len(text):
            if text[i] == '"':
                j = text.find('"', i + 1)
                if j < 0:
                    j = len(text) - 1
                out.append(text[i:j + 1])
                i = j + 1
                continue
            name = _logic_call_at(text, i)
            if name is None:
                out.append(text[i])
                i += 1
                continue
            close_idx, raw_args = _scan_call(text, i + len(name))
            args = [fix(arg) for arg in raw_args]
            expr = args[0]
            for arg in args[1:]:
                expr = f"{name}({expr}, {arg})"
            out.append(expr if len(args) >= 2 else f"{name}({', '.join(args)})")
            i = close_idx + 1
        return "".join(out)
    return fix(code)


def logic_call_errors(code: str) -> list[str]:
    """List And()/Or() calls that do not have exactly two inputs."""
    problems = []
    in_string = False
    for i, ch in enumerate(code):
        if ch == '"':
            in_string = not in_string
        elif not in_string:
            name = _logic_call_at(code, i)
            if name is None:
                continue
            _, args = _scan_call(code, i + len(name))
            if len(args) != 2:
                line = code.count("\n", 0, i) + 1
                problems.append(f"{name}() with {len(args)} input(s) on line {line}")
    return problems


def generate(nav: dict | None = None, bots: int = TEAM_SIZES[0],
             debug_spawn: bool = False, debug_route: bool = False) -> str:
    sections = []
    if nav is not None:
        sections.append(build_settings(nav, bots))
    sections.append(build_variables())
    if nav is not None:
        sections.append(build_nav_rule(nav))
    sections.append(build_spawn_rule(bots, debug_spawn))
    sections.append(build_profiles_rule())
    sections.append(build_default_profile_rule())
    sections.append(build_difficulty_rule())
    core = build_core_rules(bots)
    if debug_route and nav is not None:
        core += "\n" + build_route_target_debug_rule(nav)
        core += "\n" + build_route_live_debug_rule(nav)
    sections.append(core)
    code = "\n".join(s if s.endswith("\n") else s + "\n" for s in sections)
    return normalize_logic(code)


# ---- Checks -----------------------------------------------------------------

WORKSHOP_ELEMENT_LIMIT = 20000
WORKSHOP_ELEMENT_WARN = 15000


def estimate_workshop_elements(code: str) -> int:
    """Rough Workshop element count: rules, statements, and nested values."""
    rules = code.count("rule(")
    statements = code.count(";")
    numbers = len(re.findall(r"(?<![A-Za-z0-9_])\d+(?:\.\d+)?", code))
    control = code.count("If(") + code.count("While(") + code.count("For ")
    values = max(0, code.count("(") - rules - control)
    return rules + statements + numbers * 2 + values * 2


# ---- Navmesh gap check ------------------------------------------------------

NAV_BRIDGE_MAX = 15.0   # meters: gaps up to this length are connected by --fix-nav
NAV_SUBMAP_MIN = 20     # parts with fewer nodes than this are flagged as isolated
SPAWN_DOOR_TEAMS = ("team1", "team2", "both")  # allowed spawn-door team labels
ROUTE_TARGET_MAX_DIST = 12.0  # meters: real objective/payload targets can sit near a sparse nav node
ROUTE_TARGET_MAX_Y_DIFF = 4.0  # meters: warn when a target may be on another floor
ROUTE_TARGET_KINDS = ("objective", "payload", "payload+objective", "none")
ROUTE_TARGET_FIELDS = ("objectiveTargets", "payloadRoute")
ROUTE_MODE_RULES = {
    "Escort": ("payload", ("payloadRoute",)),
    "Push": ("payload", ("payloadRoute",)),
    "Hybrid": ("payload+objective", ("objectiveTargets", "payloadRoute")),
    "Assault": ("objective", ("objectiveTargets",)),
    "Control": ("objective", ("objectiveTargets",)),
    "Clash": ("objective", ("objectiveTargets",)),
    "Capture the Flag": ("objective", ("objectiveTargets",)),
    "Team Deathmatch": ("none", ()),
}


def is_finite_xyz(pos) -> bool:
    return (isinstance(pos, (list, tuple)) and len(pos) == 3
            and not any(isinstance(v, bool) or not isinstance(v, (int, float))
                        or not math.isfinite(v) for v in pos))


def source_ref_problem(item, required=("name", "url", "date", "version")):
    """Return the first metadata problem for a source entry, or None."""
    if not isinstance(item, dict):
        return "must be an object"
    for name in required:
        value = item.get(name)
        if not isinstance(value, str) or not value.strip():
            return f"needs a non-empty {name}"
    url = item["url"]
    if not (url.startswith("https://") or url.startswith("http://")):
        return "url must start with https:// or http://"
    try:
        datetime.date.fromisoformat(item["date"])
    except ValueError:
        return "date must be YYYY-MM-DD"
    return None


def validate_navmesh_source(source):
    """Validate the source metadata for the navmesh nodes, edges, and doors."""
    if not isinstance(source, dict):
        return ["navmeshSource metadata is missing"]
    problem = source_ref_problem(source)
    return [f"navmeshSource {problem}"] if problem else []


def validate_route_targets(route_targets, mode: str):
    """Validate routeTargets metadata and return (errors, objective, payload, missing)."""
    errors = []
    raw_objective = []
    raw_payload = []
    missing_public = []
    if not isinstance(route_targets, dict):
        return ["routeTargets metadata is missing"], raw_objective, raw_payload, missing_public
    rules = ROUTE_MODE_RULES.get(mode)
    expected_kind, needed_fields = rules if rules else (None, ())
    kind = route_targets.get("kind")
    if kind not in ROUTE_TARGET_KINDS:
        errors.append(
            f"routeTargets kind {kind!r} is not objective, payload, payload+objective, or none")
    elif expected_kind is not None and kind != expected_kind:
        errors.append(
            f"routeTargets kind {kind!r} does not match {mode} (expected {expected_kind!r})")
    source = route_targets.get("source")
    if not isinstance(source, str) or not source.strip():
        errors.append("routeTargets source is missing or empty")
    parsed = {}
    for field in ROUTE_TARGET_FIELDS:
        targets = route_targets.get(field)
        if not isinstance(targets, list):
            errors.append(f"routeTargets {field} is not a list")
            parsed[field] = []
            continue
        parsed[field] = targets
        if targets and (kind == "none" or expected_kind == "none"):
            if expected_kind == "none":
                errors.append(f"routeTargets {field} must be empty for Team Deathmatch")
            else:
                errors.append(f"routeTargets {field} must be empty when kind is none")
        for i, pos in enumerate(targets):
            if not is_finite_xyz(pos):
                errors.append(
                    f"routeTargets {field} target {i} is not a finite [x, y, z] position")
    raw_objective = parsed["objectiveTargets"]
    raw_payload = parsed["payloadRoute"]
    missing_raw = route_targets.get("missingPublicSource", [])
    if (not isinstance(missing_raw, list)
            or any(not isinstance(item, str) or item not in ROUTE_TARGET_FIELDS
                   for item in missing_raw)):
        errors.append(
            "routeTargets missingPublicSource must be a list of "
            "objectiveTargets and/or payloadRoute")
    else:
        missing_public = list(missing_raw)
        if len(set(missing_public)) != len(missing_public):
            errors.append("routeTargets missingPublicSource has duplicate entries")
    if kind == "none" and missing_public:
        errors.append("routeTargets kind none must not use missingPublicSource")
    elif rules and missing_public:
        unused = [f for f in missing_public if f not in needed_fields]
        if unused:
            errors.append(
                "routeTargets missingPublicSource lists field(s) not used by "
                f"{mode}: " + ", ".join(unused))

    sources_raw = route_targets.get("sources")
    if not isinstance(sources_raw, list):
        errors.append("routeTargets sources is missing or not a list")
        sources_raw = []
    fields_with_targets = set()
    if raw_objective:
        fields_with_targets.add("objectiveTargets")
    if raw_payload:
        fields_with_targets.add("payloadRoute")
    fields_covered = set()
    for i, item in enumerate(sources_raw):
        problem = source_ref_problem(item, ("name", "url", "date", "version"))
        if problem:
            errors.append(f"routeTargets sources {i} {problem}")
            continue
        used_for = item.get("usedFor")
        if (not isinstance(used_for, list) or not used_for
                or any(not isinstance(f, str) or f not in ROUTE_TARGET_FIELDS
                       for f in used_for)):
            errors.append(
                f"routeTargets sources {i} usedFor must be a list of "
                "objectiveTargets and/or payloadRoute")
            continue
        if len(set(used_for)) != len(used_for):
            errors.append(f"routeTargets sources {i} usedFor has duplicate entries")
        if kind == "none":
            errors.append(f"routeTargets sources {i} must not be used for kind none")
        for field in used_for:
            if field not in fields_with_targets:
                errors.append(
                    f"routeTargets sources {i} usedFor lists {field}, but "
                    f"{field} has no targets")
            fields_covered.add(field)
    for field in ROUTE_TARGET_FIELDS:
        if field in fields_with_targets and field not in fields_covered:
            errors.append(
                f"routeTargets sources has no entry for {field}, but {field} "
                "has targets")

    checked_raw = route_targets.get("checkedSources")
    if not isinstance(checked_raw, list):
        errors.append("routeTargets checkedSources is missing or not a list")
        checked_raw = []
    for i, item in enumerate(checked_raw):
        problem = source_ref_problem(item, ("name", "url", "date", "version", "note"))
        if problem:
            errors.append(f"routeTargets checkedSources {i} {problem}")
    checked_on = route_targets.get("checkedOn")
    if missing_public:
        if not checked_raw:
            errors.append(
                "routeTargets checkedSources must list the sources checked "
                "for missing public data")
        if not isinstance(checked_on, str) or not checked_on.strip():
            errors.append("routeTargets checkedOn is missing or empty")
        else:
            try:
                datetime.date.fromisoformat(checked_on)
            except ValueError:
                errors.append("routeTargets checkedOn must be YYYY-MM-DD")
    else:
        if checked_raw:
            errors.append(
                "routeTargets checkedSources must be empty when "
                "missingPublicSource is empty")
        if checked_on:
            errors.append(
                "routeTargets checkedOn must not be set when "
                "missingPublicSource is empty")
    return errors, raw_objective, raw_payload, missing_public


def route_target_status(nav: dict) -> tuple[bool, list[str]]:
    """Return (partial, missing field names) from navmesh routeTargets."""
    meta = nav.get("routeTargets")
    if not isinstance(meta, dict):
        return False, []
    missing = meta.get("missingPublicSource")
    if not isinstance(missing, list):
        return False, []
    fields = [item for item in missing
              if isinstance(item, str) and item in ROUTE_TARGET_FIELDS]
    return bool(fields), fields




def nav_components(adj: list[list[int]]) -> list[list[int]]:
    n = len(adj)
    seen = [-1] * n
    comps = []
    for start in range(n):
        if seen[start] >= 0:
            continue
        cid = len(comps)
        stack = [start]
        seen[start] = cid
        comp = []
        while stack:
            u = stack.pop()
            comp.append(u)
            for v in adj[u]:
                if seen[v] < 0:
                    seen[v] = cid
                    stack.append(v)
        comps.append(comp)
    return comps


def nav_dijkstra(nodes, adj, start):
    """Return (distance, parent) from start over one connected part."""
    n = len(adj)
    dist = [math.inf] * n
    parent = [-1] * n
    dist[start] = 0.0
    heap = [(0.0, start)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for v in adj[u]:
            nd = d + math.dist(nodes[u], nodes[v])
            if nd < dist[v] - 1e-9:
                dist[v] = nd
                parent[v] = u
                heapq.heappush(heap, (nd, v))
    return dist, parent


def nav_farthest(nodes, adj, nodes_in_part, start):
    """Return the node farthest from start and its distance."""
    dist, _ = nav_dijkstra(nodes, adj, start)
    best = start
    for node_i in nodes_in_part:
        if dist[node_i] > dist[best]:
            best = node_i
    return best, dist[best]


def nav_nearest_gap(nodes, part_a, part_b):
    """Return (distance, node_a, node_b) for the nearest pair between parts."""
    best = (math.inf, None, None)
    for i in part_a:
        for j in part_b:
            d = math.dist(nodes[i], nodes[j])
            if d < best[0]:
                best = (d, i, j)
    return best


def audit_routes(key: str, nav: dict) -> tuple[list[str], list[str], str]:
    """Check Team 1 and Team 2 spawn doors reach each map's real route targets.

    Each navmesh stores a routeTargets object with ordered payloadRoute points
    and objectiveTargets points for the map mode. The points are real in-game
    objective and payload positions from public map/Workshop data, recorded in
    routeTargets.source. When no exact public source exists, the map lists the
    affected fields in routeTargets.missingPublicSource and does not invent
    target positions. Team Deathmatch has no objective or payload, so its
    kind is "none" and both target lists are empty. The audit resolves each
    target to its nearest nav node, checks the target distance and main graph
    part, checks the order of payload-route targets across graph parts, and
    checks that objective modes have targets in every main part (one part per
    Control sub-map).

    Spawn-door candidates are grouped by team label (team1, team2, or both).
    Team 1 and Team 2 are checked separately: each main part must have a
    candidate for both teams, and each team's candidates must reach every
    route target in their scope. For Control maps the scope is the target in
    the same sub-map part. For other maps the scope is every objective and
    payload target. A missing team group or a target that a team cannot reach
    fails the audit.
    """
    errors = []
    warnings = []
    try:
        nodes = nav["nodes"]
        adj = nav["adj"]
        if (not isinstance(nodes, list) or not isinstance(adj, list)
                or not nodes or len(nodes) != len(adj)):
            return ["route audit needs matching non-empty nodes and adj lists"], [], "invalid graph"
    except KeyError as exc:
        return [f"route audit missing graph field {exc}"], [], "invalid graph"

    mode = MAP_SETTINGS.get(key, ("", None, "Unknown"))[2]
    if mode == "Unknown":
        return [f"route audit has no mode for {key!r}"], [], "unknown mode"

    try:
        comps = nav_components(adj)
    except (TypeError, IndexError, KeyError) as exc:
        return [f"route audit cannot read graph: {exc}"], [], "invalid graph"
    if not comps:
        return ["route audit found no graph parts"], [], "no graph"

    comp_of = {}
    for ci, comp in enumerate(comps):
        for node_i in comp:
            comp_of[node_i] = ci

    if mode == "Control":
        main_parts = [ci for ci, comp in enumerate(comps)
                      if len(comp) >= NAV_SUBMAP_MIN]
        extra_parts = [ci for ci, comp in enumerate(comps)
                       if len(comp) < NAV_SUBMAP_MIN]
    else:
        main_ci = max(range(len(comps)), key=lambda ci: len(comps[ci]))
        main_parts = [main_ci]
        extra_parts = [ci for ci in range(len(comps)) if ci != main_ci]
    if not main_parts:
        errors.append("route audit found no main graph part")
    main_set = set(main_parts)

    route_kind = ("payload route" if mode in ("Escort", "Hybrid", "Push")
                  else "main objective route")

    # A non-Control map must be one connected route. Extra parts are gaps.
    if extra_parts:
        main_comp = comps[main_parts[0]]
        for ci in extra_parts:
            comp = comps[ci]
            gap, ni, nj = nav_nearest_gap(nodes, main_comp, comp)
            if mode == "Control":
                msg = (f"graph gap: disconnected Control sub-map fragment with "
                       f"{len(comp)} node(s), nearest main node {gap:.1f} m away")
            else:
                msg = (f"graph gap: {route_kind} has {len(comps)} parts; "
                       f"disconnected part with {len(comp)} node(s), nearest "
                       f"main node {gap:.1f} m away ({ni}-{nj})")
            # Small fragments with no spawn door stay warnings; any route gap
            # on a non-Control map is an error because the main route is split.
            if mode != "Control" or len(comp) >= NAV_SUBMAP_MIN:
                errors.append(msg)
            else:
                warnings.append(msg)

    # Parse spawn doors and their team labels; bad data is already reported
    # by validate_navmesh, but keep this audit usable on its own.
    raw_doors = nav.get("spawnDoors", [])
    doors = []
    if isinstance(raw_doors, list):
        for i, door in enumerate(raw_doors):
            if (isinstance(door, (list, tuple)) and len(door) in (4, 5)
                    and not isinstance(door[3], bool)
                    and isinstance(door[3], int)
                    and 0 <= door[3] < len(nodes)):
                label = door[4] if len(door) == 5 else "both"
                if label not in SPAWN_DOOR_TEAMS:
                    errors.append(
                        f"spawn door {i} has unknown team label {label!r}")
                else:
                    doors.append((i, door[3], label))
            else:
                errors.append(f"spawn door {i} is invalid and cannot be audited")
    if not doors:
        errors.append("route audit found no spawn door points")

    # Read the map-specific objective and payload route targets.
    meta_errors, raw_objective, raw_payload, missing_public = \
        validate_route_targets(nav.get("routeTargets"), mode)
    errors.extend(meta_errors)

    def resolve_targets(raw, name):
        resolved = []
        for idx, pos in enumerate(raw):
            if not is_finite_xyz(pos):
                continue  # reported by validate_route_targets
            node_i = min(range(len(nodes)),
                         key=lambda ni: math.dist(nodes[ni], pos))
            dist = math.dist(nodes[node_i], pos)
            # The closest node in 3-D can sit on an upper or lower level.
            # When that node is on another floor, prefer the closest node
            # on the target floor if one is within the distance limit.
            if abs(pos[1] - nodes[node_i][1]) > ROUTE_TARGET_MAX_Y_DIFF:
                floor_nodes = [
                    (math.dist(nodes[ni], pos), ni)
                    for ni in range(len(nodes))
                    if abs(pos[1] - nodes[ni][1]) <= ROUTE_TARGET_MAX_Y_DIFF
                    and comp_of.get(ni) in main_set
                    and math.dist(nodes[ni], pos) <= ROUTE_TARGET_MAX_DIST
                ]
                if floor_nodes:
                    dist, node_i = min(floor_nodes)
            if dist > ROUTE_TARGET_MAX_DIST:
                errors.append(
                    f"{name} target {idx} is {dist:.1f} m from the nearest nav "
                    f"node; max {ROUTE_TARGET_MAX_DIST:.0f} m")
                continue
            ci = comp_of.get(node_i)
            if ci not in main_set:
                errors.append(
                    f"{name} target {idx} near ({pos[0]:.1f}, {pos[1]:.1f}, "
                    f"{pos[2]:.1f}) is not in a main graph part")
                continue
            dy = abs(pos[1] - nodes[node_i][1])
            if dy > ROUTE_TARGET_MAX_Y_DIFF:
                direction = "above" if nodes[node_i][1] > pos[1] else "below"
                warnings.append(
                    f"{name} target {idx} nearest nav node {node_i} is "
                    f"{dy:.1f} m {direction} the target; no floor-level node "
                    f"within {ROUTE_TARGET_MAX_DIST:.0f} m; max "
                    f"{ROUTE_TARGET_MAX_Y_DIFF:.1f} m, check the floor")
            resolved.append((idx, node_i, ci, pos))
        return resolved

    objective_targets = resolve_targets(raw_objective, "objective")
    payload_targets = resolve_targets(raw_payload, "payload")

    is_tdm = mode == "Team Deathmatch"
    is_partial = bool(missing_public)
    rules = ROUTE_MODE_RULES.get(mode, (None, ()))
    needed_fields = rules[1]
    needs_payload = mode in ("Escort", "Hybrid", "Push")
    needs_objective = mode not in ("Escort", "Push", "Team Deathmatch")
    objective_complete = (
        bool(main_parts)
        and all(any(t[2] == ci for t in objective_targets) for ci in main_parts)
        if mode == "Control" else bool(objective_targets)
    )
    payload_complete = len(payload_targets) >= 2
    if not is_tdm:
        if (needs_payload and not payload_complete
                and "payloadRoute" not in missing_public):
            errors.append(
                f"{mode} route needs at least 2 payloadRoute targets")
        if (needs_objective and not objective_targets
                and "objectiveTargets" not in missing_public):
            errors.append(
                f"{mode} route needs at least 1 objectiveTargets target")
    if ("payloadRoute" in missing_public and "payloadRoute" in needed_fields
            and payload_complete):
        errors.append(
            "routeTargets missingPublicSource lists payloadRoute, but the "
            "route already has at least 2 valid payloadRoute targets")
    if ("objectiveTargets" in missing_public
            and "objectiveTargets" in needed_fields and objective_complete):
        errors.append(
            "routeTargets missingPublicSource lists objectiveTargets, but "
            "objectiveTargets already covers every required part")

    # The ordered payload route must stay in one graph part.
    for i in range(len(payload_targets) - 1):
        idx_a, _na, ci_a, _pa = payload_targets[i]
        idx_b, _nb, ci_b, _pb = payload_targets[i + 1]
        if ci_a != ci_b:
            errors.append(
                f"payload route target {idx_a} and target {idx_b} are in "
                f"different graph parts")

    # Control maps need one objective target for each sub-map part. Other
    # objective and payload targets must be in the main part (checked above).
    if mode == "Control" and "objectiveTargets" not in missing_public:
        for ci in main_parts:
            if not any(t[2] == ci for t in objective_targets):
                comp = comps[ci]
                p = nodes[comp[0]]
                errors.append(
                    f"Control sub-map part near ({p[0]:.1f}, {p[1]:.1f}, "
                    f"{p[2]:.1f}) has no objective target")

    team_titles = (("team1", "Team 1"), ("team2", "Team 2"))
    doors_by_part = {}
    for door_i, node_i, label in doors:
        ci = comp_of.get(node_i)
        doors_by_part.setdefault(ci, []).append((door_i, node_i, label))

    doors_ok = {label: 0 for label, _title in team_titles}
    team_totals = {
        label: sum(1 for _i, _n, team in doors if team in (label, "both"))
        for label, _title in team_titles
    }
    all_targets = objective_targets + payload_targets

    for ci, part_doors in doors_by_part.items():
        if ci not in main_set:
            comp = comps[ci]
            gap, ni, nj = nav_nearest_gap(nodes, comps[main_parts[0]], comp)
            for label, title in team_titles:
                idx_text = ", ".join(
                    str(i) for i, _n, team in part_doors
                    if team in (label, "both"))
                if idx_text:
                    errors.append(
                        f"{title} spawn door(s) {idx_text} cannot reach the "
                        f"{route_kind}: linked node(s) are in a disconnected "
                        f"part ({len(comp)} node(s), nearest main node "
                        f"{gap:.1f} m away)")
            continue
        part_nodes = set(comps[ci])
        if mode == "Control":
            scope_targets = [t for t in all_targets if t[2] == ci]
        else:
            scope_targets = all_targets
        for door_i, node_i, label in part_doors:
            if node_i not in part_nodes:
                errors.append(
                    f"spawn door {door_i} ({label}) is not in its graph part")
                continue
            if is_tdm or (is_partial and not scope_targets):
                for team_label, _title in team_titles:
                    if label in (team_label, "both"):
                        doors_ok[team_label] += 1
                continue
            if not scope_targets:
                errors.append(
                    f"spawn door {door_i} ({label}) has no route target in its part to check")
                continue
            missing = [t for t in scope_targets if t[2] != ci]
            if missing:
                for idx, _t_node, _t_ci, pos in missing:
                    errors.append(
                        f"spawn door {door_i} ({label}) cannot reach route "
                        f"target {idx} near ({pos[0]:.1f}, {pos[1]:.1f}, "
                        f"{pos[2]:.1f})")
            else:
                for team_label, _title in team_titles:
                    if label in (team_label, "both"):
                        doors_ok[team_label] += 1

    for ci in main_parts:
        p = nodes[comps[ci][0]]
        part_name = "Control sub-map" if mode == "Control" else "map"
        if ci not in doors_by_part:
            errors.append(
                f"{part_name} part near ({p[0]:.1f}, {p[1]:.1f}, {p[2]:.1f}) "
                f"has no spawn door point")
            continue
        part_doors = doors_by_part[ci]
        for label, title in team_titles:
            if not any(team in (label, "both") for _i, _n, team in part_doors):
                errors.append(
                    f"{part_name} part near ({p[0]:.1f}, {p[1]:.1f}, {p[2]:.1f}) "
                    f"has no {title} spawn door point")

    target_text = (f"{len(objective_targets)} objective target(s), "
                   f"{len(payload_targets)} payload target(s)")
    if missing_public:
        target_text += (", missing public source: "
                        + ", ".join(missing_public))
    if is_tdm:
        team_text = (f"Team 1 {doors_ok['team1']}/{team_totals['team1']}, "
                     f"Team 2 {doors_ok['team2']}/{team_totals['team2']} doors in main part")
    elif is_partial and not all_targets:
        team_text = (f"Team 1 {doors_ok['team1']}/{team_totals['team1']}, "
                     f"Team 2 {doors_ok['team2']}/{team_totals['team2']} doors in main part")
    else:
        team_text = (f"Team 1 {doors_ok['team1']}/{team_totals['team1']}, "
                     f"Team 2 {doors_ok['team2']}/{team_totals['team2']} reach route targets")
    if mode == "Control":
        summary = (f"{mode}: {len(comps)} parts, {len(nodes)} nodes, "
                   f"{len(doors)} doors, {target_text}, {team_text}")
    else:
        summary = (f"{mode}: {len(comps)} part(s), {len(nodes)} nodes, "
                   f"{len(doors)} doors, {target_text}, {team_text}")
    return errors, warnings, summary


def nav_gap_edges(nodes, adj, max_dist: float = NAV_BRIDGE_MAX):
    """Return (i, j, distance) edges that join disconnected parts within max_dist."""
    comps = nav_components(adj)
    if len(comps) <= 1:
        return []
    candidates = []
    for a in range(len(comps)):
        for b in range(a + 1, len(comps)):
            best = None
            for i in comps[a]:
                for j in comps[b]:
                    d = math.dist(nodes[i], nodes[j])
                    if d <= max_dist and (best is None or d < best[0]):
                        best = (d, i, j)
            if best is not None:
                candidates.append((best[0], best[1], best[2], a, b))
    candidates.sort(key=lambda x: x[0])
    parent = list(range(len(comps)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    edges = []
    for d, i, j, a, b in candidates:
        ra, rb = find(a), find(b)
        if ra == rb:
            continue
        parent[ra] = rb
        edges.append((i, j, d))
    return edges


def fix_navmeshes() -> list[tuple[str, list[tuple[int, int, float]]]]:
    """Connect nearby disconnected navmesh parts and rewrite changed JSON files."""
    fixed = []
    if not os.path.isdir(NAV_DIR):
        return fixed
    for fn in sorted(os.listdir(NAV_DIR)):
        if not fn.endswith(".json"):
            continue
        path = os.path.join(NAV_DIR, fn)
        with open(path, encoding="utf-8") as f:
            nav = json.load(f)
        nodes = nav.get("nodes")
        adj = nav.get("adj")
        if (not isinstance(nodes, list) or not isinstance(adj, list)
                or len(adj) != len(nodes)):
            continue
        try:
            edges = nav_gap_edges(nodes, adj)
        except (TypeError, ValueError, IndexError):
            continue
        if not edges:
            continue
        for i, j, _d in edges:
            if j not in adj[i]:
                adj[i].append(j)
            if i not in adj[j]:
                adj[j].append(i)
        nav["adj"] = adj
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(nav, f, separators=(",", ":"))
        fixed.append((nav.get("slug", fn[:-5]), edges))
    return fixed


def validate_navmesh(key: str, nav: dict, code: str) -> tuple[list[str], list[str]]:
    errors = []
    warnings = []

    nodes = nav.get("nodes")
    adj = nav.get("adj")
    if not isinstance(nodes, list) or not nodes:
        errors.append("navmesh has no nodes")
        nodes = []
    if not isinstance(adj, list):
        errors.append("navmesh has no adjacency list")
        adj = []
    if len(adj) != len(nodes):
        errors.append(f"node count {len(nodes)} does not match adjacency rows {len(adj)}")

    for i, pos in enumerate(nodes):
        if (not isinstance(pos, (list, tuple)) or len(pos) != 3
                or any(isinstance(v, bool) or not isinstance(v, (int, float))
                       or not math.isfinite(v) for v in pos)):
            errors.append(f"node {i} is not a finite [x, y, z] position")
            if len(errors) >= 20:
                break

    n = len(nodes)
    edge_count = 0
    bad_indexes = []
    dup_bad = []
    asym = []
    for i, row in enumerate(adj):
        if not isinstance(row, list):
            errors.append(f"adjacency row {i} is not a list")
            continue
        seen = set()
        for x in row:
            if isinstance(x, bool) or not isinstance(x, int):
                bad_indexes.append(f"{i}->{x!r}")
                continue
            if not (0 <= x < n):
                bad_indexes.append(f"{i}->{x}")
                continue
            if x == i:
                dup_bad.append(f"self {i}")
                continue
            if x in seen:
                dup_bad.append(f"dup {i}->{x}")
                continue
            seen.add(x)
            edge_count += 1
            if x < len(adj) and isinstance(adj[x], list) and i not in adj[x]:
                asym.append(f"{i}->{x}")
    if bad_indexes:
        errors.append("neighbor index out of range: " + ", ".join(bad_indexes[:5])
                      + (" ..." if len(bad_indexes) > 5 else ""))
    if dup_bad:
        errors.append("bad neighbor edge: " + ", ".join(dup_bad[:5])
                      + (" ..." if len(dup_bad) > 5 else ""))
    if asym:
        errors.append("asymmetric neighbor edge: " + ", ".join(asym[:5])
                      + (" ..." if len(asym) > 5 else ""))
    if edge_count == 0:
        errors.append("navmesh has no edges")
    if n and edge_count > n * (n - 1):
        errors.append(f"edge count {edge_count} exceeds maximum {n * (n - 1)}")

    graph_ok = (isinstance(adj, list) and len(adj) == n
                and not bad_indexes and not dup_bad and not asym)
    if graph_ok and edge_count > 0:
        gap_edges = nav_gap_edges(nodes, adj)
        if gap_edges:
            detail = ", ".join(f"{i}-{j} at {d:.1f} m" for i, j, d in gap_edges)
            errors.append(
                "nearby disconnected parts: " + detail
                + "; run python3 gen.py --fix-nav"
            )
        else:
            comps = nav_components(adj)
            if len(comps) > 1:
                for comp in comps:
                    if len(comp) >= NAV_SUBMAP_MIN:
                        continue
                    p = nodes[comp[0]]
                    warnings.append(
                        "isolated part with no route to the rest of the map: "
                        f"{len(comp)} node(s) near "
                        f"({p[0]:.1f}, {p[1]:.1f}, {p[2]:.1f})"
                    )

    doors = nav.get("spawnDoors")
    if not isinstance(doors, list) or not doors:
        errors.append("navmesh has no spawnDoors list")
    else:
        for i, door in enumerate(doors):
            if (not isinstance(door, (list, tuple)) or len(door) not in (4, 5)
                    or any(isinstance(v, bool) or not isinstance(v, (int, float))
                           or not math.isfinite(v) for v in door[:3])
                    or isinstance(door[3], bool) or not isinstance(door[3], int)):
                errors.append(
                    f"spawn door {i} is not a finite [x, y, z, node, team] entry")
                if len(errors) >= 30:
                    break
                continue
            if len(door) == 4:
                warnings.append(
                    f"spawn door {i} has no team label and is treated as both")
            elif door[4] not in SPAWN_DOOR_TEAMS:
                errors.append(
                    f"spawn door {i} team label {door[4]!r} is not team1, team2, or both")
            node_i = door[3]
            if not (0 <= node_i < n):
                errors.append(f"spawn door {i} links to node {node_i} out of range")
            elif n and math.dist(door[:3], nodes[node_i]) > 2.0:
                errors.append(
                    f"spawn door {i} is too far from linked node {node_i}")

    errors.extend(validate_navmesh_source(nav.get("navmeshSource")))

    if graph_ok and edge_count > 0:
        rerr, rwarn, _route_summary = audit_routes(key, nav)
        errors.extend(rerr)
        warnings.extend(rwarn)
    else:
        mode = MAP_SETTINGS.get(key, ("", None, "Unknown"))[2]
        rerr, *_ = validate_route_targets(nav.get("routeTargets"), mode)
        errors.extend(rerr)

    if key not in MAP_SETTINGS:
        errors.append(f"missing map settings entry for {key!r}")
    else:
        settings_map, _variant_id, _mode = MAP_SETTINGS[key]
        if nav.get("map") != settings_map:
            errors.append(
                f"navmesh map {nav.get('map')!r} does not match settings map {settings_map!r}")

    map_token = nav.get("map")
    if not isinstance(map_token, str) or not map_token.strip():
        errors.append("missing map name for the Current Map guard")
    else:
        guard = f"If(Current Map == Map({map_token}));"
        guard_at = code.find(guard)
        if guard_at < 0:
            errors.append(f"missing map guard: {guard}")
        else:
            nodes_at = code.find("Global.navNodes = Array(", guard_at)
            adj_at = code.find("Global.navAdj = Array(", nodes_at if nodes_at >= 0 else guard_at)
            end_at = code.find("\t\tEnd;", adj_at) if adj_at >= 0 else -1
            if nodes_at < 0 or adj_at < 0 or end_at < 0:
                errors.append(f"nav arrays are not inside the map guard for {map_token!r}")

    estimate = estimate_workshop_elements(code)
    if estimate >= WORKSHOP_ELEMENT_WARN:
        warnings.append(
            f"map script may be too large for the Workshop element limit "
            f"(about {estimate} estimated elements; warn at {WORKSHOP_ELEMENT_WARN}, "
            f"limit about {WORKSHOP_ELEMENT_LIMIT})"
        )
    return errors, warnings


def check(code: str, bots: int = TEAM_SIZES[0],
          nav: dict | None = None) -> list[str]:
    errors = []
    if not code.startswith("settings\n{"):
        errors.append("script must start with the settings block, with no leading comments")
    variables_at = code.find("\nvariables\n{")
    if variables_at < 0:
        errors.append("missing variables block after settings")
    settings = code[:variables_at] if variables_at >= 0 else ""
    guard = re.search(r"If\(Current Map == Map\(([^)]+)\)\);", code)
    guard_name = guard.group(1) if guard else None
    entry = None
    if nav is not None:
        slug = nav.get("slug", "")
        if slug not in MAP_SETTINGS:
            errors.append(f"no map settings entry for {slug!r}")
        else:
            entry = MAP_SETTINGS[slug]
            if nav.get("map") != entry[0]:
                errors.append(
                    f"navmesh map {nav.get('map')!r} does not match settings map {entry[0]!r}")
    if entry is None and guard_name:
        matches = [row for row in MAP_SETTINGS.values() if row[0] == guard_name]
        if len(matches) == 1:
            entry = matches[0]
    if guard and entry and guard_name != entry[0]:
        errors.append(f"map guard {guard_name!r} does not match settings map {entry[0]!r}")
    if entry is None:
        errors.append("missing map settings metadata for settings block")
    else:
        settings_map, variant_id, mode = entry
        map_line = f"{settings_map} {variant_id}" if variant_id else settings_map
        maps_match = re.search(
            r"\t\t\tenabled maps\n\t\t\t\{\n(.*?)\t\t\t\}\n", settings, re.S)
        if not maps_match:
            errors.append("settings must include an enabled maps block")
        else:
            lines = [line.strip() for line in maps_match.group(1).splitlines() if line.strip()]
            if lines != [map_line]:
                errors.append(
                    f"settings enabled maps must be exactly [{map_line!r}], got {lines!r}")
        if mode not in GAME_MODES:
            errors.append(f"unknown game mode {mode!r} for {slug!r}")
        if mode == "Skirmish":
            errors.append("Skirmish must not be used as the main mode")
        if not re.search(rf"\t\t{re.escape(mode)}\n\t\t\{{\n", settings):
            errors.append(f"settings must select the main mode {mode!r}")
    for line in (f"Max Team 1 Players: {bots}", f"Max Team 2 Players: {bots}",
                 "Game Mode Start: Immediately"):
        if line not in settings:
            errors.append(f"settings is missing {line!r}")
    if "//" in code:
        errors.append("unexpected // comment in generated code")
    for problem in logic_call_errors(code):
        errors.append(f"bad Workshop logic call: {problem}")
    for bad in ("Direction And Turn Rate", "Replace Existing Throttle", "Direction And Magnitude"):
        if bad in code:
            errors.append(f"bad Workshop enum spelling: {bad}")
    for marker in ("To World, Direction and Turn Rate);",
                   "Replace existing throttle, Direction and Magnitude);",
                   "Empty Array, Array(Event Player),"):
        if marker not in code:
            errors.append(f"missing Workshop syntax marker: {marker}")
    slot_expr = slot_offset(bots)
    ti = "Player Variable(Event Player, teamIdx)"
    if len(HEROES) != len(ALL_HEROES):
        errors.append(f"HEROES has {len(HEROES)} rows, ALL_HEROES has {len(ALL_HEROES)}")
    for i, (p, h) in enumerate(zip(HEROES, ALL_HEROES)):
        if p[0] != h:
            errors.append(f"row {i}: profile hero {p[0]!r} does not match All Heroes {h!r}")
    if not (1 <= bots <= 6):
        errors.append(f"team size must be 1..6, got {bots}")
    if bots > len(ROLE_PLAN):
        errors.append(f"ROLE_PLAN needs {bots} entries, has {len(ROLE_PLAN)}")
    team1_bots = max(0, bots - 1)
    team1_creates = code.count("Create Dummy Bot(Global.spawnHero, Team(Team 1),")
    team2_creates = code.count("Create Dummy Bot(Global.spawnHero, Team(Team 2),")
    if (team1_creates, team2_creates) != (team1_bots, bots):
        errors.append(
            f"spawn rule must create {team1_bots} Team 1 bots and {bots} Team 2 bots, "
            f"found {team1_creates} and {team2_creates}")
    if code.count("Create Dummy Bot(") != team1_bots + bots:
        errors.append(
            f"spawn rule must create {team1_bots + bots} dummy bots, "
            f"found {code.count('Create Dummy Bot(')}")
    for marker in ('rule("Human AI - Spawn exit")',
                   "Is In Spawn Room(Event Player) == True;",
                   "Is In Spawn Room(Event Player) == False;",
                   "Global.spawnPos[0] = Vector(Global.navNodes[Global.navNearIdx * 3]",
                   "Global.spawnPos[1] = Vector(Global.navNodes[Global.navNearIdx * 3]",
                   "For Player Variable(Event Player, navI, 0, Count Of(Global.navNodes) / 3, 1);",
                   "Distance Between(Position Of(Event Player), Event Player.navNode)",
                   "Event Player.spawnExitPos = Player Variable(Event Player, navNode);",
                   "Event Player.navHopPos = Position Of(Event Player);",
                   "Event Player.spawnStall = Player Variable(Event Player, spawnStall) + 1;",
                   "Player Variable(Event Player, spawnStall) == 5",
                   "Player Variable(Event Player, spawnStall) >= 10",
                   "Teleport(Event Player, Global.spawnPos[Player Variable(Event Player, teamIdx)]);",
                   "Horizontal Angle From Direction(Player Variable(Event Player, spawnDir)) + 90 * Player Variable(Event Player, strafeDir)",
                   "Event Player.navDest = Global.spawnPos[Player Variable(Event Player, teamIdx)];",
                   "Event Player.navDest = Player Variable(Event Player, spawnExitPos);",
                   "For Player Variable(Event Player, navI, 0, 16, 1);",
                   "Event Player.candDir = Direction From Angles(Player Variable(Event Player, navI) * 22.5, 0);",
                   "Event Player.peekPos = Ray Cast Hit Position(Position Of(Event Player) + Player Variable(Event Player, candDir) * 3 + Up * 2",
                   "If(Distance Between(Player Variable(Event Player, peekPos), Position Of(Event Player) + Player Variable(Event Player, candDir) * 3) > 3);",
                   "Dot Product(Player Variable(Event Player, candDir), Player Variable(Event Player, navNode)) >= -0.2",
                   "Event Player.spawnDir = Player Variable(Event Player, candDir);",
                   "Event Player.desiredDir = Player Variable(Event Player, spawnDir);",
                   "Create Dummy Bot(Global.spawnHero, Team(Team 1), -1, Random Value In Array(Spawn Points(Team(Team 1))), Up - Up);",
                   "Create Dummy Bot(Global.spawnHero, Team(Team 2), -1, Random Value In Array(Spawn Points(Team(Team 2))), Up - Up);"):
        if marker not in code:
            errors.append(f"missing spawn marker: {marker}")
    spawn_at = code.find('rule("Human AI - Spawn exit")')
    nav_at = code.find('rule("Human AI - Nav path")')
    if not (0 <= spawn_at < nav_at):
        errors.append("Spawn exit rule must come before Nav path")
    else:
        spawn_block = code[spawn_at:nav_at]
        loop_at = spawn_block.find("For Player Variable(Event Player, navI, 0, Count Of(Global.navNodes) / 3, 1);")
        loop_end = spawn_block.find("\t\tEnd;", loop_at) if loop_at >= 0 else -1
        if loop_at < 0 or loop_end < 0:
            errors.append("Spawn exit must find the nearest node by distance")
        elif "Ray Cast Hit Position" in spawn_block[loop_at:loop_end]:
            errors.append("Spawn exit must not ray cast every nav node")
    if not re.search(r"\t\tIf\(Distance Between\(Event Player\.candDir, ", code):
        errors.append("ledge ray must check the no-hit end position")
    if "If(Event Player.peekPos != (Up - Up));" in code:
        errors.append("peek ray must check the no-hit end position")
    if "Event Player.teamIdx = If-Then-Else(Team Of(Event Player) == Team(Team 2), 1, 0);" not in code:
        errors.append("missing teamIdx assignment")
    plan = spawn_role_plan(bots)
    pools = hero_pools()
    for role in (1, 2, 3):
        if plan.count(role) > len(pools[role]):
            errors.append(f"role plan needs {plan.count(role)} heroes of role {role}"
                          f" but only {len(pools[role])} exist")
    if len(BOT_DIFFICULTY) < bots:
        errors.append(f"BOT_DIFFICULTY needs {bots} entries, has {len(BOT_DIFFICULTY)}")
    for name in BOT_DIFFICULTY:
        if name not in DIFFICULTY_PRESETS:
            errors.append(f"unknown difficulty {name!r} in BOT_DIFFICULTY")
    for marker in ("rule(\"Human AI - Difficulty\")",
                   "Event Player.reactionDelay = Global.diffReaction[",
                   "Event Player.fovHalf = Global.diffFov[",
                   "Player Variable(Event Player, aimError) * Global.diffAim["):
        if marker not in code:
            errors.append(f"missing difficulty marker: {marker}")
    if code.count("{") != code.count("}"):
        errors.append("brace mismatch in generated code")
    if code.count("(") != code.count(")"):
        errors.append("paren mismatch in generated code")
    if 'rule("Human AI - Profiles")' not in code:
        errors.append("missing merged Profiles rule")
    for h in ALL_HEROES:
        if f"== Hero({h})" not in code:
            errors.append(f"missing profile branch for {h}")
    if code.count("Event Player.profileSet = 1;") < len(HEROES) + 1:
        errors.append("each profile rule must set profileSet")
    for h in ALL_HEROES:
        if h not in ABILITIES:
            errors.append(f"missing ability policy for {h}")
    for h, (m1, m2, mu) in ABILITIES.items():
        for m in (m1, m2, mu):
            if m not in MODES:
                errors.append(f"unknown ability mode {m!r} for {h}")
    for h, chk in ULT_CHECKS.items():
        if h not in ALL_HEROES:
            errors.append(f"ult check hero not in roster: {h}")
        if not (0 <= chk.get("min_hp", 0) <= 1):
            errors.append(f"bad ult min_hp for {h}")
        if chk.get("min_enemies", 1) < 0:
            errors.append(f"bad ult min_enemies for {h}")
    for h, (b, hold, rng) in SHIELDS.items():
        if h not in ALL_HEROES:
            errors.append(f"shield hero not in roster: {h}")
        if hold not in (0, 1):
            errors.append(f"shield hold must be 0 or 1 for {h}")
    for h, (mode, rng) in SECONDARY.items():
        if h not in ALL_HEROES:
            errors.append(f"secondary hero not in roster: {h}")
        if mode not in SECONDARY_MODES:
            errors.append(f"unknown secondary mode {mode!r} for {h}")
        if h in SHIELDS:
            errors.append(f"hero has both shield and secondary policy: {h}")
    for h, b in ATTACK_BUTTON.items():
        if h not in ALL_HEROES:
            errors.append(f"attack button hero not in roster: {h}")
        if b not in ("Primary Fire", "Secondary Fire"):
            errors.append(f"bad attack button {b!r} for {h}")
        if h in SECONDARY or h in SHIELDS:
            errors.append(f"attack button hero also has secondary/shield policy: {h}")
    for marker in ("Payload Position", "Game Mode(Hybrid)",
                   "Is Objective Complete(0) == False",
                   "Global.goalPos = Objective Position(0);",
                   "Game Mode(Flashpoint)", "Game Mode(Clash)", "Global.goalPos"):
        if marker not in code:
            errors.append(f"missing mode-aware goal marker: {marker}")
    hybrid_at = code.find("If(Current Game Mode == Game Mode(Hybrid));")
    payload_at = code.find("Else If(Payload Position != (Up - Up));")
    if not (0 <= hybrid_at < payload_at):
        errors.append("Hybrid must check the capture point before the payload")
    hybrid_end = code.find("Else If(Or(Current Game Mode == Game Mode(Flashpoint)", hybrid_at)
    if "Objective Position(Objective Index)" in code[hybrid_at:hybrid_end]:
        errors.append("Hybrid must not fall back to another objective index")
    for marker in ("Event Player.retreating = 1;",
                   "Event Player.retreating = 0;"):
        if marker not in code:
            errors.append(f"missing retreat marker: {marker}")
    for marker in ("Global.allyCount[0] = Count Of(All Living Players(Team(Team 1)));",
                   "Global.enemyCount[0] = Count Of(All Living Players(Opposite Team Of(Team(Team 1))));",
                   "Global.allyCount[1] = Count Of(All Living Players(Team(Team 2)));",
                   "Global.enemyCount[1] = Count Of(All Living Players(Opposite Team Of(Team(Team 2))));",
                   "Event Player.outnumbered = 1;",
                   f"Event Player.desiredDir = Direction Towards(Event Player, Global.spawnPos[{ti}]);"):
        if marker not in code:
            errors.append(f"missing outnumbered marker: {marker}")
    for marker in ("Event Player.healTarget = First Of(Sorted Array(Filtered Array(All Living Players(Team Of(Event Player)), Current Array Element != Event Player), Normalized Health(Current Array Element)));",
                   "Event Player.healVisible = First Of(Sorted Array(Filtered Array(All Living Players(Team Of(Event Player)), And(Current Array Element != Event Player, Is In Line of Sight(Event Player, Current Array Element, Barriers Do Not Block LOS) == True) == True), Normalized Health(Current Array Element)));",
                   "Player Variable(Event Player, healVisible)",
                   "Or(Distance Between(Event Player, Player Variable(Event Player, healTarget)) > 8, Is In Line of Sight(Event Player, Player Variable(Event Player, healTarget), Barriers Do Not Block LOS) == False) == True",
                   "Event Player.peekPos = Ray Cast Hit Position(",
                   "Cross Product(Ray Cast Hit Normal(Position Of(Event Player) + Up * 2"):
        if marker not in code:
            errors.append(f"missing heal target marker: {marker}")
    for marker in ("Is Firing Primary(Current Array Element)",
                   "Is Firing Secondary(Current Array Element)",
                   "Angle Between Vectors(Facing Direction Of(Current Array Element), Direction Towards(Current Array Element, Event Player))"):
        if marker not in code:
            errors.append(f"missing target threat marker: {marker}")
    for marker in ("Event Player.candDir = Ray Cast Hit Position(Position Of(Event Player) + Direction From Angles(Horizontal Angle From Direction(Player Variable(Event Player, moveDir)), 0) * 2 + Up",
                   "Empty Array, Array(Event Player), False)",
                   "Event Player.ledgeStop = 0;",
                   "Event Player.ledgeStop = 1;",
                   "Event Player.throttleMag = 0;",
                   "If(Player Variable(Event Player, ledgeStop) == 0);",
                   "Player Variable(Event Player, a1Mode) == 2, Player Variable(Event Player, ability1Range) > 0",
                   "Player Variable(Event Player, a2Mode) == 2, Player Variable(Event Player, ability2Range) > 0"):
        if marker not in code:
            errors.append(f"missing ledge/stuck marker: {marker}")
    for marker in (f"Global.teamFocus[0] = First Of(Sorted Array(All Living Players(Opposite Team Of(Team(Team 1))), Distance Between(Current Array Element, Global.frontPos[0]) + Normalized Health(Current Array Element) * {num(HEALTH_WEIGHT)}));",
                   f"Global.teamFocus[1] = First Of(Sorted Array(All Living Players(Opposite Team Of(Team(Team 2))), Distance Between(Current Array Element, Global.frontPos[1]) + Normalized Health(Current Array Element) * {num(HEALTH_WEIGHT)}));",
                   normalize_logic(f"And(Global.teamFocus[{ti}] != Null, Is Alive(Global.teamFocus[{ti}]) == True, Is In Line of Sight(Event Player, Global.teamFocus[{ti}], Barriers Do Not Block LOS) == True)"),
                   f"Event Player.nextTarget = Global.teamFocus[{ti}];"):
        if marker not in code:
            errors.append(f"missing team focus marker: {marker}")
    for marker in ('rule("Human AI - Movement toggle")',
                   f"Player Variable(Event Player, a1Mode) == {TOGGLE_MODE};",
                   f"Player Variable(Event Player, a1Mode) != {TOGGLE_MODE};",
                   "Player Variable(Event Player, toggleOn) == 0",
                   "Event Player.toggleOn = 1;",
                   "Event Player.toggleOn = 0;",
                   "Press Button(Event Player, Button(Ability 1));"):
        if marker not in code:
            errors.append(f"missing movement toggle marker: {marker}")
    if "Event Player.ultEnemies = Count Of(Filtered Array(" not in code:
        errors.append("Ultimate must wait for a fight")
    for marker in ("Event Player.ultTargets = Count Of(Filtered Array(",
                   "Normalized Health(Event Player) > Player Variable(Event Player, ultMinHp)",
                   "Player Variable(Event Player, ultTargets) >= Player Variable(Event Player, ultMinEnemies)"):
        if marker not in code:
            errors.append(f"missing ultimate check marker: {marker}")
    if "Event Player.supportAlly = First Of(Sorted Array(" not in code:
        errors.append("Retreat must seek a support ally")
    for marker in ("Event Player.lastSeen = Position Of(Player Variable(Event Player, target));",
                   "Event Player.navDest = Player Variable(Event Player, lastSeen);",
                   "Event Player.desiredDir = Direction Towards(Event Player, Player Variable(Event Player, lastSeen));"):
        if marker not in code:
            errors.append(f"missing last-seen enemy marker: {marker}")
    for marker in ("Event Player.lookTarget = First Of(Sorted Array(",
                   "Is In Line of Sight(Event Player, Current Array Element, Barriers Do Not Block LOS) == True) == True), Distance Between(Event Player, Current Array Element)));",
                   "Else If(Player Variable(Event Player, lookTarget) != Null);",
                   "Horizontal Angle From Direction(Player Variable(Event Player, moveDir)) + "):
        if marker not in code:
            errors.append(f"missing look-around marker: {marker}")
    for marker in ("rule(\"Human AI - Damage reaction\")",
                   "Player Took Damage;",
                   "Event Player.hurtBy = Attacker;",
                   "Event Player.hurtAlly = First Of(Sorted Array(Filtered Array(All Living Players(Team Of(Event Player)),",
                   "Event Player.hurtEnemy = Player Variable(Player Variable(Event Player, hurtAlly), hurtBy);",
                   "Or(Player Variable(Event Player, role) != 1, Distance Between(Event Player, Player Variable(Event Player, hurtBy)) <= Player Variable(Event Player, maxRange)) == True",
                   "If(And(Player Variable(Event Player, hurtEnemy) != Null, Or(Player Variable(Event Player, target) == Null, And(Is In Line of Sight(Event Player, Player Variable(Event Player, hurtEnemy), Barriers Do Not Block LOS) == True, Distance Between(Event Player, Player Variable(Event Player, hurtEnemy)) <= Player Variable(Event Player, maxRange)) == True) == True) == True);"):
        if marker not in code:
            errors.append(f"missing damage reaction marker: {marker}")
    for mode_var in ("a1Mode", "a2Mode"):
        marker = normalize_logic(
            f"And(Player Variable(Event Player, retreating) == 1, "
            f"Player Variable(Event Player, target) != Null, "
            f"Or(Player Variable(Event Player, {mode_var}) == 2, "
            f"Player Variable(Event Player, {mode_var}) == 3, "
            f"Player Variable(Event Player, {mode_var}) == 4) == True)")
        if marker not in code:
            errors.append(f"Retreat must use escape abilities ({mode_var})")
    if code.count("Event Player.navDest = Global.goalPos;") != 1:
        errors.append("Nav path must start from Global.goalPos")
    if code.count("Event Player.goal = Global.goalPos;") != 1:
        errors.append("Move must start from Global.goalPos")
    for marker in (LEASH_TARGET, LEASH_LASTSEEN):
        if marker not in code:
            errors.append(f"missing objective leash marker: {marker}")
    for marker in ("Global.spawnPos = Array(Position Of(First Of(Spawn Points(Team(Team 1)))), Position Of(First Of(Spawn Points(Team(Team 2)))));",
                   "Global.frontTank[0] = First Of(Sorted Array(",
                   "Global.frontTank[1] = First Of(Sorted Array(",
                   f"Event Player.goal = Global.frontPos[{ti}] + Global.backDir[{ti}] * Player Variable(Event Player, maxRange) + {slot_expr};",
                   f"Event Player.goal = Global.frontPos[{ti}] + Global.backDir[{ti}] * {num(SUPPORT_STANDOFF)} + {slot_expr};",
                   f"Event Player.navDest = Global.frontPos[{ti}] + Global.backDir[{ti}] * Player Variable(Event Player, maxRange) + {slot_expr};",
                   f"Event Player.navDest = Global.frontPos[{ti}] + Global.backDir[{ti}] * {num(SUPPORT_STANDOFF)} + {slot_expr};",
                   "Event Player.slot = Player Variable(Event Player, difficultyIdx);"):
        if marker not in code:
            errors.append(f"missing role position marker: {marker}")
    # Rule blocks must be balanced.
    if code.count("rule(") != code.count('rule("'):
        errors.append("malformed rule() lines")
    if code.count("\tevent\n") != code.count("rule("):
        errors.append("each rule must have exactly one event block")
    if 'rule("Human AI - Debug route targets")' in code:
        if ("Route check: no stored route targets" not in code
                and "nearest node {2} at {3} | distance {4} m" not in code):
            errors.append("missing route target debug marker")
    if 'rule("Human AI - Debug route live")' in code:
        for marker in (
                "Check you: {0} | nearest node {1} at {2} | distance {3} m",
                "Spawn T1: live {0} | nearest node {1} | d {2} m",
                "Spawn T2: live {0} | nearest node {1} | d {2} m",
                "For Player Variable(Event Player, navI, 0, Count Of(Global.navNodes) / 3, 1);",
                "Event Player.navNearIdx = Event Player.navI;"):
            if marker not in code:
                errors.append(f"missing route live debug marker: {marker}")

    return errors


def validate_outputs(navs: dict | None = None) -> dict:
    """Validate every 5v5 and 6v6 map script and return a JSON-safe report."""
    if navs is None:
        navs = load_navmeshes()
    report = {
        "element_warn": WORKSHOP_ELEMENT_WARN,
        "element_limit": WORKSHOP_ELEMENT_LIMIT,
        "map_settings_source": MAP_SETTINGS_SOURCE,
        "valid": True,
        "maps": {},
    }
    all_errors = []
    all_warnings = []
    partial_maps = []
    for key, nav in navs.items():
        partial, missing_fields = route_target_status(nav)
        nav_source = nav.get("navmeshSource")
        nav_source = nav_source if isinstance(nav_source, dict) else {}
        entry = {"label": nav.get("map") or nav.get("name") or key,
                 "route_data": {"partial": partial,
                                "missing_public_source": missing_fields},
                 "navmesh_source": {
                     "date": nav_source.get("date"),
                     "version": nav_source.get("version"),
                     "url": nav_source.get("url"),
                 },
                 "team_sizes": {}}
        if partial:
            partial_maps.append(key)
        for bots in TEAM_SIZES:
            code = generate(nav, bots)
            nerr, nwarn = validate_navmesh(key, nav, code)
            errs = list(dict.fromkeys(list(nerr) + check(code, bots, nav)))
            warns = list(dict.fromkeys(list(nwarn)))
            size = str(bots)
            entry["team_sizes"][size] = {
                "valid": not errs,
                "elements": estimate_workshop_elements(code),
                "errors": errs,
                "warnings": warns,
            }
            if errs:
                report["valid"] = False
                all_errors.extend(f"{key} ({bots}v{bots}): {e}" for e in errs)
            all_warnings.extend(f"{key} ({bots}v{bots}): {w}" for w in warns)
        report["maps"][key] = entry
    report["partial_maps"] = partial_maps
    report["errors"] = all_errors
    report["warnings"] = all_warnings
    return report


def load_validation(path: str | None = None) -> dict | None:
    """Read dist/validation.json and return it when it has a maps object."""
    if path is None:
        path = os.path.join(OUT_DIR, "validation.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("maps"), dict):
        return None
    return data


def load_source_status(path: str | None = None) -> dict | None:
    """Read dist/source_status.json and return it when it has a maps object."""
    if path is None:
        path = os.path.join(OUT_DIR, "source_status.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None
    if (not isinstance(data, dict) or not isinstance(data.get("maps"), dict)
            or not isinstance(data.get("summary"), dict)):
        return None
    return data

def write_output(path: str, code: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(code)


def output_paths(bots: int) -> tuple[str, str]:
    """Return (main script path, maps folder) for a standard team size."""
    if bots == 5:
        return OUT_FILE, MAPS_DIR
    sub = os.path.join(OUT_DIR, f"{bots}v{bots}")
    return os.path.join(sub, "human_ai.txt"), os.path.join(sub, "maps")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--map", default=None,
                    help="navmesh slug for the main scripts (default: KINGSROW)")
    ap.add_argument("--team-size", type=int, choices=TEAM_SIZES, default=None,
                    help="build only this standard team size (default: both 5v5 and 6v6)")
    ap.add_argument("--no-maps", action="store_true",
                    help="write only the main scripts, not the map scripts")
    ap.add_argument("--fix-nav", action="store_true",
                    help="connect nearby disconnected navmesh parts in navmeshes/*.json")
    ap.add_argument("--audit-routes", action="store_true",
                    help="check every map's team spawn doors reach the main objective/payload route")
    ap.add_argument("--debug-spawn", action="store_true",
                    help="add spawn debug messages (use with --output)")
    ap.add_argument("--debug-route", action="store_true",
                    help="add route target, spawn door, and nearest node debug check (use with --output)")
    ap.add_argument("--output", default=None,
                    help="write one generated script to this path instead of dist/")
    args = ap.parse_args()

    if args.fix_nav:
        fixed = fix_navmeshes()
        for slug, edges in fixed:
            desc = ", ".join(f"{i}-{j} ({d:.1f} m)" for i, j, d in edges)
            print(f"Navmesh {slug}: added edge(s) {desc}")
        if not fixed:
            print("Navmesh fix: no nearby gaps found")

    os.makedirs(OUT_DIR, exist_ok=True)
    navs = load_navmeshes()
    default_key = args.map or DEFAULT_MAP
    if default_key not in navs:
        print(f"Navmesh not found: {default_key}")
        print("Available:", ", ".join(sorted(navs)))
        return 1

    if args.audit_routes:
        audit_errors = []
        audit_warnings = []
        total_doors = 0
        partial_maps = 0
        for key, nav in navs.items():
            rerr, rwarn, summary = audit_routes(key, nav)
            doors = nav.get("spawnDoors") if isinstance(nav.get("spawnDoors"), list) else []
            total_doors += len(doors)
            partial, _missing = route_target_status(nav)
            if rerr:
                status = "FAIL"
            elif partial:
                status = "PARTIAL"
                partial_maps += 1
            else:
                status = "OK"
            print(f"{key}: {summary} [{status}]")
            for w in rwarn:
                print(f"  warning: {w}")
                audit_warnings.append(f"{key}: {w}")
            for e in rerr:
                print(f"  error: {e}")
                audit_errors.append(f"{key}: {e}")
        if audit_errors:
            print(f"ROUTE AUDIT FAILED: {len(audit_errors)} error(s), "
                  f"{total_doors} door points checked")
            return 1
        if audit_warnings:
            print(f"ROUTE AUDIT OK WITH WARNINGS: {len(audit_warnings)} warning(s), "
                  f"{len(navs)} maps, {total_doors} door points")
        else:
            partial_text = (f", {partial_maps} map(s) partial (missing exact "
                            f"public source)") if partial_maps else ""
            print(f"ROUTE AUDIT OK: {len(navs)} maps, {total_doors} door points, "
                  f"no graph gaps{partial_text}")
        return 0

    if (args.debug_spawn or args.debug_route) and not args.output:
        ap.error("--debug-spawn and --debug-route need --output PATH")
    if args.output:
        if args.team_size is None:
            ap.error("--output needs --team-size 5 or 6")
        bots = args.team_size
        code = generate(navs[default_key], bots, args.debug_spawn,
                        args.debug_route)
        write_output(args.output, code)
        print(f"Wrote {args.output} (mode: {bots}v{bots}, map: {default_key}, "
              f"debug_spawn: {args.debug_spawn}, "
              f"debug_route: {args.debug_route})")
        if args.check:
            errs = check(code, bots, navs[default_key])
            if errs:
                print("CHECK FAILED:")
                for e in errs:
                    print("  -", e)
                return 1
            print("CHECK OK")
        return 0

    sizes = (args.team_size,) if args.team_size else TEAM_SIZES
    report = validate_outputs(navs) if args.check else None
    errors = list(report["errors"]) if report else []
    warnings = list(report["warnings"]) if report else []
    for bots in sizes:
        out_file, maps_dir = output_paths(bots)
        code = generate(navs[default_key], bots)
        write_output(out_file, code)
        print(f"Wrote {out_file} (mode: {bots}v{bots}, map: {default_key}, "
              f"{len(navs[default_key]['nodes'])} nodes)")
        print(f"  rules: {code.count('rule(' + chr(34))}")
        print(f"  profile rows: {len(HEROES)}")
        print(f"  characters: {len(code)}")
        print(f"  lines: {code.count(chr(10))}")

        if not args.no_maps:
            for key, nav in navs.items():
                path = os.path.join(maps_dir, key + ".txt")
                mcode = generate(nav, bots)
                write_output(path, mcode)
            print(f"Wrote {len(navs)} map scripts for {bots}v{bots} in {maps_dir}")

    if args.check:
        if warnings:
            print("WARNINGS:")
            for w in warnings:
                print("  - " + w)
        write_output(os.path.join(OUT_DIR, "validation.json"),
                     json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        print(f"Wrote {os.path.join(OUT_DIR, 'validation.json')} "
              f"({len(report['maps'])} maps, valid={report['valid']})")
        if errors:
            print("CHECK FAILED:")
            for e in errors:
                print("  -", e)
            return 1
        print("CHECK OK")
    return 0



if __name__ == "__main__":
    sys.exit(main())
