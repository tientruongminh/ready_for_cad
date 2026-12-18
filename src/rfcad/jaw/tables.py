"""Tables for the jaw crusher. Catalogue values are approximate and must be checked against the maker's catalogue."""
from math import ceil

GAPE = [400, 500, 600, 700, 750, 800, 900, 1000, 1100, 1200, 1300, 1400]  # feed opening, mm
WIDTH = list(range(500, 2100, 100))  # jaw width, mm

# spherical roller bearings 223xx: name -> (d, D, B mm, C kN), approximate dynamic ratings
BEARING = {
    "22312": (60, 130, 46, 285), "22314": (70, 150, 51, 360), "22316": (80, 170, 58, 450), "22318": (90, 190, 64, 560),
    "22320": (100, 215, 73, 695), "22322": (110, 240, 80, 850), "22324": (120, 260, 86, 1000), "22326": (130, 280, 93, 1150),
    "22328": (140, 300, 102, 1350), "22330": (150, 320, 108, 1500), "22332": (160, 340, 114, 1650), "22334": (170, 360, 120, 1850),
    "22336": (180, 380, 126, 2050), "22338": (190, 400, 132, 2250), "22340": (200, 420, 138, 2450), "22344": (220, 460, 145, 2750),
    "22348": (240, 500, 155, 3200), "22352": (260, 540, 165, 3650), "22356": (280, 580, 175, 4150), "22360": (300, 620, 185, 4650),
    "22364": (320, 670, 200, 5300),
}

# 4-pole IEC motors, 50 Hz: kW -> (frame shaft height H, shaft d, shaft length, mass kg), approximate
MOTOR = {
    11: (160, 42, 110, 110), 15: (160, 42, 110, 125), 18.5: (180, 48, 110, 170), 22: (180, 48, 110, 185), 30: (200, 55, 110, 250),
    37: (225, 60, 140, 310), 45: (225, 60, 140, 340), 55: (250, 65, 140, 420), 75: (280, 75, 140, 560), 90: (280, 75, 140, 620),
    110: (315, 80, 170, 900), 132: (315, 80, 170, 1000), 160: (315, 80, 170, 1150), 200: (315, 80, 170, 1300), 250: (355, 95, 170, 1800),
}
MOTOR_RPM = 1480

# SPC narrow V-belt: small pulley pitch diameter -> rating per belt at 1480 rpm (kW), approximate
SPC = {224: 15.5, 236: 17.0, 250: 18.6, 265: 20.4, 280: 22.0, 300: 24.2, 315: 25.9, 335: 28.0, 355: 30.0, 375: 32.0, 400: 34.2, 450: 38.4, 500: 42.0}
SHEAVE = [800, 900, 1000, 1120, 1250, 1400, 1600, 1800, 2000, 2240, 2500]  # flywheel and sheave pitch diameters
GROOVE = {"pitch": 25.5, "edge": 17, "width": 20, "depth": 28, "belt_w": 17, "belt_h": 14}  # simplified SPC groove and belt, mm

# parallel keys, DIN 6885 (wide sizes): (d up to, b, h, t1 shaft)
KEY = [(110, 28, 16, 10), (130, 32, 18, 11), (150, 36, 20, 12), (170, 40, 22, 13), (200, 45, 25, 15), (230, 50, 28, 17),
       (260, 56, 32, 20), (290, 63, 32, 20), (330, 70, 36, 22), (380, 80, 40, 25), (440, 90, 45, 28)]

MATERIAL = {
    "shaft": {"name": "42CrMo4, quenched and tempered", "sy": 500, "note": "HB 250…290"},
    "liner": {"name": "Manganese steel X120Mn12", "sy": 350},
    "pitman": {"name": "Cast steel GS-52", "sy": 260},
    "toggle": {"name": "Cast steel GS-45", "sy": 230},
    "frame": {"name": "Steel plate S355", "sy": 355},
    "flywheel": {"name": "Grey cast iron EN-GJL-250", "sy": 165},
    "spring": {"name": "Spring steel 51CrV4", "tau": 650},
}
DENSITY = {"steel": 7.85e-6, "iron": 7.2e-6}  # kg/mm³

# ISO 286 shaft deviations (µm) for d up to 500: (d up to, k6, m6, n6), and IT7 for H7 holes
_FIT = [(80, (2, 21), (11, 30), (20, 39)), (120, (3, 25), (13, 35), (23, 45)), (180, (3, 28), (15, 40), (27, 52)),
        (250, (4, 33), (17, 46), (31, 60)), (315, (4, 36), (20, 52), (34, 66)), (400, (4, 40), (21, 57), (37, 73)), (500, (5, 45), (23, 63), (40, 80))]
_IT7 = [(80, 30), (120, 35), (180, 40), (250, 46), (315, 52), (400, 57), (500, 63)]


def at_least(series, x):
    for v in series:
        if v >= x - 1e-9:
            return v
    raise ValueError(f"{x:.4g} is above the largest table value {series[-1]}")


def shaft_fit(d, fit):
    """-> (upper, lower) deviation in mm for k6, m6 or n6."""
    row = next(r for r in _FIT if d <= r[0])
    lo, hi = row[1 + ("k6", "m6", "n6").index(fit)]
    return hi / 1000, lo / 1000


def h7(d):
    return next(v for top, v in _IT7 if d <= top) / 1000, 0.0


def key_for(d):
    for top, b, h, t1 in KEY:
        if d <= top:
            return b, h, t1
    raise ValueError(f"no key in the table for Ø{d}")


def round_to(x, step):
    return step * ceil(x / step - 1e-9)
