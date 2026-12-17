"""Write the sample data room: two projects, the register, the links to check, and the list of planted mistakes."""
import csv
import json
import shutil
from pathlib import Path

from .. import cli
from . import papers, plant, sheets

REGISTER = [  # number, title, type, discipline, rev, status, engineer, file, cad
    ("204-G-001", "Head end general arrangement", "drawing", "mechanical", "C", "current", "M. Tran", "204-G-001.pdf", "204-G-001.dxf"),
    ("204-M-010", "Head shaft detail", "drawing", "mechanical", "C", "current", "L. Pham", "204-M-010.pdf", "204-M-010.dxf"),
    ("204-M-011", "Head pulley fabrication", "drawing", "mechanical", "B", "current", "L. Pham", "204-M-011.pdf", "204-M-011.dxf"),
    ("204-S-001", "Base plate and hold-down detail", "drawing", "structural", "B", "current", "D. Ngo", "204-S-001.pdf", "204-S-001.dxf"),
    ("204-V-003", "Split plummer block PB-110 (scan)", "vendor data", "mechanical", "2", "current", "L. Pham", "204-V-003.pdf", ""),
    ("204-D-001", "Gear reducer datasheet", "datasheet", "mechanical", "B", "current", "M. Tran", "204-D-001.pdf", ""),
    ("204-SP-001", "Mechanical design criteria", "specification", "mechanical", "2", "current", "M. Tran", "204-SP-001.pdf", ""),
    ("204-SP-001", "Mechanical design criteria", "specification", "mechanical", "1", "superseded", "M. Tran", "204-SP-001_rev1.pdf", ""),
    ("204-SP-002", "Structural steel and surface treatment", "specification", "structural", "0", "current", "D. Ngo", "204-SP-002.pdf", ""),
    ("204-QA-001", "Inspection and test plan", "test plan", "quality", "1", "current", "H. Vu", "204-QA-001.pdf", ""),
    ("204-MN-001", "Maintenance manual, head end", "manual", "mechanical", "0", "current", "M. Tran", "204-MN-001.pdf", "")]
OTHER = [("310-SP-001", "Mechanical design criteria", "specification", "mechanical", "0", "current", "K. Bui", "310-SP-001.pdf", "")]

# One engineering value that several files state. Set up once per project by an engineer; `at` says where each file states it.
LINKS = {"model": "204-model.step", "ga": "204-G-001", "owner_3d": "M. Tran", "values": [
    {"name": "Base plate thickness", "unit": "mm", "at": [
        {"doc": "204-G-001", "bom_item": "8", "find": r"PL(\d+) x"}, {"doc": "204-S-001", "find": r"BASE PLATE (\d+) THK"}, {"doc": "204-S-001", "dxf_dim": "base plate"}, {"model_item": "8", "measure": "thickness"}]},
    {"name": "Bearing seat diameter, drive side", "unit": "mm", "at": [
        {"doc": "204-M-010", "table_row": "BEARING SEAT, DRIVE SIDE", "column": "DIA"}, {"doc": "204-M-010", "dxf_dim": "bearing seat, drive side"}, {"doc": "204-G-001", "bom_item": "5", "find": r"Ø(\d+)"}, {"doc": "204-V-003", "find": r"SHAFT BORE\s+(\d+)"}, {"model_item": "5", "measure": "bore"}]},
    {"name": "Pulley shell diameter", "unit": "mm", "at": [
        {"doc": "204-G-001", "bom_item": "1", "find": r"Ø(\d+)"}, {"doc": "204-M-011", "find": r"SHELL Ø(\d+)"}, {"doc": "204-M-011", "dxf_dim": "shell od"}, {"model_item": "1", "measure": "diameter"}]},
    {"name": "Head shaft mass", "unit": "kg", "tolerance": .5, "at": [
        {"doc": "204-G-001", "bom_item": "4", "column": "UNIT KG"}, {"doc": "204-M-010", "find": r"FINISHED MASS ([\d.]+) KG"}, {"model_item": "4", "measure": "mass"}]},
    {"name": "Plummer block centre height", "unit": "mm", "at": [{"doc": "204-V-003", "find": r"CENTRE HEIGHT\s+(\d+)"}, {"model_item": "5", "measure": "centre height"}]}]}

PLANTED = [
    {"kind": "value", "subject": "Base plate thickness", "what": "204-S-001 says 25 mm, the general arrangement and the 3D model say 20 mm"},
    {"kind": "value", "subject": "Bearing seat diameter, drive side", "what": "The PDF of 204-M-010 still shows 115, its DXF and all other files show 110"},
    {"kind": "quantity", "subject": "Item 10", "what": "Parts list says 4 tie beams, the 3D model has 3"},
    {"kind": "missing", "subject": "Item 21", "what": "Coupling guard is in the 3D model but not in the parts list"},
    {"kind": "revision", "subject": "204-M-011", "what": "Title block says revision A, the register says B"},
    {"kind": "reference", "subject": "204-M-010", "what": "The general arrangement refers to revision B, the current one is C"}]


def make(root, fault=True, reducer=None):
    root = Path(root)
    if reducer is None:
        reducer = root.parent / f"{root.name}-reducer"
        if not (reducer / "record.json").exists():
            cli.run(json.dumps(plant.REDUCER), reducer)
    if root.exists():
        shutil.rmtree(root)
    a, b = root / "CV-204", root / "SC-310"
    a.mkdir(parents=True)
    b.mkdir()
    good = plant.facts()
    parts, geo = plant.build(good, reducer)
    rows = plant.bom(good, geo)
    sheets.ga(parts, geo, rows, a, fault)
    sheets.shaft(good, a, fault)
    sheets.pulley(good, a, fault)
    sheets.base(good, a, fault)
    sheets.vendor(good, a, a / "204-V-003.pdf")
    papers.all_papers(a, reducer)
    if fault:  # the corrected drawing an engineer would send back
        (a / "incoming").mkdir()
        sheets.base(good, a / "incoming", False, "C")
    papers.other_project(b)
    if fault:
        parts, geo = plant.build({**good, "ties": 3, "guard": True}, reducer)
    plant.export(parts, a / "204-model.step", a / "204-model.glb")
    for folder, rows_, name in ((a, REGISTER, "CV-204 Transfer conveyor"), (b, OTHER, "SC-310 Screening station")):
        with open(folder / "register.csv", "w", newline="") as h:
            w = csv.writer(h)
            w.writerow(["number", "title", "type", "discipline", "rev", "status", "engineer", "file", "cad"])
            w.writerows(rows_)
        (folder / "project.json").write_text(json.dumps({"name": name, "links": LINKS if folder == a else None}, indent=1, ensure_ascii=False))
    (root / "planted.json").write_text(json.dumps(PLANTED if fault else [], indent=1))
    return root
