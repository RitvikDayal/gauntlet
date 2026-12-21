"""Diff coverage: which changed lines did the tests execute?

Reads lcov, Cobertura XML, coverage.py JSON, Istanbul coverage-final.json and Go
coverprofiles, and auto-detects the format from the content.
"""
import json
import os
import re
import xml.etree.ElementTree as ET

TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|e2e)(/|$)|(_test|\.test|\.spec|_spec)\.\w+$|(^|/)test_[^/]+\.py$")
CODE_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt",
            ".rb", ".php", ".cs", ".swift", ".scala", ".c", ".cc", ".cpp", ".h", ".hpp", ".vue", ".svelte"}


def _add(cov, path, line, hit):
    entry = cov.setdefault(path, {"covered": set(), "uncovered": set()})
    if hit:
        entry["covered"].add(line)
        entry["uncovered"].discard(line)
    elif line not in entry["covered"]:
        entry["uncovered"].add(line)


def parse_lcov(text):
    cov, path = {}, None
    for line in text.splitlines():
        if line.startswith("SF:"):
            path = line[3:].strip()
        elif line.startswith("DA:") and path:
            n, hits = line[3:].split(",")[:2]
            _add(cov, path, int(n), int(hits) > 0)
    return cov


def parse_cobertura(text):
    root = ET.fromstring(text)
    sources = [s.text.strip() for s in root.iter("source") if s.text and s.text.strip()]
    cov = {}
    for cls in root.iter("class"):
        fname = cls.get("filename", "")
        path = os.path.join(sources[0], fname) if sources and not os.path.isabs(fname) else fname
        for ln in cls.iter("line"):
            _add(cov, path, int(ln.get("number")), int(ln.get("hits", "0")) > 0)
    return cov


def parse_coveragepy_json(data):
    cov = {}
    for path, info in data["files"].items():
        for n in info.get("executed_lines", []):
            _add(cov, path, n, True)
        for n in info.get("missing_lines", []):
            _add(cov, path, n, False)
    return cov


def parse_istanbul(data):
    cov = {}
    for path, info in data.items():
        for sid, loc in info.get("statementMap", {}).items():
            hit = info.get("s", {}).get(sid, 0) > 0
            for n in range(loc["start"]["line"], loc["end"]["line"] + 1):
                _add(cov, info.get("path", path), n, hit)
    return cov


def parse_goprofile(text):
    cov = {}
    pat = re.compile(r"^(.+?):(\d+)\.\d+,(\d+)\.\d+ \d+ (\d+)$")
    for line in text.splitlines():
        m = pat.match(line.strip())
        if m:
            path, start, end, count = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
            for n in range(start, end + 1):
                _add(cov, path, n, count > 0)
    return cov


def load(report_path):
    with open(report_path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    head = text.lstrip()[:200]
    if head.startswith("mode:"):
        return parse_goprofile(text)
    if head.startswith("<"):
        return parse_cobertura(text)
    if head.startswith("{"):
        data = json.loads(text)
        if "files" in data and "meta" in data:
            return parse_coveragepy_json(data)
        return parse_istanbul(data)
    if "SF:" in text:
        return parse_lcov(text)
    raise ValueError(f"unrecognised coverage format: {report_path}")


def _match(path, cov_paths):
    """Coverage tools write absolute, relative or module-prefixed paths; match on a path suffix."""
    for k in cov_paths:
        nk = k.replace("\\", "/")
        if nk == path or nk.endswith("/" + path) or path.endswith("/" + nk):
            return k
    return None


def diff_coverage(changed, cov):
    """changed: {path: iterable of added line numbers}."""
    files, missing, total_exec, total_cov = [], [], 0, 0
    for path, lines in sorted(changed.items()):
        if os.path.splitext(path)[1] not in CODE_EXT or TEST_PATH.search(path):
            continue
        key = _match(path, cov)
        if key is None:
            missing.append(path)
            continue
        entry = cov[key]
        lines = set(lines)
        covered = sorted(lines & entry["covered"])
        uncovered = sorted(lines & entry["uncovered"])
        if not covered and not uncovered:
            continue
        total_exec += len(covered) + len(uncovered)
        total_cov += len(covered)
        files.append({"path": path, "covered": len(covered), "uncovered_lines": uncovered,
                      "percent": round(100 * len(covered) / (len(covered) + len(uncovered)), 1)})
    pct = round(100 * total_cov / total_exec, 1) if total_exec else None
    return {"percent": pct, "executable_changed_lines": total_exec, "files": files,
            "changed_files_not_in_report": missing}
