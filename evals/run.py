#!/usr/bin/env python3
"""Seeded-defect evals for Gauntlet.

  run.py setup <fixture> <dir>      build a git repo: base on main, the change on branch pr
  run.py score <fixture> <report>   which planted defects the review report caught
"""
import json
import os
import re
import shutil
import subprocess
import sys


def sh(args, cwd):
    subprocess.run(args, cwd=cwd, check=True, capture_output=True)


def setup(fixture, target):
    if os.path.exists(target) and os.listdir(target):
        sys.exit(f"{target} is not empty")
    os.makedirs(target, exist_ok=True)
    sh(["git", "init", "-q", "-b", "main"], target)
    for k, v in (("user.email", "eval@example.com"), ("user.name", "eval"), ("commit.gpgsign", "false")):
        sh(["git", "config", k, v], target)
    shutil.copytree(os.path.join(fixture, "base"), target, dirs_exist_ok=True)
    sh(["git", "add", "-A"], target)
    sh(["git", "commit", "-qm", "base"], target)
    sh(["git", "checkout", "-qb", "pr"], target)
    shutil.copytree(os.path.join(fixture, "pr"), target, dirs_exist_ok=True)
    sh(["git", "add", "-A"], target)
    sh(["git", "commit", "-qm", "Add coupons and bulk discounts"], target)
    body = os.path.join(fixture, "pr_body.md")
    out = {"repo": os.path.abspath(target), "base": "main", "head": "pr"}
    if os.path.exists(body):
        out["pr_body"] = os.path.abspath(body)
    print(json.dumps(out, indent=2))


def blocks(report):
    """Split a report into findings: numbered items, headings or bullets start a new block."""
    parts = re.split(r"\n(?=\s*(?:\d+[.)]\s|#{1,6}\s|- \*\*|\*\*\d))", report)
    return [p.lower() for p in parts if p.strip()]


def score(fixture, report_path):
    with open(os.path.join(fixture, "expected.json")) as fh:
        expected = json.load(fh)
    with open(report_path) as fh:
        parts = blocks(fh.read())
    found, missed = [], []
    for d in expected["defects"]:
        hit = any((not d["file"] or d["file"].lower() in p) and any(k.lower() in p for k in d["any"]) for p in parts)
        (found if hit else missed).append(d["id"])
    slop = any(k in p for p in parts for k in expected.get("slop", {}).get("any", []))
    total = len(expected["defects"])
    print(json.dumps({"recall": f"{len(found)}/{total}", "found": found, "missed": missed,
                      "slop_mentioned": slop}, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("setup", "score"):
        sys.exit(__doc__)
    (setup if sys.argv[1] == "setup" else score)(sys.argv[2], sys.argv[3])
