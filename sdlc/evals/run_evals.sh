#!/bin/bash
# Runs the SDLC skills' evals and saves each result under the version it ran against:
#   sdlc/evals/results/<sdlc version>/structure.txt and trigger.json
#   review/evals/results/<review version>/script-checks.txt and reviewer-round.txt
# A version is metadata.version in the skill's SKILL.md. A PR sets it once and does not bump it again; the release
# tag is cut after the PR merges. The structure eval fails when a saved result of the version does not pass.
#
# Usage: bash run_evals.sh <repo checkout> [--paid]
#   free:   structure, script checks
#   --paid: also the trigger eval (one claude -p per query) and the reviewer-brief eval (three Opus runs).
#           Estimate the cost first. Ask the user only when it takes the task past $20 in total.

repo=$(cd "${1:?usage: run_evals.sh <repo checkout> [--paid]}" && pwd)
paid=$2
here=$(cd "$(dirname "$0")" && pwd)
version() { sed -n 's/^  version: "\(.*\)"$/\1/p' "$1/SKILL.md" | head -1; }
sdlc_out="$here/results/$(version "$here/..")"
review_dir="$here/../../review"
review_out="$review_dir/evals/results/$(version "$review_dir")"
mkdir -p "$sdlc_out" "$review_out"
status=0

bash "$review_dir/evals/run_script_checks_eval.sh" "$repo" > "$review_out/script-checks.txt" 2>&1 || status=1
tail -1 "$review_out/script-checks.txt"

if [ "$paid" = "--paid" ]; then
  python3 "$here/trigger/run_trigger_eval.py" --cwd "$repo" --model claude-opus-5-5 --workers 2 \
    --out "$sdlc_out/trigger.json" > "$sdlc_out/trigger.txt" 2>&1 || status=1
  tail -1 "$sdlc_out/trigger.txt"
  (cd "$repo" && bash "$review_dir/evals/run_reviewer_round_eval.sh") > "$review_out/reviewer-round.txt" 2>&1 || status=1
  tail -1 "$review_out/reviewer-round.txt"
fi

python3 -I "$here/validate_skills.py" --repo "$repo" > "$sdlc_out/structure.txt" 2>&1 || status=1
tail -1 "$sdlc_out/structure.txt"
exit $status
