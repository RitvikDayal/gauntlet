"""Slop meter: surface tells of low-care code and prose in a change.

Counts candidates on added lines only. It is a pointer for the reviewer, never a
verdict and never a merge gate. Prose rules are a small subset adapted from
de-slop (MIT, Timur Isachenko).
"""
import os
import re
from collections import defaultdict

HASH_COMMENT = {".py", ".rb", ".sh", ".bash", ".zsh", ".yaml", ".yml", ".toml", ".r", ".pl", ".ex", ".exs"}
SLASH_COMMENT = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".c", ".cc",
                 ".cpp", ".h", ".hpp", ".cs", ".swift", ".scala", ".php", ".dart", ".vue", ".svelte", ".css", ".scss"}
TEST_FILE = re.compile(r"(^|/)(tests?|__tests__|spec)/|(_test|\.test|\.spec|_spec)\.\w+$|(^|/)test_[^/]+\.py$")

WEIGHTS = {
    "swallowed_error": 3, "placeholder": 2, "debug_leftover": 2, "type_escape": 2, "skipped_test": 2,
    "tautological_test": 3, "assertion_free_test": 3, "duplicate_block": 2, "comment_heavy": 2,
    "narrating_comment": 1, "banner_comment": 1, "emoji": 1, "weak_assertion": 1,
}

NARRATION = re.compile(
    r"^(this (function|method|class|code|block|file|component|hook) |the following |here we |now we |we (now |then )?"
    r"(create|initiali[sz]e|loop|check|call|return|define|set)|step \d+|first,? we |next,? we |finally,? we |"
    r"(initiali[sz]e|create|define|import|declare|add|get|set|update|calculate|compute|loop (through|over)|"
    r"iterate (through|over)|check if|return) "
    r"(the|a|an|all|each)\b)", re.I)
BANNER = re.compile(r"([=#*/\-~_])\1{5,}")
EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF]")
SWALLOW = re.compile(
    r"except(\s+\w+(\s+as\s+\w+)?)?\s*:\s*(pass|\.\.\.)\s*$|catch\s*(\([^)]*\))?\s*\{\s*\}|"
    r"\.catch\(\s*\(\s*\w*\s*\)\s*=>\s*\{\s*\}\s*\)|_ = err\b|if err != nil \{\s*\}")
PLACEHOLDER = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b|raise NotImplementedError|"
                         r"\b(implement (this|me|later)|placeholder|stub(bed)? for now|for now\b)", re.I)
DEBUG = re.compile(r"\bconsole\.(log|debug)\(|\bdebugger;|\bpdb\.set_trace\(|\bbreakpoint\(\)|"
                   r"\bbinding\.pry\b|\bdbg!\(|\bvar_dump\(")
# Handler opened on one line and left empty on the next.
OPEN_HANDLER = re.compile(r"^\s*(except\b[^:]*:|(\}\s*)?catch\s*(\([^)]*\))?\s*\{|if err != nil \{)\s*$")
EMPTY_BODY = re.compile(r"^\s*(pass|\.\.\.|\}|\}\s*\)?;?)\s*$")
TYPE_ESCAPE = re.compile(r"\bas any\b|:\s*any\b|@ts-ignore|@ts-nocheck|eslint-disable|# type:\s*ignore|"
                         r"#\s*noqa\b|//\s*nolint\b|#\[allow\(|@SuppressWarnings|# pragma: no cover")
SKIP_TEST = re.compile(r"\b(it|test|describe)\.skip\(|\bx(it|describe|test)\(|@pytest\.mark\.skip\b|"
                       r"@unittest\.skip\b|\bt\.Skip\(|#\[ignore\]")
TAUTOLOGY = re.compile(r"\bassert\s+True\b|expect\(\s*true\s*\)\.toBe\(\s*true\s*\)|"
                       r"assertTrue\(\s*True\s*\)|assert\s+1\s*==\s*1\b|expect\(1\)\.toBe\(1\)")
WEAK_ASSERT = re.compile(r"\bassertTrue\((?!\s*(True|False)\b)|\bassertIsNotNone\(|\.toBeTruthy\(\)|\.toBeDefined\(\)|"
                         r"\bassert\s+\w+(\.\w+)*\([^)]*\)\s*$|\bassert\s+\w+\s+is not None\b")
TEST_DEF = re.compile(r"^\s*(def test_\w+|(it|test)\(\s*['\"`]|func Test\w+\(|#\[test\])")
ASSERTION = re.compile(r"\bassert|expect\(|\.should\b|\bt\.(Error|Fatal|Fail)|\brequire\.|\bverify\(|"
                       r"\.to(Be|Equal|Have|Throw|Match|Contain)|assert_|pytest\.raises|toMatchSnapshot")

PROSE_RULES = [
    ("hedge", re.compile(r"\b(it'?s|it is) (worth noting|important to (note|remember))\b|\bneedless to say\b|"
                         r"\bat the end of the day\b", re.I)),
    ("listicle", re.compile(r"\bhere are (a few|some|several)\b|\blet'?s (explore|dive into|take a look)\b", re.I)),
    ("dead_transition", re.compile(r"(?m)^\s*(moreover|furthermore|additionally)\b", re.I)),
    ("ai_vocabulary", re.compile(r"\b(delve|tapestry|testament to|seamless(ly)?|robust|leverag(e|es|ing)|"
                                 r"comprehensive|crucial|pivotal|streamlin(e|es|ed|ing)|cutting-edge|"
                                 r"game[- ]changer|elevate|empower|unlock the)\b", re.I)),
    ("servile", re.compile(r"\b(great question|certainly!|i hope this helps|happy to help|absolutely!)", re.I)),
    ("inflation", re.compile(r"\b(significantly|dramatically|greatly) (improv|enhanc|boost)\w*|"
                             r"\bbest[- ]in[- ]class\b|\bproduction[- ]ready\b|\benterprise[- ]grade\b", re.I)),
]


def _comment(path, text):
    ext = os.path.splitext(path)[1].lower()
    s = text.strip()
    if ext in HASH_COMMENT and s.startswith("#") and not s.startswith("#!"):
        return s.lstrip("#").strip()
    if ext in SLASH_COMMENT and (s.startswith("//") or s.startswith("/*") or s.startswith("*")):
        return s.lstrip("/*").strip()
    return None


def code_slop(added):
    """added: {path: {line: text}} from gitdiff. Returns hits and per-kind counts."""
    hits, added_lines = [], 0
    windows = defaultdict(list)
    for path, lines in added.items():
        is_test = bool(TEST_FILE.search(path))
        comment_lines = code_lines = test_defs = assertions = 0
        ordered = sorted(lines.items())
        prev = (None, "")
        for n, text in ordered:
            if prev[0] == n - 1 and OPEN_HANDLER.search(prev[1]) and EMPTY_BODY.search(text):
                hits.append((path, prev[0], "swallowed_error", prev[1]))
            prev = (n, text)
            if not text.strip():
                continue
            added_lines += 1
            c = _comment(path, text)
            if c is not None:
                comment_lines += 1
                if BANNER.search(text):
                    hits.append((path, n, "banner_comment", text))
                elif NARRATION.search(c):
                    hits.append((path, n, "narrating_comment", text))
            else:
                code_lines += 1
            if EMOJI.search(text):
                hits.append((path, n, "emoji", text))
            if SWALLOW.search(text):
                hits.append((path, n, "swallowed_error", text))
            if PLACEHOLDER.search(text):
                hits.append((path, n, "placeholder", text))
            if DEBUG.search(text):
                hits.append((path, n, "debug_leftover", text))
            if TYPE_ESCAPE.search(text):
                hits.append((path, n, "type_escape", text))
            if is_test:
                if SKIP_TEST.search(text):
                    hits.append((path, n, "skipped_test", text))
                if TAUTOLOGY.search(text):
                    hits.append((path, n, "tautological_test", text))
                elif WEAK_ASSERT.search(text):
                    hits.append((path, n, "weak_assertion", text))
                test_defs += bool(TEST_DEF.search(text))
                assertions += bool(ASSERTION.search(text))
        if is_test and test_defs and not assertions:
            hits.append((path, ordered[0][0], "assertion_free_test",
                         f"{test_defs} test(s) added, no assertion on any added line"))
        if code_lines >= 10 and comment_lines / max(code_lines, 1) > 0.4:
            hits.append((path, ordered[0][0], "comment_heavy",
                         f"{comment_lines} comment lines for {code_lines} code lines"))
        # Five consecutive non-trivial added lines that repeat elsewhere in the change.
        body = [(n, re.sub(r"\s+", "", t)) for n, t in ordered if len(t.strip()) > 3 and _comment(path, t) is None]
        for i in range(len(body) - 4):
            chunk = body[i:i + 5]
            if chunk[-1][0] - chunk[0][0] == 4:
                windows["\n".join(t for _, t in chunk)].append((path, chunk[0][0]))
    seen = set()
    for locs in windows.values():
        if len(locs) > 1:
            for path, n in locs[1:]:
                if (path, n) not in seen:
                    seen.add((path, n))
                    hits.append((path, n, "duplicate_block", f"repeats {locs[0][0]}:{locs[0][1]}"))
    return _summarise(hits, added_lines)


def prose_slop(text, source="prose"):
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        for kind, pat in PROSE_RULES:
            if pat.search(line):
                hits.append((source, i, kind, line))
    words = max(len(text.split()), 1)
    dashes = text.count("\u2014")
    return {"hits": [dict(zip(("path", "line", "kind", "text"), h)) for h in hits],
            "em_dashes_per_100_words": round(100 * dashes / words, 2), "words": words}


def _summarise(hits, added_lines):
    counts = defaultdict(int)
    for h in hits:
        counts[h[2]] += 1
    weighted = sum(WEIGHTS[k] * v for k, v in counts.items())
    density = round(100 * weighted / max(added_lines, 1), 2)
    band = "low" if density < 2 else "medium" if density < 6 else "high"
    return {"added_lines": added_lines, "weighted_per_100_lines": density, "band": band,
            "counts": dict(sorted(counts.items())),
            "hits": [{"path": p, "line": n, "kind": k, "text": t.strip()[:160]} for p, n, k, t in hits]}
