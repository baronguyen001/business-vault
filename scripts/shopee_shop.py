"""Mổ 1 shop Shopee VN qua shopeeanalytics.com (browser điều tra CDP 9334, user đã đăng nhập).

Không crawl shopee.vn trực tiếp (Shopee chặn bot rất nhanh). Mở trang phân tích shop như người dùng,
chờ shopeeanalytics thu thập xong, rồi bắt response JSON `/vn/shop/api/shops/<id>/analysis`.
Số liệu là ước tính: doanh thu = giá hiện tại × lượt bán 30 ngày (không tính quà tặng).

Dùng:
  python scripts/shopee_shop.py --shop 106933589
  python scripts/shopee_shop.py --shop "https://shopee.vn/ten-shop"     # link shop/sản phẩm: dán vào ô phân tích
  python scripts/shopee_shop.py --report-only research/shopee/<id>_<ngày>/raw.json
Đầu ra: research/shopee/<id>_<YYYYMMDD>/raw.json (gitignore) và research/shops/shopee-<slug>-<YYYYMMDD>.md
"""
from __future__ import annotations

import argparse, json, re, sys, time, unicodedata
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import svgcharts
import shop_img  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CDP = "http://127.0.0.1:9334"
SA = "https://www.shopeeanalytics.com/vn"


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:50]


def shop_id_from(s: str) -> str | None:
    s = s.strip()
    if s.isdigit():
        return s
    m = re.search(r"/product/(\d+)/\d+", s) or re.search(r"-i\.(\d+)\.\d+", s) or re.search(r"[?&]shop=(\d+)", s)
    return m.group(1) if m else None


def collect(shop: str, wait_s: int = 180) -> dict:
    got: dict[str, dict] = {}
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(CDP)
        pg = b.contexts[0].new_page()

        def on_resp(r):
            if "shopeeanalytics.com/vn/shop/api/" not in r.url:
                return
            try:
                d = r.json()
            except Exception:
                return
            name = re.sub(r"shops/\d+/", "shops/", r.url.split("/shop/api/")[1].split("?")[0])
            got[name] = d

        pg.on("response", on_resp)
        try:
            sid = shop_id_from(shop)
            if sid:
                pg.goto(f"{SA}/shop/?shop={sid}", wait_until="domcontentloaded")
            else:  # link dạng shopee.vn/<username>: dán vào ô phân tích
                pg.goto(f"{SA}/shop/", wait_until="domcontentloaded")
                pg.wait_for_timeout(3000)
                box = pg.locator("input[placeholder*='Link'], input[placeholder*='Shop ID']").first
                box.fill(shop)
                pg.get_by_role("button", name=re.compile("Phân tích cửa hàng")).first.click()
            t0 = time.time()
            while time.time() - t0 < wait_s:
                pg.wait_for_timeout(3000)
                a = (got.get("shops/analysis") or {}).get("data") or {}
                if a and not (a.get("shop") or {}).get("stale", True):
                    break
            pg.wait_for_timeout(3000)
        finally:
            pg.close()
    a = (got.get("shops/analysis") or {}).get("data")
    if not a:
        sys.exit("Không lấy được dữ liệu phân tích (chưa đăng nhập shopeeanalytics, hoặc shop chưa thu thập xong)")
    return {"collected": datetime.now().isoformat(timespec="seconds"), "analysis": a,
            "report": (got.get("shops/analysis-report") or {}).get("data"),
            "changes": (got.get("shops/changes") or {}).get("data")}


def vnd(x) -> str:
    x = float(x or 0)
    if x >= 1e9:
        return f"{x/1e9:.2f}".replace(".", ",") + " tỷ"
    if x >= 1e6:
        return f"{x/1e6:.1f}".replace(".", ",") + " triệu"
    return f"{x:,.0f}".replace(",", ".") + "đ"


def num(x) -> str:
    return f"{int(x or 0):,}".replace(",", ".")


def report(raw: dict) -> str:
    a = raw["analysis"]
    shop, ov = a.get("shop") or {}, a.get("overview") or {}
    top = a.get("top_products") or []
    rev = ov.get("total_revenue_est") or 0
    L = [f"# Mổ shop Shopee: {shop.get('name')}", "",
         f"- Nguồn: shopeeanalytics.com (ước tính: giá hiện tại × lượt bán 30 ngày, không tính quà tặng), dữ liệu lúc {shop.get('last_crawled_at')}. Shop ID `{shop.get('shop_id')}` · https://shopee.vn/shop/{shop.get('shop_id')}",
         "", "## Số liệu chính (30 ngày)", "",
         f"1. Doanh thu ước tính: **{vnd(rev)}**, {num(ov.get('total_sold'))} lượt bán",
         f"2. Số sản phẩm: {num(ov.get('item_count'))}, đánh giá TB {ov.get('avg_rating')} ★ ({num(ov.get('rated_count'))} mã có đánh giá)"]
    ds = a.get("dead_stock") or {}
    if ds:
        L.append(f"3. Mã chưa bán trong 30 ngày: {num(ds.get('count'))} ({str(ds.get('share')).replace('.', ',')}%)")
    if top and rev:
        s5 = sum(p.get("revenue_est") or 0 for p in top[:5])
        L.append("4. Top 5 sản phẩm chiếm " + f"{100*s5/rev:.1f}".replace(".", ",") + "% doanh thu")
    cats = a.get("category_breakdown") or []
    if cats:
        L.append("5. Theo ngành: " + "; ".join(f"{c['name']} {str(c.get('revenue_share')).replace('.', ',')}%" for c in cats[:5]))
    ps = [x for x in (a.get("price_segments") or []) if x.get("total_sold")]
    if ps:
        L.append("6. Theo phân khúc giá (lượt bán · doanh thu): " + "; ".join(f"{x['label']}: {num(x['total_sold'])} · {vnd(x['revenue_est'])}" for x in ps))
    aff = sorted((a.get("affiliate") or {}).get("recommended") or [], key=lambda p: -(p.get("sales") or 0))
    if aff:
        L.append("7. Hoa hồng affiliate (sản phẩm gợi ý): " + "; ".join(
            f"{p['name'][:40]} {p.get('commission_percent')}% ({num(p.get('sales'))} bán)" for p in aff[:5]))
    cg = [svgcharts.hbar_chart("Doanh thu ước tính theo phân khúc giá (30 ngày)", [(x["label"], x.get("revenue_est") or 0, f"{num(x.get('total_sold'))} bán") for x in (a.get("price_segments") or [])], label_w=110),
          svgcharts.hbar_chart("Doanh thu theo ngành (30 ngày)", [(c["name"][:28], c.get("revenue_est") or 0, f"{str(c.get('revenue_share')).replace('.', ',')}%") for c in cats[:6]], label_w=190)]
    L += ["", "## Biểu đồ", ""] + [c + "\n" for c in cg if c]
    L += ["", "## Top sản phẩm (30 ngày)", "", "| # | Sản phẩm | Giá | Bán 30 ngày | Doanh thu | ★ | Hoa hồng |", "|---|---|---|---|---|---|---|"]
    for i, p in enumerate(top[:15], 1):
        cr = p.get("commission_rate")
        L.append(f"| {i} | {shop_img.cell(p.get('image'))}[{p['name'][:55]}]({p.get('link')}) | {vnd(p.get('price'))} | {num(p.get('sales'))} | {vnd(p.get('revenue_est'))} | {p.get('rating')} | {f'{cr*100:.0f}%' if cr else '-'} |")
    ch = (raw.get("changes") or {}).get("totals") or {}
    if ch:
        L += ["", f"Biến động {raw['changes'].get('from')} → {raw['changes'].get('to')}: lượt bán 30 ngày {num(ch.get('sold_30d_from'))} → {num(ch.get('sold_30d_to'))}; {ch.get('rising_count')} mã tăng, {ch.get('falling_count')} mã giảm, {ch.get('price_changed')} mã đổi giá."]
    L += ["", "## Nhận định (Claude viết)", "", "- (điền: shop thắng nhờ gì, điều học được, cơ hội affiliate/nhập hàng; lấy brief trước: tao_vai.py ban-tren-san tai-chinh --viec mo-shop)", ""]
    return "\n".join(L)


def fastmoss_keep(out: Path, md: str) -> str:
    """Dựng lại báo cáo thì giữ phần '## Nhận định' đã viết tay trong file cũ (nếu khác bản mẫu)."""
    if not out.exists():
        return md
    old = out.read_text(encoding="utf-8")
    k = "\n## Nhận định"
    if k not in old or k not in md:
        return md
    tail = old[old.index(k):]
    if "(điền:" in tail:
        return md
    return md[:md.index(k)] + tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shop", help="Shop ID, link shop hoặc link sản phẩm Shopee")
    ap.add_argument("--report-only")
    a = ap.parse_args()
    if a.report_only:
        raw = json.loads(Path(a.report_only).read_text(encoding="utf-8"))
    else:
        if not a.shop:
            sys.exit("Cần --shop")
        raw = collect(a.shop)
        sid = raw["analysis"]["shop"]["shop_id"]
        d = ROOT / "research" / "shopee" / f"{sid}_{datetime.now():%Y%m%d}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "raw.json").write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        print("raw:", d / "raw.json")
    name = raw["analysis"]["shop"].get("name") or str(raw["analysis"]["shop"]["shop_id"])
    out = ROOT / "research" / "shops" / f"shopee-{slugify(name)}-{raw['collected'][:10].replace('-', '')}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(fastmoss_keep(out, report(raw)), encoding="utf-8")
    print("báo cáo:", out)


if __name__ == "__main__":
    main()
