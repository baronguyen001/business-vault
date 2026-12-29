"""Top shop Shopee theo ngành qua "Nghiên cứu thị trường" của shopeeanalytics.com (browser 9334, đã đăng nhập).

Với mỗi ngành: chạy vài từ khoá đại diện (lọc cat_id), bắt response /api/market/index.php,
gom `topShop` (doanh thu 30 ngày trong phạm vi từ khoá) và `toanCanh`. Mở trang như người dùng, nghỉ 4–7 giây.
Lưu ý: doanh thu 1 shop cộng qua nhiều từ khoá có thể trùng sản phẩm, nên ghi cả "doanh thu từ khoá lớn nhất".
Dữ liệu là phần shopeeanalytics đã thu thập, không phải toàn sàn.

Dùng:
  python scripts/shopee_market.py                     # 3 ngành mặc định: thời trang, công nghệ, mỹ phẩm
  python scripts/shopee_market.py --sector my-pham
Đầu ra: research/shopee/market_<YYYYMMDD>.json, research/shops/shopee-top-shop-<YYYYMMDD>.md
"""
from __future__ import annotations

import argparse, json, random, sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SECTORS = {
    "thoi-trang": ("Thời trang", [(100017, "áo"), (100017, "váy"), (100017, "quần"), (100017, "đầm"),
                                  (100011, "áo"), (100011, "quần")]),
    "cong-nghe": ("Công nghệ", [(100013, "sạc"), (100013, "ốp lưng"), (100013, "điện thoại"),
                                (100535, "tai nghe"), (100535, "loa"), (100644, "chuột"), (100644, "bàn phím"), (100644, "laptop")]),
    "my-pham": ("Mỹ phẩm", [(100630, "serum"), (100630, "kem chống nắng"), (100630, "son"), (100630, "sữa rửa mặt"),
                            (100630, "toner"), (100630, "kem dưỡng"), (100630, "tẩy trang")]),
}


def vnd(x) -> str:
    x = float(x or 0)
    if x >= 1e9:
        return f"{x/1e9:.2f}".replace(".", ",") + " tỷ"
    return f"{x/1e6:.0f} triệu"


def run(sectors: list[str]) -> dict:
    out: dict = {"collected": datetime.now().isoformat(timespec="seconds"), "queries": []}
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp("http://127.0.0.1:9334")
        pg = b.contexts[0].new_page()
        box: dict = {}
        pg.on("response", lambda r: box.__setitem__("d", r) if "api/market/index.php" in r.url else None)
        try:
            for s in sectors:
                for cat, kw in SECTORS[s][1]:
                    box.clear()
                    pg.goto(f"https://www.shopeeanalytics.com/vn/search/market?keywords={quote(kw)}&cat_id={cat}",
                            wait_until="domcontentloaded")
                    for _ in range(20):
                        pg.wait_for_timeout(1000)
                        if "d" in box:
                            break
                    try:
                        d = box["d"].json().get("data") or {}
                    except Exception:
                        d = {}
                    tc = d.get("toanCanh") or {}
                    print(f"{s} | {cat} | {kw}: {len(d.get('topShop') or [])} shop, doanh thu {vnd(tc.get('tongDoanhThu'))}", flush=True)
                    out["queries"].append({"sector": s, "cat_id": cat, "kw": kw, "toanCanh": tc,
                                           "topShop": d.get("topShop") or [], "sanPham": (d.get("sanPham") or [])[:20]})
                    pg.wait_for_timeout(random.randint(4000, 7000))
        finally:
            pg.close()
    return out


def report(raw: dict) -> str:
    L = ["# Top shop Shopee theo ngành", "",
         f"- Nguồn: shopeeanalytics.com, Nghiên cứu thị trường (30 ngày, phần dữ liệu đã thu thập, không phải toàn sàn), lấy lúc {raw['collected']}.",
         "- Cách tính: mỗi ngành chạy vài từ khoá đại diện; cộng doanh thu 30 ngày của shop trong top shop từng từ khoá. Một sản phẩm có thể khớp nhiều từ khoá nên tổng có thể trùng; cột \"lớn nhất\" là doanh thu ở từ khoá mạnh nhất (chắc chắn không trùng).", ""]
    for s in dict.fromkeys(q["sector"] for q in raw["queries"]):
        qs = [q for q in raw["queries"] if q["sector"] == s]
        agg: dict = {}
        for q in qs:
            for t in q["topShop"]:
                a = agg.setdefault(t["shop_id"], {"name": t.get("shop_name", ""), "sum": 0, "max": 0, "kws": []})
                a["sum"] += t.get("rv") or 0
                a["max"] = max(a["max"], t.get("rv") or 0)
                a["kws"].append(q["kw"])
        L += [f"## {SECTORS[s][0]}", "", "Từ khoá: " + "; ".join(
            f"{q['kw']} ({vnd((q['toanCanh'] or {}).get('tongDoanhThu'))}, {(q['toanCanh'] or {}).get('soShop', '?')} shop, Đại dương xanh {(q['toanCanh'] or {}).get('diemDaiDuongXanh', '-')})" for q in qs), "",
              "| # | Shop | Tổng DT 30 ngày (các từ khoá) | Lớn nhất | Xuất hiện ở |", "|---|---|---|---|---|"]
        for i, (sid, a) in enumerate(sorted(agg.items(), key=lambda x: -x[1]["max"])[:15], 1):
            L.append(f"| {i} | [{a['name']}](https://shopee.vn/shop/{sid}) `{sid}` | {vnd(a['sum'])} | {vnd(a['max'])} | {', '.join(dict.fromkeys(a['kws']))} |")
        L.append("")
    L += ["## Nhận định (Claude viết)", "", "- (điền: lấy brief trước bằng tao_vai.py ban-tren-san tai-chinh --viec mo-shop)", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sector", choices=list(SECTORS), action="append")
    ap.add_argument("--report-only")
    a = ap.parse_args()
    if a.report_only:
        raw = json.loads(Path(a.report_only).read_text(encoding="utf-8"))
    else:
        raw = run(a.sector or list(SECTORS))
        d = ROOT / "research" / "shopee"
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"market_{datetime.now():%Y%m%d}.json"
        f.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        print("raw:", f)
    out = ROOT / "research" / "shops" / f"shopee-top-shop-{raw['collected'][:10].replace('-', '')}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report(raw), encoding="utf-8")
    print("báo cáo:", out)


if __name__ == "__main__":
    main()
