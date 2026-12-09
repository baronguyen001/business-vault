# business-vault

Sổ tay bài học kinh doanh: crawl bài của các KOL (Facebook, Substack, website, newsletter), rút bài học thực chiến, đánh giá và tìm cơ hội kinh doanh.

Nội dung (bài học, ghi chú, cơ hội, plan) được xuất thành trang tĩnh **có mật khẩu** trong `docs/`. Mỗi tài liệu là một khối AES-256-GCM, khoá dẫn xuất từ mật khẩu bằng PBKDF2-HMAC-SHA256 (250.000 vòng), cùng định dạng với news-vault. Trang HTML trống cho đến khi nhập đúng mật khẩu. Clone repo hay xem mã nguồn chỉ thấy các blob đã mã hoá.

- Code crawl: `scripts/` (Substack, WordPress, Facebook qua CDP, Gmail IMAP, transcript video)
- Skill Claude của dự án: `.claude/skills/kol-lessons/`
- Build trang mã hoá: `python scripts/build_site.py` (mật khẩu `BUSINESS_VAULT_PASSWORD` trong `.env`, không commit)
- Dữ liệu thô và tài liệu dạng rõ chỉ nằm trên máy cục bộ, bị `.gitignore` chặn.
