#!/usr/bin/env bash
# Hang doi 2 (KOL them sau): cho hang doi 1 xong roi chay tuan tu.
cd "$(dirname "$0")/.." || exit 1
export PYTHONIOENCODING=utf-8 HF_HOME=E:/ai-models/hf
log=.work/queue.log
until grep -q "QUEUE DONE" $log; do sleep 60; done
# giai phong RAM: dong cac tab facebook con lai trong browser 9334, cho RAM trong >= 4 GB
curl -s http://127.0.0.1:9334/json | python -c "import sys,json,urllib.request as u;[u.urlopen('http://127.0.0.1:9334/json/close/'+t['id']) for t in json.load(sys.stdin) if t['type']=='page' and 'facebook.com' in t['url']]"
until [ "$(powershell -NoProfile -Command '[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB)' | tr -d '\r')" -ge 4 ]; do sleep 60; done
step() { echo "$(date +%H:%M) START $*" >> $log; "$@" >> ".work/q_$(echo "$*" | tr ' /' '__' | cut -c1-60).log" 2>&1; echo "$(date +%H:%M) END($?) $*" >> $log; }
step python scripts/crawl_fb.py --kol hong-phuc-nguyen --full --max-posts 400
step python scripts/crawl_fb.py --kol nhom-10000-case-study-claude --full --max-posts 200
for k in hong-phuc-nguyen nhom-10000-case-study-claude; do step python scripts/enrich_fb.py comments --kol $k; done
step python scripts/enrich_fb.py transcripts --kol hong-phuc-nguyen
echo "$(date +%H:%M) QUEUE2 DONE" >> $log
