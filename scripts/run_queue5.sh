#!/usr/bin/env bash
# Hang doi 5 (10/12 chieu): thay hang doi 4 (bi ket do MemoryError). Dung scripts/queue_lib.sh (timeout, kiem commit, chay lai).
cd "$(dirname "$0")/.." || exit 1
LOG=.work/queue5.log; TAG=q5; source scripts/queue_lib.sh
step 40 python scripts/shot_posts.py
step 30 python .work/fbg_search.py "thoi-trang|review quần áo" "thoi-trang|phối đồ outfit" "thoi-trang|săn sale thời trang" \
  "me-va-be|hội mẹ bỉm sữa" "me-va-be|đồ dùng mẹ và bé" "gia-dung|đồ gia dụng thông minh" "gia-dung|nghiện nhà cửa decor" \
  "my-pham|review mỹ phẩm" "my-pham|skincare" "cong-nghe|review đồ công nghệ" "cong-nghe|phụ kiện điện thoại" \
  "chung|săn sale shopee" "chung|review shopee tiktok shop"
step 30 python scripts/enrich_fb.py comments --kol nguyen-tung-giang
step 120 python scripts/enrich_fb.py transcripts --kol nguyen-tung-giang
close_fb
echo "$(date +%H:%M) QUEUE5 DONE" >> "$LOG"
