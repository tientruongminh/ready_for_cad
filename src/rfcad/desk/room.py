"""Read a data room folder once and write everything the web app needs: one JSON file, page images and the downloads."""
import csv
import json
import shutil
from pathlib import Path

import pymupdf

from . import check, extract

DPI = 130


def _doc(row, folder):
    d = {k: row[k] for k in ("number", "title", "type", "discipline", "rev", "status", "engineer", "file", "cad")}
    d["pdf"] = extract.pdf(folder / row["file"])
    d["dxf"] = extract.dxf(folder / row["cad"]) if row["cad"] else None
    return d


def images(pdf, folder):
    folder.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(pdf) as f:
        for n, p in enumerate(f, 1):
            p.get_pixmap(dpi=DPI).pil_save(folder / f"{pdf.stem}-{n}.webp", quality=82)


def read(folder):
    folder = Path(folder)
    project = json.loads((folder / "project.json").read_text())
    with open(folder / "register.csv", newline="") as h:
        docs = [_doc(r, folder) for r in csv.DictReader(h)]
    links = project["links"]
    incoming = []
    for pdf in sorted((folder / "incoming").glob("*.pdf")) if (folder / "incoming").is_dir() else []:
        cad = pdf.with_suffix(".dxf")
        incoming.append({"file": pdf.name, "cad": cad.name if cad.exists() else "", "pdf": extract.pdf(pdf), "dxf": extract.dxf(cad) if cad.exists() else None})
    return {"name": project["name"], "docs": docs, "links": links, "model": extract.step(folder / links["model"]) if links else {}, "incoming": incoming}


def current(docs):
    return {d["number"]: d for d in docs if d["status"] == "current"}


def findings(room):
    return check.run(current(room["docs"]), room["model"], room["links"])


def build(sample, out):
    """`sample` holds one folder per project."""
    sample, out = Path(sample), Path(out)
    if out.exists():
        shutil.rmtree(out)
    data = {}
    for folder in sorted(p for p in sample.iterdir() if p.is_dir()):
        room = data[folder.name] = read(folder)
        files = out / "files" / folder.name
        files.mkdir(parents=True)
        for src in [*folder.glob("*.*"), *folder.glob("incoming/*.*")]:
            if src.suffix in (".pdf", ".dxf", ".step", ".glb"):
                # an incoming file has the same name as the one it replaces
                name = src.name if src.parent == folder else f"{src.stem}-incoming{src.suffix}"
                shutil.copy(src, files / name)
                if src.suffix == ".pdf":
                    images(files / name, out / "pages" / folder.name)
        for d in room["incoming"]:
            d["file"] = d["file"].replace(".pdf", "-incoming.pdf")
            d["cad"] = d["cad"].replace(".dxf", "-incoming.dxf")
    (out / "data.json").write_text(json.dumps(data, ensure_ascii=False))
    return data
