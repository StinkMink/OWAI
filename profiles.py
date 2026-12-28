"""Hero profiles for the Overwatch 2 Workshop "human-like bot" script.

Order matches the Workshop value "All Heroes" (55 heroes, December 2026 roster).
Sierra, Shion, D.Mon, Doctrine, and Hudson were added after the workshop.codes
wiki page last listed the array (February 2026). They are appended in release
order, which is how the Workshop adds new heroes.

Fields:
    role    1 = tank, 2 = damage, 3 = support
    min_r   distance (m) the bot backs away if the enemy is closer than this
    max_r   distance (m) the bot closes in if the enemy is farther than this
    a1_r    distance (m) at which Ability 1 is pressed (0 = never). For the
            toggle mode (Soldier: 76 Sprint, Wrecking Ball Roll), a1_r is the
            distance from the bot's goal above which it turns the toggle on.
    a2_r    distance (m) at which Ability 2 is pressed (0 = never)
    ult_r   distance (m) at which the Ultimate is pressed
    retreat health fraction (0-1) at which the bot backs away
    lead    assumed projectile speed (m/s). Use a high value for hitscan/beam
    turn    turn rate (degrees per second) of Start Facing
    aim_err aim sway in meters (0.1 = very accurate, 0.6 = sloppy)
    heal    None, or (button, mode[, range]):
                ("Primary Fire", "hold")     hold to heal
                ("Primary Fire", "charge")   hold, then release after 0.7 s
                ("Secondary Fire", "press")  press to heal
                ("Secondary Fire", "hold")   hold to heal
                ("Ability 1", "press")
                ("Ability 2", "press")
            The optional third value is the max distance (m) to the ally
            (default 50). The bot turns to the ally before it presses.
"""

# Hero names exactly as they appear in the Workshop "All Heroes" list.
ALL_HEROES = [
    "Reaper", "Tracer", "Mercy", "Hanzo", "Torbjörn", "Reinhardt", "Pharah",
    "Winston", "Widowmaker", "Bastion", "Symmetra", "Zenyatta", "Genji",
    "Roadhog", "Cassidy", "Junkrat", "Zarya", "Soldier: 76", "Lúcio", "D.Va",
    "Mei", "Sombra", "Doomfist", "Ana", "Orisa", "Brigitte", "Moira",
    "Wrecking Ball", "Sojourn", "Ashe", "Echo", "Baptiste", "Kiriko",
    "Junker Queen", "Sigma", "Ramattra", "Lifeweaver", "Mauga", "Illari",
    "Freja", "Venture", "Hazard", "Juno", "Wuyang", "Vendetta", "Domina",
    "Emre", "Anran", "Mizuki", "Jetpack Cat",
    "Sierra", "Shion", "D.Mon", "Doctrine", "Hudson",
]

# hero, role, min_r, max_r, a1_r, a2_r, ult_r, retreat, lead, turn, aim_err, heal
HEROES = [
    ("Reaper",        2,  2,  6,  8,  0,  6, 0.18, 3000, 320, 0.40, None),
    ("Tracer",        2,  2,  6,  8,  8,  6, 0.25, 3000, 380, 0.45, None),
    ("Mercy",         3,  8, 18, 30,  0, 12, 0.50, 3000, 300, 0.30, ("Primary Fire", "hold")),
    ("Hanzo",         2, 12, 30, 20, 25, 18, 0.32,  110, 220, 0.22, None),
    ("Torbjörn",      2,  6, 16, 15, 10, 10, 0.30,   70, 300, 0.45, None),
    ("Reinhardt",     1,  2,  5, 10, 25,  6, 0.15,   60, 260, 0.50, None),
    ("Pharah",        2, 10, 25,  0,  8, 14, 0.32,   50, 260, 0.40, None),
    ("Winston",       1,  1,  6, 15, 10,  6, 0.20, 3000, 300, 0.60, None),
    ("Widowmaker",    2, 18, 40,  0, 15, 20, 0.35, 3000, 200, 0.18, None),
    ("Bastion",       2, 10, 28,  0,  0, 16, 0.30, 1500, 240, 0.45, None),
    ("Symmetra",      2,  6, 15, 10,  0, 25, 0.32,   80, 300, 0.40, None),
    ("Zenyatta",      3, 10, 25,  0, 25, 12, 0.42,   90, 220, 0.30, ("Ability 1", "press", 40)),
    ("Genji",         2,  3,  8, 15,  8,  6, 0.28,   60, 340, 0.40, None),
    ("Roadhog",       1,  3,  8, 20, 10,  8, 0.15, 3000, 280, 0.45, None),
    ("Cassidy",       2,  8, 20,  8,  7, 20, 0.30, 2500, 280, 0.28, None),
    ("Junkrat",       2,  6, 18, 10,  6, 12, 0.30,   40, 280, 0.55, None),
    ("Zarya",         1,  3, 10, 12, 30, 10, 0.22, 3000, 280, 0.45, None),
    ("Soldier: 76",   2, 10, 25, 10,  6, 14, 0.30, 2500, 280, 0.30, None),
    ("Lúcio",         3,  4, 10,  0,  0, 15, 0.32,   70, 320, 0.50, ("Ability 2", "press", 12)),
    ("D.Va",          1,  3, 10, 20, 12, 15, 0.20, 3000, 300, 0.40, None),
    ("Mei",           2,  3,  9,  8, 15,  9, 0.30,  150, 300, 0.50, None),
    ("Sombra",        3,  6, 14, 20,  0, 10, 0.38, 3000, 320, 0.35, ("Secondary Fire", "hold", 17)),
    ("Doomfist",      1,  2,  6, 12,  8, 10, 0.15, 3000, 320, 0.35, None),
    ("Ana",           3, 12, 28, 30, 25, 30, 0.42, 3000, 240, 0.28, ("Primary Fire", "hold")),
    ("Orisa",         1,  8, 22, 12,  6, 10, 0.22,  120, 240, 0.50, None),
    ("Brigitte",      3,  2,  6, 20,  0, 10, 0.30, 3000, 300, 0.45, ("Ability 2", "press", 25)),
    ("Moira",         3,  6, 15, 10, 10, 20, 0.40, 3000, 300, 0.30, ("Primary Fire", "hold")),
    ("Wrecking Ball", 1,  2,  6, 10, 10, 10, 0.20, 3000, 320, 0.50, None),
    ("Sojourn",       2, 12, 28, 12, 20, 25, 0.30, 2500, 260, 0.28, None),
    ("Ashe",          2, 12, 30, 10, 15, 20, 0.30, 2500, 220, 0.25, None),
    ("Echo",          2,  8, 22,  0, 15, 12, 0.30,   80, 300, 0.35, None),
    ("Baptiste",      3,  8, 22, 10, 15, 16, 0.40, 2500, 260, 0.32, ("Secondary Fire", "press")),
    ("Kiriko",        3,  8, 20,  0, 20, 15, 0.40,   90, 300, 0.30, ("Primary Fire", "hold")),
    ("Junker Queen",  1,  2,  7, 15,  5,  8, 0.20, 3000, 300, 0.40, None),
    ("Sigma",         1,  8, 20,  6, 20, 12, 0.25,   60, 240, 0.50, None),
    ("Ramattra",      1,  4, 12,  8, 15,  8, 0.20,  200, 280, 0.45, None),
    ("Lifeweaver",    3, 10, 24,  0, 30, 30, 0.42, 1500, 260, 0.35, ("Primary Fire", "charge", 30)),
    ("Mauga",         1,  5, 18, 15, 10, 12, 0.20, 3000, 260, 0.55, None),
    ("Illari",        3, 10, 25, 10, 15, 16, 0.40, 2500, 260, 0.28, ("Secondary Fire", "hold", 20)),
    ("Freja",         2, 12, 30,  0,  0, 20, 0.30,   90, 240, 0.25, None),
    ("Venture",       2,  3,  8, 10, 10,  9, 0.25, 3000, 320, 0.42, None),
    ("Hazard",        1,  3,  9, 10, 10, 10, 0.20, 3000, 300, 0.45, None),
    ("Juno",          3, 10, 22,  0, 12, 14, 0.40, 1000, 280, 0.30, ("Primary Fire", "hold")),
    ("Wuyang",        3,  8, 20,  0, 18, 12, 0.40,   90, 280, 0.35, ("Secondary Fire", "hold", 20)),
    ("Vendetta",      2,  2,  6,  6, 15,  8, 0.22, 3000, 340, 0.40, None),
    ("Domina",        1,  3, 12,  7, 12, 18, 0.22,  150, 260, 0.45, None),
    ("Emre",          2,  8, 22, 12, 15, 15, 0.30, 1200, 280, 0.35, None),
    ("Anran",         2,  4,  9, 12,  7, 20, 0.30,   80, 360, 0.35, None),
    ("Mizuki",        3,  8, 20,  0, 15, 12, 0.42, 1500, 280, 0.35, ("Secondary Fire", "press", 30)),
    ("Jetpack Cat",   3,  8, 20,  0,  8, 10, 0.40, 1500, 280, 0.40, ("Primary Fire", "hold", 40)),
    ("Sierra",        2,  8, 24,  0, 12, 18, 0.30, 2500, 280, 0.28, None),
    ("Shion",         2,  3, 10,  0,  0, 10, 0.25, 3000, 360, 0.40, None),
    ("D.Mon",         1,  2,  8,  0, 15,  7, 0.20, 3000, 300, 0.45, None),
    ("Doctrine",      3, 10, 24,  0, 30, 12, 0.42, 1500, 260, 0.35, ("Primary Fire", "hold")),
    ("Hudson",        2,  4, 12,  0,  5, 12, 0.28, 3000, 300, 0.38, None),
]
