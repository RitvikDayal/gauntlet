#!/usr/bin/env python3
"""Gauntlet harness. Every subcommand prints JSON on stdout.

  config     merged config and where it came from
  detect     test commands, frontend stack, CI, change groups, reviewers on the PR
  worktrees  head and merge-base checkouts for a range or PR (or --clean)
  gate       run a command at head and base; only new failures belong to the change
  diffcov    coverage of the changed lines from an lcov/cobertura/coverage.py/istanbul/go report
  anchor     is path:line inside the diff (a valid review-comment anchor)?
  slop       slop meter over the added lines and optional prose files
  mutate     break one line, run the tests, restore; killed or survived
  learn      lessons, run log, outcomes, suggestions
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config  # noqa: E402
import detect  # noqa: E402
import diffcov  # noqa: E402
import gate  # noqa: E402
import gitdiff  # noqa: E402
import learn  # noqa: E402
import mutate  # noqa: E402
import slop  # noqa: E402


def emit(obj):
    json.dump(obj, sys.stdout, indent=2, default=sorted)
    sys.stdout.write("\n")


def _diff(a):
    return gitdiff.diff(a.base, a.head or None, cwd=a.repo)


def cmd_config(a):
    emit(config.load(a.repo))


def cmd_detect(a):
    out = {"stack": detect.stack(a.repo), "reviewers": detect.reviewers(a.pr, a.repo)}
    if a.base:
        files = _diff(a)
        out["changes"] = detect.classify(sorted(files))
        out["added_lines"] = sum(len(info["added"]) for info in files.values())
    emit(out)


def cmd_worktrees(a):
    into = os.path.realpath(a.into)
    if a.clean:
        removed, discarded = [], {}
        listed = gitdiff.git(["worktree", "list", "--porcelain"], a.repo).splitlines()
        ours = [l[len("worktree "):] for l in listed if l.startswith("worktree ")]
        for path in [p for p in ours if os.path.realpath(p).startswith(into + os.sep)]:
            dirty = [d for d in gitdiff.git(["status", "--porcelain", "--untracked-files=all"], path).split("\n") if d]
            if dirty:
                discarded[os.path.relpath(os.path.realpath(path), into)] = dirty
            gitdiff.git(["worktree", "remove", "--force", path], a.repo)
            removed.append(path)
        gitdiff.git(["worktree", "prune"], a.repo)
        emit({"removed": removed, "discarded_changes": discarded})
        return
    head = a.head
    if a.pr:
        ref = f"gauntlet-pr-{a.pr}"
        gitdiff.git(["fetch", a.remote, f"+pull/{a.pr}/head:{ref}"], a.repo)
        head = ref
    if not head or not a.base:
        sys.exit("worktrees needs --base and one of --head or --pr")
    head_sha = gitdiff.rev(head, a.repo)
    base_sha = gitdiff.merge_base(a.base, head_sha, a.repo)
    os.makedirs(into, exist_ok=True)
    def add(path, sha):
        if os.path.isdir(path):
            # Reusing a checkout at another commit would review stale code under the new SHA.
            at = gitdiff.rev("HEAD", path)
            if at != sha:
                sys.exit(f"gauntlet worktrees: {path} is at {at[:10]}, not {sha[:10]}; run with --clean first")
            return path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        gitdiff.git(["worktree", "add", "--detach", path, sha], a.repo)
        return path

    paths = {name: add(os.path.join(into, name), sha) for name, sha in (("head", head_sha), ("base", base_sha))}
    # A seat that writes (tests, mutations, coverage files) gets its own pair so it can't disturb the others.
    seats = {s: {"head": add(os.path.join(into, "seats", s, "head"), head_sha),
                 "base": add(os.path.join(into, "seats", s, "base"), base_sha)} for s in a.seat}
    emit({"head_sha": head_sha, "merge_base": base_sha, **paths, "seats": seats})


def cmd_gate(a):
    res = gate.gate(a.cmd, a.head_dir, a.base_dir, a.out, a.timeout, a.name)
    emit(res)
    if a.strict and res["verdict"] in ("new-failures", "head-broken-unparsed", "fail"):
        sys.exit(1)


def cmd_diffcov(a):
    changed = {p: list(info["added"]) for p, info in _diff(a).items()}
    emit(diffcov.diff_coverage(changed, diffcov.load(a.report)))


def cmd_anchor(a):
    files = _diff(a)
    out = []
    for spec in a.locations:
        path, _, line = spec.rpartition(":")
        line = int(line)
        hunk = files.get(path, {}).get("hunk", set())
        entry = {"location": spec, "in_diff": line in hunk, "added": line in files.get(path, {}).get("added", {})}
        if not entry["in_diff"]:
            entry["nearest"] = min(hunk, key=lambda n: abs(n - line)) if hunk else None
            if not hunk:
                entry["reason"] = "file is not in the diff; anchor on a changed file or put it in the summary"
        out.append(entry)
    emit(out)


def cmd_slop(a):
    added = {p: info["added"] for p, info in _diff(a).items()}
    out = {"code": slop.code_slop(added)}
    prose = {p: lines for p, lines in added.items()
             if os.path.splitext(p)[1].lower() in (".md", ".rst", ".txt")}
    if prose:
        out["docs"] = slop.prose_slop("\n".join(t for lines in prose.values() for t in lines.values()), "docs")
    for path in a.prose:
        with open(path) as fh:
            out[os.path.basename(path)] = slop.prose_slop(fh.read(), os.path.basename(path))
    emit(out)


def cmd_mutate(a):
    res = mutate.mutate(a.file, a.line, a.op, a.cmd, a.cwd or os.path.dirname(os.path.abspath(a.file)),
                        a.replacement, a.timeout)
    emit(res)
    if not res["restored"]:
        sys.exit(f"could not restore {a.file}; check it by hand")


def cmd_learn(a):
    if a.action == "add":
        emit({"written": learn.add_lesson(a.text, a.scope, a.tag, a.repo)})
    elif a.action == "list":
        emit(learn.list_lessons(a.repo))
    elif a.action == "record":
        with open(a.file) if a.file != "-" else sys.stdin as fh:
            emit({"run_id": learn.record_run(json.load(fh))})
    elif a.action == "outcome":
        learn.record_outcome(a.run, a.finding, a.verdict, a.reason)
        emit({"ok": True})
    elif a.action == "suggest":
        emit(learn.suggest(a.repo_name, repo=a.repo))


def main(argv=None):
    p = argparse.ArgumentParser(prog="gauntlet", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    def with_range(sp, need_base=True):
        sp.add_argument("--repo", default=".")
        sp.add_argument("--base", required=need_base, help="base ref (use the merge-base)")
        sp.add_argument("--head", help="head ref; omit to use the working tree")

    sp = sub.add_parser("config")
    sp.add_argument("--repo", default=".")
    sp.set_defaults(fn=cmd_config)

    sp = sub.add_parser("detect")
    with_range(sp, need_base=False)
    sp.add_argument("--pr", help="PR number, to list bots and checks via gh")
    sp.set_defaults(fn=cmd_detect)

    sp = sub.add_parser("worktrees")
    sp.add_argument("--repo", default=".")
    sp.add_argument("--base", help="target branch, e.g. origin/main")
    sp.add_argument("--head")
    sp.add_argument("--pr")
    sp.add_argument("--remote", default="origin")
    sp.add_argument("--into", required=True)
    sp.add_argument("--seat", action="append", default=[], metavar="NAME",
                    help="also make a private head+base pair for a seat that writes files (repeatable)")
    sp.add_argument("--clean", action="store_true", help="remove every worktree under --into")
    sp.set_defaults(fn=cmd_worktrees)

    sp = sub.add_parser("gate")
    sp.add_argument("--cmd", required=True)
    sp.add_argument("--head-dir", required=True)
    sp.add_argument("--base-dir")
    sp.add_argument("--out")
    sp.add_argument("--name", default="gate")
    sp.add_argument("--timeout", type=int, default=1800)
    sp.add_argument("--strict", action="store_true", help="exit 1 when the change introduced failures")
    sp.set_defaults(fn=cmd_gate)

    sp = sub.add_parser("diffcov")
    with_range(sp)
    sp.add_argument("--report", required=True)
    sp.set_defaults(fn=cmd_diffcov)

    sp = sub.add_parser("anchor")
    with_range(sp)
    sp.add_argument("locations", nargs="+", metavar="path:line")
    sp.set_defaults(fn=cmd_anchor)

    sp = sub.add_parser("slop")
    with_range(sp)
    sp.add_argument("--prose", nargs="*", default=[], help="extra prose files, e.g. the PR body")
    sp.set_defaults(fn=cmd_slop)

    sp = sub.add_parser("mutate")
    sp.add_argument("--file", required=True)
    sp.add_argument("--line", type=int, required=True)
    sp.add_argument("--op", choices=("negate", "boundary", "delete", "replace"), default="negate",
                    help="negate: flip a condition; boundary: >= <-> >, <= <-> <; delete the line; replace --with TEXT")
    sp.add_argument("--with", dest="replacement")
    sp.add_argument("--cmd", required=True)
    sp.add_argument("--cwd")
    sp.add_argument("--timeout", type=int, default=1800)
    sp.set_defaults(fn=cmd_mutate)

    sp = sub.add_parser("learn", help="add | list | record | outcome | suggest")
    sp.add_argument("action", choices=("add", "list", "record", "outcome", "suggest"))
    sp.add_argument("text", nargs="?", default="")
    sp.add_argument("--repo", default=".")
    sp.add_argument("--repo-name")
    sp.add_argument("--scope", choices=("user", "repo"), default="user")
    sp.add_argument("--tag")
    sp.add_argument("--file", default="-", help="record: run JSON file, or - for stdin. Keys: repo, effort (required), "
                    "target, modes {stage: mode}, seats [], bots [], findings [{id, seats [] (every seat that found it), severity}]")
    sp.add_argument("--run")
    sp.add_argument("--finding")
    sp.add_argument("--verdict", choices=("accepted", "dismissed"))
    sp.add_argument("--reason", default="")
    sp.set_defaults(fn=cmd_learn)

    a = p.parse_args(argv)
    try:
        a.fn(a)
    except (RuntimeError, ValueError, OSError) as e:
        sys.exit(f"gauntlet {a.command}: {e}")


if __name__ == "__main__":
    main()
