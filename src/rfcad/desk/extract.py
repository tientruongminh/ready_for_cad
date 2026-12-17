"""Read drawings back: PDF text with positions, ruled tables, title blocks, scans by OCR, DXF dimensions, STEP parts."""
import re
from functools import lru_cache

import pdfplumber

TITLE_LABELS = ("PROJECT", "TITLE", "DRAWING NO", "REV", "DATE", "STATUS", "SCALE", "CHECKED")
HEADS = {"bom": ("ITEM", "QTY", "DESCRIPTION", "MATERIAL", "UNIT KG", "TOTAL KG"), "references": ("REFERENCE DRAWING", "AT REV"), "steps": ("STEP", "LOCATION", "DIA", "LENGTH"), "revisions": ("REV", "DATE", "REVISION DESCRIPTION", "APPROVED")}
OCR_MIN = .80      # a scanned word below this confidence is sent to a person
RHO = 7.85e-6


def cell(page, x, y):
    """The ruled cell around a point: nearest line on each side."""
    v = [e["x0"] for e in page.vertical_edges if e["top"] - .5 <= y <= e["bottom"] + .5]
    h = [e["top"] for e in page.horizontal_edges if e["x0"] - .5 <= x <= e["x1"] + .5]
    l, r = [a for a in v if a < x], [a for a in v if a > x]
    t, b = [a for a in h if a < y], [a for a in h if a > y]
    return (max(l), max(t), min(r), min(b)) if l and r and t and b else None


def _mid(w):
    return (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2


def _inside(words, box):
    return " ".join(w["text"] for w in words if box[0] <= _mid(w)[0] <= box[2] and box[1] <= _mid(w)[1] <= box[3])


def grid(page, words, heads):
    """Find a table by its heading row, then walk down its ruled cells."""
    for first in (w for w in words if w["text"] == heads[0]):
        row = [first] + [next((w for w in words if w["text"] == h and abs(w["top"] - first["top"]) < 2 and w["x0"] > first["x0"]), None) for h in heads[1:]]
        if None in row:
            continue
        cols = [cell(page, *_mid(w)) for w in row]
        if None in cols:
            continue
        out, y = [], cols[0][3]
        while True:
            boxes = [cell(page, (c[0] + c[2]) / 2, y + 2) for c in cols]
            if any(b is None or abs(b[0] - c[0]) > 1 or abs(b[2] - c[2]) > 1 for b, c in zip(boxes, cols)):
                break
            out.append({h: {"text": _inside(words, b), "box": b} for h, b in zip(heads, boxes)})
            y = boxes[0][3]
        return out
    return []


def _lines(words, tol=2.5):
    """Words on one baseline become one line: segments joined by ' | ', each keeping its box."""
    rows = []
    for w in sorted(words, key=lambda w: (w["bottom"], w["x0"])):
        row = next((r for r in rows[-4:] if abs(r[0]["bottom"] - w["bottom"]) <= tol), None)
        rows.append([w]) if row is None else row.append(w)
    return [{"text": " | ".join(w["text"] for w in r), "segments": [{"text": w["text"], "box": [w["x0"], w["top"], w["x1"], w["bottom"]]} for w in r]}
            for r in (sorted(r, key=lambda w: w["x0"]) for r in rows)]


@lru_cache(1)
def _reader():
    import logging

    from rapidocr import RapidOCR
    logging.getLogger("RapidOCR").setLevel(logging.ERROR)
    return RapidOCR()


def _ocr(path, n, width):
    """-> words in PDF points with a confidence. The page is straightened by the median slope of its text."""
    import math
    import statistics

    import numpy as np
    import pymupdf
    pix = pymupdf.open(path)[n].get_pixmap(dpi=200)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3]
    r = _reader()(img)
    if r.boxes is None:
        return []
    k = width / pix.w
    slope = statistics.median(math.atan2(b[1][1] - b[0][1], b[1][0] - b[0][0]) for b in r.boxes if b[1][0] - b[0][0] > 60)
    out = []
    for b, t, s in zip(r.boxes, r.txts, r.scores):
        xs, ys = [p[0] * k for p in b], [p[1] * k for p in b]
        out.append({"text": t.strip(), "score": round(float(s), 3), "x0": float(min(xs)), "x1": float(max(xs)), "top": float(min(ys)), "bottom": float(max(ys)), "flat": float(max(ys) - math.tan(slope) * min(xs))})
    return out


def _below(words, label):
    """OCR title block: the text just under a label. The lowest label on the sheet is the title block."""
    squash = lambda s: s.replace(" ", "").replace(".", "").upper()
    for a in sorted((w for w in words if squash(w["text"]) == squash(label)), key=lambda w: -w["bottom"]):
        under = [w for w in words if 0 < w["top"] - a["top"] < 30 and w["x0"] - 6 < a["x0"] + 8 < w["x1"] + 14 and w is not a]
        if under:
            return min(under, key=lambda w: w["top"])
    return None


def pdf(path):
    """-> {pages: [{n, w, h, scan, lines}], title, tables, unsure}"""
    out = {"pages": [], "title": {}, "tables": {}, "unsure": []}
    with pdfplumber.open(path) as doc:
        for i, page in enumerate(doc.pages):
            words = page.extract_words(keep_blank_chars=True, x_tolerance=2, y_tolerance=2, use_text_flow=False)
            words = [{**w, "text": w["text"].strip()} for w in words if w.get("upright", True) and w["text"].strip()]
            scan = not words and bool(page.images)
            if scan:
                words = _ocr(path, i, float(page.width))
                flat = [{**w, "bottom": w["flat"]} for w in words]
                lines = _lines(flat, 4)
                boxes = {(w["text"], w["x0"]): w for w in words}
                for l in lines:
                    for s in l["segments"]:
                        w = boxes[(s["text"], s["box"][0])]
                        s["box"], s["score"] = [w["x0"], w["top"], w["x1"], w["bottom"]], w["score"]
                for label in TITLE_LABELS:
                    if w := _below(words, label):
                        out["title"][label] = {"text": w["text"], "box": [w["x0"], w["top"], w["x1"], w["bottom"]], "page": i + 1, "score": w["score"]}
                out["unsure"] += [{"page": i + 1, "text": w["text"], "score": w["score"], "box": [w["x0"], w["top"], w["x1"], w["bottom"]]} for w in words if w["score"] < OCR_MIN]
            else:
                lines = _lines(words)
                for name, heads in HEADS.items():
                    if rows := grid(page, words, heads):
                        out["tables"][name] = {"page": i + 1, "rows": rows}
                if any(w["text"] == "DRAWING NO" for w in words):
                    for label in TITLE_LABELS:  # the lowest match is the title block; the revision table sits above it
                        for w in sorted((w for w in words if w["text"] == label), key=lambda w: -w["top"])[:1]:
                            if box := cell(page, *_mid(w)):
                                out["title"][label] = {"text": _inside([x for x in words if x is not w], box), "box": box, "page": i + 1}
                elif i == 0:
                    for l in lines:
                        for s in l["segments"]:
                            for key, pat in (("DRAWING NO", r"Document No: (\S+)"), ("REV", r"Revision: (\S+)"), ("DATE", r"Date: (\S+)")):
                                if m := re.search(pat, s["text"]):
                                    out["title"][key] = {"text": m[1], "box": s["box"], "page": 1}
                    if lines:
                        out["title"]["TITLE"] = {"text": lines[0]["segments"][0]["text"], "box": lines[0]["segments"][0]["box"], "page": 1}
            out["pages"].append({"n": i + 1, "w": float(page.width), "h": float(page.height), "scan": scan, "lines": lines})
    return out


def dxf(path):
    """Title block attributes and every dimension with its measured value. A typed-over dimension is reported as such."""
    import ezdxf
    doc = ezdxf.readfile(path)
    out = {"title": {}, "dims": []}
    for e in doc.modelspace():
        if e.dxftype() == "INSERT" and e.dxf.name == "TITLE":
            out["title"] = {a.dxf.tag: a.dxf.text for a in e.attribs}
        elif e.dxftype() == "DIMENSION":
            lfac = e.get_dim_style_override().get("dimlfac", 1) if hasattr(e, "get_dim_style_override") else e.override().get("dimlfac", 1)
            text = e.dxf.get("text", "") or "<>"
            role = next((v for c, v in e.get_xdata("DESK") if c == 1000), None) if e.has_xdata("DESK") else None
            out["dims"].append({"role": role, "value": round(e.get_measurement() * lfac, 2), "typed": None if "<>" in text else text})
    return out


def step(path):
    """Parts of a STEP assembly named 'item|instance|name|k' -> {item: {name, count, measures}}"""
    import cadquery as cq
    items, seen = {}, set()
    for c in cq.Assembly.importStep(str(path)).children:
        item, n, name, _ = c.name.split("|")
        if (item, n) in seen:
            continue
        seen.add((item, n))
        if item in items:
            items[item]["count"] += 1
            continue
        s = cq.Workplane(obj=c.obj).val().moved(c.loc)
        b = s.BoundingBox()
        cyl = [(f._geomAdaptor().Cylinder().Radius(), f._geomAdaptor().Cylinder().Axis().Location()) for f in s.Faces() if f.geomType() == "CYLINDER"]
        m = {"thickness": min(b.xlen, b.ylen, b.zlen), "mass": s.Volume() * RHO}
        if cyl:
            small = min(cyl, key=lambda q: q[0])
            m |= {"bore": 2 * small[0], "diameter": 2 * max(q[0] for q in cyl), "centre height": small[1].Z() - b.zmin}
        items[item] = {"name": re.sub(r" part \d+$", "", name), "count": 1, "measures": {k: round(v, 1) for k, v in m.items()}}
    return items
