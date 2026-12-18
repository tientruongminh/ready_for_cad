"""Copy one stored jaw run and its chat change into the public site, for /crusher in recorded mode.

    python -m rfcad.jaw.showcase <site> <v1 run dir> <v2 run dir> --brief ... --message ... --seconds-run 58 --seconds-chat 40

The public site has no CAD kernel and no model, so it replays this run: the files are the ones the designer wrote, unchanged.
"""
import argparse
import json
import shutil
from pathlib import Path

FILES = ["jaw-crusher.glb", "jaw-crusher.step", "calculation-report.docx", "record.json",
         *(f"{s}.{e}" for s in ("arrangement", "kinematics", "shaft", "wheel") for e in ("svg", "pdf", "dxf"))]


def build(site: Path, runs: list[Path], brief: str, message: str, seconds_run: float, seconds_chat: float):
    out = site / "crusher"
    shutil.rmtree(out, ignore_errors=True)
    versions = []
    for run in runs:
        rec = json.loads((run / "record.json").read_text())
        if not all(c["ok"] for c in rec["checks"]) or not all(c["ok"] for c in rec["file_checks"]):
            raise SystemExit(f"{run.name}: not every check passed, so it is not published")
        (out / "files" / run.name).mkdir(parents=True)
        for f in FILES:
            shutil.copy2(run / f, out / "files" / run.name / f)
        versions.append({"id": run.name, "record": rec})
    if len(versions) > 1 and not versions[1]["record"].get("log"):
        raise SystemExit("the second run has no change log")
    (out / "run.json").write_text(json.dumps({"brief": brief, "message": message, "seconds_run": round(seconds_run),
                                              "seconds_chat": round(seconds_chat), "versions": versions}))
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("site", type=Path)
    a.add_argument("runs", type=Path, nargs=2)
    a.add_argument("--brief", required=True)
    a.add_argument("--message", required=True)
    a.add_argument("--seconds-run", type=float, required=True)
    a.add_argument("--seconds-chat", type=float, required=True)
    x = a.parse_args()
    print(build(x.site, x.runs, x.brief, x.message, x.seconds_run, x.seconds_chat))
