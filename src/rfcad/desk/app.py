"""The web app. Every visitor gets a private copy of the decisions, so people trying the demo do not disturb each other.

DESK_LIVE=1     ask the language model for real and allow uploads (local use; needs a signed-in Claude CLI)
DESK_SITE       folder written by `python -m rfcad.desk build`
DESK_STATE      SQLite file for sessions
DESK_WEBHOOK    a URL that gets each confirmed finding as JSON (n8n, Make, Apps Script)
"""
import copy
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Cookie, Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..calc import DesignError
from . import answer, check, report, text

HERE = Path(__file__).parent
SITE = Path(os.environ.get("DESK_SITE", "out/desk/site"))
STATE = os.environ.get("DESK_STATE", "out/desk/state.db")
LIVE = os.environ.get("DESK_LIVE") == "1"
WEBHOOK = os.environ.get("DESK_WEBHOOK")
DAY, LIMIT = 86400, 20 * 1024 * 1024

# Demo sign-in. A real install takes people and groups from the company's own sign-in.
PEOPLE = {"M. Tran": {"role": "Lead mechanical engineer", "lead": True, "projects": ["CV-204", "SC-310"]},
          "L. Pham": {"role": "Mechanical engineer", "projects": ["CV-204"]},
          "D. Ngo": {"role": "Structural engineer", "projects": ["CV-204"]},
          "K. Bui": {"role": "Mechanical engineer", "projects": ["SC-310"]}}

DATA = json.loads((SITE / "data.json").read_text())
RECORDED = json.loads(answer.RECORDED.read_text())
app = FastAPI(title="Ready for CAD desk", docs_url=None, redoc_url=None, openapi_url=None)
lock = threading.Lock()


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


@contextmanager
def db():
    with lock:
        c = sqlite3.connect(STATE)
        try:
            c.execute("create table if not exists session(id text primary key, seen real, body text)")
            yield c
            c.commit()
        finally:
            c.close()


def load(sid):
    with db() as c:
        row = c.execute("select body from session where id=?", (sid,)).fetchone() if sid else None
    return json.loads(row[0]) if row else None


def save(sid, body):
    with db() as c:
        c.execute("delete from session where seen < ?", (time.time() - 7 * DAY,))
        c.execute("insert or replace into session values(?,?,?)", (sid, time.time(), json.dumps(body, ensure_ascii=False)))


class Seat:
    """One signed-in visitor in one project they may open."""
    def __init__(self, pid, desk: str | None = Cookie(None)):
        self.sid, self.body = desk, load(desk)
        if not self.body:
            raise HTTPException(401, "Sign in first.")
        self.user = self.body["user"]
        if pid not in PEOPLE[self.user]["projects"]:
            raise HTTPException(404, "No such project.")  # do not reveal that it exists
        self.pid, self.base = pid, DATA[pid]
        self.own = self.body["projects"].setdefault(pid, {"decisions": {}, "docs": [], "done": [], "uploads": [], "issues": []})

    def save(self):
        save(self.sid, self.body)

    @property
    def lead(self):
        return bool(PEOPLE[self.user].get("lead"))

    @property
    def docs(self):
        new = {d["number"] for d in self.own["docs"]}
        latest = {d["number"]: i for i, d in enumerate(self.own["docs"])}
        old = [d | {"status": "superseded"} if d["number"] in new else d for d in self.base["docs"]]
        return old + [d | {"status": "current" if latest[d["number"]] == i else "superseded"} for i, d in enumerate(self.own["docs"])]

    @property
    def current(self):
        return {d["number"]: d for d in self.docs if d["status"] == "current"}

    @property
    def incoming(self):
        return [d for d in self.base["incoming"] + self.own["uploads"] if d["file"] not in self.own["done"]]

    def findings(self):
        found, checks = check.run(copy.deepcopy(self.current), self.base["model"], self.base["links"])
        for f in found:
            f |= self.own["decisions"].get(f["id"], {"status": "open"})
            f["mine"] = self.lead or f["owner"] == self.user
        return found, checks


def slim(d):
    t = d["pdf"]["title"]
    return {k: d[k] for k in ("number", "title", "type", "discipline", "rev", "status", "engineer", "file", "cad") if k in d} | {
        "pages": [{"n": p["n"], "w": p["w"], "h": p["h"]} for p in d["pdf"]["pages"]], "scan": any(p["scan"] for p in d["pdf"]["pages"]),
        "unsure": len(d["pdf"]["unsure"]), "read": {k: t[k]["text"] for k in ("DRAWING NO", "REV") if k in t}}


@app.middleware("http")
async def headers(request: Request, go):
    r = await go(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "same-origin"
    r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data: blob:; connect-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    if request.url.path.startswith("/api/"):
        r.headers.setdefault("Cache-Control", "private, no-store")
    return r


class Who(BaseModel):
    user: str


@app.post("/api/signin")
def signin(who: Who, request: Request, response: Response, desk: str | None = Cookie(None)):
    if who.user not in PEOPLE:
        raise HTTPException(422, "Unknown person.")
    body = load(desk)
    if body is None:
        desk, body = secrets.token_urlsafe(24), {"projects": {}}
    body["user"] = who.user
    save(desk, body)
    response.set_cookie("desk", desk, max_age=7 * DAY, httponly=True, samesite="lax", secure=request.headers.get("x-forwarded-proto") == "https")
    return me(desk)


@app.get("/api/me")
def me(desk: str | None = Cookie(None)):
    body = load(desk)
    people = [{"name": n, "role": p["role"], "projects": p["projects"]} for n, p in PEOPLE.items()]
    if not body:
        return {"user": None, "people": people, "live": LIVE}
    u = body["user"]
    return {"user": u, "role": PEOPLE[u]["role"], "people": people, "live": LIVE, "projects": [{"id": p, "name": DATA[p]["name"]} for p in PEOPLE[u]["projects"]]}


@app.post("/api/reset")
def reset(desk: str | None = Cookie(None)):
    body = load(desk)
    if body:
        save(desk, {"user": body["user"], "projects": {}})
    return {"ok": True}


@app.get("/api/p/{pid}")
def project(seat: Seat = Depends()):
    t = time.perf_counter()
    found, checks = seat.findings()
    ms = round((time.perf_counter() - t) * 1000, 1)
    asks = [{"question": r["question"], "status": r["got"]["status"]} for r in RECORDED["rows"] if r["project"] == seat.pid]
    model = (seat.base["links"] or {}).get("model", "")
    return {"id": seat.pid, "name": seat.base["name"], "user": seat.user, "lead": seat.lead, "docs": [slim(d) for d in seat.docs], "findings": found, "checks": checks, "check_ms": ms,
            "incoming": [slim(d | {"status": "waiting"}) for d in seat.incoming], "issues": seat.own["issues"], "questions": asks, "model": model.replace(".step", ".glb"), "live": LIVE}


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)


@app.post("/api/p/{pid}/ask")
def ask(q: Question, seat: Seat = Depends()):
    if LIVE:
        try:
            return answer.answer(seat.current, q.question) | {"mode": "live"}
        except DesignError as e:
            raise HTTPException(502, str(e)) from e
    row = next((r for r in RECORDED["rows"] if r["project"] == seat.pid and text.norm(r["question"]) == text.norm(q.question)), None)
    if row:
        got = row["got"]
        # a recorded answer is only as current as the revisions it was made from
        stale = sorted({c["doc"] for c in got["citations"] if seat.current.get(c["doc"], {}).get("rev") != c["rev"]})
        return got | {"mode": "recorded", "date": RECORDED["date"], "stale": stale}
    hits = answer.search(seat.current, q.question, 4)
    words = [w for w in re.findall(r"\w{4,}", q.question.lower())]
    out = []
    for d, p in hits:
        score, line = max(((sum(w[:5] in l["text"].lower() for w in words), l["text"]) for l in p["lines"]), key=lambda x: x[0])
        if score >= min(2, len(words)) and score:
            out.append(answer.cite(d, p, line))
    return {"status": "pages", "answer": "", "citations": out, "mode": "search"}


class Decision(BaseModel):
    status: str = Field(pattern="^(open|confirmed|dismissed)$")
    note: str = Field("", max_length=500)


@app.post("/api/p/{pid}/findings/{fid}")
def decide(fid: str, d: Decision, seat: Seat = Depends()):
    f = next((f for f in seat.findings()[0] if f["id"] == fid), None)
    if not f:
        raise HTTPException(404, "This finding is no longer there.")
    if not f["mine"]:
        raise HTTPException(403, f"Only {f['owner']} or the lead engineer can decide this one.")
    if d.status == "dismissed" and not d.note.strip():
        raise HTTPException(422, "Write why this is not a problem.")
    seat.own["decisions"][fid] = {"status": d.status, "note": d.note.strip(), "by": seat.user, "at": now()}
    seat.save()
    if WEBHOOK and d.status == "confirmed":
        threading.Thread(target=_send, args=({"project": seat.pid, "finding": f["message"], "subject": f["subject"], "engineer": f["owner"], "confirmed_by": seat.user, "note": d.note},), daemon=True).start()
    return {"ok": True}


def _send(body):
    import httpx
    try:
        httpx.post(WEBHOOK, json=body, timeout=10).raise_for_status()
    except httpx.HTTPError as e:
        print("webhook failed:", type(e).__name__, flush=True)


def _rank(rev):
    """0, 1, 2 come before A, B, C only within their own series; a change of series is left to a person."""
    return (rev.isdigit(), int(rev) if rev.isdigit() else (len(rev), rev))


def _line(f):
    return f["message"] if f["message"].startswith(f["subject"]) else f"{f['subject']}: {f['message']}"


@app.post("/api/p/{pid}/incoming/{file}/approve")
def approve(file: str, seat: Seat = Depends()):
    d = next((d for d in seat.incoming if d["file"] == file), None)
    if not d:
        raise HTTPException(404, "This file is not waiting.")
    t = d["pdf"]["title"]
    number, rev = (t.get(k, {}).get("text") for k in ("DRAWING NO", "REV"))
    if not number or not rev:
        raise HTTPException(422, "The title block could not be read. Register this file by hand.")
    old = seat.current.get(number)
    if not seat.lead and (not old or old["engineer"] != seat.user):
        raise HTTPException(403, "Only the responsible engineer or the lead can approve a revision.")
    if old and (_rank(rev)[0] != _rank(old["rev"])[0] or _rank(rev)[1] <= _rank(old["rev"])[1]):
        raise HTTPException(422, f"Revision {rev} does not come after the current revision {old['rev']}.")
    before = {f["id"]: f for f in seat.findings()[0]}
    meta = {k: old[k] for k in ("title", "type", "discipline", "engineer")} if old else {**d["guess"], "engineer": seat.user}
    seat.own["docs"].append(d | meta | {"number": number, "rev": rev, "status": "current"})
    seat.own["done"].append(file)
    seat.save()
    after = {f["id"]: f for f in seat.findings()[0]}
    return {"number": number, "rev": rev, "old": old["rev"] if old else None, "cleared": [_line(f) for i, f in before.items() if i not in after], "new": [_line(f) for i, f in after.items() if i not in before]}


@app.post("/api/p/{pid}/upload")
def upload(pdf: UploadFile = File(), dxf: UploadFile | None = File(None), seat: Seat = Depends()):
    if not LIVE:
        raise HTTPException(403, "Uploads are off on the public demo.")
    from . import extract, room
    name = f"up-{secrets.token_hex(6)}"
    files = SITE / "files" / seat.pid
    body = pdf.file.read(LIMIT + 1)
    if len(body) > LIMIT or not body.startswith(b"%PDF-"):
        raise HTTPException(422, "Send a PDF of at most 20 MB.")
    (files / f"{name}.pdf").write_bytes(body)
    try:
        d = {"file": f"{name}.pdf", "cad": "", "dxf": None, "pdf": extract.pdf(files / f"{name}.pdf")}
        if dxf and dxf.filename:
            body = dxf.file.read(LIMIT + 1)
            if len(body) > LIMIT:
                raise ValueError("DXF too large")
            (files / f"{name}.dxf").write_bytes(body)
            d |= {"cad": f"{name}.dxf", "dxf": extract.dxf(files / f"{name}.dxf")}
        room.images(files / f"{name}.pdf", SITE / "pages" / seat.pid)
        guess = answer.classify(d["pdf"])
    except DesignError as e:
        raise HTTPException(502, str(e)) from e
    except Exception as e:  # any broken file ends here, the reader libraries raise many types
        for f in files.glob(f"{name}.*"):
            f.unlink()
        raise HTTPException(422, "This file could not be read.") from e
    d["guess"] = {k: guess[k] for k in ("title", "type", "discipline")}
    seat.own["uploads"].append(d)
    seat.save()
    return slim(d | d["guess"] | {"status": "waiting"})


class Issue(BaseModel):
    about: str = Field(max_length=300)
    text: str = Field(min_length=3, max_length=500)


@app.post("/api/p/{pid}/issues")
def issue(i: Issue, seat: Seat = Depends()):
    if len(seat.own["issues"]) >= 50:
        raise HTTPException(422, "The demo log is full. Reset the demo to clear it.")
    seat.own["issues"].insert(0, {"about": i.about, "text": i.text, "by": seat.user, "at": now()})
    seat.save()
    return seat.own["issues"]


@app.get("/api/p/{pid}/report.docx")
def get_report(seat: Seat = Depends()):
    found, checks = seat.findings()
    return Response(report.word(f"{seat.pid}, {seat.base['name']}", seat.current, found, checks, now()), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{seat.pid}-check-report.docx"'})


@app.get("/api/p/{pid}/findings.csv")
def get_csv(seat: Seat = Depends()):
    return Response(report.table(seat.findings()[0]), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{seat.pid}-findings.csv"'})


def _file(folder, seat, name):
    if not re.fullmatch(r"[\w.-]+", name) or not (SITE / folder / seat.pid / name).is_file():
        raise HTTPException(404, "No such file.")
    if name.startswith("up-") and not any(name.startswith(d["file"][:15]) for d in seat.own["uploads"]):
        raise HTTPException(404, "No such file.")
    return FileResponse(SITE / folder / seat.pid / name, headers={"Cache-Control": "private, max-age=3600"})


@app.get("/api/p/{pid}/page/{name}")
def page(name: str, seat: Seat = Depends()):
    return _file("pages", seat, name)


@app.get("/api/p/{pid}/file/{name}")
def file(name: str, seat: Seat = Depends()):
    return _file("files", seat, name)


@app.get("/api/eval")
def evaluation():
    """Scores only. The answers stay behind project access."""
    return {k: v for k, v in RECORDED.items() if k != "rows"}


@app.get("/healthz")
def health():
    return {"ok": True}


@app.get("/desk")
def desk_page():
    return FileResponse(HERE / "web" / "desk.html")


# the jaw crusher designer in recorded mode: the same page replays one stored run from SITE/crusher (built by rfcad.jaw.showcase)
JAW = (HERE.parent / "jaw" / "page.html").read_text().replace("<script type=\"importmap\">", "<script>window.RECORDED='/crusher/'</script><script type=\"importmap\">", 1)


@app.get("/crusher")
def crusher_page():
    return HTMLResponse(JAW)


if (SITE / "crusher").is_dir():
    app.mount("/crusher", StaticFiles(directory=SITE / "crusher"))
app.mount("/three", StaticFiles(directory=HERE.parent / "vendor" / "three"))
app.mount("/", StaticFiles(directory=HERE / "web", html=True))
