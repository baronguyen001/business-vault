"""Build trang tinh co mat khau vao docs/ (giong news-vault): moi file .md rieng tu -> 1 blob AES-256-GCM.

Dung: python scripts/build_site.py
Mat khau: BUSINESS_VAULT_PASSWORD trong .env (git-ignored). Ten file blob la hash, nen repo chi lo so luong file.
Dinh dang container NVLT giong E:/news-vault/newsvault/crypto.py (PBKDF2-HMAC-SHA256 250k + AES-GCM, noi dung zlib),
giai ma phia trinh duyet bang docs/assets/crypto.js (copy tu news-vault).

Ngoai tai lieu md, build con sinh (deu ma hoa): docs/lessons.enc (bai hoc co cau truc + diem + KOL),
docs/changes.enc (nhat ky thay doi, giu 30 lan build gan nhat). Thu vien marked + DOMPurify nam o scripts/vendor/.
"""
import base64, hashlib, json, os, re, shutil, struct, sys, zlib
from datetime import date, datetime
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lessons_parse as lp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
ITER = 250_000
KEEP_BUILDS = 30

# (nhom hien thi, glob) theo thu tu sidebar
SOURCES = [
    ("Tổng hợp", ["BAI-HOC-TONG-HOP.md"]),
    ("Cơ hội", ["opportunities/_scorecard.md", "opportunities/*.md"]),
    ("Plan", ["plans/*.md"]),
    ("Nghiên cứu shop", ["research/shops/*.md"]),
    ("Bài học theo chủ đề", ["lessons/*.md"]),
    ("Bài học theo KOL", ["kols/*/lessons.md"]),
    ("Ghi chú của tôi", ["my-notes/*.md"]),
    ("Dự án", ["00_HISTORY_vi.md", "00_PLAN_de-xuat_vi.md", "00_DE-XUAT_cau-truc-bai-hoc-tong-hop_vi.md",
               "00_DE-XUAT_cai-tien-trang-vault_vi.md"]),
]
ASSETS = [("site_crypto.js", "crypto.js"), ("site_unlock_store.js", "unlock-store.js"), ("site_app.js", "app.js"),
          ("site_app.css", "app.css"), ("vendor/marked.min.js", "marked.min.js"), ("vendor/purify.min.js", "purify.min.js"),
          ("site_apple_touch_icon.png", "apple-touch-icon.png")]


def env(name):
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip()
    return os.environ[name]


def encrypt(payload, password, salt):
    from hashlib import pbkdf2_hmac
    key = pbkdf2_hmac("sha256", password.encode(), salt, ITER, dklen=32)
    iv = os.urandom(12)
    data = zlib.compress(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(), 6)
    return b"NVLT" + struct.pack("B", 1) + struct.pack(">I", ITER) + salt + iv + AESGCM(key).encrypt(iv, data, None)


def decrypt(blob, password, salt):
    """Giai ma container NVLT do encrypt() tao; None neu khong giai ma duoc (khac mat khau/salt)."""
    from hashlib import pbkdf2_hmac
    try:
        if blob[:4] != b"NVLT":
            return None
        iters = struct.unpack(">I", blob[5:9])[0]
        s = blob[9:9 + len(salt)]
        iv = blob[9 + len(salt):21 + len(salt)]
        key = pbkdf2_hmac("sha256", password.encode(), s, iters, dklen=32)
        return json.loads(zlib.decompress(AESGCM(key).decrypt(iv, blob[21 + len(salt):], None)).decode())
    except Exception:
        return None


IMG_RE = re.compile(r"!\[([^\]]*)\]\((img/[A-Za-z0-9_.-]+\.(?:webp|png|jpe?g))\)")


def inline_images(text, base):
    """Ảnh cục bộ (img/...) nhúng thành data URI để mã hoá cùng tài liệu; không để link ngoài."""
    def rep(m):
        f = base / m.group(2)
        if not f.is_file():
            return ""
        mime = "image/webp" if f.suffix == ".webp" else "image/png" if f.suffix == ".png" else "image/jpeg"
        return f'<img class="thumb" alt="{m.group(1)}" src="data:{mime};base64,{base64.b64encode(f.read_bytes()).decode()}">'
    return IMG_RE.sub(rep, text)


SHOTS = ROOT / "research" / "shots"


def build_shots(lessons, password, salt):
    """Ảnh chụp bài gốc (scripts/shot_posts.py ghi research/shots/index.json {url: file}).
    Chỉ đưa lên ảnh của nguồn đang được trích; mỗi ảnh một file docs/s/<id>.enc. Trả về {url: id}."""
    out_dir = DOCS / "s"
    idx_f = SHOTS / "index.json"
    idx = json.loads(idx_f.read_text(encoding="utf-8")) if idx_f.exists() else {}
    used = {s["url"] for l in lessons for s in l.get("sources", []) if s.get("url")}
    res, keep = {}, set()
    for url, fn in idx.items():
        f = SHOTS / fn
        if url not in used or not f.is_file():
            continue
        data = f.read_bytes()
        # ten file co dinh theo noi dung anh: anh khong doi thi giu nguyen file .enc cu,
        # tranh moi lan build sinh blob moi lam phinh repo (IV ngau nhien)
        hid = hashlib.sha256((password + "shot:" + url + hashlib.sha1(data).hexdigest()).encode()).hexdigest()[:20]
        out_dir.mkdir(parents=True, exist_ok=True)
        if not (out_dir / f"{hid}.enc").exists():
            img = "data:image/webp;base64," + base64.b64encode(data).decode()
            (out_dir / f"{hid}.enc").write_bytes(encrypt({"url": url, "img": img}, password, salt))
        res[url] = hid; keep.add(f"{hid}.enc")
    if out_dir.exists():
        for old in out_dir.glob("*.enc"):
            if old.name not in keep:
                old.unlink()
    return res


def title_of(path, text):
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return path.stem


def diff_lessons(old, new, old_kols, new_kols):
    """So 2 danh sach bai hoc (theo id): bai them, bai doi ky hieu, bai bi go, KOL moi."""
    om = {l["id"]: l for l in old}
    nm = {l["id"]: l for l in new}
    added = [{"id": i, "title": l["title"], "rating": l["rating"], "origin": l["origin"], "type": l["type"], "kols": l["kols"]}
             for i, l in nm.items() if i not in om]
    changed = [{"id": i, "title": l["title"], "from": om[i]["rating"], "to": l["rating"], "origin": l["origin"]}
               for i, l in nm.items() if i in om and om[i]["rating"] != l["rating"]]
    removed = [{"id": i, "title": l["title"]} for i, l in om.items() if i not in nm]
    new_kol = [k for k in new_kols if k not in set(old_kols)]
    return added, changed, removed, new_kol


def main():
    password = env("BUSINESS_VAULT_PASSWORD")
    # salt CO DINH (BUSINESS_VAULT_SALT trong .env): khoa "nho thiet bi" luu o trinh duyet van dung sau moi lan build.
    # Doi mat khau hoac salt -> moi thiet bi da nho phai nhap lai.
    salt = base64.b64decode(env("BUSINESS_VAULT_SALT"))
    warns = []
    warn = warns.append
    now = datetime.now()
    built = now.isoformat(timespec="minutes")

    # ---- bai hoc co cau truc + so voi lan build truoc (doc truoc khi xoa docs/)
    kols = json.loads((ROOT / "kols" / "kols.json").read_text(encoding="utf-8"))["kols"]
    skipped = []
    lessons = lp.build_all(ROOT, kols, date.today(), warn, skipped)
    prev = None
    if (DOCS / "lessons.enc").exists():
        prev = decrypt((DOCS / "lessons.enc").read_bytes(), password, salt)
    changes = []
    if (DOCS / "changes.enc").exists():
        changes = decrypt((DOCS / "changes.enc").read_bytes(), password, salt) or []
    kol_has = {k: True for l in lessons for k in l["kols"]}
    if prev:
        added, changed, removed, new_kol = diff_lessons(prev["lessons"], lessons, prev.get("kols_seen", []), sorted(kol_has))
        if added or changed or removed or new_kol:
            changes.insert(0, {"built": built, "added": added, "changed": changed, "removed": removed, "new_kols": new_kol})
            changes = changes[:KEEP_BUILDS]
    elif not changes:
        changes = [{"built": built, "baseline": True, "added": [], "changed": [], "removed": [], "new_kols": [],
                    "note": "Lần build đầu tiên có chỉ mục bài học: chưa có bản trước để so sánh."}]
    # bai them o lan thay doi gan nhat (dau danh sach) la "moi"; build lai khong doi gi thi giu nguyen
    new_ids = {a["id"] for a in changes[0]["added"]} if changes and not changes[0].get("baseline") else set()
    for l in lessons:
        l["is_new"] = l["id"] in new_ids
    new_kol_set = set(changes[0]["new_kols"]) if changes and not changes[0].get("baseline") else set()
    kols_new_lessons = {k for l in lessons if l["is_new"] for k in l["kols"]}

    # ---- thu muc docs
    if (DOCS / "d").exists():
        shutil.rmtree(DOCS / "d")
    (DOCS / "d").mkdir(parents=True)
    (DOCS / "assets").mkdir(exist_ok=True)
    for src, dst in ASSETS:
        shutil.copy(ROOT / "scripts" / src, DOCS / "assets" / dst)
    # cong khai: chi salt + so vong PBKDF2 (can de dan xuat lai khoa da nho), khong lo noi dung
    (DOCS / "site.json").write_text(json.dumps({"salt": base64.b64encode(salt).decode(), "kdf_iterations": ITER}), encoding="utf-8")
    shutil.copy(ROOT / "scripts" / "site_index.html", DOCS / "index.html")
    (DOCS / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")

    # ---- tai lieu md
    kol_by_slug = {k["slug"]: k for k in kols}
    km = lp.KolMap(kols)
    manifest, seen = {"built": built, "groups": []}, set()
    for group, globs in SOURCES:
        items = []
        for g in globs:
            for p in sorted(ROOT.glob(g)):
                if p in seen or not p.is_file():
                    continue
                seen.add(p)
                text = inline_images(p.read_text(encoding="utf-8"), p.parent)
                rel = p.relative_to(ROOT).as_posix()
                hid = hashlib.sha256((password + rel).encode()).hexdigest()[:20]
                (DOCS / "d" / f"{hid}.enc").write_bytes(encrypt({"path": rel, "md": text}, password, salt))
                it = {"id": hid, "title": title_of(p, text), "path": rel, "size": len(text)}
                if group == "Bài học theo KOL":
                    slug = p.parent.name
                    it.update({"kol": slug, "icons": km.icons(slug),
                               "n": sum(1 for l in lessons if l["origin"] == "kol" and l["kols"] == [slug]),
                               "new": slug in kols_new_lessons or slug in new_kol_set})
                items.append(it)
        if items:
            manifest["groups"].append({"name": group, "items": items})
    (DOCS / "manifest.enc").write_bytes(encrypt(manifest, password, salt))

    # ---- lessons.enc
    kol_info = []
    for k in kols:
        n_raw = sum(1 for l in lessons if l["origin"] == "kol" and l["kols"] == [k["slug"]])
        n_th = sum(1 for l in lessons if l["origin"] == "tonghop" and l["type"] == "lesson" and k["slug"] in l["kols"])
        kol_info.append({"slug": k["slug"], "name": k["name"].split("(")[0].strip(), "full": k["name"], "areas": k.get("areas", []),
                         "icons": km.icons(k["slug"]), "n_raw": n_raw, "n_th": n_th, "new": k["slug"] in kols_new_lessons})
    shots = build_shots(lessons, password, salt)
    payload = {"built": built, "today": date.today().isoformat(), "lessons": lessons, "kols": kol_info, "scoring": lp.SCORING_DOC,
               "kols_seen": sorted(kol_has), "mark_label": lp.MARK_LABEL, "shots": shots}
    (DOCS / "lessons.enc").write_bytes(encrypt({**payload}, password, salt))
    (DOCS / "changes.enc").write_bytes(encrypt(changes, password, salt))

    n = sum(len(g["items"]) for g in manifest["groups"])
    th = [l for l in lessons if l["origin"] == "tonghop" and l["type"] == "lesson"]
    cf = [l for l in lessons if l["type"] == "conflict"]
    op = [l for l in lessons if l["type"] == "opportunity"]
    raw = [l for l in lessons if l["origin"] == "kol"]
    print(f"docs/: {n} tai lieu da ma hoa, {len(shots)} anh bai goc")
    print(f"bai hoc: {len(th)} tong hop + {len(cf)} mau thuan = {len(th) + len(cf)} muc; {len(op)} co hoi; {len(raw)} bai tho "
          f"(bo qua {len(skipped)} muc khong phai bai hoc); moi: {len(new_ids)}; review_due: {sum(1 for l in lessons if l['review_due'])}")
    print(f"canh bao: {len(warns)}")
    for w in warns:
        print("  !", w)


if __name__ == "__main__":
    main()
