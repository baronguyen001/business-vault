"""Build trang tinh co mat khau vao docs/ (giong news-vault): moi file .md rieng tu -> 1 blob AES-256-GCM.

Dung: python scripts/build_site.py
Mat khau: BUSINESS_VAULT_PASSWORD trong .env (git-ignored). Ten file blob la hash, nen repo chi lo so luong file.
Dinh dang container NVLT giong E:/news-vault/newsvault/crypto.py (PBKDF2-HMAC-SHA256 250k + AES-GCM, noi dung zlib),
giai ma phia trinh duyet bang docs/assets/crypto.js (copy tu news-vault).
"""
import base64, hashlib, json, os, shutil, struct, zlib
from datetime import datetime
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
ITER = 250_000

# (nhom hien thi, glob) theo thu tu sidebar
SOURCES = [
    ("Tổng hợp", ["BAI-HOC-TONG-HOP.md"]),
    ("Cơ hội", ["opportunities/_scorecard.md", "opportunities/*.md"]),
    ("Plan", ["plans/*.md"]),
    ("Nghiên cứu shop", ["research/shops/*.md"]),
    ("Bài học theo chủ đề", ["lessons/*.md"]),
    ("Bài học theo KOL", ["kols/*/lessons.md"]),
    ("Ghi chú của tôi", ["my-notes/*.md"]),
    ("Dự án", ["00_HISTORY_vi.md", "00_PLAN_de-xuat_vi.md", "00_DE-XUAT_cau-truc-bai-hoc-tong-hop_vi.md"]),
]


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


def title_of(path, text):
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return path.stem


def main():
    password = env("BUSINESS_VAULT_PASSWORD")
    # salt CO DINH (BUSINESS_VAULT_SALT trong .env): khoa "nho thiet bi" luu o trinh duyet van dung sau moi lan build.
    # Doi mat khau hoac salt -> moi thiet bi da nho phai nhap lai.
    salt = base64.b64decode(env("BUSINESS_VAULT_SALT"))
    if (DOCS / "d").exists():
        shutil.rmtree(DOCS / "d")
    (DOCS / "d").mkdir(parents=True)
    (DOCS / "assets").mkdir(exist_ok=True)
    shutil.copy(ROOT / "scripts" / "site_crypto.js", DOCS / "assets" / "crypto.js")
    shutil.copy(ROOT / "scripts" / "site_unlock_store.js", DOCS / "assets" / "unlock-store.js")
    # cong khai: chi salt + so vong PBKDF2 (can de dan xuat lai khoa da nho), khong lo noi dung
    (DOCS / "site.json").write_text(json.dumps({"salt": base64.b64encode(salt).decode(), "kdf_iterations": ITER}), encoding="utf-8")
    shutil.copy(ROOT / "scripts" / "site_index.html", DOCS / "index.html")
    (DOCS / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    manifest, seen = {"built": datetime.now().isoformat(timespec="minutes"), "groups": []}, set()
    for group, globs in SOURCES:
        items = []
        for g in globs:
            for p in sorted(ROOT.glob(g)):
                if p in seen or not p.is_file():
                    continue
                seen.add(p)
                text = p.read_text(encoding="utf-8")
                rel = p.relative_to(ROOT).as_posix()
                hid = hashlib.sha256((password + rel).encode()).hexdigest()[:20]
                (DOCS / "d" / f"{hid}.enc").write_bytes(encrypt({"path": rel, "md": text}, password, salt))
                items.append({"id": hid, "title": title_of(p, text), "path": rel, "size": len(text)})
        if items:
            manifest["groups"].append({"name": group, "items": items})
    (DOCS / "manifest.enc").write_bytes(encrypt(manifest, password, salt))
    n = sum(len(g["items"]) for g in manifest["groups"])
    print(f"docs/: {n} tai lieu da ma hoa")


if __name__ == "__main__":
    main()
