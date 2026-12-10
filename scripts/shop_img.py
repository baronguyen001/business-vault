"""Ảnh nhỏ sản phẩm cho báo cáo shop: tải về research/shops/img/, thu về WebP ~96px.
build_site.py nhúng ảnh này vào tài liệu đã mã hoá (data URI), nên trang vault không gọi link ngoài.
Thư mục research/ không commit; ảnh chỉ đi lên repo dưới dạng đã mã hoá."""
import hashlib, io, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "research" / "shops" / "img"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"


def thumb(url: str, size: int = 96) -> str:
    """Trả về đường dẫn tương đối 'img/<hash>.webp' (so với research/shops/), '' nếu lỗi."""
    if not url:
        return ""
    if "cf.shopee.vn/file/" in url or "susercontent.com/file/" in url:
        url = url.split("?")[0].rstrip("/") + ("" if url.endswith("_tn") else "_tn")
    key = hashlib.sha1(url.encode()).hexdigest()[:16]
    out = IMG_DIR / f"{key}.webp"
    if not out.exists():
        try:
            from PIL import Image
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.fastmoss.com/"})
            data = urllib.request.urlopen(req, timeout=20).read()
            im = Image.open(io.BytesIO(data)).convert("RGB")
            im.thumbnail((size, size))
            IMG_DIR.mkdir(parents=True, exist_ok=True)
            im.save(out, "WEBP", quality=70, method=6)
        except Exception as e:  # ảnh lỗi không được làm hỏng báo cáo
            print("anh loi:", url[:80], type(e).__name__)
            return ""
    return f"img/{key}.webp"


def cell(url: str) -> str:
    p = thumb(url)
    return f"![]({p}) " if p else ""
