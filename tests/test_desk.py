"""The document desk end to end: make the sample, read it back, check it, and use the web API as each person would."""
import importlib
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

pytest.importorskip("fastapi", reason="needs the `desk` extra")
from docx import Document
from fastapi.testclient import TestClient

from rfcad.desk import answer, questions, room, sample

P = "/api/p/CV-204"


@pytest.fixture(scope="session")
def site(tmp_path_factory):
    root = tmp_path_factory.mktemp("desk")
    sample.make(root / "sample")
    room.build(root / "sample", root / "site")
    return root


@pytest.fixture
def web(site, tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_SITE", str(site / "site"))
    monkeypatch.setenv("DESK_STATE", str(tmp_path / "state.db"))
    monkeypatch.delenv("DESK_LIVE", raising=False)
    monkeypatch.delenv("DESK_WEBHOOK", raising=False)
    from rfcad.desk import app
    return importlib.reload(app)


def enter(web, user):
    c = TestClient(web.app)
    assert c.post("/api/signin", json={"user": user}).status_code == 200
    return c


def about(c, word):
    return next(f for f in c.get(P).json()["findings"] if word in f["message"])


def test_finds_the_six_planted_faults_and_nothing_else(web):
    got = {f["subject"] + ": " + f["message"] for f in enter(web, "M. Tran").get(P).json()["findings"]}
    assert len(got) == 6
    for word in ("title block says A", "at revision B", "parts list says 4", "not in the parts list", "20 mm", "110 mm"):
        assert sum(word in g for g in got) == 1, (word, got)


def test_a_clean_set_has_no_findings(site):
    sample.make(site / "clean", fault=False, reducer=site / "sample-reducer")
    found, checks = room.findings(room.read(site / "clean" / "CV-204"))
    assert found == [] and checks > 50


def test_people_only_reach_their_own_projects(web):
    assert TestClient(web.app).get(P).status_code == 401
    k = enter(web, "K. Bui")
    stem = json.loads((web.SITE / "data.json").read_text())["CV-204"]["docs"][0]["file"][:-4]
    for path in ("", f"/page/{stem}-1.webp", f"/file/{stem}.pdf", "/report.docx", "/findings.csv"):
        assert k.get(P + path).status_code == 404, path
    assert k.post(P + "/ask", json={"question": "What is the belt speed?"}).status_code == 404
    assert k.get("/api/p/SC-310").status_code == 200
    m = enter(web, "M. Tran")
    assert m.get(f"{P}/page/{stem}-1.webp").status_code == m.get(f"{P}/file/{stem}.pdf").status_code == 200
    assert m.get(P + "/file/..%2f..%2fdata.json").status_code == 404


def test_only_the_owner_or_the_lead_decides(web):
    d = enter(web, "D. Ngo")
    f = about(d, "title block says A")  # belongs to L. Pham
    url = f"{P}/findings/{f['id']}"
    assert d.post(url, json={"status": "confirmed"}).status_code == 403
    m = enter(web, "M. Tran")
    assert m.post(url, json={"status": "dismissed", "note": " "}).status_code == 422
    assert m.post(url, json={"status": "confirmed", "note": "Reissue"}).status_code == 200
    assert about(m, "title block says A")["by"] == "M. Tran"
    assert about(d, "title block says A")["status"] == "open"  # another visitor's demo is untouched


def test_approving_a_revision_reruns_the_checks(web):
    m = enter(web, "M. Tran")
    file = m.get(P).json()["incoming"][0]["file"]
    assert enter(web, "L. Pham").post(f"{P}/incoming/{file}/approve").status_code == 403
    r = m.post(f"{P}/incoming/{file}/approve").json()
    assert (r["number"], r["old"], r["rev"]) == ("204-S-001", "B", "C")
    assert len(r["cleared"]) == len(r["new"]) == 1
    assert m.post(f"{P}/incoming/{file}/approve").status_code == 404


def test_recorded_answers_are_marked_and_go_stale(web):
    m = enter(web, "M. Tran")
    rows = [r for r in json.loads(answer.RECORDED.read_text())["rows"] if r["project"] == "CV-204" and r["got"]["status"] == "answered"]
    row = next(r for r in rows if any(c["doc"] == "204-S-001" for c in r["got"]["citations"]))
    a = m.post(P + "/ask", json={"question": row["question"]}).json()
    assert (a["mode"], a["stale"]) == ("recorded", [])
    m.post(f"{P}/incoming/{m.get(P).json()['incoming'][0]['file']}/approve")
    assert m.post(P + "/ask", json={"question": row["question"]}).json()["stale"] == ["204-S-001"]


def test_recorded_quotes_are_on_the_pages_they_name(web):
    """Guards the recording against a changed sample: every quote must still be found where it says."""
    data = json.loads((web.SITE / "data.json").read_text())
    from rfcad.desk import text
    for r in json.loads(answer.RECORDED.read_text())["rows"]:
        docs = room.current(data[r["project"]]["docs"])
        for c in r["got"]["citations"]:
            page = docs[c["doc"]]["pdf"]["pages"][c["page"] - 1]
            assert docs[c["doc"]]["rev"] == c["rev"]
            assert text.norm(c["quote"]) in text.norm(" ".join(line["text"] for line in page["lines"])), c


def test_other_questions_get_pages_not_an_answer(web):
    m = enter(web, "M. Tran")
    a = m.post(P + "/ask", json={"question": "Which holding down bolts are galvanised?"}).json()
    assert (a["status"], a["answer"], a["mode"]) == ("pages", "", "search") and a["citations"]
    assert m.post(P + "/ask", json={"question": "Who won the football yesterday?"}).json()["citations"] == []


def test_report_and_csv(web):
    m = enter(web, "M. Tran")
    m.post(f"{P}/findings/{about(m, 'parts list says 4')['id']}", json={"status": "dismissed", "note": "=1+1 fourth beam by others"})
    words = Document(io.BytesIO(m.get(P + "/report.docx").content))
    body = "\n".join([p.text for p in words.paragraphs] + [c.text for t in words.tables for r in t.rows for c in r.cells])
    assert "204-M-010" in body and "fourth beam by others" in body
    assert "\n=" not in m.get(P + "/findings.csv").text and ',=' not in m.get(P + "/findings.csv").text and '"=' not in m.get(P + "/findings.csv").text


def test_no_uploads_on_the_public_demo(web):
    assert enter(web, "M. Tran").post(P + "/upload", files={"pdf": ("a.pdf", b"%PDF-1.4")}).status_code == 403


def test_a_confirmed_finding_reaches_the_webhook(web, monkeypatch):
    got, done = [], threading.Event()

    class Hook(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()
            done.set()

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Hook)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(web, "WEBHOOK", f"http://127.0.0.1:{server.server_port}/")
    m = enter(web, "M. Tran")
    f = about(m, "110 mm")
    m.post(f"{P}/findings/{f['id']}", json={"status": "confirmed"})
    assert done.wait(5)
    server.shutdown()
    assert got[0]["finding"] == f["message"] and got[0]["engineer"] == f["owner"]


def test_every_question_is_recorded():
    rows = json.loads(answer.RECORDED.read_text())["rows"]
    assert [(r["project"], r["question"]) for r in rows] == [(q[0], q[1]) for q in questions.QUESTIONS]
