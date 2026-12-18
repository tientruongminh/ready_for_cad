import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from . import assembly, sheet, wheel
from .brief import read
from .calc import DesignError, design
from .chat import respond
from .render import render
from .report import write
from .verify import GLB, REPORT, SHEETS, STEP, check_files, check_model
from .viewer import to_svg


def run(text, out):
    """Brief text (or JSON) -> files in `out`. Returns the record with the file check attached."""
    try:
        inputs = json.loads(text)
    except ValueError:
        inputs = read(text)
    if not isinstance(inputs, dict):
        raise DesignError("JSON input must be an object")
    rec = design(inputs, inputs.get("choices"))
    rec["source"], rec["log"] = text, []
    return build(rec, out)


def build(rec, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    draw = {"truc-ra": sheet.draw, "truc-vao": lambda r, p: sheet.draw(r, p, "in"), "banh-rang": wheel.draw, "lap": assembly.draw}
    with ProcessPoolExecutor(1, mp_context=get_context("spawn")) as pool:  # the 3D model takes longest, so it runs beside the sheets
        solid = pool.submit(model_files, dict(rec), out)
        for name in SHEETS:
            doc = draw[name](rec, out / f"{name}.dxf")
            render(doc, out / f"{name}.pdf", out / f"{name}.png")
            (out / f"{name}.svg").write_text(to_svg(out / f"{name}.dxf"))
        write(rec, {n: out / f"{k}.png" for k, n in SHEETS.items()}, out / REPORT)
        rec["file_checks"] = check_files(rec, out) + solid.result()
    (out / "record.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2))
    return rec


def model_files(rec, out):
    from . import model
    model.write(rec, out / STEP, out / GLB)
    return check_model(rec, out)


def main():
    p = argparse.ArgumentParser(prog="rfcad")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="brief (.txt or .json) -> drawings, calculation report, check results")
    r.add_argument("brief", type=Path)
    r.add_argument("-o", "--out", type=Path, default=Path("out/run"))
    c = sub.add_parser("chat", help="change or ask about an existing design in plain words")
    c.add_argument("source", type=Path, help="output folder containing record.json")
    c.add_argument("message")
    c.add_argument("-o", "--out", type=Path, required=True, help="folder for the revised design")
    w = sub.add_parser("web", help="start the local web interface")
    w.add_argument("--port", type=int, default=8765)
    a = p.parse_args()
    if a.cmd == "web":
        from .web import serve
        return serve(a.port)
    try:
        if a.cmd == "run":
            rec = run(a.brief.read_text(), a.out)
        else:
            rec, reply, odd = respond(json.loads((a.source / "record.json").read_text()), a.message)
            if rec is None:
                print(reply)
                if odd:
                    print("Note, numbers not found in the design record: " + ", ".join(odd))
                return 0
            for name, old, new in rec["log"][-1]["changes"]:
                print(f"{name}: {old} → {new}")
            build(rec, a.out)
    except DesignError as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 2
    for c in rec["checks"]:
        print(f"{'PASS' if c['ok'] else 'FAIL'} {c['name']}: {c['value']:.2f} {c['sense']} {c['limit']:.2f} {c['unit']}")
    for c in rec["file_checks"]:
        print(f"{'PASS' if c['ok'] else 'FAIL'} [{c['file']}] {c['name']} {c['detail']}")
    print(f"File: {a.out}")
    return 0 if all(c["ok"] for c in rec["file_checks"]) else 1


if __name__ == "__main__":
    sys.exit(main())
