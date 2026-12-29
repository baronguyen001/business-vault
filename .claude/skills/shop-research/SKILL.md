---
name: shop-research
description: Dự án E:\business. Điều tra doanh số gian hàng TikTok Shop (qua dashboard FastMoss) và shop Shopee VN (qua shopeeanalytics.com) để học cách shop làm hiệu quả, tìm sản phẩm affiliate hoặc nhập hàng tiềm năng. Trigger: "mổ shop", "phân tích shop <tên/link>", "soi doanh số shop", "điều tra doanh số tiktok/shopee", "fastmoss", "shopeeanalytics", "tìm sản phẩm affiliate tiềm năng".
---

# Điều tra doanh số shop TikTok / Shopee

Mục đích: lấy số liệu ước tính của một gian hàng (doanh thu, mẫu chủ lực, KOC, live, video, kênh bán), rút 3 điều học được và gợi ý cơ hội affiliate/OEM. Tham khảo cách làm: bài "mổ gian hàng Đồ bộ xinh Vy Linh" (Đoàn Quyền Anh, 12/2026), đã tái hiện khớp ở `research/shops/tiktok-do-bo-xinh-vy-linh-20261209.md`.

## Điều kiện
- Browser điều tra dùng chung `E:\content-factory` (CDP 9334). Chưa mở thì: `python E:/content-factory/scripts/research_browser.py open`. Không dùng cổng 9222/9333/9433.
- User đã đăng nhập FastMoss (Google) và shopeeanalytics.com trong Chrome đó. Hết phiên đăng nhập thì nhờ user đăng nhập lại, KHÔNG tự nhập mật khẩu.
- FastMoss đang là tài khoản free: xem được số 7/28 ngày, bấm chuyển trang bảng (5 dòng/trang). Nút "Xuất dữ liệu" và 90/180 ngày có thể cần gói trả phí.
- Khi FastMoss hết hạn dùng thử, bị giới hạn lượt xem, hoặc trang yêu cầu nâng cấp mới xem được số (response `userPayTrial`/`userInfo` đổi trạng thái, bảng trống, popup "Nâng cấp"): DỪNG và báo user qua Telegram để user đổi sang tài khoản khác (user yêu cầu 09/12/2026). Không tự đăng ký tài khoản mới.

## Quy tắc (chống bị chặn)
- KHÔNG gọi API FastMoss trực tiếp: API có chữ ký `fm-sign`, gọi tay sẽ bị `MSG_SAFE_0001`. Chỉ mở trang, cuộn, bấm chuyển trang, rồi bắt response JSON mà trang tự gọi.
- KHÔNG crawl shopee.vn trực tiếp: Shopee chuyển sang trang `verify/traffic/error` chỉ sau vài request (đã gặp 09/12/2026). Dùng shopeeanalytics.com.
- Nghỉ 2–3,5 giây giữa các lần bấm. Mỗi shop chỉ quét vài chục trang. Gặp captcha thì script in `CAPTCHA` và chờ 10 phút: báo user giải trên Chrome 9334 (user đã đồng ý giải khi được báo).
- Playwright sync chỉ xử lý sự kiện khi có lệnh Playwright chạy: trong vòng chờ dùng `pg.wait_for_timeout()`, không dùng `time.sleep()`.
- Đang có tiến trình khác gắn CDP vào Chrome (vd. crawl FB) thì một số trang (Kalodata, Shopee) dễ nghi bot hơn. Muốn user đăng nhập trang mới thì chờ các tiến trình đó xong.
- Xong việc thì đóng tab đã mở (script tự đóng). Không đóng cả browser nếu hàng đợi crawl khác đang dùng.

## Mổ một shop TikTok (FastMoss)
```
python scripts/fastmoss_shop.py --shop "<tên shop>"          # tìm theo tên, region VN
python scripts/fastmoss_shop.py --seller-id <id>
  tuỳ chọn: --pages-products 20 --pages-authors 10 --pages-lives 10 --pages-videos 10
python scripts/fastmoss_shop.py --report-only research/fastmoss/<id>_<ngày>/raw.json
```
- Lấy được (28 ngày): doanh thu, lượt bán, số mẫu có đơn, KOC/video/live; doanh thu theo kênh (thẻ sản phẩm, tài khoản shop, affiliate); đơn theo nội dung (video/live/thẻ); tổng hợp live và video; KOC theo tầng follow (doanh thu, số KOC, TB/KOC); top sản phẩm; top KOC; top live (thời lượng, người xem, doanh thu); top video (`is_ad` = có chạy quảng cáo).
- Tìm theo tên trả nhiều ứng viên: kiểm `seller_id` đúng shop (in ra màn hình) trước khi viết nhận định.

## Mổ một shop Shopee (shopeeanalytics.com)
```
python scripts/shopee_shop.py --shop <shop_id | link shop | link sản phẩm>
python scripts/shopee_shop.py --report-only research/shopee/<id>_<ngày>/raw.json
```
- Lấy được (30 ngày): doanh thu ước tính (giá hiện tại × lượt bán), lượt bán, số mã, mã chưa bán, top sản phẩm kèm % hoa hồng affiliate, ngành, phân khúc giá, biến động giá/lượt bán theo ngày.
- Lần đầu phân tích một shop, shopeeanalytics cần thời gian thu thập (script chờ tối đa 3 phút).
- Không có dữ liệu KOC/live như TikTok.

## Top shop Shopee theo ngành
```
python scripts/shopee_market.py                       # thời trang, công nghệ, mỹ phẩm
python scripts/shopee_market.py --sector my-pham      # thoi-trang | cong-nghe | my-pham (từ khoá sửa trong SECTORS)
```
- Dùng "Nghiên cứu thị trường" (`/vn/search/market?keywords=<kw>&cat_id=<id>`): mỗi từ khoá trả toàn cảnh (số shop, doanh thu, điểm Đại dương xanh), top 10 shop và top sản phẩm.
- Báo cáo `research/shops/shopee-top-shop-<ngày>.md`. Sau đó chọn shop độc lập (không phải Mall của hãng lớn) để mổ bằng `shopee_shop.py`.

## Viết nhận định (bắt buộc sau khi chạy script)
Script tạo `research/shops/<sàn>-<slug>-<ngày>.md` với số liệu và mục "Nhận định (Claude viết)". Trước khi viết, chạy `python -X utf8 .claude/skills/co-van-kinh-doanh/scripts/tao_vai.py ban-tren-san tai-chinh --viec mo-shop` rồi làm theo (phí sàn, thuế, phép tính một đơn, giá xưởng tối đa). Claude điền:
1. Shop thắng nhờ gì (kênh nào ra tiền, cơ cấu giá rẻ kéo đơn / chủ lực kéo tiền, KOC nhỏ hay lớn, live đều, quảng cáo).
2. 3 điều shop nhỏ học được (hành động cụ thể).
3. Gợi ý cơ hội cho chủ dự án (ghi rõ là suy luận): sản phẩm affiliate (hoa hồng, lượt bán), mẫu đáng tra giá xưởng để nhập/OEM.
Luôn ghi "số liệu ước tính" và kỳ dữ liệu. Không chép số chưa có trong raw.json.

## Tìm sản phẩm affiliate tiềm năng (làm tay, chưa có script)
- TikTok: FastMoss → "Sản phẩm" → BXH bán chạy / "Sản phẩm có hoa hồng cao nhất" (region VN). Lọc ngành, xem tăng trưởng 7 ngày.
- Shopee: shopeeanalytics → "Nghiên cứu thị trường" (`/vn/search/market?keywords=<từ khoá>`): số shop, tỷ lệ sản phẩm có đơn, doanh thu, điểm "Đại dương xanh".
- Chọn 3–5 shop dẫn đầu ngách rồi mổ từng shop bằng 2 script trên. Gom kết quả vào `opportunities/<ten-co-hoi>.md` và chấm theo `opportunities/_template.md`.

## Sau khi làm xong
- `python scripts/build_site.py`, commit, push (theo CLAUDE.md). `research/` không được commit (dữ liệu thô); báo cáo vào trang vault qua mục "Nghiên cứu shop" (bản mã hoá).
- Tool đã xem nhưng chưa dùng: Kalodata (API chỉ có ở gói Enterprise), Metric.vn (không có API công khai, phải mua gói), FastMoss MCP ($16/tháng, chính thức, nhanh hơn điều khiển UI nếu sau này cần quét nhiều).
