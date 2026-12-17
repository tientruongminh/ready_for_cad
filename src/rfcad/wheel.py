"""Detail sheet of the wheel (A3): axial section, hub bore view, gear data."""
from math import asin, cos, pi, tan

from .sheet import AXIS, PART, THIN, Al, Sheet, new_doc, vn

SCALES = [1, 0.5, 0.4, 0.25, 0.2]


def section(w):
    """Hatched areas of the half above the axis as (axial, radius) points, bore at its plain radius."""
    h, b, hd, df, bore = w["hub_l"] / 2, w["b"] / 2, w["hub_d"] / 2, w["df"] / 2, w["bore"] / 2
    if not w["rim"]:
        if h == b:
            return [[(-h, bore), (-h, df), (h, df), (h, bore)]]
        return [[(-h, bore), (-h, hd), (-b, hd), (-b, df), (b, df), (b, hd), (h, hd), (h, bore)]]
    e, r, p, q = w["web"] / 2, w["rim"] / 2, w["hole_pcd"] / 2, w["hole_d"] / 2
    return [[(-h, bore), (-h, hd), (-e, hd), (-e, p - q), (e, p - q), (e, hd), (h, hd), (h, bore)],
            [(-e, p + q), (-e, r), (-b, r), (-b, df), (b, df), (b, r), (e, r), (e, p + q)]]


def draw(rec, path):
    w = rec["wheel"]
    s = next(k for k in SCALES if w["da"] * k <= 165)
    doc = new_doc(s)
    S = Sheet(doc, s, rec)
    with S.part("wheel"):
        _section(S, w, s)
        _bore(S, w, s)
        S.gear_table(325, 285, w["z"], w["m"], w["d"])
    with S.part("sheet"):
        x, y = 240, 100
        S.text("YÊU CẦU KỸ THUẬT", (x + 45, y), 5)
        for i, n in enumerate((f"1. Vật liệu: {w['material'].replace('Thép', 'thép')}, tôi cải thiện đạt độ rắn {S.hard()}.", "2. Dung sai kích thước không chỉ dẫn: ±IT14/2.",
                               f"3. Vát mép không chỉ dẫn {vn(w['chamfer'])}×45°; góc lượn đúc, rèn R3.", "4. Bề mặt không chỉ dẫn độ nhám: Ra 6,3.", "5. Làm sạch bavia, cạnh sắc.")):
            S.text(n, (x, y - 8 - i * 6), 3)
        S.title("BÁNH RĂNG LỚN", w["material"], w["mass_kg"], 3)
    doc.saveas(path)
    return doc


def _section(S, w, s):
    cx, cy = 118, 150
    P = lambda a, r: (cx + a * s, cy + r * s)
    h, b, da, df, c = w["hub_l"] / 2, w["b"] / 2, w["da"] / 2, w["df"] / 2, w["chamfer"]
    for q in (1, -1):
        areas = section(w)
        if q == 1:  # the keyway is on the upper side
            rb, rk = w["bore"] / 2, w["depth"] - w["bore"] / 2
            areas[0] = [(a, rk if r == rb else r) for a, r in areas[0]]
            S.line(P(-h, rb), P(h, rb), PART)
            for a in (-h, h):
                S.line(P(a, rb), P(a, rk), PART)
        for pts in areas:
            S.shape([P(a, q * r) for a, r in pts], hatch=(0, 0.7))
        S.shape([P(a, q * r) for a, r in ((-b, df), (-b, da - c), (-b + c, da), (b - c, da), (b, da - c), (b, df))])
        S.line(P(-b - 4 / s, q * w["d"] / 2), P(b + 4 / s, q * w["d"] / 2), AXIS)
        if w["rim"]:
            e, p, r = w["web"] / 2, w["hole_pcd"] / 2, w["hole_d"] / 2
            for a in (-e, e):
                S.line(P(a, q * (p - r)), P(a, q * (p + r)), PART)
            S.line(P(-e - 4 / s, q * p), P(e + 4 / s, q * p), AXIS)
    for a in (-h, h):
        S.line(P(a, -w["bore"] / 2), P(a, w["bore"] / 2), PART)
    S.line(P(-h - 6 / s, 0), P(h + 6 / s, 0), AXIS)
    v = lambda a, d, x, text="%%c<>", dev=None, lo=None: S._dim(P(a, -d / 2 if lo is None else lo), P(a, d / 2 if lo is None else lo + d), (cx + x, cy), 90, text, dev)
    left, right = -h * s - 12, h * s + 12
    v(-b, w["da"], left - 22, "%%c<>h8", w["da_dev"])
    v(-b, w["d"], left - 10, "(%%c<>)")
    if w["rim"]:
        v(-b, w["rim"], left, "%%c<>")
        v(w["web"] / 2, w["hole_pcd"], right + 16)
        S.hdim(P(-w["web"] / 2, w["rim"] / 2 - 2), P(w["web"] / 2, w["rim"] / 2 - 2), cy + da * s + 10)
        at = P(0, -w["hole_pcd"] / 2)
        end = (cx + right + 24, cy - da * s - 4)
        S.line(at, end)
        S.line(end, (end[0] + 24, end[1]))
        S.text(f"{w['holes']} lỗ Ø{w['hole_d']}", (end[0] + 2, end[1] + 1.2))
    S.line(P(h, -w["bore"] / 2), (cx + h * s + 10, cy - w["bore"] / 2 * s))
    if w["hub_l"] > w["b"]:
        v(h, w["hub_d"], right + 5)
        S.hdim(P(-h, -w["hub_d"] / 2), P(h, -w["hub_d"] / 2), cy - da * s - 20)
    S.hdim(P(-b, -da + c), P(b, -da + c), cy - da * s - 10)
    x, y = P(0, da)
    x += b * s * 0.6
    S.frame(x, y + 24, y, "run", "0,05", "A")
    S.rough(x + 6, y + 31, "Ra 3,2")
    px, py = cx + h * s + 5, cy - w["bore"] / 2 * s  # datum A hangs on the bore extension line
    S.m.add_solid([(px - 1.6, py - 2.6), (px + 1.6, py - 2.6), (px, py)], dxfattribs={"layer": THIN})
    S.line((px, py - 2.6), (px, py - 5))
    S.shape([(px - 2.5, py - 10), (px + 2.5, py - 10), (px + 2.5, py - 5), (px - 2.5, py - 5)], THIN)
    S.text("A", (px, py - 7.5), 3.5, Al.MIDDLE_CENTER)


def _bore(S, w, s):
    cx, cy, r, hb = 268, 195, w["bore"] / 2 * s, w["key_b"] / 2 * s
    top, a = (w["depth"] - w["bore"] / 2) * s, asin(w["key_b"] / w["bore"])
    yb = r * cos(a)
    S.m.add_lwpolyline([(cx - hb, cy + yb, _bulge(a)), (cx + hb, cy + yb, 0), (cx + hb, cy + top, 0), (cx - hb, cy + top, 0)],
                       format="xyb", close=True, dxfattribs={"layer": PART})
    S.m.add_circle((cx, cy), w["hub_d"] / 2 * s, dxfattribs={"layer": PART})
    R = w["hub_d"] / 2 * s + 5
    S.line((cx - R, cy), (cx + R, cy), AXIS)
    S.line((cx, cy - R), (cx, cy + R), AXIS)
    S.text("Lỗ moay ơ", (cx, cy + R + 22), 5, Al.MIDDLE_CENTER)
    S._dim((cx, cy - r), (cx, cy + r), (cx - R - 9, cy), 90, "%%c<>H7", w["bore_dev"], cy + r)
    S._dim((cx - hb, cy + top), (cx + hb, cy + top), (cx, cy + R + 5), 0, "<>Js9", w["key_dev"])
    S._dim((cx, cy - r), (cx + hb, cy + top), (cx + R + 9, cy), 90, "<>", w["depth_dev"])


def _bulge(a):
    """Arc from the left to the right slot edge, the long way round under the axis."""
    return tan((2 * pi - 2 * a) / 4)
