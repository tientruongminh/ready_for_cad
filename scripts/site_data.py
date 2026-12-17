"""Copy one finished design into docs/sample for the landing page.

uv run --no-project -p 3.12 --with pillow python scripts/site_data.py <design folder> <folder of the same design after one chat change>
"""
import json
import re
import shutil
import sys
from pathlib import Path

from PIL import Image

old, new, out = Path(sys.argv[1]), Path(sys.argv[2]), Path("docs/sample")
out.mkdir(parents=True, exist_ok=True)
for sheet in ("truc-ra", "truc-vao", "banh-rang", "lap"):
    for kind in ("dxf", "pdf"):
        shutil.copy(old / f"{sheet}.{kind}", out)
    im = Image.open(old / f"{sheet}.png").convert("L")
    im.resize((1800, round(1800 * im.height / im.width)), Image.LANCZOS).save(out / f"{sheet}.webp", quality=82)
for name in ("truc-ra.svg", "hop-giam-toc.step", "thuyet-minh.docx"):
    shutil.copy(old / name, out)

# the numbers behind each clickable part of the output shaft sheet
r = json.loads((old / "record.json").read_text())
num = lambda x: x if isinstance(x, str) else f"{x:.{0 if abs(x) >= 1000 else 2 if abs(x) >= 1 else 3}f}".rstrip("0").rstrip(".").replace(".", ",") if abs(x) < 1000 else f"{x:.0f}"
unit = lambda x: f"{num(x['value'])} {x['unit']}".strip()
parts = {}
for key in ("bearing_a", "collar", "gear", "bearing_b", "coupling", "key_A", "key_B"):
    p, rows = r["parts"][key], []
    for s in r["shaft"]["steps"]:
        if s["role"] == key:
            tol = s["tol"]
            rows += [["Đường kính", f"Ø{num(s['d'])}{tol['fit'] if tol else ''}", "sai lệch " + " / ".join(f"{'+' if d > 0 else ''}{num(d)}" for d in tol["dev"]) if tol else "không ghi dung sai", False], ["Chiều dài", f"{num(s['l'])} mm", "kết cấu", False]]
    for k in r["shaft"]["keys"]:
        if f"key_{k['tag']}" == key:
            rows += [["Then b×h×l", f"{k['b']}×{k['h']}×{k['l']}", f"tra theo đường kính Ø{k['d']}", False], ["Chiều sâu rãnh t1", f"{num(k['t1'])} mm", "tra bảng", False]]
    rows += [[v["name"], unit(v), v["how"], v["assumed"]] for v in (r["values"][x] for x in p["values"])]
    rows += [[c["name"], unit(c), f"cần {c['sense']} {num(c['limit'])} {c['unit']}".strip() + (": đạt" if c["ok"] else ": không đạt"), False] for c in r["checks"] if c["name"] in p["checks"]]
    parts[key] = {"name": p["name"], "rows": rows}
(out / "parts.json").write_text(json.dumps(parts, ensure_ascii=False))


def front(folder):
    """Outline of the front view, moved so that the output shaft axis and the base line are at 0, 0 (both sheets are 1:2)."""
    size, aw = json.loads((folder / "record.json").read_text())["case"]["size"], json.loads((folder / "record.json").read_text())["case"]["aw"]
    svg, keep = (folder / "lap.svg").read_text(), []
    base = 35 + size["height"] / 2
    for part, body in re.findall(r'<g data-part="(\w+)">(.*?)</g>', svg):
        if part not in ("case", "caps", "fasteners", "in_coupling", "in_bearing_b"):
            continue
        for d, w in re.findall(r'd="([^"]+)" stroke-width="([\d.]+)"', body):
            pts = [tuple(map(float, t.split())) for t in re.findall(r"-?[\d.]+ -?[\d.]+", d)]
            if float(w) >= .5 and all(y < base + 1 and 70 < x < 300 for x, y in pts):
                keep.append(pts)
    xs = [x for pts in keep for x, _ in pts]
    left = min(xs)
    right = min(max(xs), left + size["length"] / 2 + .5)
    keep = [p for p in keep if max(x for x, _ in p) <= right]
    return keep, left, base, aw


body = []
for folder, cls in ((new, "new"), (old, "old")):
    keep, left, base, aw = front(folder)
    body.append(f'<g class="{cls}">' + "".join(f'<path d="M{"L".join(f"{x - left:.2f} {y - base:.2f}" for x, y in pts)}"/>' for pts in keep) + "</g>")
    print(cls, len(keep), "lines")
(out / "change.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -164 200 166">{"".join(body)}</svg>')
