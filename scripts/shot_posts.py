"""Chụp ảnh bài Facebook gốc được trích trong BAI-HOC-TONG-HOP.md (chỉ đọc, CDP 9334).
Ảnh WebP rộng ~720px lưu ở research/shots/ (không commit); index.json {url: file}.
build_site.py mã hoá từng ảnh thành docs/s/<id>.enc, trang vault có nút "Xem bài gốc".

Dùng: python scripts/shot_posts.py [--limit N] [--src FILE.md ...] [--redo]
Nghỉ 2–3,5 giây giữa các bài; gặp checkpoint/đăng nhập thì dừng ngay.
"""
import argparse, hashlib, io, json, random, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from crawl_fb import CDP, Blocked, check_block  # noqa: E402

OUT = ROOT / "research" / "shots"
FB_RE = re.compile(r"\]\((https://(?:www\.|m\.)?facebook\.com/[^)\s]+)\)")
MAX_H = 2600  # cắt bài quá dài


def urls_from(files):
    seen = []
    for f in files:
        for u in FB_RE.findall(Path(f).read_text(encoding="utf-8")):
            if re.search(r"/(posts|permalink|videos|reel|groups/[^/]+/posts)|story_fbid=", u) and u not in seen:
                seen.append(u)
    return seen


def post_box(pg):
    for sel in ['div[role=dialog] div[role=article]', 'div[role=main] div[role=article]', 'div[role=article]']:
        loc = pg.locator(sel)
        for i in range(min(loc.count(), 4)):
            el = loc.nth(i)
            bb = el.bounding_box()
            if bb and bb["height"] > 150 and bb["width"] > 300:
                return el
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", nargs="*", default=[str(ROOT / "BAI-HOC-TONG-HOP.md")])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--redo", action="store_true")
    a = ap.parse_args()
    from PIL import Image
    from playwright.sync_api import sync_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    idx_f = OUT / "index.json"
    idx = json.loads(idx_f.read_text(encoding="utf-8")) if idx_f.exists() else {}
    todo = [u for u in urls_from(a.src) if a.redo or u not in idx]
    if a.limit:
        todo = todo[:a.limit]
    print(f"{len(todo)} bai can chup ({len(idx)} da co)")
    ok = fail = 0
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(CDP)
        pg = b.contexts[0].new_page()
        pg.set_viewport_size({"width": 1100, "height": 1400})
        try:
            for u in todo:
                try:
                    pg.goto(u, wait_until="domcontentloaded", timeout=45000)
                    pg.wait_for_timeout(3500)
                    check_block(pg)
                    el = post_box(pg)
                    if not el:
                        raise RuntimeError("khong thay khung bai")
                    try:
                        btn = el.locator('[role=button]').filter(has_text=re.compile(r"^(See more|Xem thêm)$"))
                        if btn.count():
                            btn.first.click(timeout=3000); pg.wait_for_timeout(700)
                    except Exception:
                        pass
                    el.scroll_into_view_if_needed()
                    png = el.screenshot(timeout=15000)
                    im = Image.open(io.BytesIO(png)).convert("RGB")
                    if im.height > MAX_H * im.width / 1100:
                        im = im.crop((0, 0, im.width, int(MAX_H * im.width / 1100)))
                    if im.width > 720:
                        im = im.resize((720, int(im.height * 720 / im.width)))
                    fn = hashlib.sha1(u.encode()).hexdigest()[:16] + ".webp"
                    im.save(OUT / fn, "WEBP", quality=60, method=6)
                    idx[u] = fn
                    idx_f.write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
                    ok += 1
                    print(f"ok {(OUT / fn).stat().st_size // 1024}KB {u[:90]}", flush=True)
                except Blocked as e:
                    print("CHECKPOINT/DANG NHAP, dung ngay:", e, flush=True)
                    break
                except Exception as e:
                    fail += 1
                    print(f"loi {type(e).__name__}: {str(e)[:80]} {u[:90]}", flush=True)
                time.sleep(random.uniform(2.0, 3.5))
        finally:
            pg.close()
    print(f"xong: {ok} ok, {fail} loi, tong {len(idx)} anh")


if __name__ == "__main__":
    main()
