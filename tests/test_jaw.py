"""Jaw crusher: the full chain, the linkage over a whole turn, and the checker catching edited files."""
import json
import shutil
from math import atan2, radians

import ezdxf
import pytest
from docx import Document

from rfcad import llm
from rfcad.calc import DesignError
from rfcad.jaw import chat, kin
from rfcad.jaw.calc import CHOICES, design
from rfcad.jaw.cli import run
from rfcad.jaw.verify import check_files

J1 = {"feed_mm": 560, "capacity_tph": 250, "css_mm": 100, "wi_kwh_t": 14, "life_h": 40000}


def failed(rec, d):
    return [c["name"] for c in check_files(rec, d) if not c["ok"]]


@pytest.fixture(scope="session")
def once(tmp_path_factory):
    d = tmp_path_factory.mktemp("j1")
    rec = run(json.dumps(J1), d)
    assert [c for c in rec["file_checks"] if not c["ok"]] == []
    return rec, d


@pytest.fixture
def made(once, tmp_path):
    d = shutil.copytree(once[1], tmp_path / "v1")
    return json.loads((d / "record.json").read_text()), d


@pytest.mark.parametrize("bad", [{"feed_mm": 900}, {"css_mm": 5}, {"capacity_tph": None}])
def test_out_of_range_is_refused(bad):
    b = {k: v for k, v in (J1 | bad).items() if v is not None}
    with pytest.raises(DesignError):
        design(b)


# small, large and hard rock: each size moves the drawing scales and the layout, so the files are checked too
@pytest.mark.parametrize("b", [{"feed_mm": 350, "capacity_tph": 90, "css_mm": 60}, {"feed_mm": 700, "capacity_tph": 400, "css_mm": 130},
                               {"feed_mm": 600, "capacity_tph": 300, "css_mm": 110, "wi_kwh_t": 18, "life_h": 50000}])
def test_other_sizes_pass_every_check(b, tmp_path):
    r = run(json.dumps(J1 | b), tmp_path)
    assert all(c["ok"] for c in r["checks"])
    assert [(c["file"], c["name"], c["detail"]) for c in r["file_checks"] if not c["ok"]] == []


def test_linkage_parts_never_overlap_over_a_turn():
    shapely = pytest.importorskip("shapely")
    from shapely import affinity
    from shapely.geometry import Polygon
    r = design(J1)
    g, L = r["geo"], r["kin"]
    P = lambda pts: Polygon(pts).buffer(0)
    still = [P(g["toggle_block"]), P(g["fixed"])] + [P(w) for w in g["wedges"]]
    E0, T0, B = L["E0"], L["T0"], L["B"]
    for k in range(0, 360, 5):
        E, T, phi = kin.pose(L, radians(k))
        mv = lambda s: affinity.translate(affinity.rotate(affinity.translate(s, -E0[0], -E0[1]), phi, origin=(0, 0), use_radians=True), *E)
        a = atan2(T[1] - B[1], T[0] - B[0]) - atan2(T0[1] - B[1], T0[0] - B[0])
        pit, swing, tog = mv(P(g["pitman"])), mv(P(g["swing"])), affinity.rotate(P(g["toggle"]), a, origin=tuple(B), use_radians=True)
        assert pit.intersection(tog).area < 1, k
        for s in still:
            for m in (pit, swing, tog):
                assert m.intersection(s).area < 1, k


def test_typed_over_dimension_is_caught(made):
    rec, d = made
    doc = ezdxf.readfile(d / "kinematics.dxf")
    texts = [t for e in doc.modelspace().query("DIMENSION") for t in doc.blocks.get(e.dxf.geometry) if t.dxftype() == "MTEXT"]
    t = next(t for t in texts if t.text.endswith("420"))
    t.text = t.text[:-3] + "430"
    doc.saveas(d / "kinematics.dxf")
    assert "Dimension text matches the geometry" in failed(rec, d)


def test_deleted_dimension_is_caught(made):
    rec, d = made
    doc = ezdxf.readfile(d / "shaft.dxf")
    m = doc.modelspace()
    m.delete_entity(m.query("DIMENSION").first)
    doc.saveas(d / "shaft.dxf")
    assert "Dimension set matches the design record" in failed(rec, d)


def test_edited_report_is_caught(made):
    rec, d = made
    doc = Document(d / "calculation-report.docx")
    cell = next(r.cells[1] for t in doc.tables for r in t.rows if r.cells[0].text == "Pitman mass")
    cell.text = "1.0 kg"
    doc.save(d / "calculation-report.docx")
    assert any("report" in n.lower() for n in failed(rec, d))


def test_chat_change_makes_a_new_checked_design(once, monkeypatch):
    rec = once[0]
    now = rec["choices"].get("flywheel_d") or rec["values"]["flywheel_d"]["value"]
    other = next(v for v in CHOICES["flywheel_d"][2] if v != now)

    class P:
        returncode, stderr = 0, ""
        stdout = json.dumps({"is_error": False, "structured_output": {"action": "change", "set": {"flywheel_d": other}, "reset": [], "reply": ""}})
    monkeypatch.setattr(llm.subprocess, "run", lambda *a, **k: P)
    new, reply, _ = chat.respond(rec, "use another flywheel")
    assert new["choices"]["flywheel_d"] == other
    assert any(c[0] for c in new["log"][-1]["changes"])
    assert all(c["ok"] for c in new["checks"])
