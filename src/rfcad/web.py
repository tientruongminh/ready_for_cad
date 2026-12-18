"""Local page: brief in, files out. Bound to this machine only."""
import json
import re
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .calc import DesignError
from .chat import respond
from .cli import build, run
from .jaw import chat as jaw_chat, cli as jaw_cli
from .jaw.sheets import SHEETS as JAW_SHEETS
from .jaw.verify import GLB as JAW_GLB, STEP as JAW_STEP
from .verify import GLB, REPORT, SHEETS, STEP

OUT = Path("out/web")
KIND = {"dxf": "application/dxf", "pdf": "application/pdf", "png": "image/png", "svg": "image/svg+xml"}
TYPES = {f"{s}.{e}": k for s in (*SHEETS, *JAW_SHEETS) for e, k in KIND.items()} | {
    STEP: "model/step", GLB: "model/gltf-binary", JAW_STEP: "model/step", JAW_GLB: "model/gltf-binary", "record.json": "application/json",
    REPORT: "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
HERE = Path(__file__).parent
PAGE = (HERE / "page.html").read_bytes()
JAW_PAGE = (HERE / "jaw/page.html").read_bytes()
# machine -> (brief to files, record to files, chat)
MACHINE = {"gear": (run, build, respond), "jaw": (jaw_cli.run, jaw_cli.build, jaw_chat.respond)}
THREE = {f"/three/{f}": (HERE / "vendor/three" / f).read_bytes() for f in ("build/three.module.min.js", "loaders/GLTFLoader.js", "controls/OrbitControls.js", "utils/BufferGeometryUtils.js")}


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + ("; charset=utf-8" if kind.startswith("text") else ""))
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Refuse other sites reaching this port through the browser."""
        hosts = {f"{h}:{self.server.server_port}" for h in ("127.0.0.1", "localhost")}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (origin is None or origin.removeprefix("http://") in hosts)

    def do_GET(self):
        if not self.local():
            return self.send(403, {"error": "local use only"})
        if self.path == "/":
            return self.send(200, PAGE, "text/html")
        if self.path == "/jaw":
            return self.send(200, JAW_PAGE, "text/html")
        if self.path in THREE:
            return self.send(200, THREE[self.path], "text/javascript")
        m = re.fullmatch(r"/files/([0-9a-f]{32})/([a-z.-]+)", self.path)
        f = m and m[2] in TYPES and OUT / m[1] / m[2]
        if not f or not f.is_file():
            return self.send(404, {"error": "file not found"})
        self.send(200, f.read_bytes(), TYPES[m[2]])

    def do_POST(self):
        job = {"/run": self.new, "/chat": self.chat, "/jaw/run": lambda t: self.new(t, "jaw")}.get(self.path)
        if not self.local() or not job:
            return self.send(403, {"error": "invalid request"})
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 < n <= 20_000:
            return self.send(400, {"error": "message is empty or too long"})
        try:
            self.send(200, job(self.rfile.read(n).decode()))
        except (DesignError, UnicodeDecodeError) as e:
            self.send(422, {"error": str(e)})
        except Exception as e:  # the page must not hang on an internal fault
            self.log_error("request failed: %r", e)
            self.send(500, {"error": f"internal error: {type(e).__name__}"})

    def new(self, text, machine="gear"):
        rid = uuid.uuid4().hex
        return {"id": rid, "record": MACHINE[machine][0](text, OUT / rid)}

    def chat(self, text):
        """Every change is a new version in its own folder; the one it came from stays as it was."""
        q = json.loads(text)
        src = OUT / str(q["id"]) / "record.json"
        if not re.fullmatch(r"[0-9a-f]{32}", str(q["id"])) or not src.is_file():
            raise DesignError("no design found to change")
        old = json.loads(src.read_text())
        _, build_, respond_ = MACHINE[old.get("machine", "gear")]
        rec, reply, odd = respond_(old, str(q["message"]), q.get("part"), q.get("history", [])[-8:])
        if rec is None:
            return {"reply": reply, "unverified": odd}
        rid = uuid.uuid4().hex
        return {"id": rid, "record": build_(rec, OUT / rid)}


def serve(port):
    s = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"http://127.0.0.1:{port}")
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
