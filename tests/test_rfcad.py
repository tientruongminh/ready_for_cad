import json
import math
import shutil

import ezdxf
import pytest
from docx import Document

from rfcad import brief, chat, llm
from rfcad.calc import PARTS, DesignError, design
from rfcad.cli import build, run
from rfcad.sheet import APP, PART
from rfcad.verify import SHEETS, STEP, check_files, check_model

DE01 = {"p_out_kw": 5.5, "n_in_rpm": 1450, "ratio": 4, "life_h": 20000}


def failed(rec, d):
    return [c["name"] for c in check_files(rec, d) if not c["ok"]]


def claude_says(monkeypatch, answer):
    class P:
        returncode, stdout, stderr = 0, json.dumps({"is_error": False, "structured_output": answer}), ""
    monkeypatch.setattr(llm.subprocess, "run", lambda *a, **k: P)


def edit(monkeypatch, rec, set_=(), reset=(), action="change", reply=""):
    claude_says(monkeypatch, {"action": action, "set": dict(set_), "reset": list(reset), "reply": reply})
    return chat.respond(rec, "request")


def clean(rec):
    return [c for c in rec["file_checks"] if not c["ok"]] == []


@pytest.fixture(scope="session")
def once(tmp_path_factory):
    d = tmp_path_factory.mktemp("de01")
    rec = run(json.dumps(DE01), d)
    assert clean(rec)
    return rec, d


@pytest.fixture
def made(once, tmp_path):
    d = shutil.copytree(once[1], tmp_path / "v1")
    return json.loads((d / "record.json").read_text()), d


def test_torque_matches_power():
    rec = design(DE01)
    t2 = next(v["value"] for v in rec["values"].values() if v["unit"] == "N·mm" and abs(v["value"] - 5500 / (2 * math.pi * 362.5 / 60) * 1000) < 100)
    assert t2 == pytest.approx(144_890, rel=1e-3)


@pytest.mark.parametrize("bad", [{"ratio": 9}, {"p_out_kw": None}, {"n_in_rpm": 10}])
def test_out_of_range_is_refused(bad):
    with pytest.raises(DesignError):
        design(DE01 | bad)


@pytest.mark.parametrize("p,n,u", [(0.5, 2900, 2), (1.5, 720, 6), (15, 1450, 3.15), (30, 2900, 4)])
def test_other_sizes(tmp_path, p, n, u):
    rec = run(json.dumps({"p_out_kw": p, "n_in_rpm": n, "ratio": u, "life_h": 20000}), tmp_path)
    assert clean(rec)


def test_typed_over_dimension_is_caught(made):
    rec, d = made
    doc = ezdxf.readfile(d / "truc-ra.dxf")
    dim = next(e for e in doc.modelspace().query("DIMENSION") if abs(e.get_measurement() - 55) < 1e-6)
    next(e for e in doc.blocks.get(dim.dxf.geometry) if e.dxftype() == "MTEXT").text = "%%c56"
    doc.saveas(d / "truc-ra.dxf")
    assert "Dimension text matches the geometry" in failed(rec, d)


def test_moved_outline_is_caught(made):
    rec, d = made
    doc = ezdxf.readfile(d / "truc-ra.dxf")
    o = next(e for e in doc.modelspace().query("LWPOLYLINE") if e.dxf.layer == PART and not e.closed)
    pts = o.get_points("xyb")
    o.set_points([(x, y + 1 if i in (4, 5) else y, b) for i, (x, y, b) in enumerate(pts)], format="xyb")
    doc.saveas(d / "truc-ra.dxf")
    assert "Shaft outline matches the design record" in failed(rec, d)


def test_deleted_dimension_is_caught(made):
    rec, d = made
    doc = ezdxf.readfile(d / "truc-ra.dxf")
    m = doc.modelspace()
    m.delete_entity(m.query("DIMENSION").first)
    doc.saveas(d / "truc-ra.dxf")
    assert "Dimension set matches the design record" in failed(rec, d)


def test_overlapping_text_is_caught(made):
    rec, d = made
    doc = ezdxf.readfile(d / "truc-ra.dxf")
    t = doc.modelspace().query("TEXT").first
    doc.modelspace().add_entity(t.copy())
    doc.saveas(d / "truc-ra.dxf")
    assert "No overlapping text" in failed(rec, d)


def test_edited_report_is_caught(made):
    rec, d = made
    doc = Document(d / "thuyet-minh.docx")
    next(t for t in doc.tables if t.cell(0, 0).text == "Shaft step").cell(1, 1).text = "Ø41k6"
    doc.save(d / "thuyet-minh.docx")
    assert "Shaft layout table in the report matches the record" in failed(rec, d)


@pytest.mark.parametrize("answer,msg", [
    ({"p_out_kw": 5.5, "n_in_rpm": 1450, "ratio": 4, "life_h": None}, "required life"),
    (DE01 | {"other_type": "worm gear reducer"}, "worm gear"),
])
def test_brief_gaps_are_refused(monkeypatch, answer, msg):
    claude_says(monkeypatch, answer)
    with pytest.raises(DesignError, match=msg):
        brief.read("x")


def test_lost_zero_in_report_is_caught(made):
    rec, d = made
    doc = Document(d / "thuyet-minh.docx")
    cell = next(r.cells[1] for t in doc.tables for r in t.rows if r.cells[0].text == "Bending moment at wheel")
    assert cell.text == "64750 N·mm"
    cell.text = "6475 N·mm"
    doc.save(d / "thuyet-minh.docx")
    assert "Calculation table in the report matches the record" in failed(rec, d)


def test_swapped_part_name_is_caught(made):
    rec, d = made
    doc = ezdxf.readfile(d / "truc-ra.dxf")
    dim = next(e for e in doc.modelspace().query("DIMENSION") if abs(e.get_measurement() - 55) < 1e-6)
    dim.set_xdata(APP, [(1000, "gear")])
    doc.saveas(d / "truc-ra.dxf")
    assert "Dimension set matches the design record" in failed(rec, d)


def test_untagged_line_is_caught(made):
    rec, d = made
    doc = ezdxf.readfile(d / "truc-ra.dxf")
    doc.modelspace().add_line((100, 100), (110, 100))
    doc.saveas(d / "truc-ra.dxf")
    assert failed(rec, d) == ["Every entity is tagged with a part"]


def test_svg_covers_every_part(made):
    rec, d = made
    svg = "".join((d / f"{s}.svg").read_text() for s in SHEETS)
    assert {p for p in rec["parts"] if f'data-part="{p}"' in svg} == set(rec["parts"])
    assert 'data-part=""' not in svg


def test_chat_change_rebuilds_files(made, monkeypatch):
    rec, d = made
    new, _, _ = edit(monkeypatch, rec, {"d_coupling": 40, "p_out_kw": None})
    assert new["shaft"]["steps"][4]["d"] == 40 and rec["shaft"]["steps"][4]["d"] == 35
    assert any(c[0] == "Coupling seat" for c in new["log"][0]["changes"])
    assert clean(build(new, d / "v2"))
    back, _, _ = edit(monkeypatch, new, reset=["d_coupling"])
    assert json.dumps(back["shaft"]) == json.dumps(rec["shaft"]) and len(back["log"]) == 2


@pytest.mark.parametrize("pin,msg", [({"d_coupling": 22}, "Fatigue safety factor at coupling"), ({"d_coupling": 33}, "series"), ({"aw": 80}, "centre distance 80"), ({"aw": 100}, "contact"),
                                     ({"bearing": "6205"}, "shoulder|bearing"), ({"d_coupling": 40, "d_gear": 45}, "larger than the bearing seat")])
def test_unsafe_choice_is_refused(made, monkeypatch, pin, msg):
    with pytest.raises(DesignError, match=msg):
        edit(monkeypatch, made[0], pin)


def test_answer_changes_nothing_and_flags_unknown_numbers(made, monkeypatch):
    new, _, odd = edit(monkeypatch, made[0], action="answer", reply="Ø35 because 33.09 mm is required; factor 7.95; torque 144.9 N·m; bearing 6208; deflection 0.037 mm, load 8123 N.")
    assert new is None and odd == ["0.037", "8123"]


def test_svg_keeps_accents_separate():
    from types import SimpleNamespace

    from ezdxf.fonts import fonts

    from rfcad.viewer import Svg
    b = Svg(297)
    b.entity_stack.append((SimpleNamespace(dxftype=lambda: "TEXT"), None))
    b.draw_filled_paths([fonts.make_font("LiberationSans-Regular.ttf", 5).text_path("\u1ebf")], None)
    assert b.out[-1].count("M") == 4  # body, its counter, circumflex, acute


def spoil(d, sheet, change):
    doc = ezdxf.readfile(d / f"{sheet}.dxf")
    change(doc.modelspace())
    doc.saveas(d / f"{sheet}.dxf")


def shift(part, layer=PART):
    def change(m):
        e = max((e for e in m.query("LWPOLYLINE") if e.dxf.layer == layer and e.closed and e.get_xdata(APP)[0][1] == part), key=lambda e: len(e))
        pts = e.get_points("xyb")
        top = max(y for _, y, _ in pts)
        e.set_points([(x, y + 1 if y == top else y, b) for x, y, b in pts], format="xyb")
    return change


@pytest.mark.parametrize("sheet,part,name", [("banh-rang", "wheel", "Wheel section matches the design record"), ("lap", "gear", "Shafts and centre distance on the assembly match the design record")])
def test_moved_edge_on_other_sheets_is_caught(made, sheet, part, name):
    rec, d = made
    spoil(d, sheet, shift(part))
    assert name in failed(rec, d)


@pytest.mark.parametrize("sheet", SHEETS)
def test_lost_dimension_is_caught_on_every_sheet(made, sheet):
    rec, d = made
    spoil(d, sheet, lambda m: m.delete_entity(m.query("DIMENSION").first))
    assert "Dimension set matches the design record" in failed(rec, d)


def test_wrong_solid_is_caught(made):
    import cadquery as cq
    rec, d = made
    asm, out = cq.Assembly.importStep(str(d / STEP)), cq.Assembly(name="x")
    for c in asm.children:
        if "|bushing|" in c.name:
            continue
        out.add(c.obj, name=c.name, loc=cq.Location((0, -3, 0)) if "|wheel|" in c.name else c.loc)
    out.export(str(d / STEP))
    bad = [c["name"] for c in check_model(rec, d) if not c["ok"]]
    assert "3D part count matches the parts list" in bad and "No parts interfere" in bad


def test_material_and_input_shaft_can_be_changed(made, monkeypatch):
    new, _, _ = edit(monkeypatch, made[0], {"material": "40X", "d_in_coupling": 24})
    assert new["material"] == "40X" and new["input"]["shaft"]["steps"][-1]["d"] == 24
    assert {"Material", "Input shaft: coupling seat"} <= {c[0] for c in new["log"][0]["changes"]}


def test_part_names_are_unique():
    names = [n for n, _, _ in PARTS.values()]
    assert len(names) == len(set(names))
