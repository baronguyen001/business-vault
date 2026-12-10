"""Tach bai hoc co cau truc tu BAI-HOC-TONG-HOP.md (nguon chinh) va kols/<slug>/lessons.md (nguon tho).

Dung boi build_site.py. Khong ghi file ra ngoai: tra ve list dict, build_site ma hoa thanh docs/lessons.enc.
Cong thuc diem (0-100) nam o score_lesson(); mo ta cho nguoi doc o SCORING_DOC (hien o trang "Cach tinh diem").
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]*)\)")
MARK_TRUST = {"✅": 1.0, "🟡": 0.6, "⚠": 0.3, "⏳": 0.5, "❌": 0.0, "": 0.4}
MARK_LABEL = {"✅": "Đã kiểm chứng", "🟡": "Hợp lý, chưa kiểm chứng", "⚠": "Cần thận trọng", "⏳": "Nhận định thời điểm",
              "❌": "Sai / lỗi thời", "": "Chưa đánh giá"}

AREA_TH = {1: "Nguyên tắc chung", 2: "OEM / nhập hàng", 3: "Affiliate", 4: "Kinh doanh tri thức",
           5: "Xuyên biên giới", 6: "Solo + AI", 7: "Vĩ mô", 8: "Mâu thuẫn KOL", 9: "Cơ hội"}
AREA_KEY = {  # areas trong kols.json -> nhan mang hien thi
    "oem-nhap-hang": "OEM / nhập hàng", "affiliate": "Affiliate", "kinh-doanh-tri-thuc": "Kinh doanh tri thức",
    "xuyen-bien-gioi": "Xuyên biên giới", "dropship": "Xuyên biên giới",
    "solo-ai": "Solo + AI", "solo": "Solo + AI", "san-pham-ai": "Solo + AI", "ung-dung-ai": "Solo + AI",
    "kinh-te-vi-mo": "Vĩ mô", "dau-tu": "Vĩ mô", "fintech": "Vĩ mô",
    "startup": "Nguyên tắc chung", "san-pham": "Nguyên tắc chung", "tu-duy-van-hanh": "Nguyên tắc chung",
    "cong-nghe": "Nguyên tắc chung",
}
AREA_ICON = {  # key area -> icon (toi da 2 icon moi KOL)
    "oem-nhap-hang": "📦", "affiliate": "🔗", "kinh-doanh-tri-thuc": "🎓",
    "xuyen-bien-gioi": "🌏", "dropship": "🌏",
    "solo-ai": "🤖", "solo": "🤖", "san-pham-ai": "🤖", "ung-dung-ai": "🤖",
    "kinh-te-vi-mo": "📈", "dau-tu": "📈", "fintech": "📈",
    "startup": "🚀", "san-pham": "🚀", "tu-duy-van-hanh": "🧭", "cong-nghe": "💻",
}
TAG_AREA = {"oem": "OEM / nhập hàng", "affiliate": "Affiliate", "xuyen-bien-gioi": "Xuyên biên giới", "dropship": "Xuyên biên giới"}
AREA_TAG = {"OEM / nhập hàng": "oem", "Affiliate": "affiliate", "Kinh doanh tri thức": "tri-thuc", "Xuyên biên giới": "xuyen-bien-gioi",
            "Solo + AI": "solo-ai", "Vĩ mô": "vi-mo", "Nguyên tắc chung": "tu-duy"}
STEP_TAG = {"Rủi ro": "rui-ro", "Vận hành": "van-hanh", "Kênh": "marketing", "Giá": "dinh-gia", "Kiểm chứng": "kiem-chung",
            "Chọn": "chon", "Sản phẩm": "san-pham"}
KW_TAG = [("ai", r"\bAI\b|agent|Claude|ChatGPT"), ("shopee", r"Shopee"), ("tiktok", r"TikTok"), ("email", r"email|newsletter"),
          ("thue-quan", r"thuế"), ("affiliate", r"affiliate|hoa hồng"), ("khoa-hoc", r"khóa học|cohort"),
          ("b2b", r"B2B"), ("saas", r"SaaS")]

SCORING_DOC = {
    "weights": {"trust": 0.40, "consensus": 0.25, "action": 0.20, "fit": 0.15},
    "trust": {"✅": 1.0, "🟡": 0.6, "⚠️": 0.3, "⏳": 0.5, "❌": 0.0, "chưa đánh giá (bài thô)": 0.4},
    "consensus": {"1 KOL": 0.3, "2 KOL": 0.6, "3 KOL trở lên": 1.0},
    "action": "Điểm khởi đầu 0,15; có chữ số +0,20 (≥ 4 chữ số: +0,15 nữa); có %, tiền, USD, k: +0,15; có từ khoá quy trình "
              "(bước, quy trình, checklist, →, trước khi, sau đó, hằng tuần, mỗi ngày, danh sách): +0,20; câu bắt đầu bằng động từ hành động "
              "(Viết, Lập, Rà, Chọn, Đặt, Tạo, Dùng, Đo, Chạy, Thử, Bán, Làm, Kiểm): 1 câu +0,15, từ 2 câu +0,30. Trần 1,0. "
              "Đây là heuristic đơn giản, chỉ để xếp tương đối.",
    "fit": "Mảng OEM, affiliate, tri thức, xuyên biên giới, solo AI, nguyên tắc chung = 1,0; vĩ mô = 0,5.",
    "review_due": "Bài ⏳ có ngày nguồn gần nhất cách ngày build quá 90 ngày: gắn nhãn cần xem lại và trừ 10 điểm.",
    "pins": "Trên trình duyệt: ⭐ cộng 15 điểm, ✖ trừ 30 điểm vào điểm hiển thị (chỉ hiển thị, không đổi dữ liệu gốc).",
}

ACTION_VERBS = r"(?:^|[.!?]\s+|\bÁp dụng:\s*)(?:Viết|Lập|Rà|Chọn|Đặt|Tạo|Dùng|Đo|Chạy|Thử|Bán|Làm|Kiểm|Xây|Tính|So|Gom|Đọc|Bắt đầu)\b"
STEP_PATTERNS = [("Rủi ro", r"rủi ro"), ("Kiểm chứng", r"kiểm chứng"), ("Giá", r"giá"), ("Kênh", r"kênh|bán hàng|nội dung"),
                 ("Vận hành", r"vận hành|thanh toán"), ("Chọn", r"chọn"), ("Sản phẩm", r"sản phẩm|nguồn hàng|dịch vụ")]


def strip_accents(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", strip_accents(s).lower()).strip("-")


def norm_title(s: str) -> str:
    return re.sub(r"\s+", " ", strip_accents(s).lower()).strip()


def lesson_id(origin: str, owner: str, title: str) -> str:
    return hashlib.sha1(f"{origin}|{owner}|{norm_title(title)}".encode("utf-8")).hexdigest()[:10]


def canon_marker(m: str) -> str:
    m = m.replace("\ufe0f", "").strip()
    return m if m in MARK_TRUST else ""


def canon_step(name: str) -> str:
    n = name.lower()
    for label, pat in STEP_PATTERNS:
        if re.search(pat, n):
            return label
    return re.sub(r"\s*\(.*?\)", "", name).strip()


def clean_md(s: str) -> str:
    return re.sub(r"[`*]", "", s).strip()


# ----------------------------------------------------------------- KOL alias
class KolMap:
    def __init__(self, kols: list[dict]):
        self.kols = {k["slug"]: k for k in kols}
        self.alias: dict[str, str] = {}
        for k in kols:
            self.alias[strip_accents(k["name"].split("(")[0]).lower().strip()] = k["slug"]
            self.alias[k["slug"].replace("-", " ")] = k["slug"]
        extra = {"vc corner": "vc-corner", "the vc corner": "vc-corner", "noah smith": "noahpinion", "noahpinion": "noahpinion",
                 "founders corner": "founders-corner", "the founders corner": "founders-corner", "lenny": "lenny",
                 "lenny's newsletter": "lenny", "shopee farm": "shopeefarm", "tram nguyen": "tram-nguyen",
                 "tramnntmkt": "tram-nguyen", "truong phuong": "truong-phuong", "truong ha phuong": "truong-phuong",
                 "thai van linh": "thai-van-linh", "goon nguyen": "goon-nguyen", "vu minh tra": "vu-minh-tra",
                 "ho quoc tuan": "ho-quoc-tuan", "hong phuc nguyen": "hong-phuc-nguyen",
                 "exponential view": "exponential-view", "the contrarian capitalist": "contrarian-capitalist",
                 "fintech wrap up": "fintech-wrap-up", "macro mornings": "macro-mornings", "marc lou": "marc-lou",
                 "timo mason": "timo-mason", "a16z": "a16z", "linh phan": "linh-phan", "vietnam solo expert": "vietnam-solo-expert"}
        for k, v in extra.items():
            if v in self.kols:
                self.alias[k] = v

    def find(self, name: str) -> str | None:
        n = strip_accents(re.sub(r"\(.*?\)", "", name)).lower().strip(" ,;·")
        n = re.sub(r"\s+", " ", n)
        return self.alias.get(n)

    def scan_text(self, text: str) -> list[str]:
        t = strip_accents(text).lower()
        out = []
        for a, slug_ in self.alias.items():
            if len(a) >= 5 and re.search(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", t) and slug_ not in out:
                out.append(slug_)
        return out

    def primary_area(self, slug_: str) -> str:
        for a in (self.kols.get(slug_, {}).get("areas") or []):
            if a in AREA_KEY:
                return AREA_KEY[a]
        return "Nguyên tắc chung"

    def icons(self, slug_: str) -> str:
        out = []
        for a in (self.kols.get(slug_, {}).get("areas") or []):
            ic = AREA_ICON.get(a)
            if ic and ic not in out:
                out.append(ic)
        return "".join(out[:2])


# ----------------------------------------------------------------- nguon
def parse_sources(s: str, km: KolMap, warn, ctx: str, default_slug: str | None = None) -> list[dict]:
    out = []
    for m in LINK_RE.finditer(s):
        label, url = m.group(1), m.group(2)
        dm = re.search(r"(?:,\s*|^)(\d{4}-\d{2}-\d{2})\b(?:\s*\([^)]*\))?[^,\]]*$", label)
        d = dm.group(1) if dm else ""
        name = label[:dm.start()] if dm else label
        out.append({"kol_name": name.strip(), "date": d, "url": url if url.startswith("http") else ""})
    rest = LINK_RE.sub("", s)
    for m in re.finditer(r"([^,;()\n]+?)\s*\((?:mail|thư|email)\s+([\d\-,\s]+?)\)", rest):
        name = m.group(1).strip(" ;,·")
        for d in re.findall(r"\d{4}-\d{2}-\d{2}", m.group(2)):
            out.append({"kol_name": name, "date": d, "url": ""})
    if not out and default_slug:  # nguon dang "[Ten, 2026-11-21]" khong co link
        out = [{"kol_name": default_slug, "date": d, "url": ""} for d in re.findall(r"\d{4}-\d{2}-\d{2}", s)]
    res = []
    for o in out:
        slug_ = default_slug or km.find(o["kol_name"])
        if not slug_:
            warn(f"{ctx}: không nhận ra KOL '{o['kol_name']}'")
        if o["date"]:
            try:
                datetime.strptime(o["date"], "%Y-%m-%d")
            except ValueError:
                warn(f"{ctx}: ngày sai '{o['date']}'")
                o["date"] = ""
        else:
            warn(f"{ctx}: nguồn thiếu ngày ({o['kol_name']})")
        res.append({"kol": slug_ or "", "name": o["kol_name"], "date": o["date"], "url": o["url"]})
    return res


# ----------------------------------------------------------------- diem
def actionability(text: str) -> float:
    s = 0.15
    nums = len(re.findall(r"\d+(?:[.,]\d+)?", text))
    if nums >= 1:
        s += 0.20
    if nums >= 4:
        s += 0.15
    if re.search(r"%|triệu|tỷ|USD|\$|\d\s?k\b|\dđ", text):
        s += 0.15
    if re.search(r"bước|quy trình|checklist|→|trước khi|sau đó|hằng tuần|mỗi tuần|mỗi ngày|danh sách", text, re.I):
        s += 0.20
    verbs = len(re.findall(ACTION_VERBS, text))
    s += 0.30 if verbs >= 2 else 0.15 if verbs == 1 else 0
    return min(1.0, s)


def consensus_w(n: int) -> float:
    return 1.0 if n >= 3 else 0.6 if n == 2 else 0.3


def score_lesson(l: dict, today: date) -> None:
    trust = MARK_TRUST[l["rating"]]
    cons = consensus_w(max(1, l["consensus"]))
    act = actionability(l["summary"] + " " + l.get("apply", ""))
    fit = 0.5 if l["area"] == "Vĩ mô" else 1.0
    raw = 100 * (0.40 * trust + 0.25 * cons + 0.20 * act + 0.15 * fit)
    l["review_due"] = False
    if l["rating"] == "⏳" and l["latest_date"]:
        age = (today - datetime.strptime(l["latest_date"], "%Y-%m-%d").date()).days
        l["review_at"] = (datetime.strptime(l["latest_date"], "%Y-%m-%d").date().toordinal() + 90)
        l["review_at"] = date.fromordinal(l["review_at"]).isoformat()
        if age > 90:
            l["review_due"] = True
            raw -= 10
    l["score"] = int(round(max(0, min(100, raw))))
    l["score_parts"] = {"trust": round(trust, 2), "consensus": round(cons, 2), "action": round(act, 2), "fit": fit}


def derive_tags(area: str, step: str, text: str) -> list[str]:
    tags = []
    if area in AREA_TAG:
        tags.append(AREA_TAG[area])
    if step in STEP_TAG:
        tags.append(STEP_TAG[step])
    for t, pat in KW_TAG:
        if re.search(pat, text) and t not in tags:
            tags.append(t)
    return tags


# ----------------------------------------------------------------- tong hop
def parse_tonghop(path: Path, km: KolMap, warn) -> list[dict]:
    rel = path.name
    lines = path.read_text(encoding="utf-8").splitlines()
    out: list[dict] = []
    sec = 0
    area = ""
    step = ""
    step_raw = ""
    cur: dict | None = None
    last_key = None
    seen: dict[str, int] = {}

    def finish():
        nonlocal cur
        if not cur:
            return
        b = cur
        cur = None
        ctx = f"tổng hợp '{b['title'][:50]}'"
        if b["type"] == "conflict":
            srcs = parse_sources(" ".join([b["f"].get("Bên A", ""), b["f"].get("Bên B", ""), b["f"].get("Nghiêng", "")]), km, lambda m: None, ctx)
            names = [x["kol"] for x in srcs if x["kol"]] + km.scan_text(" ".join(b["f"].values()))
            kols = list(dict.fromkeys(names))
            dates = [x["date"] for x in srcs if x["date"]]
            if not b["f"].get("Bên A") or not b["f"].get("Nghiêng"):
                warn(f"{ctx}: mâu thuẫn thiếu Bên A hoặc Nghiêng")
            rec = {"type": "conflict", "origin": "tonghop", "title": b["title"], "area": "Mâu thuẫn KOL", "step": "", "rating": b["rating"],
                   "summary": "", "apply": "", "evaluation": "", "detail": "", "sides": {"a": b["f"].get("Bên A", ""), "b": b["f"].get("Bên B", ""),
                   "lean": b["f"].get("Nghiêng", "")}, "sources": srcs, "latest_date": max(dates) if dates else "", "consensus": len(kols),
                   "tags": ["mau-thuan"], "kols": kols}
            rec["summary"] = rec["sides"]["a"][:300]
        else:
            f = b["f"]
            srcline = f.get("Nguồn", "")
            cons_m = re.search(r"Đồng thuận:\s*(\d+)\s*KOL", srcline)
            consensus = int(cons_m.group(1)) if cons_m else 0
            srcs = parse_sources(srcline.split("· Đồng thuận")[0], km, warn, ctx)
            if not srcs:
                warn(f"{ctx}: thiếu nguồn")
            if not cons_m:
                warn(f"{ctx}: thiếu 'Đồng thuận: n KOL'")
            if not b["rating"] and b["rating_raw"] != "":
                warn(f"{ctx}: ký hiệu lạ '{b['rating_raw']}'")
            if not b["rating_raw"]:
                warn(f"{ctx}: thiếu ký hiệu đánh giá")
            if "Ý chính · Áp dụng" not in f:
                warn(f"{ctx}: thiếu dòng Ý chính · Áp dụng")
            kols = list(dict.fromkeys(x["kol"] for x in srcs if x["kol"]))
            dates = [x["date"] for x in srcs if x["date"]]
            rec = {"type": "lesson", "origin": "tonghop", "title": b["title"], "area": area, "step": step, "rating": b["rating"],
                   "summary": f.get("Ý chính · Áp dụng", ""), "apply": "", "detail": "", "evaluation": f.get("Đánh giá", ""),
                   "sources": srcs, "latest_date": max(dates) if dates else "", "consensus": consensus or len(kols), "kols": kols,
                   "tags": derive_tags(area, step, b["title"] + " " + f.get("Ý chính · Áp dụng", ""))}
        rec["doc_path"] = rel
        rec["anchor"] = clean_md(f"[{b['rating_raw']}] {b['title']}")
        rec["section"] = step_raw
        base = lesson_id("th", rec["type"], rec["title"])
        seen[base] = seen.get(base, 0) + 1
        rec["id"] = base if seen[base] == 1 else lesson_id("th", rec["type"] + str(seen[base]), rec["title"])
        out.append(rec)

    for line in lines:
        m = re.match(r"^## (\d+)\.\s*(.*)", line)
        if m:
            finish()
            sec = int(m.group(1))
            area = AREA_TH.get(sec, m.group(2))
            step = ""
            continue
        if line.startswith("## "):  # Top 20 hoac muc khac khong danh so
            finish()
            sec = 0
            continue
        m = re.match(r"^### (\d+\.\d+)\s+(.*)", line)
        if m:
            finish()
            step_raw = m.group(2).strip()
            step = canon_step(step_raw)
            continue
        m = re.match(r"^#### \[([^\]]*)\]\s*(.*)", line)
        if m and 1 <= sec <= 8:
            finish()
            raw = m.group(1)
            cur = {"type": "conflict" if sec == 8 else "lesson", "rating_raw": raw.replace("\ufe0f", ""), "rating": canon_marker(raw),
                   "title": m.group(2).strip(), "f": {}}
            last_key = None
            continue
        if cur is not None:
            fm = re.match(r"^- (Ý chính · Áp dụng|Đánh giá|Nguồn|Bên A|Nghiêng):\s*(.*)", line)
            if fm:
                key, val = fm.group(1), fm.group(2)
                if key == "Bên A" and "Bên B:" in val:
                    a, bsd = val.split("Bên B:", 1)
                    cur["f"]["Bên A"] = a.strip(" .")
                    cur["f"]["Bên B"] = bsd.strip()
                    last_key = "Bên B"
                else:
                    cur["f"][key] = val.strip()
                    last_key = key
            elif line.strip() and not line.startswith("#") and last_key:
                cur["f"][last_key] += " " + line.strip()
        elif sec == 9:
            om = re.match(r"^\d+\.\s+`(opportunities/([^`]+)\.md)`:\s*(.*)", line)
            if om:
                desc = om.group(3)
                title = re.split(r"\s\(|:|,|\.\s", desc, 1)[0][:90].strip()
                title = title[:1].upper() + title[1:]
                srcline = re.search(r"Dựa trên:\s*(.*)$", desc)
                out.append({"type": "opportunity", "origin": "tonghop", "id": lesson_id("th", "opportunity", om.group(2)), "title": title,
                            "slug": om.group(2), "area": "Cơ hội", "step": "", "rating": "", "summary": desc, "apply": "", "detail": "",
                            "evaluation": srcline.group(1) if srcline else "", "sources": [], "latest_date": "", "consensus": 0, "kols": [],
                            "tags": ["co-hoi"], "doc_path": rel, "anchor": "9.1 Cơ hội gợi ý", "section": "9.1"})
    finish()
    return out


# ----------------------------------------------------------------- tho theo KOL
def parse_kol_lessons(path: Path, slug_: str, km: KolMap, warn, skipped: list) -> list[dict]:
    rel = path.relative_to(path.parents[2]).as_posix()
    out: list[dict] = []
    cur = None
    last = None
    sec = ""
    seen: dict[str, int] = {}

    def finish():
        nonlocal cur
        if not cur:
            return
        b, cur = cur, None
        f = b["f"]
        ctx = f"{slug_} '{b['title'][:50]}'"
        if not f.get("Ý chính") and not f.get("Nguồn"):
            skipped.append(f"{slug_}: bỏ qua mục không phải bài học '{b['title'][:40]}'")
            return
        srcs = parse_sources(f.get("Nguồn", ""), km, warn, ctx, default_slug=slug_)
        if not srcs:
            warn(f"{ctx}: thiếu nguồn")
        tags = [t.lstrip("#") for t in f.get("Tag", "").split() if t.startswith("#")]
        area = km.primary_area(slug_)
        for t in tags:
            if t in TAG_AREA:
                area = TAG_AREA[t]
                break
        dates = [x["date"] for x in srcs if x["date"]]
        rec = {"type": "lesson", "origin": "kol", "title": b["title"], "area": area, "step": "", "rating": "",
               "summary": f.get("Ý chính", ""), "detail": f.get("Chi tiết", ""), "apply": f.get("Áp dụng", ""), "evaluation": "",
               "sources": srcs, "latest_date": max(dates) if dates else "", "consensus": 1, "kols": [slug_], "tags": tags,
               "doc_path": rel, "anchor": clean_md(b["title"]), "section": sec}
        if not rec["summary"]:
            warn(f"{ctx}: thiếu Ý chính")
        base = lesson_id("kol", slug_, rec["title"])
        seen[base] = seen.get(base, 0) + 1
        rec["id"] = base if seen[base] == 1 else lesson_id("kol", slug_ + str(seen[base]), rec["title"])
        out.append(rec)

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            finish()
            sec = re.sub(r"^\d+\.\s*", "", line[3:]).strip()
            continue
        m = re.match(r"^### (.*)", line)
        if m:
            finish()
            cur = {"title": m.group(1).strip(), "f": {}}
            last = None
            continue
        if cur is None:
            continue
        fm = re.match(r"^- (Ý chính|Chi tiết[^:]*|Áp dụng|Nguồn|Tag):\s*(.*)", line)
        if fm:
            key = "Chi tiết" if fm.group(1).startswith("Chi tiết") else fm.group(1)
            cur["f"][key] = fm.group(2).strip()
            last = key
        elif line.strip() and last and not line.startswith("#"):
            cur["f"][last] += " " + line.strip()
    finish()
    return out


# ----------------------------------------------------------------- tong
def build_all(root: Path, kols: list[dict], today: date, warn, skipped: list | None = None) -> list[dict]:
    skipped = skipped if skipped is not None else []
    km = KolMap(kols)
    items = parse_tonghop(root / "BAI-HOC-TONG-HOP.md", km, warn)
    for k in kols:
        p = root / "kols" / k["slug"] / "lessons.md"
        if p.is_file():
            items += parse_kol_lessons(p, k["slug"], km, warn, skipped)
    for l in items:
        if l["type"] == "lesson":
            score_lesson(l, today)
        else:
            l["score"] = None
            l["review_due"] = False
    # Top 20: 20 bai diem cao nhat trong bai tong hop
    th = sorted([l for l in items if l["type"] == "lesson" and l["origin"] == "tonghop"],
                key=lambda l: (-l["score"], -l["consensus"], -int(l["latest_date"].replace("-", "") or 0), l["title"]))
    for i, l in enumerate(th[:20], 1):
        l["top20"] = i
    for l in items:
        l.setdefault("top20", 0)
        l["is_new"] = False
    return items
