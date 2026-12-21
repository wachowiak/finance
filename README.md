# finance

Personal scripts and resources for managing my investments: broker report
collection (IBKR, mBank eMAKLER IKE/IKZE) and a momentum strategy on GPW.
Everything ends up in Google Drive via `rclone` (remote `finance:`), where the
reports are analysed further.

## Layout

```
scripts/
  emakler-gpw-upload.sh   uploads eMAKLER/IKE/IKZE exports from ~/Downloads to Drive
  ibkr-flex-upload.sh     fetches the IBKR Flex statement, uploads it to Drive
  gpw-momentum/
    gpw-momentum.sh       runs the selection, uploads gpw-momentum/output/ to Drive
    momentum-selection.py Momentum GPW portfolio selection (weekly + monthly variants)
    sectors_spec.json     SPEC sector mapping used for the per-sector cap
    requirements.txt      Python deps for momentum-selection.py
    output/               selection reports (*.md), strategy state (state_*.json), caches
launchd/                  LaunchAgent plists that schedule the scripts
```

## Setup

Prerequisites: macOS, Homebrew, `rclone` with a configured `finance:` remote
(Google Drive), Python 3.

```sh
cd scripts/gpw-momentum
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

The IBKR Flex Web Service token is read from the login keychain:

```sh
security add-generic-password -s ibkr-flex-token -a "$USER" -w '<token>'
```

## What runs when

| Script | When | Collects | Uploaded to |
|--------|------|----------|-------------|
| `gpw-momentum/gpw-momentum.sh` | Saturday 10:00 (weekly + monthly) and 1st/2nd of the month 07:00 (monthly only) (launchd; on wake if the Mac was asleep) | Runs `momentum-selection.py`: WIG20/mWIG40/sWIG80 members and sectors from bankier.pl, ~3y of daily prices from Yahoo Finance → weekly and monthly portfolio selections (`weekly_*.md`, `monthly_*.md`), strategy state (`state_*.json`), caches, `ERROR_*.md` on a crash | `finance:reports/momentum gpw/input/` (copy of `scripts/gpw-momentum/output/`) |
| `ibkr-flex-upload.sh` | Daily 03:00 + at login (launchd; every run re-uploads, overwriting that day's file) | IBKR Flex query statement (query `1604041`) as XML | `finance:reports/ibkr/input/ibkr_report_<YYYYMMDD>.xml` |
| `emakler-gpw-upload.sh` | Manually, after downloading the exports to `~/Downloads` | mBank eMAKLER exports for IKE and IKZE: portfolio and transaction history (`eMAKLER_*.Csv`), plus `ike.json` / `ikze.json`; deleted from `~/Downloads` after upload | `finance:reports/gpw/input/` (overwrites existing files) |

## Scheduling

| Job | Script | Logs |
|-----|--------|------|
| `com.mhw.gpw-momentum` | `gpw-momentum/gpw-momentum.sh` | `~/Library/Logs/gpw-momentum/` |
| `com.mhw.ibkr-flex-upload` | `ibkr-flex-upload.sh` | `~/Library/Logs/ibkr-flex-upload/` |

Install / reload a job:

```sh
# launchd won't start a job whose log directory is missing (exit 78)
mkdir -p ~/Library/Logs/gpw-momentum ~/Library/Logs/ibkr-flex-upload
cp launchd/com.mhw.gpw-momentum.plist ~/Library/LaunchAgents/
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/com.mhw.gpw-momentum.plist 2>/dev/null
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.mhw.gpw-momentum.plist
```

The plists hold absolute paths to this repo (`/Users/mhw/projects/finance`);
update them if the repo moves.

## Running manually

```sh
scripts/gpw-momentum/venv/bin/python3 scripts/gpw-momentum/momentum-selection.py --dry-run  # print proposals, save nothing
scripts/gpw-momentum/gpw-momentum.sh                                                        # selection + upload
scripts/ibkr-flex-upload.sh
scripts/emakler-gpw-upload.sh
```

Without `--dry-run`, every run on a new day records a weekly rebalance: it
writes `weekly_<date>.md` and overwrites `state_weekly.json`, using intraday
prices if the market is open. Run it for real only when you mean to rebalance.

## Secrets

No credentials are stored in the repo. Tokens live in the macOS keychain and
Drive access in the `rclone` config (`~/.config/rclone/rclone.conf`). Raw broker
exports (`*.csv`, IBKR XML statements) are git-ignored.
