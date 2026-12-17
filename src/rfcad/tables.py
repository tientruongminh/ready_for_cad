"""Lookup tables. Values must be checked against the standard or catalogue before real use."""
from bisect import bisect_left

CENTRE = [80, 100, 125, 140, 160, 180, 200, 225, 250, 280, 315, 355, 400]
MODULE = [1.5, 2, 2.5, 3, 4, 5, 6, 8]
DIAMETER = [20, 22, 24, 25, 28, 30, 32, 35, 38, 40, 42, 45, 48, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100]
KEY_LENGTH = [18, 20, 22, 25, 28, 32, 36, 40, 45, 50, 56, 63, 70, 80, 90, 100, 110, 125]

# over d, up to d: b, h, t1 (shaft), t2 (hub)
KEY = [(17, 22, 6, 6, 3.5, 2.8), (22, 30, 8, 7, 4, 3.3), (30, 38, 10, 8, 5, 3.3), (38, 44, 12, 8, 5, 3.3),
       (44, 50, 14, 9, 5.5, 3.8), (50, 58, 16, 10, 6, 4.3), (58, 65, 18, 11, 7, 4.4),
       (65, 75, 20, 12, 7.5, 4.9), (75, 85, 22, 14, 9, 5.4), (85, 95, 25, 14, 9, 5.4)]

# designation: d, D, B in mm, C in kN (deep groove ball bearings)
BEARING = {
    "6205": (25, 52, 15, 14.0), "6206": (30, 62, 16, 19.5), "6207": (35, 72, 17, 25.5), "6208": (40, 80, 18, 30.7),
    "6209": (45, 85, 19, 33.2), "6210": (50, 90, 20, 35.1), "6211": (55, 100, 21, 43.6), "6212": (60, 110, 22, 47.5),
    "6213": (65, 120, 23, 55.9), "6214": (70, 125, 24, 60.5), "6215": (75, 130, 25, 66.3),
    "6305": (25, 62, 17, 22.5), "6306": (30, 72, 19, 28.1), "6307": (35, 80, 21, 33.2), "6308": (40, 90, 23, 41.0),
    "6309": (45, 100, 25, 52.7), "6310": (50, 110, 27, 61.8), "6311": (55, 120, 29, 71.5), "6312": (60, 130, 31, 81.9),
    "6313": (65, 140, 33, 92.3), "6314": (70, 150, 35, 104.0), "6315": (75, 160, 37, 114.0),
}

# elastic pin coupling: torque up to N.m -> pin circle diameter mm
COUPLING = [(63, 71), (125, 90), (250, 105), (500, 130), (1000, 160), (2000, 200)]

_SIZE = ([15, 20, 30, 40, 50, 70, 80, 100],
         [0.95, 0.92, 0.88, 0.85, 0.81, 0.76, 0.73, 0.70],
         [0.92, 0.89, 0.81, 0.78, 0.76, 0.73, 0.71, 0.70])


def at_least(series, x):
    i = bisect_left(series, x - 1e-9)
    if i == len(series):
        raise ValueError(f"{x:.1f} vượt dãy tiêu chuẩn đang có (lớn nhất {series[-1]})")
    return series[i]


def at_most(series, x):
    ok = [s for s in series if s <= x + 1e-9]
    if not ok:
        raise ValueError(f"{x:.1f} nhỏ hơn dãy tiêu chuẩn đang có (nhỏ nhất {series[0]})")
    return ok[-1]


def _band(d, bands):
    for lo, hi, value in bands:
        if lo < d <= hi:
            return value
    raise ValueError(f"không có dung sai cho kích thước {d} mm")


def k6(d):
    """ISO 286 limit deviations in mm."""
    return _band(d, [(18, 30, (0.015, 0.002)), (30, 50, (0.018, 0.002)), (50, 80, (0.021, 0.002)), (80, 120, (0.025, 0.003))])


def n9(b):
    return _band(b, [(3, 6, (0, -0.030)), (6, 10, (0, -0.036)), (10, 18, (0, -0.043)), (18, 30, (0, -0.052))])


def key_for(d):
    for lo, hi, *rest in KEY:
        if lo < d <= hi:
            return tuple(rest)
    raise ValueError(f"không có then cho trục {d} mm")


def size_factor(d):
    xs, sig, tau = _SIZE
    i = min(max(bisect_left(xs, d), 1), len(xs) - 1)
    k = (d - xs[i - 1]) / (xs[i] - xs[i - 1])
    return sig[i - 1] + k * (sig[i] - sig[i - 1]), tau[i - 1] + k * (tau[i] - tau[i - 1])
