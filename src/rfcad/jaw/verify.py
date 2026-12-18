"""Reopen the jaw crusher files and compare them with the record. The expected dimensions are rebuilt from the record, not from the drawing code."""
import json
import struct
from collections import Counter
from itertools import combinations
from math import hypot
from pathlib import Path

from docx import Document
from ezdxf import bbox, recover
from ezdxf.addons import MTextExplode

from ..sheet import X0, Y0, fnum
from ..verify import _list, _overlap, _parse, part_of
from . import kin
from .sheets import SHEETS
from .tables import DENSITY, GROOVE

REPORT, STEP, GLB = "calculation-report.docx", "jaw-crusher.step", "jaw-crusher.glb"
# 3D part -> (mass value in the record, density)
MASS = {"ecc_shaft": ("m_shaft", "steel"), "flywheel": ("m_flywheel", "iron"), "sheave": ("m_sheave", "iron"),
        "pitman": ("m_pitman", "steel"), "fixed_jaw": ("m_fixed", "steel"), "swing_jaw": ("m_swing", "steel")}


def check_files(rec, folder):
    return [c for s in SHEETS for c in check_sheet(rec, s, Path(folder) / f"{s}.dxf")] + check_report(rec, Path(folder) / REPORT)


def check_sheet(rec, sheet, dxf):
    out, add = _list(SHEETS[sheet])
    doc, audit = recover.readfile(dxf)
    m = doc.modelspace()
    add("DXF reopens without structural errors", not audit.errors, f"{len(audit.errors)} errors")
    add("Units are millimetres", doc.units == 4)
    lost = [e.dxftype() for e in m if part_of(e) not in rec["parts"]]
    add("Every entity is tagged with a part", not lost, ", ".join(lost) or f"{len(m)} entities")
    shown, lies = Counter(), []
    for d in m.query("DIMENSION"):
        true = d.get_measurement() * d.override().get("dimlfac")
        txt = next(e.text for e in d.virtual_entities() if e.dxftype() == "MTEXT")
        p = _parse(txt)
        if p is None or abs(p[1] - true) > 0.01:
            lies.append(f"{txt} ≠ {true:.3f}")
        shown[(part_of(d), p)] += 1
    add("Dimension text matches the geometry", not lies, "; ".join(lies))
    want = expected(rec, sheet)
    add("Dimension set matches the design record", shown == want,
        f"missing {list((want - shown).elements())}, extra {list((shown - want).elements())}" if shown != want else f"{sum(want.values())} dimensions")
    cache, boxes = bbox.Cache(), []
    for e in m:
        for q in e.virtual_entities() if e.dxftype() == "DIMENSION" else [e]:
            if q.dxftype() == "TEXT":
                boxes.append((q.plain_text(), bbox.extents([q], cache=cache)))
            elif q.dxftype() == "MTEXT":
                name, tmp = q.plain_text(), doc.blocks.new_anonymous_block()
                with MTextExplode(tmp) as x:
                    x.explode(q)
                boxes.append((name, bbox.extents(tmp, cache=cache)))
    clash = [f"{a} / {b}" for i, (a, A) in enumerate(boxes) for b, B in boxes[i + 1:] if _overlap(A, B)]
    add("No overlapping text", not clash, "; ".join(clash))
    ext, (W, H) = bbox.extents(m, cache=cache), doc.header["$LIMMAX"][:2]
    add("Everything lies inside the frame", ext.extmin.x >= X0 - .01 and ext.extmax.x <= W - 4.99 and ext.extmin.y >= Y0 - .01 and ext.extmax.y <= H - 4.99,
        f"{ext.extmin.x:.1f}…{ext.extmax.x:.1f} × {ext.extmin.y:.1f}…{ext.extmax.y:.1f}")
    return out


def expected(rec, sheet):
    w = Counter()
    dim = lambda part, v, dia=False, fit="", dev=None: w.update([(part, (dia, round(float(v), 2), fit, *((round(dev[0], 3), round(dev[1], 3)) if dev else (None, None))))])
    g, v = rec["geo"], rec["values"]
    if sheet == "shaft":
        st, key = g["shaft"], g["key"]
        for s in st:
            dim("ecc_shaft", s["d"], True, s["fit"], s["dev"])
        dim("ecc_shaft", 2 * st[0]["y1"])
        for s in st[1:]:
            dim("ecc_shaft", s["l"])
        dim("ecc_shaft", 2 * st[-1]["y1"])
        dim("ecc_shaft", st[0]["off"])
        dim("keys", key["l"])
        dim("keys", key["b"])
        dim("keys", key["t1"])
    elif sheet == "wheel":
        h = g["wheel"]
        R = h["D"] / 2 + 6
        dim("sheave", GROOVE["pitch"])
        dim("sheave", h["rim"])
        dim("flywheel", h["hub"])
        dim("flywheel", h["web"])
        for d in (2 * R, 2 * (R - h["tr"]), 2 * h["hub_r"], 2 * h["holes"][2], h["holes"][1]):
            dim("flywheel", d, True)
        dim("flywheel", h["bore"], True, "H7", h["bore_dev"])
    elif sheet == "kinematics":
        k = rec["kin"]
        sw = [q["gap"] for q in kin.sweep(kin.linkage(k["O"], k["e"], k["B"], k["lt"], k["E0"], k["T0"]), k["face"][0], k["face"][1])]
        dim("swing_jaw", min(sw))
        dim("swing_jaw", max(sw))
        dim("fixed_jaw", v["height"]["value"])
        dim("pitman", k["lp"])
        dim("toggle", v["toggle_l"]["value"])
    else:
        dim("frame", v["size_l"]["value"])
        dim("frame", v["size_h"]["value"])
        dim("frame", v["size_w"]["value"])
        dim("frame", 2 * g["frame_y"]["yi"])
        O, mo = rec["kin"]["O"], g["motor"]
        dim("belts", hypot(mo["x"] - O[0], mo["z"] - O[1]))
    return w


def check_report(rec, docx):
    out, add = _list("Report")
    tables = [[[c.text for c in r.cells] for r in t.rows] for t in Document(docx).tables]
    rows = [r for t in tables if t[0][0] == "Shaft step" for r in t[1:]]
    add("Shaft layout table in the report matches the record", [tuple(r[1:]) for r in rows] == [(f"Ø{fnum(s['d'], 2)}{s['fit']}", fnum(s["l"], 2)) for s in rec["geo"]["shaft"]])
    rows = [r for t in tables if t[0][0] == "No." for r in t[1:]]
    add("Parts list in the report matches the record", rows == [[str(b["n"]), b["name"], str(b["qty"]), b["material"]] for b in rec["bom"]], f"{len(rows)} rows")
    got = [[tuple(r) for r in x[1:]] for x in tables if x[0][0] == "Change"]
    add("Change log in the report matches the record", got == [[tuple(r) for r in c["changes"]] for c in rec.get("log", [])], f"{len(got)} changes")

    def same(s, val):
        if isinstance(val, str):
            return s.startswith(val)
        x = float(s.split()[0])
        return abs(x - val) <= max(0.006, abs(val) * 5e-4)
    cells = [r for t in tables if t[0][0] == "Quantity" for r in t[1:]]
    vals = [x for gr in dict.fromkeys(x["group"] for x in rec["values"].values()) for x in rec["values"].values() if x["group"] == gr]
    bad = [x["name"] for r, x in zip(cells, vals) if r[0] != x["name"] or not same(r[1], x["value"])]
    add("Calculation table in the report matches the record", len(cells) == len(vals) and not bad, ", ".join(bad) or f"{len(cells)} values")
    cells = [r for t in tables if t[0][0] == "Check" for r in t[1:]]
    bad = [c["name"] for r, c in zip(cells, rec["checks"]) if r[0] != c["name"] or not same(r[1], c["value"]) or not same(r[2][2:], c["limit"])]
    add("Check table in the report matches the record", len(cells) == len(rec["checks"]) and not bad, ", ".join(bad) or f"{len(cells)} checks")
    return out


def check_model(rec, folder):
    import cadquery as cq
    out, add = _list("3D model")
    asm = cq.Assembly.importStep(str(Path(folder) / STEP))
    items = [(c.name, c.name.split("|")[1], cq.Workplane(obj=c.obj).val().moved(c.loc)) for c in asm.children]
    bad = [n for n, _, s in items if not s.isValid()]
    add("STEP reopens, every solid valid", items and not bad, ", ".join(bad) or f"{len(items)} parts")
    want = Counter()
    for b in rec["bom"]:
        want[b["part"]] += b["qty"]
    got = Counter(p for _, p, _ in items)
    add("3D part count matches the parts list", got == want, "" if got == want else f"3D {dict(got)}, parts list {dict(want)}")
    gaps = []
    for part, (key, mat) in MASS.items():
        real = sum(s.Volume() for _, p, s in items if p == part) * DENSITY[mat]
        gaps.append((rec["parts"][part]["name"], real, rec["values"][key]["value"]))
    add("Masses of the main parts match the record within 4%", all(abs(a / b - 1) < 0.04 for _, a, b in gaps),
        "; ".join(f"{n} {fnum(a, 0)} / {fnum(b, 0)} kg" for n, a, b in gaps))
    boxes = [s.BoundingBox() for _, _, s in items]
    span = lambda lo, hi: max(getattr(b, hi) for b in boxes) - min(getattr(b, lo) for b in boxes)
    z = (span("xmin", "xmax"), span("ymin", "ymax"), span("zmin", "zmax"))
    v = rec["values"]
    want = (v["size_l"]["value"], v["size_w"]["value"], v["size_h"]["value"])
    add("3D overall size matches the record", all(abs(a - b) < 1 for a, b in zip(z, want)), " × ".join(fnum(x, 1) for x in z) + " mm")
    hit = []
    for (i, a), (j, b) in combinations(enumerate(items), 2):
        x, y = boxes[i], boxes[j]
        if all(min(getattr(x, k + "max"), getattr(y, k + "max")) - max(getattr(x, k + "min"), getattr(y, k + "min")) > 0.01 for k in "xyz"):
            vol = a[2].intersect(b[2]).Volume()
            if vol > 1:
                hit.append(f"{a[0]} / {b[0]}: {fnum(vol, 1)} mm³")
    add("No parts interfere", not hit, "; ".join(hit))
    raw = (Path(folder) / GLB).read_bytes()
    nodes = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])["nodes"]
    add("Web 3D file has the same parts as the STEP", {n for n, _, _ in items} <= {n.get("name") for n in nodes})
    return out
