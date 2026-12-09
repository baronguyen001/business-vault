"""Crawl bai Substack cua KOL (API cong khai, khong can trinh duyet) -> kols/<slug>/raw/substack.jsonl

Dung: python scripts/crawl_substack.py --kol linh-phan [--months 6]
Doc danh sach tu kols/kols.json (truong substack: list domain). Incremental: bo qua bai da co trong jsonl.
"""
import argparse, html, json, re, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 business-kol-notes"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def text_of(body_html):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body_html or "", flags=re.S)
    t = re.sub(r"</(p|h\d|li|blockquote)>|<br\s*/?>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return "\n".join(re.sub(r"[ \t]+", " ", l).strip() for l in t.splitlines() if l.strip())


def archive(domain, since):
    out, cursor = [], None
    while True:
        q = "sort=new&limit=25" + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else "")
        d = get(f"https://{domain}/api/v1/archive?{q}")
        posts = d.get("posts", []) if isinstance(d, dict) else d
        cursor = d.get("nextCursor") if isinstance(d, dict) else None
        if not posts:
            break
        for p in posts:
            when = datetime.fromisoformat(p["post_date"].replace("Z", "+00:00"))
            if when < since:
                return out
            out.append(p)
        if not cursor:
            break
        time.sleep(1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kol", required=True)
    ap.add_argument("--months", type=int, default=6)
    a = ap.parse_args()
    cfg = {k["slug"]: k for k in json.loads((ROOT / "kols/kols.json").read_text(encoding="utf-8"))["kols"]}[a.kol]
    since = datetime.now(timezone.utc) - timedelta(days=30 * a.months)
    f = ROOT / "kols" / a.kol / "raw" / "substack.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    seen = {json.loads(l)["url"] for l in f.read_text(encoding="utf-8").splitlines() if l.strip()} if f.exists() else set()
    new = 0
    with f.open("a", encoding="utf-8") as fh:
        for domain in cfg.get("substack", []):
            for p in archive(domain, since):
                if p["canonical_url"] in seen:
                    continue
                paid = p.get("audience") not in (None, "everyone")
                body = ""
                try:
                    full = get(f"https://{domain}/api/v1/posts/{p['slug']}")
                    body = text_of(full.get("body_html"))
                except Exception as e:
                    body = f"(loi tai noi dung: {e})"
                rec = {"source": "substack", "domain": domain, "url": p["canonical_url"], "date": p["post_date"][:10],
                       "title": p["title"], "subtitle": p.get("subtitle"), "paid": paid,
                       "likes": p.get("reaction_count"), "comments": p.get("comment_count"), "text": body}
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                new += 1
                time.sleep(0.8)
    print(f"{a.kol}: +{new} bai moi -> {f}")


if __name__ == "__main__":
    main()
