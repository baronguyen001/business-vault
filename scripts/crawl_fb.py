"""Crawl timeline Facebook cua KOL qua browser dieu tra dung chung (CDP 9334, da dang nhap) -> kols/<slug>/raw/facebook.jsonl

Dung:
    python E:/content-factory/scripts/research_browser.py open      # neu browser chua chay
    python scripts/crawl_fb.py --kol vu-minh-tra [--months 6] [--max-posts 300]

Cach lam (da kiem chung 09/12/2026):
- Moi bai tren timeline = to tien gan nhat cua [data-ad-rendering-role=story_message] co chua like_button.
- Link bai + ngay dang bi FB an: anchor dau tien co href bat dau bang "?__cft__" la moc thoi gian;
  hover vao thi href doi thanh permalink that va [role=tooltip] hien ngay ("Monday 7 December 2026 at 20:41").
- Chi doc, khong bam like/comment. Nghi 2-3.5 giay giua cac lan cuon. Gap checkpoint thi dung ngay.
- Incremental: bo qua bai da co; dung khi gap 6 bai lien tiep cu hon moc --months (bo qua bai ghim).
Bai khong co caption (video tran) bi bo qua o buoc nay.
"""
import argparse, json, random, re, sys
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse, parse_qs, urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent))
import watchdog  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CDP = "http://127.0.0.1:9334"
MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}

MARK = r"""() => {
  let n = Number(document.body.getAttribute('data-bz-n') || 0);
  for (const m of document.querySelectorAll('[data-ad-rendering-role="story_message"]')) {
    let c = m; while (c && c !== document.body && !c.querySelector('[data-ad-rendering-role="like_button"]')) c = c.parentElement;
    if (!c || c === document.body || c.hasAttribute('data-bz')) continue;
    if (c.querySelector('[data-bz]')) continue;
    c.setAttribute('data-bz', String(n++));
  }
  document.body.setAttribute('data-bz-n', String(n));
  return n;
}"""

EXTRACT = r"""c => {
  const m = c.querySelector('[data-ad-rendering-role="story_message"]');
  const text = (m ? m.innerText : '').replace(/\s*(See less|Ẩn bớt)\s*$/i, '').trim();
  const lines = (c.innerText || '').split('\n').map(s => s.trim());
  const metrics = {};
  for (const t of lines) {
    if (/^[\d.,]+\s*[KMN]?\s+(comments?|bình luận)$/i.test(t)) metrics.comments = t;
    if (/^[\d.,]+\s*[KMN]?\s+(shares?|lượt chia sẻ)$/i.test(t)) metrics.shares = t;
    if (/^[\d.,]+\s*[KMN]?\s+(views?|lượt xem)$/i.test(t)) metrics.views = t;
  }
  const r = c.querySelector('[aria-label^="See who reacted"], [aria-label^="Xem ai đã bày tỏ"]');
  if (r) metrics.reactions = r.innerText || r.getAttribute('aria-label');
  const ext = [...c.querySelectorAll('a[href*="l.facebook.com/l.php"]')].map(a => { try { return new URL(a.href).searchParams.get('u'); } catch (e) { return null; } }).filter(Boolean);
  const head = (c.innerText || '').slice(0, 300);
  return {text, metrics, external_links: [...new Set(ext)], has_video: !!c.querySelector('video'),
          shared: /shared a|đã chia sẻ/i.test(head), live: /was live|đã phát trực tiếp/i.test(head)};
}"""


def parse_date(s):
    s = (s or "").lower()
    m = re.search(r"(\d{1,2}) (\w+) (\d{4})", s)  # "7 december 2026"
    if m and m.group(2) in MONTHS:
        return datetime(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
    m = re.search(r"(\d{1,2}) tháng (\d{1,2}),? (\d{4})", s)  # "7 tháng 12, 2026"
    if m:
        return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return None


def text_key(rec):
    """Khoa so trung theo (ngay, noi dung): FB cap pfbid khac nhau cho cung mot bai. Caption ngan thi khong so."""
    text = " ".join((rec.get("text") or "").split())
    return (rec.get("date") or "", text) if len(text) >= 40 else None


def clean_url(u):
    p = urlparse(u)
    q = parse_qs(p.query)
    keep = {k: q[k][0] for k in ("story_fbid", "id", "v") if k in q}
    return f"{p.scheme}://{p.netloc}{p.path}" + (("?" + urlencode(keep)) if keep else "")


def kind_of(url, rec):
    if "/reel/" in url: return "reel"
    if "/videos/" in url or "/watch" in url: return "live" if rec.get("live") else "video"
    return "post"


class Blocked(Exception):
    pass


def check_block(pg):
    if re.search(r"/(checkpoint|challenge)/|/login", pg.url):
        raise Blocked(pg.url)
    if pg.locator("input[type=password]").count():
        raise Blocked("trang yeu cau dang nhap")


def expand(c):
    try:
        btn = c.locator('[data-ad-rendering-role="story_message"] [role=button]').filter(has_text=re.compile(r"^(See more|Xem thêm)$"))
        if btn.count():
            btn.first.click(timeout=3000)
            c.page.wait_for_timeout(500)
    except Exception:
        pass


def stamp(pg, c):
    for a in c.locator("a").element_handles()[:12]:
        h = a.get_attribute("href") or ""
        if not h.startswith("?__cft__"):
            continue
        try:
            a.hover(timeout=2500)
            pg.wait_for_timeout(700)
            tips = pg.locator("[role=tooltip]").all_text_contents()
            href = a.get_attribute("href") or ""
            if href.startswith("http"):
                return clean_url(href), next((t for t in tips if parse_date(t)), "")
        except Exception:
            pass
    return None, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kol", required=True)
    ap.add_argument("--months", type=int, default=6)
    ap.add_argument("--max-posts", type=int, default=300)
    ap.add_argument("--full", action="store_true", help="khong dung khi gap bai da co (lan crawl dau / vet lai)")
    a = ap.parse_args()
    watchdog.start()
    cfg = {k["slug"]: k for k in json.loads((ROOT / "kols/kols.json").read_text(encoding="utf-8"))["kols"]}[a.kol]
    since = datetime.now() - timedelta(days=30 * a.months)
    out = ROOT / "kols" / a.kol / "raw" / "facebook.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    old = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()] if out.exists() else []
    seen = {r["url"] for r in old}
    seen_text = {text_key(r) for r in old} - {None}
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(CDP)
        pg = b.contexts[0].new_page()
        pg.set_default_timeout(8000)
        try:
            for profile in cfg.get("facebook", []):
                pg.goto(profile, wait_until="domcontentloaded", timeout=45000)
                pg.wait_for_timeout(5000)
                check_block(pg)
                done, old_streak, seen_streak, stale, new = 0, 0, 0, 0, 0
                with out.open("a", encoding="utf-8") as fh:
                    while new < a.max_posts:
                        watchdog.beat()
                        check_block(pg)
                        total = pg.evaluate(MARK)
                        if total == done:
                            stale += 1
                            if stale >= 10:
                                print("het timeline (10 lan cuon khong co bai moi)"); break
                        else:
                            stale = 0
                        for i in range(done, total):
                            c = pg.locator(f'[data-bz="{i}"]')
                            try:
                                c.evaluate("e => e.scrollIntoView({block: 'center'})")
                                pg.wait_for_timeout(400)
                                expand(c)
                                url, date_raw = stamp(pg, c)
                                rec = c.evaluate(EXTRACT)
                                # giai phong bo nho: bo media cua bai da doc (tab FB cuon dai de bi crash)
                                c.evaluate("e => e.querySelectorAll('video, img, svg image').forEach(x => x.remove())")
                            except Exception as e:
                                print("loi bai", i, str(e).split("\n")[0][:120]); continue
                            if not url:
                                info = c.evaluate("e => [e.getBoundingClientRect().height, (e.innerText||'').slice(0,60)]")
                                print("khong lay duoc link bai", i, info); continue
                            d = parse_date(date_raw)
                            if d and d < since:
                                old_streak += 1
                            elif d:
                                old_streak = 0
                            day = d.strftime("%Y-%m-%d") if d else ""
                            key = text_key({"date": day, "text": rec.get("text")})
                            if url in seen or key in seen_text:
                                seen_streak += 1
                                continue
                            seen_streak = 0
                            if d and d < since:
                                continue
                            rec.update(source="facebook", profile=profile, url=url, date=day,
                                       date_raw=date_raw, kind=kind_of(url, rec), collected=datetime.now().isoformat(timespec="seconds"))
                            if key: seen_text.add(key)
                            fh.write(json.dumps(rec, ensure_ascii=False) + "\n"); fh.flush()
                            seen.add(url); new += 1
                            print(f"+ {rec['date']} {rec['kind']} {len(rec['text'])}c {url[:70]}", flush=True)
                        done = total
                        if old_streak >= 6:
                            print("da qua moc", a.months, "thang"); break
                        if seen_streak >= 6 and not a.full:
                            print("gap 6 bai da co -> dung (incremental)"); break
                        pg.mouse.wheel(0, random.randint(1400, 2200))
                        pg.wait_for_timeout(random.randint(2000, 3500))
                print(f"{profile}: +{new} bai moi")
        except Blocked as e:
            print("BI CHAN / CHECKPOINT, dung ngay:", e); sys.exit(2)
        finally:
            pg.close()


if __name__ == "__main__":
    main()
