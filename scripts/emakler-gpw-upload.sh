#!/bin/bash
# Upload GPW portfolio exports from ~/Downloads to Google Drive
# (finance:reports/gpw/input), overwriting the files already there,
# then remove them from ~/Downloads.
# eMAKLER exports without a suffix are IKE, the " (1)" ones are IKZE.
set -euo pipefail

# Homebrew, where rclone lives, may be missing from PATH (e.g. non-login shells)
export PATH="/opt/homebrew/bin:$PATH"

SRC_DIR="$HOME/Downloads"
REMOTE_DIR='finance:reports/gpw/input'

log() { echo "$(date -u '+%Y-%m-%dT%H:%M:%SZ') $*"; }

# local name -> name on Drive
FILES=(
  "ike.json|ike.json"
  "ikze.json|ikze.json"
  "eMAKLER_portfel.Csv|eMAKLER_portfel IKE.Csv"
  "eMAKLER_historia_transakcji.Csv|eMAKLER_historia_transakcji IKE.Csv"
  "eMAKLER_portfel (1).Csv|eMAKLER_portfel IKZE.Csv"
  "eMAKLER_historia_transakcji (1).Csv|eMAKLER_historia_transakcji IKZE.Csv"
)

# Check everything up front so a missing file doesn't leave Drive half-updated.
missing=0
for entry in "${FILES[@]}"; do
  src="${entry%%|*}"
  if [[ ! -f "$SRC_DIR/$src" ]]; then
    log "ERROR: missing $SRC_DIR/$src"
    missing=1
  fi
done
[[ $missing -eq 0 ]] || exit 1

for entry in "${FILES[@]}"; do
  src="${entry%%|*}"
  dst="${entry#*|}"
  # --ignore-times: always replace the Drive file, even if size/modtime match
  rclone copyto --ignore-times "$SRC_DIR/$src" "$REMOTE_DIR/$dst"
  log "Uploaded $src -> $REMOTE_DIR/$dst"
done

# Delete only once every upload succeeded (set -e aborts earlier on failure),
# so a failed run can simply be re-run with the same files.
for entry in "${FILES[@]}"; do
  src="${entry%%|*}"
  rm -- "$SRC_DIR/$src"
  log "Deleted $SRC_DIR/$src"
done
