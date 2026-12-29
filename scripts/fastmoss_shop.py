"""Mổ 1 gian hàng TikTok Shop bằng dashboard FastMoss (browser điều tra CDP 9334, user đã đăng nhập).

Không gọi API trực tiếp (API có chữ ký fm-sign): chỉ mở trang, cuộn, bấm chuyển trang như người dùng,
rồi bắt các response JSON mà trang tự gọi. Tài khoản free xem được số 28 ngày.

Dùng:
  python scripts/fastmoss_shop.py --shop "Đồ bộ xinh Vy Linh"        # tìm theo tên (region VN)
  python scripts/fastmoss_shop.py --seller-id 7495194499289418011
  tuỳ chọn: --pages-products 20 --pages-authors 10 --pages-lives 10 --pages-videos 10 --region VN

Đầu ra:
  research/fastmoss/<seller_id>_<YYYYMMDD>/raw.json   (gitignore, dữ liệu thô)
  research/shops/tiktok-<slug>-<YYYYMMDD>.md          (báo cáo số liệu; phần nhận định do Claude viết thêm)
Gặp captcha/chặn: in "CAPTCHA" và chờ tối đa 10 phút để user giải trên Chrome 9334.
"""
from __future__ import annotations

import argparse, json, random, re, sys, time, unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import svgcharts
import shop_img  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CDP = "http://127.0.0.1:9334"
BASE = "https://www.fastmoss.com/vi"


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:50]


def nap(a=2.0, b=3.5):
    time.sleep(random.uniform(a, b))


class Collector:
    """Bắt response JSON của /api/ theo tên endpoint; bảng phân trang thì gom theo trang."""

    def __init__(self):
        self.last: dict[str, dict] = {}
        self.pages: dict[str, dict[int, list]] = {}
        self.blocked = False

    def on_resp(self, r):
        if "fastmoss.com/api/" not in r.url or r.request.resource_type not in ("xhr", "fetch"):
            return
        try:
            d = r.json()
        except Exception:
            return
        name = r.url.split("/api/")[1].split("?")[0]
        if str(d.get("code", "")).startswith("MSG_SAFE") or d.get("code") in (401, 403, 429):
            self.blocked = True
        self.last[name] = d
        m = re.search(r"[?&]page=(\d+)", r.url)
        data = d.get("data") or {}
        rows = data.get("product_list") or data.get("list") if isinstance(data, dict) else None
        if m and isinstance(rows, list):
            self.pages.setdefault(name, {})[int(m.group(1))] = rows


def wait_captcha(pg, col: Collector):
    sel = "iframe[src*=captcha], [class*=captcha], [id*=captcha], .geetest_panel, [class*=verify]"
    if not col.blocked and pg.locator(sel).count() == 0:
        return
    print("CAPTCHA: cần user giải trên Chrome 9334 (chờ tối đa 10 phút)", flush=True)
    for _ in range(60):
        pg.wait_for_timeout(10000)
        if pg.locator(sel).count() == 0:
            col.blocked = False
            print("CAPTCHA đã qua", flush=True)
            return
    sys.exit("Dừng: captcha chưa được giải sau 10 phút")


def find_seller(pg, col: Collector, name: str, region: str) -> str:
    pg.goto(f"{BASE}/shop-marketing/search?words={quote(name)}&region={region}", wait_until="domcontentloaded")
    for _ in range(20):
        pg.wait_for_timeout(1000)  # sync API chỉ xử lý sự kiện khi có lệnh Playwright chạy
        if "shop/v3/search" in col.last:
            break
    wait_captcha(pg, col)
    rows = ((col.last.get("shop/v3/search") or {}).get("data") or {}).get("list") or []
    if not rows:
        sys.exit("Không tìm thấy shop: " + name)
    for r in rows:
        print("  ứng viên:", r.get("seller_id"), r.get("shop_name") or "", r.get("sale_amount"), flush=True)
    exact = [r for r in rows if slugify(r.get("shop_name", "")) == slugify(name)]
    return (exact or rows)[0]["seller_id"]


def paginate(pg, col: Collector, idx: int, endpoint: str, max_pages: int, stop_zero: bool):
    """Bấm 'trang sau' của bảng thứ idx; dừng khi hết trang / đủ max_pages / dòng không còn doanh số."""
    pag = pg.locator(".ant-table-pagination").nth(idx)
    for _ in range(max_pages - 1):
        got = col.pages.get(endpoint, {})
        if got and stop_zero and all((x.get("sold_count") or 0) == 0 for x in got[max(got)]):
            break
        nxt = pag.locator(".ant-pagination-next")
        if nxt.count() == 0 or "disabled" in (nxt.get_attribute("class") or ""):
            break
        nxt.scroll_into_view_if_needed()
        nxt.click()
        nap()
        wait_captcha(pg, col)


def collect(seller_id: str | None, shop: str | None, region: str, a) -> tuple[str, dict]:
    col = Collector()
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(CDP)
        pg = b.contexts[0].new_page()
        pg.on("response", col.on_resp)
        try:
            if not seller_id:
                seller_id = find_seller(pg, col, shop, region)
                nap()
            pg.goto(f"{BASE}/shop-marketing/detail/{seller_id}", wait_until="domcontentloaded")
            time.sleep(8)
            wait_captcha(pg, col)
            for _ in range(22):  # cuộn để các khối lười tải gọi API
                pg.mouse.wheel(0, 1200)
                time.sleep(random.uniform(0.9, 1.6))
            time.sleep(3)
            n = pg.locator(".ant-table-pagination").count()
            print("số bảng phân trang:", n, flush=True)
            plan = [(0, "shop/v3/goods", a.pages_products, True), (1, "shop/v3/author", a.pages_authors, False),
                    (2, "shop/v3/liveAnalysis", a.pages_lives, False), (3, "shop/v3/videoAnalysis", a.pages_videos, False)]
            for idx, ep, mp, sz in plan:
                if idx < n:
                    paginate(pg, col, idx, ep, mp, sz)
                    print(f"  {ep}: {len(col.pages.get(ep, {}))} trang", flush=True)
        finally:
            pg.close()
    raw = {"seller_id": seller_id, "collected": datetime.now().isoformat(timespec="seconds"),
           "last": col.last, "pages": {k: [r for _, rows in sorted(v.items()) for r in rows] for k, v in col.pages.items()}}
    return seller_id, raw


# ---------------- báo cáo ----------------
def D(raw, name):
    return ((raw["last"].get(name) or {}).get("data")) or {}


def vnd(x) -> str:
    x = float(x or 0)
    if x >= 1e9:
        return f"{x/1e9:.2f} tỷ".replace(".", ",")
    if x >= 1e6:
        return f"{x/1e6:.1f} triệu".replace(".", ",")
    return f"{x:,.0f}đ".replace(",", ".")


def num(x) -> str:
    return f"{int(x or 0):,}".replace(",", ".")


def pct(a, b) -> str:
    return f"{100*a/b:.1f}%".replace(".", ",") if b else "-"


def charts(trend, sa, ch, lab):
    """Biểu đồ SVG inline: doanh thu theo ngày, doanh thu theo tầng follow của KOC, doanh thu theo kênh bán."""
    out = []
    pts = [(x["dt"][5:], x.get("inc_sale_amount") or 0) for x in trend]
    out.append(svgcharts.line_chart("Doanh thu theo ngày (28 ngày)", pts))
    order = ["<=1k", "1k-5k", "5k-10k", "10k-50k", "50k-100k", ">100k"]
    if sa:
        rows = sorted(sa, key=lambda x: order.index(x["label"]) if x["label"] in order else 9)
        out.append(svgcharts.hbar_chart("Doanh thu theo tầng follow của KOC", [(r["label"] + " follow", r["value"], "") for r in rows], label_w=110))
    if ch:
        out.append(svgcharts.hbar_chart("Doanh thu theo kênh bán", [(lab.get(c["source"], c["source"]), c.get("sale_amount") or 0, c["propotion"].replace(".", ",")) for c in ch], label_w=170))
    return out


def report(raw: dict) -> str:
    info, base, recent = D(raw, "shop/V3/baseInfo"), D(raw, "shop/v3/base"), D(raw, "shop/v3/recentData")
    tot = (recent.get("list") or {}).get("total_info") or {}
    trend = (recent.get("list") or {}).get("trend") or []
    sale = D(raw, "shop/v3/saleAnalysis")
    aa = D(raw, "shop/v3/authorAnalysis").get("follower_range") or {}
    lsum, vsum = D(raw, "shop/v3/liveAnalysisSummary"), D(raw, "shop/v3/videoAnalysisSummary")
    goods = raw["pages"].get("shop/v3/goods", [])
    authors = raw["pages"].get("shop/v3/author", [])
    lives = raw["pages"].get("shop/v3/liveAnalysis", [])
    videos = raw["pages"].get("shop/v3/videoAnalysis", [])
    rev, sold = tot.get("sale_amount") or 0, tot.get("sold_count") or 0
    name = info.get("shop_name") or raw["seller_id"]
    period = f"{trend[0]['dt']} – {trend[-1]['dt']}" if trend else "28 ngày gần nhất"
    L = [f"# Mổ gian hàng TikTok Shop: {name}", "",
         f"- Nguồn: FastMoss (số ước tính), kỳ {period}, lấy lúc {raw['collected']}. seller_id `{raw['seller_id']}`.",
         f"- Ngành: {info.get('shop_category_name','-')} · giá {vnd(info.get('min_good_price_amount'))}–{vnd(info.get('max_good_price_amount'))} · mở từ {info.get('ctime','-')}",
         "", "## Số liệu chính (28 ngày)", ""]
    sold_items = [g for g in goods if (g.get("sold_count") or 0) > 0]
    L += [f"1. Doanh thu: **{vnd(rev)}**, {num(sold)} sản phẩm bán ra",
          f"2. Mẫu có đơn: {tot.get('sold_product_count', len(sold_items))} / {base.get('product_count','?')} mẫu đang bán (lịch sử {base.get('total_product_count','?')})",
          f"3. KOC có bán: {tot.get('author_count','?')} · video có gắn sản phẩm: {tot.get('aweme_count','?')} · phiên live: {tot.get('live_count','?')}"]
    ch = ((sale.get("channel_distribution") or {}).get("gmv") or {}).get("list") or []
    lab = {"common.goods.product_card": "thẻ sản phẩm/tìm kiếm", "common.goods.shop_account": "tài khoản shop tự bán",
           "common.goods.affiliate": "KOC affiliate"}
    if ch:
        L.append("4. Doanh thu theo kênh: " + "; ".join(f"{lab.get(c['source'], c['source'])} {c['propotion'].replace('.', ',')}" for c in ch))
    cd = ((sale.get("content_distribution") or {}).get("units_sold") or {}).get("list") or []
    labc = {"video.name": "video", "live.name": "live", "common.goods.product_card": "thẻ sản phẩm"}
    if cd:
        L.append("5. Đơn theo nội dung: " + "; ".join(f"{labc.get(c['category'], c['category'])} {c['propotion'].replace('.', ',')}" for c in cd))
    if lsum:
        L.append(f"6. Live: {lsum.get('total_count')} phiên, doanh thu {vnd(lsum.get('sale_amount'))}, TB {lsum.get('avg_enter_count_show','?')} lượt vào/phiên")
    if vsum:
        L.append(f"7. Video: {vsum.get('video_count')} video, doanh thu {vnd(vsum.get('video_amount'))}, {vsum.get('play_count_show','?')} lượt xem")
    # sản phẩm
    if sold_items:
        top = sorted(sold_items, key=lambda g: -(g.get("sale_amount") or 0))
        top_units = sorted(sold_items, key=lambda g: -(g.get("sold_count") or 0))
        u_all = sum(g.get("sold_count") or 0 for g in sold_items)
        u2 = sum(g.get("sold_count") or 0 for g in top_units[:2])
        L.append(f"8. 2 mẫu bán nhiều nhất chiếm {pct(u2, u_all)} số món (trong {len(sold_items)} mẫu có đơn đã quét); mẫu đứng đầu doanh thu: {top[0]['title'][:60]} ({top[0].get('price')}, {vnd(top[0].get('sale_amount'))})")
    # KOC theo tầng follow
    sa, sc = aa.get("sale_amount_range") or [], aa.get("product_num_range") or []
    if sa:
        order = ["<=1k", "1k-5k", "5k-10k", "10k-50k", "50k-100k", ">100k"]
        cnt = {x["label"]: x["value"] for x in sc}
        rows = sorted(sa, key=lambda x: order.index(x["label"]) if x["label"] in order else 9)
        L.append("9. KOC theo tầng follow (doanh thu · số KOC · TB/KOC): " + "; ".join(
            f"{r['label']}: {vnd(r['value'])} · {cnt.get(r['label'],'?')} · {vnd(r['value']/cnt[r['label']]) if cnt.get(r['label']) else '-'}" for r in rows))
    shop_uid = (info.get("shop_author") or {}).get("uid")
    koc = [x for x in authors if x.get("uid") != shop_uid]
    if koc and rev:
        k0 = max(koc, key=lambda x: x.get("sale_amount") or 0)
        L.append(f"10. KOC lớn nhất (ngoài tài khoản shop): {k0.get('nickname')} ({num(k0.get('follower_count'))} follow) = {pct(k0.get('sale_amount') or 0, rev)} doanh thu shop")
    if videos:
        ad = sum(1 for v in videos if v.get("is_ad") == 1)
        L.append(f"11. Trong {len(videos)} video ra đơn nhiều nhất đã quét: {ad} video có chạy quảng cáo ({pct(ad, len(videos))})")
    if lives:
        best = max(lives, key=lambda x: x.get("sale_amount") or 0)
        own = [x for x in lives if x.get("is_shop") == 1]
        avg_h = sum((x.get("duration") or 0) for x in own) / len(own) / 3600 if own else 0
        L.append(f"12. Live của shop: TB {str(round(avg_h, 1)).replace('.', ',')} giờ/phiên, ~{sum(x.get('product_count') or 0 for x in own)//max(len(own),1)} mẫu/phiên; phiên tốt nhất {vnd(best.get('sale_amount'))} với {best.get('total_user_show','?')} lượt vào ({best.get('duration_show','')})")
    L += ["", "## Biểu đồ", ""] + [c + "\n" for c in charts(trend, sa, ch, lab) if c]
    L += ["", "## Top sản phẩm (28 ngày)", "", "| # | Sản phẩm | Giá | Lên kệ | Bán | Doanh thu | KOC |", "|---|---|---|---|---|---|---|"]
    for i, g in enumerate(sorted(sold_items, key=lambda g: -(g.get("sale_amount") or 0))[:15], 1):
        L.append(f"| {i} | {shop_img.cell(g.get('img'))}{g['title'][:55]} | {g.get('price')} | {g.get('ctime','')[:10]} | {g.get('sold_count')} | {vnd(g.get('sale_amount'))} | {g.get('relate_author_count')} |")
    L += ["", "## Nhận định (Claude viết)", "", "- (điền: shop thắng nhờ gì, 3 điều shop nhỏ học được, cơ hội affiliate/nhập hàng; lấy brief trước: tao_vai.py ban-tren-san tai-chinh --viec mo-shop)", ""]
    return "\n".join(L)


def keep_insight(out: Path, md: str) -> str:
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
    ap.add_argument("--shop")
    ap.add_argument("--seller-id")
    ap.add_argument("--region", default="VN")
    ap.add_argument("--pages-products", type=int, default=20)
    ap.add_argument("--pages-authors", type=int, default=10)
    ap.add_argument("--pages-lives", type=int, default=10)
    ap.add_argument("--pages-videos", type=int, default=10)
    ap.add_argument("--report-only", help="đường dẫn raw.json có sẵn: chỉ dựng lại báo cáo")
    a = ap.parse_args()
    if a.report_only:
        raw = json.loads(Path(a.report_only).read_text(encoding="utf-8"))
    else:
        if not (a.shop or a.seller_id):
            sys.exit("Cần --shop hoặc --seller-id")
        sid, raw = collect(a.seller_id, a.shop, a.region, a)
        d = ROOT / "research" / "fastmoss" / f"{sid}_{datetime.now():%Y%m%d}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "raw.json").write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        print("raw:", d / "raw.json")
    md = report(raw)
    name = (D(raw, "shop/V3/baseInfo").get("shop_name")) or raw["seller_id"]
    out = ROOT / "research" / "shops" / f"tiktok-{slugify(name)}-{raw['collected'][:10].replace('-', '')}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    md = keep_insight(out, md)
    out.write_text(md, encoding="utf-8")
    print("báo cáo:", out)


if __name__ == "__main__":
    main()
