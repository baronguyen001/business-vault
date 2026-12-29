# Dự án business: bài học kinh doanh, KOL, cơ hội

Mục đích: ghi bài học kinh doanh và kinh nghiệm thực chiến → brainstorm, tìm và đánh giá cơ hội → lên plan → triển khai.
Mảng hiện tại: `oem-nhap-hang`, `affiliate`, `kinh-doanh-tri-thuc` (sẽ thêm mảng sau).
Ngôn ngữ: tiếng Việt có dấu đầy đủ.

## Cấu trúc
- `kols/kols.json`: danh sách KOL (slug, mảng, link FB/Substack/web, `last_crawl`).
- `kols/<slug>/raw/*.jsonl`: dữ liệu gốc (facebook, substack, web, comments, transcripts). Không sửa tay.
- `kols/<slug>/lessons.md`: bài học rút từ KOL này.
- `lessons/<chu-de>.md`: bài học gom theo chủ đề, tổng hợp nhiều KOL.
- `my-notes/`: kinh nghiệm thực chiến của chính chủ dự án (ưu tiên cao hơn bài học KOL).
- `opportunities/`: `_template.md`, `_scorecard.md`, mỗi cơ hội một file.
- `plans/`: plan triển khai cho cơ hội đã chọn.
- `research/shops/`: báo cáo mổ shop TikTok/Shopee; `research/fastmoss/`, `research/shopee/`: dữ liệu thô (không commit).
- `scripts/`: crawler. `.work/`: file tạm, có thể xoá.
- Skill dự án: `.claude/skills/kol-lessons/` (crawl, cập nhật, đánh giá cơ hội); `.claude/skills/shop-research/` (điều tra doanh số shop qua FastMoss + shopeeanalytics); `.claude/skills/co-van-kinh-doanh/` (vai chuyên gia, mốc chấm, thuế/phí/giá thuê Hà Nội có ngày kiểm; hai skill trên gọi tới).

## Quy ước ghi bài học
Mỗi bài học là một mục:
```
### <Tên ngắn của bài học>
- Ý chính: 1–3 câu.
- Chi tiết/con số: ví dụ cụ thể, số liệu, quy trình (nếu có).
- Áp dụng: làm gì với nó (hành động cụ thể).
- Nguồn: [KOL, YYYY-MM-DD](link) (nhiều nguồn thì liệt kê hết)
- Tag: #oem #affiliate #tri-thuc #van-hanh #marketing #tu-duy ...
```
- Ý đã có thì thêm nguồn, bổ sung chi tiết, không viết lại mục mới.
- Ghi rõ đâu là quảng cáo/bán khóa học của KOL, đâu là bài học thật. Không chép nguyên văn dài.
- Comment chỉ lấy khi có Q&A hoặc phản biện thực chiến; transcript video là ASR chưa sửa nên tên riêng có thể sai.

## Chấm cơ hội
Dùng `opportunities/_template.md` (9 tiêu chí, thang 1–5), mốc từng mức ở skill `co-van-kinh-doanh`. Ràng buộc vốn/thời gian của chủ dự án: xem `my-notes/rang-buoc.md` (riêng tư).

## Crawl
- Trình duyệt: dùng chung browser điều tra của `E:\content-factory` (CDP 9334, đã đăng nhập FB). Mở: `python E:/content-factory/scripts/research_browser.py open`. Không dùng cổng 9222/9333/9433.
- Facebook chỉ đọc, nghỉ 2–3,5 giây giữa các lần cuộn; gặp checkpoint thì dừng ngay và báo user.
- Crawl incremental: lần sau chỉ lấy bài mới.
- Việc crawl dài (nhiều KOL, comment, transcript, chụp ảnh) chạy bằng hàng đợi `scripts/run_queueN.sh` dùng `scripts/queue_lib.sh` (mỗi bước có timeout, chờ RAM trống ≥ 3 GB và commit còn ≥ 4 GB, tự chạy lại khi script thoát 75/124), khởi động bằng Start-Process với Git Bash `E:\Git\bin\bash.exe` để Claude Code không tự dừng khi thiếu RAM. Script Playwright mới phải gọi `watchdog.start()` + `watchdog.beat()` (`scripts/watchdog.py`). Không sửa file hàng đợi đang chạy; tạo file mới. (Bài học 10/12/2026: MemoryError làm script treo, hàng đợi kẹt 2,5 giờ.)
- Chrome 9334 chạy lâu với FB sẽ chậm dần (timeout khi điều hướng). `research_browser.py close` có thể không tắt được ("Van con chay"), khi đó tắt các process chrome có `content-factory\research-browser` rồi `open` lại; kiểm `CreationDate` để chắc đã khởi động lại.

## Publish (bắt buộc)
- Mỗi lần crawl, cập nhật bài học hay sửa tài liệu xong: chạy `python scripts/build_site.py` rồi commit + push, để trang https://baronguyen001.github.io/business-vault/ luôn mới.
- Repo `baronguyen001/business-vault` là PUBLIC: `.gitignore` chỉ cho phép code, skill, `kols/kols.json`, template và `docs/` đã mã hoá. Trước khi push, chạy `git grep --cached` để kiểm không lộ email/mật khẩu.
- Mật khẩu và salt nằm trong `.env` (`BUSINESS_VAULT_PASSWORD`, `BUSINESS_VAULT_SALT`). Giữ salt cố định để thiết bị đã "nhớ" không phải nhập lại.
