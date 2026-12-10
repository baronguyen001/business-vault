#!/usr/bin/env bash
# Hang doi 4 (10/12): crawl nốt Nguyen Tung Giang, comment + transcript, chup anh bai goc, tim group FB affiliate.
# Chay tach khoi Claude Code (Start-Process). Log: .work/queue4.log
cd "$(dirname "$0")/.." || exit 1
export PYTHONIOENCODING=utf-8 HF_HOME=E:/ai-models/hf
log=.work/queue4.log
close_fb() {
  curl -s -m 5 http://127.0.0.1:9334/json | python -c "import sys,json,urllib.request as u;[u.urlopen('http://127.0.0.1:9334/json/close/'+t['id']) for t in json.load(sys.stdin) if t['type']=='page' and 'facebook.com' in t['url']]" 2>/dev/null
}
free_gb() { powershell -NoProfile -Command '[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB)' | tr -d '\r'; }
step() {
  close_fb
  until [ "$(free_gb)" -ge 3 ]; do echo "$(date +%H:%M) WAIT RAM $(free_gb)GB" >> $log; sleep 60; done
  echo "$(date +%H:%M) START $* (RAM $(free_gb)GB)" >> $log
  "$@" >> ".work/q4_$(echo "$*" | tr ' /|' '___' | cut -c1-60).log" 2>&1
  echo "$(date +%H:%M) END($?) $*" >> $log
}
step python scripts/crawl_fb.py --kol nguyen-tung-giang --full --max-posts 300
step python scripts/enrich_fb.py comments --kol nguyen-tung-giang
step python scripts/shot_posts.py
step python .work/fbg_search.py "thoi-trang|review quần áo" "thoi-trang|phối đồ outfit" "thoi-trang|săn sale thời trang" \
  "me-va-be|hội mẹ bỉm sữa" "me-va-be|đồ dùng mẹ và bé" "gia-dung|đồ gia dụng thông minh" "gia-dung|nghiện nhà cửa decor" \
  "my-pham|review mỹ phẩm" "my-pham|skincare" "cong-nghe|review đồ công nghệ" "cong-nghe|phụ kiện điện thoại" \
  "chung|săn sale shopee" "chung|review shopee tiktok shop"
step python scripts/enrich_fb.py transcripts --kol nguyen-tung-giang
close_fb
echo "$(date +%H:%M) QUEUE4 DONE" >> $log
