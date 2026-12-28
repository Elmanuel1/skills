#!/usr/bin/env bash
# Waits until a pull request needs attention, prints what is new, and ends, which wakes the session that started it.
# What it already printed is remembered between runs, so nothing that arrives while it is off is missed.
# usage: watch-pr.sh <owner/repo> <number>      (WATCH_SECONDS between looks, WATCH_LIMIT in all)
set -uo pipefail
repo=$1 pr=$2 wait=${WATCH_SECONDS:-60} limit=${WATCH_LIMIT:-6600}
seen=${XDG_CACHE_HOME:-$HOME/.cache}/watch-pr/${repo/\//-}-$pr
mkdir -p "${seen%/*}" || exit 1
[ -s "$seen" ] || echo "already reported:" > "$seen"  # never empty: grep on macOS can treat an empty list differently

look() { # one line for each thing that needs attention; a check counts by its latest run, since GitHub lists every rerun
  gh pr view "$pr" --repo "$repo" --json state,mergeable,statusCheckRollup,comments,reviews --jq '
    (select(.state != "OPEN") | "state: \(.state)"),
    (select(.mergeable != "MERGEABLE") | "conflict: \(.mergeable)"),
    ([.statusCheckRollup[]?] | group_by([.workflowName, .name // .context])[] | max_by(.startedAt // "")
      | select((.conclusion // .state) | IN("FAILURE", "ERROR", "TIMED_OUT", "STARTUP_FAILURE", "ACTION_REQUIRED"))
      | "failed check: \(.name // .context), started \(.startedAt)"),
    (.comments[] | "comment: \(.author.login) at \(.createdAt)"),
    (.reviews[] | "review: \(.author.login) at \(.submittedAt), \(.state)")' 2>/dev/null
}

while :; do
  if now=$(look); then
    unreadable=
    # GitHub is still working out whether there is a conflict: keep the last answer.
    now=${now/conflict: UNKNOWN/$(grep '^conflict' "$seen")}
    new=$(grep -vxFf "$seen" <<<"$now" | grep .)
    printf 'already reported:\n%s\n' "$now" | grep . > "$seen"
    [ -n "$new" ] && { printf 'New on PR #%s in %s:\n%s\n' "$pr" "$repo" "$new"; exit 0; }
    case $now in "state: "*) echo "PR #$pr in $repo is closed or merged."; exit 0 ;; esac
  else
    unreadable=1
  fi
  [ "$SECONDS" -ge "$limit" ] && break
  sleep "$wait"
done
[ -n "$unreadable" ] && { echo "Cannot read PR #$pr in $repo: is gh signed in?"; exit 1; }
echo "Nothing new on PR #$pr in $repo."
