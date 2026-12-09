#!/usr/bin/env bash
# Chay tuan tu tung viec mot (tranh thieu RAM): FB con thieu -> comment -> transcript.
# Log: .work/queue.log
cd "$(dirname "$0")/.." || exit 1
export PYTHONIOENCODING=utf-8 HF_HOME=E:/ai-models/hf
log=.work/queue.log
step() { echo "$(date +%H:%M) START $*" >> $log; "$@" >> ".work/q_$(echo "$*" | tr ' /' '__' | cut -c1-60).log" 2>&1; echo "$(date +%H:%M) END($?) $*" >> $log; }
step python scripts/crawl_fb.py --kol vu-minh-tra --full --max-posts 400
step python scripts/crawl_fb.py --kol tram-nguyen --full --max-posts 400
step python scripts/crawl_fb.py --kol ho-quoc-tuan --full --max-posts 400
for k in vu-minh-tra linh-phan tram-nguyen ho-quoc-tuan; do step python scripts/enrich_fb.py comments --kol $k; done
for k in vu-minh-tra linh-phan tram-nguyen ho-quoc-tuan; do step python scripts/enrich_fb.py transcripts --kol $k; done
echo "$(date +%H:%M) QUEUE DONE" >> $log
