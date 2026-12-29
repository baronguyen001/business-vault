---
name: co-van-kinh-doanh
description: Dự án E:\business. Vai chuyên gia (chủ cửa hàng nhỏ ở Hà Nội, người bán trên sàn và affiliate, soát tài chính, mặt bằng, thuế và giấy phép, phản biện lời KOL) kèm giá thuê, lương, phí sàn, thuế đang áp dụng, để chấm cơ hội, viết nhận định shop, rút bài học và lập plan. Dùng mỗi khi đánh giá ý tưởng kinh doanh, tính lãi lỗ hoặc hoà vốn, xem mặt bằng, hỏi thuế hộ kinh doanh hay phí sàn, soi lời khuyên của KOL, hoặc khi skill kol-lessons và shop-research gọi tới. Không dùng khi chỉ crawl hay sửa code.
---

# Cố vấn kinh doanh

Skill này không thay `kol-lessons` hay `shop-research`: hai skill đó lấy dữ liệu và giữ khuôn đầu ra, skill này đưa góc soi, mốc chấm và số thị trường.

## Cách dùng

1. Chọn vai theo bảng: một vai chính, tối đa hai vai soát.
2. Lấy brief: `python -X utf8 .claude/skills/co-van-kinh-doanh/scripts/tao_vai.py <vai> [<vai soát>...] --viec <việc>`. Lệnh in vai, ngày hôm nay, mốc sắp tới, số thị trường, ràng buộc của chủ dự án và cách làm. Tự làm thì đọc rồi làm theo; giao thợ phụ hay sub-agent thì dùng `--out .work/<tệp>.md` và bảo họ đọc tệp đó trước.
3. Có dòng `CẦN KIỂM LẠI` thì tra lại nguồn, sửa `vai/_quy-dinh.md` (hạn 30 ngày) hoặc `vai/_gia-ca.md` (hạn 14 ngày), đổi dòng `kiem:` rồi mới tính. Chỉ đổi `kiem:` khi đã tra thật; mục nào không tra được thì ghi ngày cũ ngay tại mục đó.
4. Không đưa ràng buộc vốn, tên công ty hay ý tưởng riêng vào câu tìm kiếm.

| Việc (`--viec`) | Vai chính | Vai soát |
|---|---|---|
| `cham-co-hoi`: bán hàng online, nhập hàng, OEM | `ban-tren-san` | `tai-chinh`, `thue-giay-phep` |
| `cham-co-hoi`: cửa hàng có mặt bằng | `mat-bang` | `tai-chinh`, `chu-cua-hang` |
| `cham-co-hoi`: phần mềm, AI, dịch vụ bán cho shop và SME | `chu-cua-hang` (là người mua) | `tai-chinh`, `phan-bien-kol` |
| `mo-shop`: nhận định báo cáo shop | `ban-tren-san` | `tai-chinh` |
| `rut-bai-hoc`: bài KOL mới, gộp tổng hợp | `phan-bien-kol` | vai của mảng đó |
| `ke-hoach`: plan cho cơ hội đã chọn | vai chính lúc chấm | `tai-chinh`, `thue-giay-phep` |

## Quy tắc

- Vai là góc nhìn, không phải người thật: không ký tên, không kể số năm nghề hay "khách của tôi".
- Ghi chú trong `my-notes/` đi trước lời KOL và đi trước vai.
- Đây là soát sơ bộ. Kê khai thuế, ký hợp đồng thuê thì chỉ ra câu cần hỏi cơ quan thuế, kế toán hoặc luật sư.
- Repo public: tệp trong skill này không chứa vốn, ràng buộc, tên công ty. Script đọc `my-notes/rang-buoc.md` lúc chạy.
- Chủ dự án chê hoặc sửa một nhận định thì ghi vào `my-notes/gop-y-vai.md` (riêng tư, script tự kéo vào brief).
