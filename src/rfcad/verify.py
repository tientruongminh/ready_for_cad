"""Reopen the written files and compare them with the record. Never trusts the in-memory drawing."""
import re
from collections import Counter

from docx import Document
from ezdxf import bbox, recover
from ezdxf.addons import MTextExplode

from .sheet import APP, PART, X0, X1, Y0, Y1, vn


def check_files(rec, dxf, docx):
    out = []
    add = lambda name, ok, detail="": out.append({"name": name, "ok": bool(ok), "detail": detail})
    doc, audit = recover.readfile(dxf)
    m = doc.modelspace()
    add("DXF mở lại được, không lỗi cấu trúc", not audit.errors, f"{len(audit.errors)} lỗi")
    add("Đơn vị là milimét", doc.units == 4)

    # 0. every entity names a known part, so a click on the sheet can be traced to the calculation
    lost = [e.dxftype() for e in m if part_of(e) not in rec["parts"]]
    add("Mọi nét đều gắn với một chi tiết", not lost, ", ".join(lost) or f"{len(m)} đối tượng")

    # 1. every dimension: shown text agrees with measured geometry, and the set equals the record
    shown, lies = Counter(), []
    for d in m.query("DIMENSION"):
        true = d.get_measurement() * d.override().get("dimlfac")
        txt = next(e.text for e in d.virtual_entities() if e.dxftype() == "MTEXT")
        p = _parse(txt)
        if p is None or abs(p[1] - true) > 0.01:
            lies.append(f"{txt} ≠ {true:.3f}")
        shown[(part_of(d), p)] += 1
    add("Số ghi trên kích thước khớp hình vẽ", not lies, "; ".join(lies))
    want = _expected(rec)
    add("Bộ kích thước khớp hồ sơ thiết kế", shown == want, f"thiếu {list((want - shown).elements())}, thừa {list((shown - want).elements())}" if shown != want else f"{sum(want.values())} kích thước")

    # 2. the outline itself, independent of dimensions
    lf = next(iter(m.query("DIMENSION"))).override().get("dimlfac")
    want_steps = [(round(s["x"], 2), round(s["d"], 2)) for s in rec["shaft"]["steps"]]
    got = [_steps(pts, lf) for pts in _contours(m, [s["role"] for s in rec["shaft"]["steps"]])]
    add("Biên dạng trục khớp hồ sơ thiết kế", len(got) == 2 and all(g == want_steps for g in got), "" if got == [want_steps] * 2 else str(got))

    # 3. legibility
    cache, boxes = bbox.Cache(), []
    for e in m:
        for q in e.virtual_entities() if e.dxftype() == "DIMENSION" else [e]:
            if q.dxftype() == "TEXT":
                boxes.append((q.plain_text(), bbox.extents([q], cache=cache)))
            elif q.dxftype() == "MTEXT":  # stacked tolerances: measure the pieces as laid out
                name, tmp = q.plain_text(), doc.blocks.new_anonymous_block()
                with MTextExplode(tmp) as x:
                    x.explode(q)
                boxes.append((name, bbox.extents(tmp, cache=cache)))
    clash = [f"{a} / {b}" for i, (a, A) in enumerate(boxes) for b, B in boxes[i + 1:] if _overlap(A, B)]
    add("Chữ không đè nhau", not clash, "; ".join(clash))
    ext = bbox.extents(m, cache=cache)
    add("Mọi nét nằm trong khung", ext.extmin.x >= X0 - .01 and ext.extmax.x <= X1 + .01 and ext.extmin.y >= Y0 - .01 and ext.extmax.y <= Y1 + .01)

    # 4. report tables against the record
    tables = [[[c.text for c in r.cells] for r in t.rows] for t in Document(docx).tables]
    rows = next((t[1:] for t in tables if t[0][0] == "Đoạn trục"), [])
    want_rows = [(f"Ø{s['d']}" + (s["tol"]["fit"] if s["tol"] else ""), vn(s["l"], 2)) for s in rec["shaft"]["steps"]]
    add("Bảng kết cấu trục trong thuyết minh khớp hồ sơ", [tuple(r[1:]) for r in rows] == want_rows)
    keys = next((t[1:] for t in tables if t[0][0] == "Then"), [])
    add("Bảng then trong thuyết minh khớp hồ sơ", [r[1] for r in keys] == [f"{k['b']} × {k['h']} × {k['l']}" for k in rec["shaft"]["keys"]])
    got = [[tuple(r) for r in x[1:]] for x in tables if x[0][0] == "Thay đổi"]
    add("Nhật ký thay đổi trong thuyết minh khớp hồ sơ", got == [[tuple(r) for r in c["changes"]] for c in rec.get("log", [])], f"{len(got)} lần sửa")
    # numbers are parsed back, so a formatting fault in the report shows up here
    num = lambda s: _num(s.split()[0])
    near = lambda s, v: abs(num(s) - v) <= max(0.006, abs(v) * 5e-4)
    cells = [r for t in tables if t[0][0] == "Đại lượng" for r in t[1:]]
    vals = list(rec["values"].values())
    bad = [v["name"] for r, v in zip(cells, vals) if r[0] != v["name"] or not near(r[1], v["value"])]
    add("Bảng tính trong thuyết minh khớp hồ sơ", len(cells) == len(vals) and not bad, ", ".join(bad) or f"{len(cells)} trị số")
    cells = [r for t in tables if t[0][0] == "Nội dung" for r in t[1:]]
    bad = [c["name"] for r, c in zip(cells, rec["checks"]) if r[0] != c["name"] or not near(r[1], c["value"]) or not near(r[2][2:], c["limit"])]
    add("Bảng kiểm nghiệm trong thuyết minh khớp hồ sơ", len(cells) == len(rec["checks"]) and not bad, ", ".join(bad) or f"{len(cells)} mục")
    return out


def part_of(e):
    return e.get_xdata(APP)[0].value if e.has_xdata(APP) else None


def _contours(m, roles):
    """Join the upper and the lower contour, each from one polyline per step. A gap or a swapped part gives none."""
    by = {r: [list(e.get_points("xy")) for e in m.query("LWPOLYLINE") if e.dxf.layer == PART and not e.closed and part_of(e) == r] for r in roles}
    if any(len(v) != 2 for v in by.values()):
        return []
    out = []
    for i in (0, 1):
        pts = []
        for r in roles:
            p = by[r][i]
            if pts and max(abs(pts[-1][0] - p[0][0]), abs(pts[-1][1] - p[0][1])) > 1e-6:
                return []
            pts += p[1:] if pts else p
        out.append(pts)
    return out


def _num(s):
    return float(s.replace(",", "."))


def _parse(txt):
    """-> (diameter?, value, fit, upper, lower)"""
    tol = re.search(r"\\S\s*([+-]?[\d,]+)\s*\^\s*([+-]?[\d,]+);", txt)
    core = re.sub(r"\{.*\}", "", txt.replace("\\A1;", "")).strip("() ")
    g = re.fullmatch(r"(%%c|Ø)?([\d,]+)([a-zA-Z]+\d+)?", core)
    if not g:
        return None
    return (bool(g[1]), round(_num(g[2]), 2), g[3] or "", *((round(_num(tol[1]), 3), round(_num(tol[2]), 3)) if tol else (None, None)))


def _expected(rec):
    sh, w = rec["shaft"], Counter()
    for s in sh["steps"]:
        t = s["tol"]
        w[s["role"], (True, float(s["d"]), t["fit"] if t else "", *(t["dev"] if t else (None, None)))] += 1
        w[s["role"], (False, float(s["l"]), "", None, None)] += 1
    w["shaft", (False, float(sh["length"]), "", None, None)] += 1
    for k in sh["keys"]:
        tag = "key_" + k["tag"]
        w[tag, (False, float(k["l"]), "", None, None)] += 1
        w[tag, (False, float(k["offset"]), "", None, None)] += 1
        w[tag, (False, float(k["b"]), "N9", *k["b_dev"])] += 1
        w[tag, (False, float(k["depth"]), "", *k["depth_dev"])] += 1
    return w


def _steps(pts, lf):
    """Recover (start, diameter) of each cylinder from the long horizontal runs of an outline."""
    x0, yc = pts[0]
    runs, walls = [], [0.0]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        if abs(ay - by) < 1e-6 and bx - ax > 1e-6:
            runs.append(round(abs(ay - yc) * 2 * lf, 2))
        elif abs(ax - bx) < 1e-6 and abs(ax - pts[0][0]) > 1e-6 and abs(ax - pts[-1][0]) > 1e-6:
            walls.append(round((ax - x0) * lf, 2))
    return list(zip(walls, runs)) if len(walls) == len(runs) else [("?", walls, runs)]


def _overlap(a, b, e=0.15):
    return a.extmin.x + e < b.extmax.x and b.extmin.x + e < a.extmax.x and a.extmin.y + e < b.extmax.y and b.extmin.y + e < a.extmax.y
