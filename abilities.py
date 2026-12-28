"""Per-hero ability policies for the Overwatch 2 Workshop bot script.

Each hero maps to (Ability 1 mode, Ability 2 mode, Ultimate mode).
Modes:
    "off"         never press this button
    "attack"      press at a visible enemy inside the ability range
    "mobility"    press to close distance: enemy in sight, farther than the
                  hero's max range, inside the ability range
    "barrier"     press only when hurt (health below 95%) and an enemy is
                  in sight inside the ability range
    "self"        press only when health is below 60% (escape or self-heal)
    "ally"        aim at the most injured visible ally below 75% health,
                  then press
    "ally_first"  like "ally" when an ally needs healing; otherwise attack
    "area"        press when the bot is hurt or a nearby ally needs healing
    "pylon"       special Illari Healing Pylon placement rule (wall near ally)
    "toggle"      press once to turn a movement toggle on while the bot walks
                  to a goal farther than the ability range with no target, and
                  once to turn it off in a fight or near the goal. The bot
                  tracks the assumed state in toggleOn and uses the default
                  Toggle input for the hero option.

SHIELDS maps a hero to (button, hold, range):
    button  Workshop button name ("Secondary Fire", ...)
    hold    1 = hold the button while hurt; 0 = press once when hurt
    range   enemy distance in meters for the reaction

The bot presses Ability 1/2 only when the range in profiles.py is above 0,
so the range also sets the maximum useful distance for ally and mobility use.

SECONDARY maps a hero to (mode, range) for a combat ability on Secondary Fire:
    "press"  press on cooldown when a visible enemy is inside the range
    "hold"   hold while a visible enemy is inside the range, or while healing
             an injured ally inside heal range (Doctrine Infuse)

ULT_CHECKS maps selected heroes to extra ultimate requirements:
    min_hp       own health fraction must be above this to press the ultimate
    min_enemies  visible enemies inside ultimate range needed before pressing
                 (default 1 for attack, barrier, and area ultimate modes)
"""

MODES = {
    "off": 0,
    "attack": 1,
    "mobility": 2,
    "barrier": 3,
    "self": 4,
    "ally": 5,
    "ally_first": 6,
    "area": 7,
    "pylon": 8,
    "toggle": 9,
}

ABILITIES = {
    "Reaper":       ("self",       "off",        "attack"),
    "Tracer":       ("mobility",   "self",       "attack"),
    "Mercy":        ("ally",       "off",        "area"),
    "Hanzo":        ("attack",     "attack",     "attack"),
    "Torbjörn":     ("attack",     "self",       "attack"),
    "Reinhardt":    ("mobility",   "attack",     "attack"),
    "Pharah":       ("off",        "attack",     "attack"),
    "Winston":      ("mobility",   "barrier",    "attack"),
    "Widowmaker":   ("off",        "attack",     "attack"),
    "Bastion":      ("off",        "off",        "attack"),
    "Symmetra":     ("attack",     "off",        "barrier"),
    "Zenyatta":     ("off",        "attack",     "area"),
    "Genji":        ("mobility",   "barrier",    "attack"),
    "Roadhog":      ("attack",     "self",       "attack"),
    "Cassidy":      ("self",       "attack",     "attack"),
    "Junkrat":      ("attack",     "attack",     "attack"),
    "Zarya":        ("barrier",    "ally",       "attack"),
    "Soldier: 76":  ("toggle",     "area",       "attack"),
    "Lúcio":        ("off",        "off",        "area"),
    "D.Va":         ("mobility",   "attack",     "attack"),
    "Mei":          ("self",       "barrier",    "attack"),
    "Sombra":       ("ally_first", "off",        "attack"),
    "Doomfist":     ("mobility",   "barrier",    "attack"),
    "Ana":          ("attack",     "ally_first", "ally"),
    "Orisa":        ("barrier",    "barrier",    "attack"),
    "Brigitte":     ("attack",     "off",        "area"),
    "Moira":        ("self",       "attack",     "attack"),
    "Wrecking Ball": ("toggle",    "barrier",    "attack"),
    "Sojourn":      ("self",       "attack",     "attack"),
    "Ashe":         ("self",       "attack",     "attack"),
    "Echo":         ("off",        "attack",     "attack"),
    "Baptiste":     ("area",       "ally",       "attack"),
    "Kiriko":       ("off",        "ally",       "area"),
    "Junker Queen": ("area",       "attack",     "attack"),
    "Sigma":        ("barrier",    "attack",     "attack"),
    "Ramattra":     ("attack",     "attack",     "attack"),
    "Lifeweaver":   ("off",        "ally",       "ally"),
    "Mauga":        ("attack",     "barrier",    "attack"),
    "Illari":       ("self",       "pylon",      "attack"),
    "Freja":        ("off",        "off",        "attack"),
    "Venture":      ("mobility",   "self",       "attack"),
    "Hazard":       ("mobility",   "barrier",    "attack"),
    "Juno":         ("off",        "attack",     "area"),
    "Wuyang":       ("off",        "ally_first", "ally"),
    "Vendetta":     ("attack",     "mobility",   "attack"),
    "Domina":       ("attack",     "attack",     "attack"),
    "Emre":         ("attack",     "attack",     "attack"),
    "Anran":        ("mobility",   "attack",     "attack"),
    "Mizuki":       ("off",        "attack",     "area"),
    "Jetpack Cat":  ("off",        "area",       "attack"),
    "Sierra":       ("off",        "attack",     "attack"),
    "Shion":        ("off",        "off",        "attack"),
    "D.Mon":        ("off",        "attack",     "attack"),
    "Doctrine":     ("off",        "ally",       "attack"),
    "Hudson":       ("off",        "attack",     "attack"),
}

# Heroes that fight with a weapon on a different button than their heal.
# Key = hero, value = button for the damage weapon. Missing heroes use
# "Primary Fire". Do not list a hero here if it is in SECONDARY or SHIELDS.
ATTACK_BUTTON = {
    "Kiriko":     "Secondary Fire",  # Kunai; Primary Fire is Healing Ofuda
    "Lifeweaver": "Secondary Fire",  # Thorn Volley; Primary Fire is Healing Blossom
    "Moira":      "Secondary Fire",  # Biotic Grasp damage; Primary Fire heals
}

SECONDARY_MODES = {"off": 0, "press": 1, "hold": 2}

SECONDARY = {
    "Lúcio":        ("press", 7),
    "Soldier: 76":  ("press", 20),
    "Bastion":      ("press", 12),
    "Orisa":        ("press", 18),
    "Echo":         ("press", 12),
    "Junker Queen": ("press", 20),
    "Doctrine":     ("hold", 24),
}

SHIELDS = {
    "Reinhardt":  ("Secondary Fire", 1, 15),
    "Brigitte":   ("Secondary Fire", 1, 10),
    "D.Va":       ("Secondary Fire", 1, 15),
    "Sigma":      ("Secondary Fire", 1, 15),
    "Ramattra":   ("Secondary Fire", 0, 20),
    "Hazard":     ("Secondary Fire", 1, 15),
    "Vendetta":   ("Secondary Fire", 1, 10),
    "Domina":     ("Secondary Fire", 1, 15),
    "D.Mon":      ("Secondary Fire", 1, 15),
    "Hudson":     ("Secondary Fire", 1, 15),
}

# Extra simple checks before a hero presses the Ultimate.
#   min_hp       own health fraction must be above this value (default 0)
#   min_enemies  visible enemies inside ult_range needed (default 1)
# Channelled ults (Barrage, Deadeye, Whole Hog) wait for some health so the
# bot is not killed mid-channel. Close and area ults wait for two targets.
ULT_CHECKS = {
    "Reaper":        {"min_hp": 0.35, "min_enemies": 2},
    "Pharah":        {"min_hp": 0.50, "min_enemies": 2},
    "Reinhardt":     {"min_enemies": 2},
    "Junkrat":       {"min_hp": 0.40, "min_enemies": 2},
    "Zarya":         {"min_enemies": 2},
    "Cassidy":       {"min_hp": 0.50},
    "D.Va":          {"min_enemies": 2},
    "Mei":           {"min_enemies": 2},
    "Roadhog":       {"min_hp": 0.40},
    "Bastion":       {"min_hp": 0.50, "min_enemies": 2},
    "Doomfist":      {"min_enemies": 2},
    "Sigma":         {"min_enemies": 2},
    "Wrecking Ball": {"min_enemies": 2},
    "Junker Queen":  {"min_enemies": 2},
    "Sombra":        {"min_enemies": 2},
}
