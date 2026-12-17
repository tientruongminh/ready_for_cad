"""Reopen the written files and compare them with the record. Never trusts the in-memory drawing."""
import json
import re
import struct
from collections import Counter
from itertools import combinations
from pathlib import Path

from docx import Document
from ezdxf import bbox, recover
from ezdxf.addons import MTextExplode

from .sheet import APP, AXIS, PART, X0, Y0, vn

SHEETS = {"truc-ra": "Trục ra", "truc-vao": "Trục vào", "banh-rang": "Bánh răng lớn", "lap": "Bản vẽ lắp"}
REPORT, STEP, GLB = "thuyet-minh.docx", "hop-giam-toc.step", "hop-giam-toc.glb"


def check_files(rec, folder):
    """Drawings and report. The 3D files are checked by check_model."""
    return [c for s in SHEETS for c in check_sheet(rec, s, Path(folder) / f"{s}.dxf")] + check_report(rec, Path(folder) / REPORT)


def _list(where):
    out = []
    return out, lambda name, ok, detail="": out.append({"file": where, "name": name, "ok": bool(ok), "detail": detail})


def check_sheet(rec, sheet, dxf):
    out, add = _list(SHEETS[sheet])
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
    want = _expected(rec, sheet)
    add("Bộ kích thước khớp hồ sơ thiết kế", shown == want, f"thiếu {list((want - shown).elements())}, thừa {list((shown - want).elements())}" if shown != want else f"{sum(want.values())} kích thước")

    # 2. the outline itself, independent of dimensions
    lf = next(iter(m.query("DIMENSION"))).override().get("dimlfac")
    if sheet.startswith("truc"):
        sh = (rec if sheet == "truc-ra" else rec["input"])["shaft"]
        want_steps = [(round(s["x"], 2), round(s["d"], 2)) for s in sh["steps"]]
        got = [_steps(pts, lf) for pts in _contours(m, [s["role"] for s in sh["steps"]])]
        add("Biên dạng trục khớp hồ sơ thiết kế", len(got) == 2 and all(g == want_steps for g in got), "" if got == [want_steps] * 2 else str(got))
    elif sheet == "banh-rang":
        w = rec["wheel"]
        bad = _wheel(m, w, lf)
        add("Mặt cắt bánh răng khớp hồ sơ thiết kế", not bad, bad)
    else:
        bad = _assembly(m, rec, lf)
        add("Trục và khoảng cách trục trên bản lắp khớp hồ sơ thiết kế", not bad, bad)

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
    ext, (W, H) = bbox.extents(m, cache=cache), doc.header["$LIMMAX"][:2]
    add("Mọi nét nằm trong khung", ext.extmin.x >= X0 - .01 and ext.extmax.x <= W - 4.99 and ext.extmin.y >= Y0 - .01 and ext.extmax.y <= H - 4.99)
    return out


def check_report(rec, docx):
    out, add = _list("Thuyết minh")
    tables = [[[c.text for c in r.cells] for r in t.rows] for t in Document(docx).tables]
    shafts = [rec["input"]["shaft"], rec["shaft"]]
    rows = [r for t in tables if t[0][0] == "Đoạn trục" for r in t[1:]]
    want_rows = [(f"Ø{vn(s['d'], 2)}" + (s["tol"]["fit"] if s["tol"] else ""), vn(s["l"], 2)) for sh in shafts for s in sh["steps"]]
    add("Bảng kết cấu trục trong thuyết minh khớp hồ sơ", [tuple(r[1:]) for r in rows] == want_rows)
    keys = [r for t in tables if t[0][0] == "Then" for r in t[1:]]
    add("Bảng then trong thuyết minh khớp hồ sơ", [r[1] for r in keys] == [f"{k['b']} × {k['h']} × {k['l']}" for sh in shafts for k in sh["keys"]])
    rows = [r for t in tables if t[0][0] == "STT" for r in t[1:]]
    add("Bảng kê chi tiết trong thuyết minh khớp hồ sơ", rows == [[str(b["n"]), b["name"], str(b["qty"]), b["material"]] for b in rec["bom"]], f"{len(rows)} dòng")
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


def check_model(rec, folder):
    """Reopen the STEP file: parts, masses, overall size and interference."""
    import cadquery as cq
    out, add = _list("Mô hình 3D")
    asm = cq.Assembly.importStep(str(Path(folder) / STEP))
    items = [(c.name, c.name.split("|")[1], cq.Workplane(obj=c.obj).val().moved(c.loc)) for c in asm.children]
    bad = [n for n, _, s in items if not s.isValid()]
    add("STEP mở lại được, mọi khối hợp lệ", items and not bad, ", ".join(bad) or f"{len(items)} chi tiết")
    want = Counter()
    for b in rec["bom"]:
        want[b["part"]] += b["qty"]
    got = Counter(p for _, p, _ in items)
    add("Số chi tiết 3D khớp bảng kê", got == want, "" if got == want else f"3D {dict(got)}, bảng kê {dict(want)}")
    gaps = []
    for part, mass in (("shaft", rec["shaft"]["mass_kg"]), ("in_shaft", rec["input"]["shaft"]["mass_kg"]), ("wheel", rec["wheel"]["mass_kg"])):
        real = sum(s.Volume() for _, p, s in items if p == part) * 7.85e-6
        gaps.append((rec["parts"][part]["name"], real, mass))
    add("Khối lượng trục và bánh răng khớp hồ sơ trong 4%", all(abs(a / b - 1) < 0.04 for _, a, b in gaps), "; ".join(f"{n} {vn(a, 2)} / {vn(b, 2)} kg" for n, a, b in gaps))
    boxes = [s.BoundingBox() for _, _, s in items]
    span = lambda lo, hi: max(getattr(b, hi) for b in boxes) - min(getattr(b, lo) for b in boxes)
    size, z = rec["case"]["size"], (span("xmin", "xmax"), span("ymin", "ymax"), span("zmin", "zmax"))
    want = (size["length"], size["width"], size["height"] + 18)  # the breather stands 18 mm above the cover
    add("Kích thước bao 3D khớp hồ sơ", all(abs(a - b) < 0.05 for a, b in zip(z, want)), " × ".join(vn(v, 1) for v in z) + " mm, kể cả nút thông hơi")
    hit = []
    for (i, a), (j, b) in combinations(enumerate(items), 2):
        x, y = boxes[i], boxes[j]
        if all(min(getattr(x, k + "max"), getattr(y, k + "max")) - max(getattr(x, k + "min"), getattr(y, k + "min")) > 0.01 for k in "xyz"):
            v = a[2].intersect(b[2]).Volume()
            if v > 1:
                hit.append(f"{a[0]} / {b[0]}: {vn(v, 1)} mm³")
    add("Không có chi tiết nào đè lên nhau", not hit, "; ".join(hit))
    raw = (Path(folder) / GLB).read_bytes()
    nodes = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])["nodes"]
    add("File 3D cho trang web có cùng chi tiết với STEP", {n for n, _, _ in items} <= {n.get("name") for n in nodes})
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
    even = re.search(r"±([\d,]+)", txt)
    core = re.sub(r"\{.*\}", "", txt.replace("\\A1;", "")).strip("() ")
    g = re.fullmatch(r"(%%c|Ø)?([\d,]+)([a-zA-Z]+\d+(?:/[a-z]+\d+)?)?", core)
    if not g:
        return None
    dev = (round(_num(tol[1]), 3), round(_num(tol[2]), 3)) if tol else (round(_num(even[1]), 3), -round(_num(even[1]), 3)) if even else (None, None)
    return (bool(g[1]), round(_num(g[2]), 2), g[3] or "", *dev)


def _expected(rec, sheet):
    w = Counter()
    dim = lambda part, v, dia=False, fit="", dev=(None, None): w.update([(part, (dia, round(float(v), 2), fit, *dev))])
    if sheet == "banh-rang":
        g = rec["wheel"]
        dim("wheel", g["da"], True, "h8", g["da_dev"])
        dim("wheel", g["d"], True)
        dim("wheel", g["b"])
        dim("wheel", g["bore"], True, "H7", g["bore_dev"])
        dim("wheel", g["key_b"], False, "Js9", g["key_dev"])
        dim("wheel", g["depth"], False, "", g["depth_dev"])
        if g["hub_l"] > g["b"]:
            dim("wheel", g["hub_l"])
            dim("wheel", g["hub_d"], True)
        if g["rim"]:
            dim("wheel", g["rim"], True)
            dim("wheel", g["hole_pcd"], True)
            dim("wheel", g["web"])
        return w
    if sheet == "lap":
        c = rec["case"]
        for v in (c["aw"], c["height"], 2 * c["face"], *c["size"].values()):
            dim("case", v)
        for part, brg, r in (("brg_in", "in_coupling", rec["input"]), ("brg_out", "coupling", rec)):
            dim(part, r["bearing"]["d"], True, "k6")
            dim(part, r["bearing"]["D"], True, "H7")
            dim(brg, r["shaft"]["steps"][-1]["d"], True, "k6")
        dim("wheel", rec["wheel"]["bore"], True, "H7/k6")
        return w
    pre, sh = ("", rec["shaft"]) if sheet == "truc-ra" else ("in_", rec["input"]["shaft"])
    for s in sh["steps"]:
        t = s["tol"]
        dim(s["role"], s["d"], True, t["fit"] if t else "", t["dev"] if t else (None, None))
        dim(s["role"], s["l"])
    dim(pre + "shaft", sh["length"])
    for k in sh["keys"]:
        tag = pre + "key_" + k["tag"]
        dim(tag, k["l"])
        dim(tag, k["offset"])
        dim(tag, k["b"], False, "N9", k["b_dev"])
        dim(tag, k["depth"], False, "", k["depth_dev"])
    return w


def _closed(m, part):
    return [list(e.get_points("xy")) for e in m.query("LWPOLYLINE") if e.dxf.layer == PART and e.closed and part_of(e) == part]


def _wheel(m, w, lf):
    """The section is cut back into radii: every boundary radius of the blank must be there, on both sides of the axis."""
    sec = [p for p in _closed(m, "wheel") if min(x for x, _ in p) < 200]  # the bore view stands to the right
    ys, xs = [y for p in sec for _, y in p], [x for p in sec for x, _ in p]
    if not ys:
        return "không có mặt cắt"
    mid = (max(ys) + min(ys)) / 2
    up, low = ({round((y - mid) * q * 2 * lf, 2) for y in ys if (y - mid) * q > 0} for q in (1, -1))
    need = {round(v, 2) for v in (w["da"], w["df"], *((w["rim"], w["hole_pcd"] - w["hole_d"], w["hole_pcd"] + w["hole_d"]) if w["rim"] else ()), *((w["hub_d"],) if w["hub_l"] > w["b"] else ()))}
    lost = sorted((need | {round(2 * w["depth"] - w["bore"], 2)}) - up) + sorted((need | {round(w["bore"], 2)}) - low)
    wide = round((max(xs) - min(xs)) * lf, 2)
    return "; ".join([f"thiếu biên Ø{vn(v, 2)}" for v in lost] + ([f"rộng {wide}"] if abs(wide - max(w["hub_l"], w["b"])) > 0.02 else []))


def _assembly(m, rec, lf):
    bad = []
    for sh in (rec["shaft"], rec["input"]["shaft"]):
        for s in sh["steps"]:
            sizes = [(round((max(x) - min(x)) * lf, 2), round((max(y) - min(y)) * lf, 2)) for x, y in (zip(*p) for p in _closed(m, s["role"]))]
            if not any(abs(a - s["d"]) < 0.02 and abs(b - s["l"]) < 0.02 for a, b in sizes):
                bad.append(f"{rec['parts'][s['role']]['name']}: {sizes}")
    axis = [next((e.dxf.start.x for e in m.query("LINE") if e.dxf.layer == AXIS and part_of(e) == p), None) for p in ("in_shaft", "shaft")]
    if None in axis or abs((axis[1] - axis[0]) * lf - rec["case"]["aw"]) > 0.02:
        bad.append("khoảng cách hai đường tâm")
    return "; ".join(bad)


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
