#!/bin/sh
# Run the app. If it crashes it is restarted; if it crashes too often
# (5 times within 60 s) give up, so it doesn't loop forever (the session then ends).
LOG_DIR="$HOME/.cache/arthurios"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/app.log"
[ -f "$LOG" ] && [ "$(stat -c %s "$LOG")" -gt 1000000 ] && mv "$LOG" "$LOG.old"
cd /opt/arthurios/app || exit 1
fails=0
window_start=$(date +%s)
while true; do
    echo "--- start $(date -Is)" >>"$LOG"
    /opt/arthurios/venv/bin/python -W ignore -m arthurios >>"$LOG" 2>&1
    rc=$?
    echo "--- end $(date -Is), code $rc" >>"$LOG"
    [ $rc -eq 0 ] && exit 0
    now=$(date +%s)
    if [ $((now - window_start)) -gt 60 ]; then fails=0; window_start=$now; fi
    fails=$((fails + 1))
    [ $fails -ge 5 ] && exit 1
    sleep 1
done
