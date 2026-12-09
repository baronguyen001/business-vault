#!/usr/bin/env bash
# Hang doi 3 (09/12 chieu): crawl phan con lai, tuan tu tung buoc.
# Truoc moi buoc: dong tab facebook trong browser 9334 va cho RAM trong >= 4 GB.
# Chay tach khoi Claude Code (Start-Process) de khong bi dung khi thieu RAM. Log: .work/queue3.log
cd "$(dirname "$0")/.." || exit 1
export PYTHONIOENCODING=utf-8 HF_HOME=E:/ai-models/hf
log=.work/queue3.log
close_fb() {
  curl -s -m 5 http://127.0.0.1:9334/json | python -c "import sys,json,urllib.request as u;[u.urlopen('http://127.0.0.1:9334/json/close/'+t['id']) for t in json.load(sys.stdin) if t['type']=='page' and 'facebook.com' in t['url']]" 2>/dev/null
}
free_gb() { powershell -NoProfile -Command '[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB)' | tr -d '\r'; }
step() {
  close_fb
  until [ "$(free_gb)" -ge 4 ]; do echo "$(date +%H:%M) WAIT RAM $(free_gb)GB" >> $log; sleep 60; done
  echo "$(date +%H:%M) START $* (RAM $(free_gb)GB)" >> $log
  "$@" >> ".work/q3_$(echo "$*" | tr ' /' '__' | cut -c1-60).log" 2>&1
  echo "$(date +%H:%M) END($?) $*" >> $log
}
step python scripts/crawl_fb.py --kol tram-nguyen --full --max-posts 400
step python scripts/crawl_fb.py --kol ho-quoc-tuan --full --max-posts 400
step python scripts/crawl_fb.py --kol hong-phuc-nguyen --full --max-posts 400
step python scripts/crawl_fb.py --kol nhom-10000-case-study-claude --full --max-posts 200
for k in vu-minh-tra linh-phan tram-nguyen ho-quoc-tuan hong-phuc-nguyen nhom-10000-case-study-claude; do
  step python scripts/enrich_fb.py comments --kol $k
done
for k in vu-minh-tra linh-phan tram-nguyen ho-quoc-tuan hong-phuc-nguyen; do
  step python scripts/enrich_fb.py transcripts --kol $k
done
close_fb
echo "$(date +%H:%M) QUEUE3 DONE" >> $log
