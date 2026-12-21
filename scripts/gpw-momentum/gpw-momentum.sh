#!/bin/bash
# Run the Momentum GPW selection, then upload ./output to Google Drive.
# Scheduled via launchd: ~/Library/LaunchAgents/com.mhw.gpw-momentum.plist
#   - Saturday 10:00            -> weekly + monthly (Yahoo usually has Friday's
#                                  session by then; at 06:00 it often did not)
#   - 1st and 2nd of the month, 07:00 -> monthly only, so the monthly signal
#     (last session of the month) is ready before the first session of the new
#     month instead of waiting for the next Saturday. The 2nd-of-month run is a
#     retry: the script skips the monthly variant if it is already done, and
#     does not save it if Yahoo still lacks the month's last session.
# On wake if the Mac was asleep. Logs: ~/Library/Logs/gpw-momentum/
# Extra arguments are passed to the Python script (e.g. --dry-run).
#
# Uses `rclone copy`, never `rclone sync`: the Drive folder also holds files
# that don't exist locally (e.g. SPEC.md) and `sync` would delete them.
set -uo pipefail  # no -e: upload even if Python fails, so ERROR_*.md reaches Drive

export PATH="/opt/homebrew/bin:$PATH"  # rclone
cd "$(dirname "$0")"
REMOTE="finance:reports/momentum gpw/input"

log() { echo "== $(date '+%F %T') $* =="; }

# Saturday (date +%u = 6) from 09:00 runs both variants; any other run (incl. a
# 1st/2nd-of-month run that falls on a Saturday morning) only the monthly one, so
# the weekly variant is never computed twice in one weekend.
if [[ "$(date +%u)" == "6" && $((10#$(date +%H))) -ge 9 ]]; then
  ONLY="both"
else
  ONLY="monthly"
fi

# On wake the job starts before the network is up; wait up to ~2 min for it.
# Carry on anyway after that, so a failure still ends up as ERROR_*.md on Drive.
for _ in $(seq 1 24); do
  curl -sS --head --max-time 5 -o /dev/null https://query1.finance.yahoo.com && break
  log "network not ready, retrying in 5s"
  sleep 5
done

log "running selection (--only ${ONLY} $*)"
venv/bin/python3 momentum-selection.py --only "$ONLY" "$@"
PY_STATUS=$?

log "uploading output -> ${REMOTE}"
rclone copy output "$REMOTE" -v
RCLONE_STATUS=$?

if [[ $PY_STATUS -ne 0 || $RCLONE_STATUS -ne 0 ]]; then
  log "FAILED (python=${PY_STATUS}, rclone=${RCLONE_STATUS})"
  exit 1
fi
log "done"
