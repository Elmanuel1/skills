#!/usr/bin/env python3
"""Check that each request loads the right SDLC stage skill (sdlc, design, build, test, review), or none.

PAID: each query is a real `claude -p` session. Estimate the cost first, and ask the user only when it
takes the task past $20 in total.

Each query runs in plan mode (read only), with the skills of this folder loaded through --plugin-dir (so a
machine without the skills installed, such as a cloud container, runs the skills under test) and the user's own
setup when it exists: the skill list and ~/.claude/rules. The first stage skill Claude loads (a Skill call, or a Read of <skill>/SKILL.md) is the
answer; the run stops there. A query passes when that skill is one its "expect" list allows. "expect": [] means
no stage skill may load; a run that loads none ends at --max-turns or --timeout. An optional "forbid" list names
other skills that must not be the one loaded (a near-miss for a skill outside the stages, such as customer-docs).

Usage:
  python3 run_trigger_eval.py --cwd <repo checkout> [--only 1,11] [--runs 1] [--model claude-opus-5-5]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

STAGES = ["sdlc", "design", "build", "test", "review"]
HERE = Path(__file__).resolve().parent


def loaded_stage(tool_name, tool_input):
    """The skill a tool call loads: a Skill call, or a Read or cat of <skill>/SKILL.md."""
    if tool_name == "Skill":
        return str(tool_input.get("skill", "")).split(":")[-1] or None
    text = str(tool_input.get("file_path", "")) if tool_name == "Read" else ""
    text = str(tool_input.get("command", "")) if tool_name == "Bash" else text
    match = re.search(r"/([a-z0-9-]+)/SKILL\.md", text)
    return match.group(1) if match else None


def skills_as_plugin(folder):
    """--plugin-dir wants a plugin, and this folder holds bare skills: copy them into one."""
    skills = HERE.parents[2]
    (folder / ".claude-plugin").mkdir()
    (folder / ".claude-plugin/plugin.json").write_text(json.dumps({"name": "sdlc-skills", "version": "1.0.0"}))
    for skill in skills.glob("*/SKILL.md"):
        shutil.copytree(skill.parent, folder / "skills" / skill.parent.name)
    return str(folder)


def describe(tool_name, tool_input):
    if tool_name == "Skill":
        return f"Skill({tool_input.get('skill')})"
    if tool_name == "Bash":
        return f"Bash({str(tool_input.get('command', ''))[:60]})"
    if tool_name == "Read":
        return f"Read({str(tool_input.get('file_path', ''))[-60:]})"
    return tool_name


def run_query(query, cwd, model, max_turns, timeout, plugin_dir):
    cmd = ["claude", "-p", query, "--output-format", "stream-json", "--verbose",
           "--permission-mode", "plan", "--max-turns", str(max_turns)]
    if plugin_dir:
        cmd += ["--plugin-dir", plugin_dir]
    if model:
        cmd += ["--model", model]
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    started = time.time()
    tools_seen = []
    process = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        for line in process.stdout:
            if time.time() - started > timeout:
                return None, tools_seen, "timeout"
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("type") != "assistant":
                continue
            for item in event.get("message", {}).get("content", []):
                if item.get("type") != "tool_use":
                    continue
                tools_seen.append(describe(item.get("name"), item.get("input", {})))
                stage = loaded_stage(item.get("name"), item.get("input", {}))
                if stage:
                    return stage, tools_seen, "loaded"
        return None, tools_seen, "ended"
    finally:
        if process.poll() is None:
            process.kill()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cwd", default=".")
    parser.add_argument("--queries", default=str(HERE / "queries.json"))
    parser.add_argument("--only", default="", help="1-based query numbers, comma separated")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--model", default=None)
    parser.add_argument("--max-turns", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=420)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", default=str(HERE / "results.json"))
    parser.add_argument("--plugin-dir", default=None,
                        help="the plugin to load for each query, so the eval does not depend on an installed "
                             "copy (default: one made from the skills in this folder); pass '' to use only the installed skills")
    args = parser.parse_args()

    if args.plugin_dir is None:
        made = tempfile.TemporaryDirectory()
        args.plugin_dir = skills_as_plugin(Path(made.name))
    queries = json.loads(Path(args.queries).read_text())
    picked = [int(n) for n in args.only.split(",") if n.strip()]
    cases = [(i + 1, q) for i, q in enumerate(queries) if not picked or i + 1 in picked]
    jobs = [(number, case, run) for number, case in cases for run in range(args.runs)]

    def work(job):
        number, case, run = job
        stage, tools, how = run_query(case["query"], args.cwd, args.model, args.max_turns, args.timeout,
                                       args.plugin_dir)
        allowed = case["expect"]
        passed = stage in allowed if allowed else stage not in STAGES
        passed = passed and stage not in case.get("forbid", [])
        return {"number": number, "run": run + 1, "query": case["query"], "expect": allowed,
                "loaded": stage, "passed": passed, "how": how, "tools_before": tools}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(work, jobs))

    for r in sorted(results, key=lambda r: (r["number"], r["run"])):
        mark = "PASS" if r["passed"] else "FAIL"
        want = "/".join(r["expect"]) or "none"
        print(f"{mark} #{r['number']:>2} run {r['run']} want={want:<14} loaded={r['loaded']} ({r['how']}) {r['query'][:60]}")
    passed = sum(r["passed"] for r in results)
    print(f"\n{passed}/{len(results)} passed")
    Path(args.out).write_text(json.dumps(results, indent=2) + "\n")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
