"""Cross-check the issued files. Fixed rules only: no model decides whether two numbers agree. Nothing is corrected, every difference goes to an engineer."""
import hashlib
import re

from . import text


def names(xs):
    return " and ".join(filter(None, [", ".join(xs[:-1]), xs[-1]]))


def number(s):
    m = re.search(r"\d[\d ]*\.?\d*", str(s))
    return float(m[0].replace(" ", "")) if m else None


def _read(at, docs, model):
    """One statement of one value -> evidence with its place in the file. value None means it could not be read."""
    if "model_item" in at:
        part = model.get(at["model_item"])
        return {"source": "3D model", "doc": "3D model", "item": at["model_item"], "value": part["measures"].get(at["measure"]) if part else None, "text": f"{part['name']}, {at['measure']}" if part else ""}
    d = docs.get(at["doc"])
    ev = {"source": f"{at['doc']} PDF", "doc": at["doc"], "value": None, "text": ""}
    if d is None:
        return ev
    ev |= {"rev": d["rev"], "file": d["file"]}
    if "dxf_dim" in at:
        ev["source"] = f"{at['doc']} DXF"
        ev["text"] = f"dimension '{at['dxf_dim']}'"
        if not d.get("dxf"):
            return ev
        hit = next((m for m in d["dxf"]["dims"] if m["role"] == at["dxf_dim"]), None)
        return ev | ({"value": number(hit["typed"]) if hit["typed"] else hit["value"], "file": d["cad"]} if hit else {})
    if "bom_item" in at or "table_row" in at:
        name, key, want = ("bom", "ITEM", at["bom_item"]) if "bom_item" in at else ("steps", "LOCATION", at["table_row"])
        table = d["pdf"]["tables"].get(name)
        row = table and next((r for r in table["rows"] if r[key]["text"] == want), None)
        if not row:
            return ev
        c = row[at.get("column", "DESCRIPTION")]
        m = re.search(at["find"], c["text"]) if "find" in at else None
        return ev | {"value": number(m[1] if m else c["text"]) if m or "find" not in at else None, "text": c["text"], "page": table["page"], "boxes": [c["box"]]}
    for p in d["pdf"]["pages"]:
        for l in p["lines"]:
            if m := re.search(at["find"], l["text"].replace(" | ", "  ")):
                return ev | {"value": number(m[1]), "text": l["text"].replace(" | ", "  "), "page": p["n"], "boxes": text.locate(p, m[0])}
    return ev


def _finding(kind, subject, message, owner, evidence):
    key = repr((kind, subject, [(e["source"], e.get("rev"), e.get("value")) for e in evidence]))
    return {"id": hashlib.sha1(key.encode()).hexdigest()[:10], "kind": kind, "subject": subject, "message": message, "owner": owner, "evidence": evidence}


def run(docs, model, links):
    """`docs`: current documents by number. -> (findings, checks done)"""
    out, done = [], 0
    if not links:
        return out, done
    for n, d in docs.items():
        t = d["pdf"]["title"]
        for field, want in (("DRAWING NO", n), ("REV", d["rev"])):
            got, done = t.get(field), done + 1
            where = {"source": f"{n} PDF", "doc": n, "rev": d["rev"], "file": d["file"], "page": got["page"] if got else 1, "boxes": [got["box"]] if got else [], "value": got["text"] if got else None}
            if not got or got["text"] != want:
                said = f"says {got['text']}" if got else "could not be read"
                out.append(_finding("revision" if field == "REV" else "number", n, f"The title block {said}. The register says {want}.", d["engineer"], [where, {"source": "Register", "doc": "Register", "value": want}]))
            if d.get("dxf") and got and (cad := d["dxf"]["title"].get(field.replace(" ", "_"))) != got["text"]:
                out.append(_finding("revision" if field == "REV" else "number", f"{n} DXF", f"The DXF title block says {cad}. The PDF says {got['text']}.", d["engineer"], [where, {"source": f"{n} DXF", "doc": n, "value": cad}]))
    ga = docs[links["ga"]]
    base = {"source": f"{links['ga']} PDF", "doc": links["ga"], "rev": ga["rev"], "file": ga["file"]}
    refs = ga["pdf"]["tables"].get("references", {"page": 1, "rows": []})
    for r in refs["rows"]:
        n, rev, done = r["REFERENCE DRAWING"]["text"], r["AT REV"]["text"], done + 1
        now = docs.get(n, {}).get("rev")
        if rev != now:
            out.append(_finding("reference", n, f"{links['ga']} refers to {n} at revision {rev}. The current revision is {now or 'not in the register'}.", ga["engineer"],
                                [base | {"page": refs["page"], "boxes": [r["AT REV"]["box"]], "value": rev}, {"source": "Register", "doc": "Register", "value": now}]))
    bom = ga["pdf"]["tables"].get("bom", {"page": 1, "rows": []})
    listed = {r["ITEM"]["text"]: r for r in bom["rows"]}
    for item in sorted({*listed, *model}, key=int):
        r, part, done = listed.get(item), model.get(item), done + 1
        a = base | {"page": bom["page"], "boxes": [r["QTY"]["box"], r["DESCRIPTION"]["box"]] if r else [], "value": number(r["QTY"]["text"]) if r else None, "text": r["DESCRIPTION"]["text"] if r else "not listed"}
        b = {"source": "3D model", "doc": "3D model", "item": item, "value": part["count"] if part else None, "text": part["name"] if part else "not modelled"}
        if not r or not part:
            out.append(_finding("missing", f"Item {item}", f"{part['name']} is in the 3D model but not in the parts list." if part else f"{r['DESCRIPTION']['text']} is in the parts list but not in the 3D model.", ga["engineer"], [a, b]))
        elif a["value"] != b["value"]:
            out.append(_finding("quantity", f"Item {item}", f"{part['name']}: the parts list says {a['value']:g}, the 3D model has {b['value']}.", ga["engineer"], [a, b]))
        if r and (u := number(r["UNIT KG"]["text"])) is not None:
            done += 1
            if abs(u * a["value"] - number(r["TOTAL KG"]["text"])) > .051 * a["value"] + .051:
                out.append(_finding("sum", f"Item {item}", f"{a['value']:g} x {u:g} kg is not {r['TOTAL KG']['text']} kg.", ga["engineer"], [a | {"boxes": [r["UNIT KG"]["box"], r["TOTAL KG"]["box"]]}]))
    for link in links["values"]:
        ev, done = [_read(at, docs, model) for at in link["at"]], done + 1
        for e in ev:
            e["unit"] = link["unit"]
        owner = lambda e: docs[e["doc"]]["engineer"] if e["doc"] in docs else links["owner_3d"]
        blind = [e for e in ev if e["value"] is None]
        if blind:
            out.append(_finding("unread", link["name"], f"Could not read this value in {', '.join(e['source'] for e in blind)}. Check it by hand.", owner(blind[0]), ev))
        groups = []
        for e in ev:
            if e["value"] is None:
                continue
            g = next((g for g in groups if abs(g[0]["value"] - e["value"]) <= link.get("tolerance", .05)), None)
            groups.append([e]) if g is None else g.append(e)
        if len(groups) > 1:
            groups.sort(key=lambda g: -len({e["doc"] for e in g}))
            odd = groups[-1]
            for e in odd:
                e["odd"] = True
            parts = [f"{g[0]['value']:g} {link['unit']} in {names([e['source'] for e in g])}" for g in groups]
            out.append(_finding("value", link["name"], "; ".join(parts) + ".", owner(odd[0]), ev))
    return out, done
