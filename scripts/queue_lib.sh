#!/usr/bin/env bash
# Thu vien cho hang doi crawl (source tu run_queueN.sh). Bai hoc 10/12/2026: buoc comment treo 2,5 gio
# sau MemoryError vi commit memory ca may gan cham tran; hang doi cu chi kiem RAM trong, khong co timeout.
#   LOG=.work/queueN.log; TAG=qN; source scripts/queue_lib.sh
#   step 90 python scripts/crawl_fb.py --kol x --full    # 90 = so phut toi da cua buoc
# - Truoc moi buoc: dong tab facebook tren 9334, cho RAM trong >= MIN_FREE_GB VA commit con >= MIN_COMMIT_GB.
# - Moi buoc chay duoi `timeout`; script tu thoat 75 (thieu RAM) / 124 (treo, watchdog.py) thi cho RAM roi chay lai
#   (toi da RETRIES lan; cac script deu resume duoc vi bo qua muc da co).
# - KHONG sua file run_queueN.sh khi no dang chay (bash doc script tung doan) -> tao file hang doi moi.
export PYTHONIOENCODING=utf-8 HF_HOME=E:/ai-models/hf
: "${LOG:=.work/queue.log}" "${TAG:=q}" "${MIN_FREE_GB:=3}" "${MIN_COMMIT_GB:=4}" "${RETRIES:=2}"
close_fb() {
  curl -s -m 5 http://127.0.0.1:9334/json | python -c "import sys,json,urllib.request as u;[u.urlopen('http://127.0.0.1:9334/json/close/'+t['id']) for t in json.load(sys.stdin) if t['type']=='page' and 'facebook.com' in t['url']]" 2>/dev/null
}
mem() { python -c "import sys;sys.path.insert(0,'scripts');import watchdog as w;p,c=w.mem_gb();print(int(p),int(c))" | tr -d "\r"; }
wait_mem() {
  local p c
  while read -r p c < <(mem); [ "$p" -lt "$MIN_FREE_GB" ] || [ "$c" -lt "$MIN_COMMIT_GB" ]; do
    echo "$(date +%H:%M) WAIT RAM ${p}GB commit ${c}GB" >> "$LOG"; sleep 60
  done
}
step() {
  local mins=$1; shift
  local name; name=".work/${TAG}_$(echo "$*" | tr ' /|' '___' | cut -c1-60).log"
  local try=0 rc
  while :; do
    close_fb; wait_mem
    echo "$(date +%H:%M) START $* (lan $((try+1)), $(mem | awk '{print "RAM "$1"GB commit "$2"GB"}'))" >> "$LOG"
    timeout --kill-after=30 "${mins}m" "$@" >> "$name" 2>&1; rc=$?
    echo "$(date +%H:%M) END($rc) $*" >> "$LOG"
    case $rc in
      75|124|137) try=$((try+1)); [ $try -le "$RETRIES" ] || { echo "$(date +%H:%M) BO QUA sau $RETRIES lan thu lai" >> "$LOG"; return $rc; } ;;
      *) return $rc ;;
    esac
  done
}
