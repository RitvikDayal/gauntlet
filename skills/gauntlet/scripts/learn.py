"""Learning store: lessons the user taught, a log of past runs, and suggestions derived from both.

Suggestions are proposals. The skill applies one only after the user says yes.
"""
import datetime
import json
import os
import re
import uuid
from collections import Counter, defaultdict

import config

LESSON = re.compile(r"^- (\d{4}-\d{2}-\d{2})(?: \[([\w-]+)\])?: (.+)$")


def lessons_path(scope, repo="."):
    base = config.user_dir() if scope == "user" else os.path.join(repo, ".gauntlet")
    return os.path.join(base, "lessons.md")


def runs_path():
    return os.path.join(config.user_dir(), "runs.jsonl")


def add_lesson(text, scope="user", tag=None, repo="."):
    text = " ".join(text.split())
    if not text:
        raise ValueError("empty lesson")
    path = lessons_path(scope, repo)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new = not os.path.exists(path)
    with open(path, "a") as fh:
        if new:
            fh.write(f"# Gauntlet lessons ({scope})\n\nOne line per lesson. These override the skill's defaults.\n\n")
        tag_part = f" [{tag}]" if tag else ""
        fh.write(f"- {datetime.date.today().isoformat()}{tag_part}: {text}\n")
    return path


def list_lessons(repo="."):
    out = []
    for scope in ("user", "repo"):
        path = lessons_path(scope, repo)
        if os.path.exists(path):
            with open(path) as fh:
                for line in fh:
                    m = LESSON.match(line.strip())
                    if m:
                        out.append({"scope": scope, "date": m.group(1), "tag": m.group(2), "text": m.group(3)})
    return out


def _append(event):
    os.makedirs(config.user_dir(), exist_ok=True)
    with open(runs_path(), "a") as fh:
        fh.write(json.dumps(event, sort_keys=True) + "\n")


def record_run(run):
    """run: {repo, target, effort, modes{stage: mode}, seats[], bots[], findings[{id, seats[] or seat, severity}]}"""
    for key in ("repo", "effort"):
        if key not in run:
            raise ValueError(f"run is missing {key}")
    run = {**run, "type": "run", "id": run.get("id") or uuid.uuid4().hex[:8],
           "date": datetime.date.today().isoformat()}
    _append(run)
    return run["id"]


def record_outcome(run_id, finding_id, verdict, reason=""):
    if verdict not in ("accepted", "dismissed"):
        raise ValueError("verdict must be accepted or dismissed")
    _append({"type": "outcome", "run": run_id, "finding": finding_id, "verdict": verdict, "reason": reason,
             "date": datetime.date.today().isoformat()})


def _events():
    if not os.path.exists(runs_path()):
        return []
    with open(runs_path()) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def suggest(repo_name=None, cfg=None, repo="."):
    cfg = cfg or config.load(repo)["config"]
    events = _events()
    runs = [e for e in events if e["type"] == "run" and (repo_name is None or e["repo"] == repo_name)]
    out = []

    recent = runs[-10:]
    if len(recent) >= 3:
        level, n = Counter(r["effort"] for r in recent).most_common(1)[0]
        if n / len(recent) >= 0.7 and cfg["review"]["effort"] != level:
            out.append({"kind": "effort-default", "change": f'review.effort = "{level}" (or keep "ask" with it pre-selected)',
                        "evidence": f"{n} of the last {len(recent)} reviews used {level}"})

    by_run = {r["id"]: r for r in runs}
    seats_of = {}
    for r in runs:
        for f in r.get("findings", []):
            seats = f.get("seats") or [f.get("seat", "unknown")]
            seats_of[(r["id"], f["id"])] = seats if isinstance(seats, list) else [seats]
    tally = defaultdict(lambda: [0, 0])
    for e in events:
        if e["type"] == "outcome" and e["run"] in by_run:
            for seat in seats_of.get((e["run"], e["finding"]), ["unknown"]):
                tally[seat][0 if e["verdict"] == "accepted" else 1] += 1
    for seat, (acc, dis) in sorted(tally.items()):
        decided = acc + dis
        if decided >= 5 and acc / decided < 0.3:
            out.append({"kind": "seat-precision", "change": f"retune or drop the {seat} seat",
                        "evidence": f"{acc} of {decided} of its findings were accepted"})

    last5 = runs[-5:]
    bot_counts = Counter(b for r in last5 for b in set(r.get("bots", [])))
    for bot, n in sorted(bot_counts.items()):
        if n >= 3 and bot not in cfg["bots"]["defer"]:
            out.append({"kind": "defer-bot", "change": f'add "{bot}" to bots.defer',
                        "evidence": f"present on {n} of the last {len(last5)} reviews"})

    tags = Counter(l["tag"] for l in list_lessons(repo) if l["tag"])
    for tag, n in sorted(tags.items()):
        if n >= 3:
            out.append({"kind": "promote-lessons", "change": f"fold the {n} [{tag}] lessons into one rule in the config or the repo guidelines",
                        "evidence": f"{n} lessons tagged {tag}"})
    return out
