import argparse
import json
import sys
from pathlib import Path

from .brief import read
from .calc import DesignError, design
from .chat import respond
from .render import render
from .report import write
from .sheet import draw
from .verify import check_files
from .viewer import to_svg


def run(text, out):
    """Brief text (or JSON) -> files in `out`. Returns the record with the file check attached."""
    try:
        inputs = json.loads(text)
    except ValueError:
        inputs = read(text)
    if not isinstance(inputs, dict):
        raise DesignError("đầu vào JSON phải là một đối tượng")
    rec = design(inputs, inputs.get("choices"))
    rec["source"], rec["log"] = text, []
    return build(rec, out)


def build(rec, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    doc = draw(rec, out / "truc-ra.dxf")
    render(doc, out / "truc-ra.pdf", out / "truc-ra.png")
    (out / "truc-ra.svg").write_text(to_svg(out / "truc-ra.dxf"))
    write(rec, out / "truc-ra.png", out / "thuyet-minh.docx")
    rec["file_checks"] = check_files(rec, out / "truc-ra.dxf", out / "thuyet-minh.docx")
    (out / "record.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2))
    return rec


def main():
    p = argparse.ArgumentParser(prog="rfcad")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="đề bài (.txt hoặc .json) -> bản vẽ, thuyết minh, kết quả kiểm")
    r.add_argument("brief", type=Path)
    r.add_argument("-o", "--out", type=Path, default=Path("out/run"))
    c = sub.add_parser("chat", help="sửa hoặc hỏi về thiết kế đã có bằng lời")
    c.add_argument("source", type=Path, help="thư mục kết quả có record.json")
    c.add_argument("message")
    c.add_argument("-o", "--out", type=Path, required=True, help="thư mục cho bản đã sửa")
    w = sub.add_parser("web", help="mở giao diện trên máy này")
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
                    print("Lưu ý, số không có trong hồ sơ tính: " + ", ".join(odd))
                return 0
            for name, old, new in rec["log"][-1]["changes"]:
                print(f"{name}: {old} → {new}")
            build(rec, a.out)
    except DesignError as e:
        print(f"Dừng: {e}", file=sys.stderr)
        return 2
    for c in rec["checks"]:
        print(f"{'ĐẠT ' if c['ok'] else 'LỖI '} {c['name']}: {c['value']:.2f} {c['sense']} {c['limit']:.2f} {c['unit']}")
    for c in rec["file_checks"]:
        print(f"{'ĐẠT ' if c['ok'] else 'LỖI '} {c['name']} {c['detail']}")
    print(f"File: {a.out}")
    return 0 if all(c["ok"] for c in rec["file_checks"]) else 1


if __name__ == "__main__":
    sys.exit(main())
