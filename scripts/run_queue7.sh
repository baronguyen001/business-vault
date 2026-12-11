#!/usr/bin/env bash
# Hang doi 7 (11/12): crawl KOL moi quin-vuot-luoi (hoc tap / cai thien ban than), task #205.
cd "$(dirname "$0")/.." || exit 1
LOG=.work/queue7.log; TAG=q7; source scripts/queue_lib.sh
export PYTHONIOENCODING=utf-8
step 90 python scripts/crawl_fb.py --kol quin-vuot-luoi --months 6
step 60 python scripts/enrich_fb.py comments --kol quin-vuot-luoi
step 120 python scripts/enrich_fb.py transcripts --kol quin-vuot-luoi
close_fb
echo "$(date +%H:%M) QUEUE7 DONE" >> "$LOG"
