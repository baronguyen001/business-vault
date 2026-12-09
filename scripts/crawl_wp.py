"""Crawl site WordPress cua KOL qua wp-json (post + product/khoa hoc + page chon loc) -> kols/<slug>/raw/web.jsonl

Dung: python scripts/crawl_wp.py --kol shopeefarm [--months 6] [--pages spf82,our-story]
Bai post loc theo --months; product (khoa hoc) va page lay het vi la thong tin san pham hien hanh.
Incremental theo (url, modified).
"""
import argparse, html, json, re, time, urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 business-kol-notes"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def text_of(body_html):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body_html or "", flags=re.S)
    t = re.sub(r"</(p|h\d|li|div|blockquote)>|<br\s*/?>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    lines, seen = [], set()
    for l in t.splitlines():
        l = re.sub(r"[ \t\xa0]+", " ", l).strip()
        if l and l not in seen:
            seen.add(l); lines.append(l)
    return "\n".join(lines)


def page_text(url):
    """Fallback khi REST tra content rong (Elementor/WooCommerce): tai HTML va lay phan than trang."""
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        h = r.read().decode("utf-8", "ignore")
    m = re.search(r"<main[^>]*>(.*)</main>", h, re.S) or re.search(r"<body[^>]*>(.*)</body>", h, re.S)
    h = re.sub(r"<(header|footer|nav|form)[^>]*>.*?</\1>", " ", m.group(1) if m else h, flags=re.S)
    return text_of(h)


def items(base, kind, extra=""):
    out, page = [], 1
    while True:
        try:
            batch = get(f"{base}/wp-json/wp/v2/{kind}?per_page=50&page={page}{extra}")
        except Exception:
            break
        if not batch:
            break
        out += batch
        if len(batch) < 50:
            break
        page += 1
        time.sleep(1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kol", required=True)
    ap.add_argument("--months", type=int, default=6)
    ap.add_argument("--pages", default="", help="slug page can lay them, cach nhau dau phay")
    a = ap.parse_args()
    cfg = {k["slug"]: k for k in json.loads((ROOT / "kols/kols.json").read_text(encoding="utf-8"))["kols"]}[a.kol]
    since = (datetime.now() - timedelta(days=30 * a.months)).strftime("%Y-%m-%dT00:00:00")
    f = ROOT / "kols" / a.kol / "raw" / "web.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    if f.exists():
        for l in f.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l); seen.add((r["url"], r["modified"]))
    new = 0
    with f.open("a", encoding="utf-8") as fh:
        for site in cfg.get("web", []):
            u = urlparse(site); base = f"{u.scheme}://{u.netloc}"
            rows = [("post", p) for p in items(base, "posts", f"&after={since}")]
            rows += [("product", p) for p in items(base, "product")]
            for slug in filter(None, a.pages.split(",")):
                rows += [("page", p) for p in items(base, "pages", f"&slug={slug}")]
            for kind, p in rows:
                key = (p["link"], p.get("modified", ""))
                if key in seen:
                    continue
                rec = {"source": "web", "kind": kind, "url": p["link"], "date": p.get("date", "")[:10],
                       "modified": p.get("modified", ""), "title": html.unescape(p["title"]["rendered"]),
                       "text": text_of(p.get("content", {}).get("rendered", "") + "\n" + p.get("excerpt", {}).get("rendered", ""))}
                if len(rec["text"]) < 200:
                    try:
                        rec["text"] = page_text(p["link"]); time.sleep(1)
                    except Exception as e:
                        rec["text"] += f"\n(loi tai trang: {e})"
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                new += 1
    print(f"{a.kol}: +{new} muc moi -> {f}")


if __name__ == "__main__":
    main()
