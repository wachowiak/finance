#!/bin/bash
# Fetch the IBKR Flex query statement and upload it to Google Drive
# (finance:reports/ibkr/input/ibkr_report_<YYYYMMDD>.xml).
# Scheduled via launchd (daily 03:00 + at login): ~/Library/LaunchAgents/com.mhw.ibkr-flex-upload.plist
set -euo pipefail

# launchd's default PATH lacks Homebrew, where rclone lives
export PATH="/opt/homebrew/bin:$PATH"

# Flex token lives in the login keychain (service "ibkr-flex-token")
TOKEN="$(security find-generic-password -s ibkr-flex-token -w)" || {
  echo "ERROR: cannot read ibkr-flex-token from keychain" >&2; exit 1; }
QUERY_ID='1604041'
BASE_URL='https://ndcdyn.interactivebrokers.com/AccountManagement/FlexWebService'
REMOTE_DIR='finance:reports/ibkr/input'
# Local date: a login just after midnight must stamp today, not yesterday (UTC)
DATE_STAMP="$(date +%Y%m%d)"
OUT_FILE="$(mktemp -t "ibkr_report_${DATE_STAMP}")"
trap 'rm -f "$OUT_FILE"' EXIT

log() { echo "$(date -u '+%Y-%m-%dT%H:%M:%SZ') $*"; }

# Runs at 03:00 and at every login/load, with no once-per-day guard: each run
# fetches a fresh statement and overwrites that day's file on Drive.

# Right after wake/login the network may not be up yet; retry transient failures.
CURL=(curl -sSL --fail --connect-timeout 20 --max-time 120 --retry 6 --retry-delay 20 --retry-all-errors)

RESPONSE="$("${CURL[@]}" "${BASE_URL}/SendRequest?t=${TOKEN}&q=${QUERY_ID}&v=3")"
REF="$(sed -n 's:.*<ReferenceCode>\(.*\)</ReferenceCode>.*:\1:p' <<<"$RESPONSE")"
if [[ -z "$REF" ]]; then
  log "ERROR: no ReferenceCode in SendRequest response: $RESPONSE"
  exit 1
fi
log "SendRequest OK, ReferenceCode=$REF"

# IBKR may still be generating the statement; retry while it returns an error body.
for attempt in $(seq 1 10); do
  "${CURL[@]}" "${BASE_URL}/GetStatement?t=${TOKEN}&q=${REF}&v=3" -o "$OUT_FILE"
  if grep -q '<FlexQueryResponse' "$OUT_FILE" && ! grep -q '<ErrorCode>' "$OUT_FILE"; then
    break
  fi
  if [[ "$attempt" -eq 10 ]]; then
    log "ERROR: statement not ready after ${attempt} attempts: $(head -c 300 "$OUT_FILE")"
    exit 1
  fi
  log "Statement not ready (attempt ${attempt}), retrying in 5s"
  sleep 5
done
log "GetStatement OK, $(wc -c <"$OUT_FILE") bytes"

rclone copyto "$OUT_FILE" "${REMOTE_DIR}/ibkr_report_${DATE_STAMP}.xml"
log "Uploaded ${REMOTE_DIR}/ibkr_report_${DATE_STAMP}.xml"
