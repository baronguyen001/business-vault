---
name: kol-lessons
description: Dự án E:\business. Crawl/cập nhật bài của các KOL kinh doanh (Facebook, Substack, website WordPress), rút bài học thực chiến vào kols/<slug>/lessons.md và lessons/<chủ-đề>.md, thêm KOL mới, và chấm điểm cơ hội kinh doanh. Trigger: "crawl update KOL", "cập nhật bài học KOL", "thêm KOL <link>", "đánh giá cơ hội <ý tưởng>", "brainstorm cơ hội", "update bài học".
---

# kol-lessons

Đọc `E:\business\CLAUDE.md` trước (quy ước bài học, khung chấm cơ hội) và `my-notes/rang-buoc.md`.

## A. Cập nhật bài học KOL ("crawl update")
1. Kiểm browser điều tra: `python E:/content-factory/scripts/research_browser.py status`. Chưa chạy thì `open`. FB phải "DA DANG NHAP"; nếu không, nhờ user đăng nhập trong cửa sổ đó.
2. Với từng KOL trong `kols/kols.json` (hoặc KOL user chỉ định), chạy incremental:
   - Substack: `python scripts/crawl_substack.py --kol <slug>`
   - WordPress: `PYTHONIOENCODING=utf-8 python scripts/crawl_wp.py --kol <slug> --pages <slug-page,...>`
   - Facebook: `PYTHONIOENCODING=utf-8 python scripts/crawl_fb.py --kol <slug>` (tự dừng khi gặp 6 bài đã có; `--full` để vét lại; `--months N` cho lần đầu, mặc định 6)
   - Comment: `python scripts/enrich_fb.py comments --kol <slug>` (~20–30 giây/bài, chạy nền)
   - Transcript video: `python scripts/enrich_fb.py transcripts --kol <slug>` (faster-whisper small trên CPU, chạy nền)
   Ghi số bài mới của từng nguồn. FB chỉ đọc; gặp checkpoint (exit code 2) thì DỪNG, báo user, không thử lại liên tục.
3. Rút bài học từ bản ghi MỚI (so với ngày "Nguồn đã xử lý" ở đầu `kols/<slug>/lessons.md`): giao sub-agent Sonnet đọc raw theo lô (không in cả file), cập nhật `kols/<slug>/lessons.md` theo đúng định dạng; ý trùng thì thêm nguồn. Trước khi giao, tạo brief vai phản biện và bảo sub-agent đọc trước: `python -X utf8 .claude/skills/co-van-kinh-doanh/scripts/tao_vai.py phan-bien-kol <vai của mảng> --viec rut-bai-hoc --out .work/vai_rut.md` (bảng chọn vai ở skill `co-van-kinh-doanh`). Cập nhật dòng "Nguồn đã xử lý".
4. Gộp vào `lessons/<chủ-đề>.md` (oem-nhap-hang, affiliate, kinh-doanh-tri-thuc, tu-duy-van-hanh): thêm bài học mới, gắn nguồn KOL, không trùng.
5. Cập nhật `last_crawl` trong `kols/kols.json` (sửa bằng Edit tool, không dùng Bash để ghi JSON). Ghi `00_HISTORY_vi.md`.
6. Publish bản mã hoá: `python scripts/build_site.py`, rồi `git add -A && git commit -m "Cập nhật bài học <ngày>" && git push` (repo public `baronguyen001/business-vault`; `.gitignore` chỉ cho phép code + `docs/` mã hoá; trước khi push chạy `git grep --cached` kiểm không lộ email/mật khẩu). Trang: https://baronguyen001.github.io/business-vault/ (mật khẩu `BUSINESS_VAULT_PASSWORD` trong `.env`).
7. Đóng tab đã mở; nếu không còn ai dùng browser 9334 thì `research_browser.py close`.
8. Báo Telegram: số bài mới từng KOL, 3–5 bài học mới đáng giá nhất, cơ hội gợi ý (nếu có).

## B. Thêm KOL mới
- Thêm một mục vào `kols/kols.json` (slug kebab-case, name, areas, facebook/substack/web). Substack có custom domain: lấy domain qua `https://substack.com/api/v1/user/<handle>/public_profile` (publicationUsers[].publication.custom_domain hoặc subdomain.substack.com).
- Tạo `kols/<slug>/raw/`, rồi chạy luồng A cho KOL đó với `--months 6`.

## C. Đánh giá cơ hội
- Trước tiên lấy brief vai, chọn vai theo bảng ở skill `co-van-kinh-doanh`: `python -X utf8 .claude/skills/co-van-kinh-doanh/scripts/tao_vai.py <vai chính> <vai soát> --viec cham-co-hoi`. Chấm 1–5 theo mốc trong brief, không chấm theo cảm giác. Có dòng `CẦN KIỂM LẠI` thì tra lại số trước.
- Copy `opportunities/_template.md` thành `opportunities/<ten-co-hoi>.md`, điền dựa trên bài học liên quan (grep `lessons/`, `my-notes/`) và research thị trường (web search) khi cần số liệu.
- Ràng buộc vốn/thời gian: đọc `my-notes/rang-buoc.md`. Vượt trần vốn thì đề xuất cách chia nhỏ bước thử.
- Cập nhật `opportunities/_scorecard.md`. Cơ hội chọn "Làm thử" thì tạo plan trong `plans/` theo `--viec ke-hoach`.

## Ghi chú kỹ thuật (đã kiểm chứng 09/12/2026)
- Chạy crawl dài: xem `CLAUDE.md` mục Crawl (hàng đợi `scripts/queue_lib.sh` + `scripts/watchdog.py`, chạy bằng Start-Process). Ảnh bài gốc: `python scripts/shot_posts.py` (chụp popup bài qua CDP `Page.captureScreenshot`, bỏ reel/video), sau đó build.
- FB timeline: bài = tổ tiên gần nhất của `[data-ad-rendering-role=story_message]` có chứa like_button. Mốc thời gian là anchor đầu tiên có href bắt đầu `?__cft__`; hover thì href thành permalink thật và `[role=tooltip]` hiện ngày.
- Bài FB không có caption (video trần) bị bỏ qua. Một số bài lỗi `scroll_into_view` do FB virtualize DOM, chấp nhận mất vài bài.
- Substack archive phân trang bằng `nextCursor` (tham số `offset` bị 400). Bài trả phí chỉ có phần mở đầu.
- shopeefarm.com: WooCommerce, nội dung khóa học nằm ở `product`, REST trả content rỗng nên phải tải HTML trang.
