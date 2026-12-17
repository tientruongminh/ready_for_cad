"""Compare quotes with page text, and find where on the page they are."""
import re
import unicodedata


def norm(s):
    s = unicodedata.normalize("NFKD", s.replace("|", " "))
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip().casefold()


def page_text(page):
    return "\n".join(l["text"] for l in page["lines"])


def on_page(page, quote):
    q = norm(quote)
    return bool(q) and bool(re.search(rf"(?<!\w){re.escape(q)}(?!\w)", norm(page_text(page))))


def locate(page, quote):
    """Boxes of the segments that hold the quote; it may run over up to four lines."""
    q = norm(quote)
    for size in range(1, 5):
        for i in range(len(page["lines"]) - size + 1):
            segs = [s for l in page["lines"][i:i + size] for s in l["segments"]]
            if q in norm(" ".join(s["text"] for s in segs)):
                hit = [s["box"] for s in segs if (t := norm(s["text"])) in q or q in t or size > 1]
                return hit or [s["box"] for s in segs]
    return []


def numbers(s):
    """'60 000', '60,000' and '60000' are the same number."""
    s = re.sub(r"(?<=\d)[ ,\u00a0](?=\d{3}(?!\d))", "", s)
    return {f"{float(n):g}" for n in re.findall(r"\d+(?:\.\d+)?", s)}
