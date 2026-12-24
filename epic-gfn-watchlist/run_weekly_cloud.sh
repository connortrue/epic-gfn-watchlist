#!/bin/sh
# Runs the multi-service weekly digest and appends it to weekly_cloud.log.
#
# By default it asks weekly_cloud.py whether a rotation is actually unhandled,
# so a Monday run does nothing when Thursday already handled that rotation.
#
#   ./run_weekly_cloud.sh            run if a rotation is waiting, otherwise do nothing
#   ./run_weekly_cloud.sh --force    run now regardless
#   ./run_weekly_cloud.sh --refresh  extra flags are passed through to weekly_cloud.py
set -u

DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
LOG="$DIR/weekly_cloud.log"

FORCE=0
EXTRA=""
for arg in "$@"; do
    case "$arg" in
        --force) FORCE=1 ;;
        -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
        *) EXTRA="$EXTRA $arg" ;;
    esac
done

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python

DUE="--if-due"
[ "$FORCE" -eq 1 ] && DUE=""

{
    echo ""
    echo "===== $(date '+%a %d %b %Y %H:%M:%S %Z') ====="
} >> "$LOG"

cd "$DIR" || exit 1
# shellcheck disable=SC2086 # EXTRA is intentionally word-split
"$PY" weekly_cloud.py $DUE $EXTRA >> "$LOG" 2>&1
STATUS=$?
echo "----- exit $STATUS -----" >> "$LOG"

# In a terminal, show the result. Under cron, stay quiet: the log is the record.
if [ -t 1 ]; then
    tail -n 30 "$LOG"
fi
exit "$STATUS"
