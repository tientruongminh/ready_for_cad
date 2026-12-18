"""Jaw crusher: brief -> record -> sheets, report, 3D model, then every file reopened and checked."""
import json
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from ..calc import DesignError
from ..render import render
from ..viewer import to_svg
from .brief import read
from .calc import design
from .report import write
from .sheets import DRAW, SHEETS
from .verify import GLB, REPORT, STEP, check_files, check_model


def run(text, out):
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
    with ProcessPoolExecutor(1, mp_context=get_context("spawn")) as pool:
        solid = pool.submit(model_files, dict(rec), out)
        for name in SHEETS:
            doc = DRAW[name](rec, out / f"{name}.dxf")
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
