# Agent rules

## Keep comments and docs in sync

Before every change, check the comments and text that describe what you are
about to touch, and update anything that no longer matches:

- script header comments and docstrings (schedule, script names, remote paths, outputs)
- `README.md`, especially the "What runs when" and "Scheduling" tables
- `launchd/*.plist` (labels, paths, schedule, log locations)

The plist is the source of truth for schedules and job labels. Comments and the
README must match it.

## Keep launchd plists in sync

`launchd/` in this repo and `~/Library/LaunchAgents/` must stay identical.
After changing a plist (or anything a plist refers to: script paths, log
locations), copy it over and reload the job:

```sh
P=com.mhw.<job>.plist
cp launchd/$P ~/Library/LaunchAgents/
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/$P 2>/dev/null
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/$P
```

If a job label changes, boot out the old label first
(`launchctl bootout gui/$(id -u)/<old label>`). Verify with
`diff launchd/$P ~/Library/LaunchAgents/$P` and `launchctl list | grep mhw`.

## Commits and pull requests

Do not add any co-author trailer (`Co-Authored-By: ...`), "Generated with ..."
line or other reference to an AI agent in commit messages or PR descriptions.

## Git identity

Commit as the personal profile, never the Huuuge one:

- author/committer email `mwach@wp.pl` (set in this repo's local git config:
  `git config user.email mwach@wp.pl`); check with `git config user.email`
  before committing.
- before any GitHub operation (`git push`, `gh ...`), run `gh-account personal`
  to make `mwach` the active gh account; check with `gh-account`.
