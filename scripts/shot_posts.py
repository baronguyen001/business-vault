"""Chụp ảnh bài Facebook gốc (bỏ qua reel/video) được trích trong BAI-HOC-TONG-HOP.md (chỉ đọc, CDP 9334).
Ảnh WebP rộng ~720px lưu ở research/shots/ (không commit); index.json {url: file}.
build_site.py mã hoá từng ảnh thành docs/s/<id>.enc, trang vault có nút "Xem bài gốc".

Dùng: python scripts/shot_posts.py [--limit N] [--src FILE.md ...] [--redo]
Nghỉ 2–3,5 giây giữa các bài; gặp checkpoint/đăng nhập thì dừng ngay.
"""
import argparse, base64, hashlib, io, json, random, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from crawl_fb import CDP, Blocked, check_block  # noqa: E402
import watchdog  # noqa: E402

OUT = ROOT / "research" / "shots"
FB_RE = re.compile(r"\]\((https://(?:www\.|m\.)?facebook\.com/[^)\s]+)\)")
MAX_H = 2200  # cắt bài quá dài


def urls_from(files):
    seen = []
    for f in files:
        for u in FB_RE.findall(Path(f).read_text(encoding="utf-8")):
            if re.search(r"/(posts|permalink|groups/[^/]+/posts)|story_fbid=", u) and u not in seen:
                seen.append(u)
    return seen


RECT_JS = r"""
() => {
  const big = (e) => { const r = e.getBoundingClientRect(); return r.width > 300 && r.height > 120; };
  const dlg = [...document.querySelectorAll('div[role=dialog]')].filter((e) => { const r = e.getBoundingClientRect(); return r.width > 300 && r.width < 1000; })[0];
  const scope = dlg || document.querySelector('div[role=main]') || document.body;
  let post = [...scope.querySelectorAll('div[aria-posinset], div[role=article]')].filter(big).filter((e) => !(e.getAttribute('aria-label') || '').match(/^(Comment|Bình luận)/))[0] || (dlg ? dlg : null);
  if (!post) return null;
  const btn = [...post.querySelectorAll('[role=button]')].find((b) => /^(See more|Xem thêm)$/.test(b.innerText.trim()));
  if (btn) btn.click();
  return true;
}
"""
BOX_JS = r"""
() => {
  const dlg = [...document.querySelectorAll('div[role=dialog]')].filter((e) => { const r = e.getBoundingClientRect(); return r.width > 300 && r.width < 1000; })[0];
  const scope = dlg || document.querySelector('div[role=main]') || document.body;
  const post = [...scope.querySelectorAll('div[aria-posinset], div[role=article]')].filter((e) => { const r = e.getBoundingClientRect(); return r.width > 300 && r.height > 120 && !(e.getAttribute('aria-label') || '').match(/^(Comment|Bình luận)/); })[0] || dlg;
  if (!post) return null;
  const r = post.getBoundingClientRect();
  const c = post.querySelector('div[role=article][aria-label^="Comment"], div[role=article][aria-label^="Bình luận"]');
  const bottom = c ? c.getBoundingClientRect().top - 8 : r.bottom;
  return { x: r.x, y: r.y + window.scrollY, width: r.width, height: Math.max(80, bottom - r.y) };
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", nargs="*", default=[str(ROOT / "BAI-HOC-TONG-HOP.md")])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--redo", action="store_true")
    a = ap.parse_args()
    watchdog.start()
    from PIL import Image
    from playwright.sync_api import sync_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    idx_f = OUT / "index.json"
    idx = json.loads(idx_f.read_text(encoding="utf-8")) if idx_f.exists() else {}
    todo = [u for u in urls_from(a.src) if a.redo or u not in idx]
    if a.limit:
        todo = todo[:a.limit]
    print(f"{len(todo)} bai can chup ({len(idx)} da co)")
    ok = fail = streak = 0
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(CDP)
        def new_page():
            pg = b.contexts[0].new_page()
            pg.set_viewport_size({"width": 1100, "height": 2800})
            return pg
        pg = new_page()
        try:
            for u in todo:
                watchdog.beat()
                try:
                    pg.goto(u, wait_until="domcontentloaded", timeout=45000)
                    pg.wait_for_timeout(3500)
                    check_block(pg)
                    if not pg.evaluate(RECT_JS):
                        raise RuntimeError("khong thay khung bai")
                    pg.wait_for_timeout(900)
                    box = pg.evaluate(BOX_JS)
                    box["height"] = min(box["height"], MAX_H)
                    # chup qua CDP: page.screenshot cua Playwright hay treo cho font tren FB
                    cdp = pg.context.new_cdp_session(pg)
                    shot = cdp.send("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True,
                                    "clip": {**{k: box[k] for k in ("x", "y", "width", "height")}, "scale": 1}})
                    cdp.detach()
                    im = Image.open(io.BytesIO(base64.b64decode(shot["data"]))).convert("RGB")
                    if im.width > 600:
                        im = im.resize((600, int(im.height * 600 / im.width)))
                    fn = hashlib.sha1(u.encode()).hexdigest()[:16] + ".webp"
                    im.save(OUT / fn, "WEBP", quality=45, method=6)
                    idx[u] = fn
                    idx_f.write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
                    ok += 1; streak = 0
                    print(f"ok {(OUT / fn).stat().st_size // 1024}KB {u[:90]}", flush=True)
                except Blocked as e:
                    print("CHECKPOINT/DANG NHAP, dung ngay:", e, flush=True)
                    break
                except Exception as e:
                    fail += 1
                    streak = 0 if isinstance(e, RuntimeError) else streak + 1  # bai khong co khung (video...) khong tinh
                    print(f"loi {type(e).__name__}: {str(e)[:80]} {u[:90]}", flush=True)
                    if streak >= 5:  # tab/browser hong hoac thieu RAM: dung, hang doi se cho RAM roi chay lai
                        print("5 loi lien tiep, thoat 75", flush=True); sys.stdout.flush(); import os; os._exit(75)
                    if "closed" in str(e) or pg.is_closed():  # Chrome dong tab (thuong do thieu RAM): mo tab moi
                        try: pg.close()
                        except Exception: pass
                        pg = new_page()
                time.sleep(random.uniform(2.0, 3.5))
        finally:
            pg.close()
    print(f"xong: {ok} ok, {fail} loi, tong {len(idx)} anh")


if __name__ == "__main__":
    main()
