"""Git helpers: run git, parse unified diffs into added lines and hunk lines."""
import re
import subprocess

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def git(args, cwd="."):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def parse_diff(text):
    """Map each new-side path to {"added": {line: text}, "hunk": set(lines)}.

    "hunk" holds every new-side line shown in the diff (added plus context),
    which is what a code host accepts as a review-comment anchor.
    """
    files, cur, line = {}, None, 0
    for raw in text.splitlines():
        if raw.startswith("+++ "):
            path = raw[4:].strip()
            if path == "/dev/null":
                cur = None
            else:
                cur = files.setdefault(path[2:] if path.startswith("b/") else path,
                                       {"added": {}, "hunk": set()})
            continue
        if raw.startswith("--- ") or raw.startswith("diff --git"):
            continue
        m = HUNK.match(raw)
        if m:
            line = int(m.group(1))
            continue
        if cur is None or not raw:
            continue
        tag = raw[0]
        if tag == "+":
            cur["added"][line] = raw[1:]
            cur["hunk"].add(line)
            line += 1
        elif tag == " ":
            cur["hunk"].add(line)
            line += 1
        # "-" lines and "\ No newline" markers do not advance the new side.
    return files


def diff(base, head=None, cwd=".", context=3, paths=()):
    """Parsed diff from base to head; head=None diffs against the working tree."""
    args = ["diff", f"-U{context}", "--no-color", "--no-ext-diff", base]
    if head:
        args.append(head)
    if paths:
        args += ["--", *paths]
    return parse_diff(git(args, cwd))


def merge_base(a, b, cwd="."):
    return git(["merge-base", a, b], cwd).strip()


def rev(ref, cwd="."):
    return git(["rev-parse", ref], cwd).strip()
