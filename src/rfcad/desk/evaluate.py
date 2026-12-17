"""Ask every test question for real, keep the answers, and score them."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from . import answer, room, text
from .questions import QUESTIONS, TUNED


def score(got, want):
    _, _, status, docs, values = want
    return {"status": got["status"] == status, "citation": set(docs) <= {c["doc"] for c in got["citations"]}, "value": {f"{float(v):g}" for v in values} <= text.numbers(got["answer"])}


def run(site):
    site = Path(site)
    data = json.loads((site / "data.json").read_text())
    docs = {k: room.current(v["docs"]) for k, v in data.items()}
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda q: answer.answer(docs[q[0]], q[1]), QUESTIONS))
    rows = [{"project": q[0], "question": q[1], "expected": q[2], "got": g, "score": score(g, q)} for q, g in zip(QUESTIONS, got)]
    n = len(rows)
    secs, cost = sorted(g.get("seconds") or 0 for g in got), sum(g.get("cost_usd") or 0 for g in got)
    out = {"date": date.today().isoformat(), "model": next((g["model"] for g in got if g.get("model")), None), "questions": n, "unseen": n - TUNED,
           "unseen_right": sum(all(r["score"].values()) for r in rows[TUNED:]), "all_right": sum(all(r["score"].values()) for r in rows),
           "status_right": sum(r["score"]["status"] for r in rows), "citations_right": sum(r["score"]["citation"] for r in rows), "values_right": sum(r["score"]["value"] for r in rows),
           "quotes_dropped": sum(len(g["dropped"]) for g in got), "median_seconds": secs[n // 2], "max_seconds": secs[-1], "cost_usd": round(cost, 3), "rows": rows}
    answer.RECORDED.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    return out
