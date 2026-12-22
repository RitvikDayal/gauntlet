"""Run a test command at head and base; report only the failures the change introduced."""
import os
import re
import subprocess
import time

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")

# One pattern per runner; each captures a failing test id.
FAILURE_PATTERNS = [
    re.compile(r"^(?:FAILED|ERROR) ([^\s(]\S*)", re.M),           # pytest summary (not unittest's "FAILED (failures=1)")
    re.compile(r"^\s*● (?!Console)(.+?)\s*$", re.M),              # jest failure headers
    re.compile(r"^\s*(?:×|✗|❯) (\S.*?)(?:\s+\d+m?s)?\s*$", re.M),  # vitest / mocha style
    re.compile(r"^--- FAIL: (\S+)", re.M),                        # go test
    re.compile(r"^test (\S+) \.\.\. FAILED", re.M),               # cargo test
    re.compile(r"^rspec (\S+)", re.M),                            # rspec
    re.compile(r"^\[ERROR\]\s+(\S+?)(?:\(|\s+Time elapsed).*?(?:FAIL|ERROR)", re.M),  # maven surefire
    re.compile(r"^(?:FAIL|ERROR): (\w+ \([\w.]+\))", re.M),                            # python unittest
]
COUNT = re.compile(r"(\d+) (passed|failed|errors?|skipped|xfailed|xpassed|pending|todo)\b")


def parse(output):
    text = ANSI.sub("", output)
    failures = set()
    for pat in FAILURE_PATTERNS:
        failures.update(m.group(1).strip() for m in pat.finditer(text))
    counts = {}
    for n, kind in COUNT.findall(text):
        kind = "errors" if kind.startswith("error") else kind
        counts[kind] = max(counts.get(kind, 0), int(n))
    # python unittest: "Ran 4 tests" then "OK" or "FAILED (failures=1, errors=2)"
    m = re.search(r"^Ran (\d+) tests? in", text, re.M)
    if m:
        counts["ran"] = int(m.group(1))
        for kind, n in re.findall(r"(failures|errors|skipped)=(\d+)", text):
            counts["failed" if kind == "failures" else kind] = int(n)
    return failures, counts


def run(cmd, cwd, timeout=1800, log=None):
    start = time.time()
    try:
        r = subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True,
                           timeout=timeout, env={**os.environ, "CI": "1", "FORCE_COLOR": "0", "PYTHONDONTWRITEBYTECODE": "1"})
        out, code = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        out, code = out + f"\n[gauntlet] timed out after {timeout}s", 124
    if log:
        with open(log, "w") as fh:
            fh.write(out)
    failures, counts = parse(out)
    return {"cwd": cwd, "exit": code, "seconds": round(time.time() - start, 1),
            "failures": sorted(failures), "counts": counts, "log": log,
            "tail": "\n".join(ANSI.sub("", out).splitlines()[-25:])}


def ran(r):
    """False when the command itself never ran tests: not found, not executable, or no output we recognise."""
    return r["exit"] not in (126, 127) and (r["exit"] == 0 or bool(r.get("failures")) or bool(r.get("counts")))


def compare(head, base):
    """Classify the head run against the base run."""
    runs = [(name, r) for name, r in (("head", head), ("base", base)) if r is not None]
    broken = [name for name, r in runs if r["exit"] in (126, 127)]
    if not broken and not any(ran(r) for _, r in runs):
        broken = [name for name, _ in runs]  # nothing readable on any side
    if broken:
        return {"verdict": "did-not-run", "did_not_run": broken, "new_failures": [], "fixed": [], "still_failing": []}
    if base is None:
        verdict = "pass" if head["exit"] == 0 else "fail"
        return {"verdict": verdict, "new_failures": head["failures"], "fixed": [], "still_failing": []}
    h, b = set(head["failures"]), set(base["failures"])
    new, fixed, still = sorted(h - b), sorted(b - h), sorted(h & b)
    if new:
        verdict = "new-failures"
    elif head["exit"] != 0 and base["exit"] == 0:
        # The run broke but no test id was parsed: a build error, import error or an unknown runner.
        verdict = "head-broken-unparsed"
    elif head["exit"] != 0:
        verdict = "inherited-failures"
    else:
        verdict = "pass"
    return {"verdict": verdict, "new_failures": new, "fixed": fixed, "still_failing": still}


def gate(cmd, head_dir, base_dir=None, out_dir=None, timeout=1800, name="gate"):
    logs = {}
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        logs = {k: os.path.join(out_dir, f"{name}-{k}.log") for k in ("head", "base")}
    head = run(cmd, head_dir, timeout, logs.get("head"))
    base = run(cmd, base_dir, timeout, logs.get("base")) if base_dir else None
    return {"cmd": cmd, "head": head, "base": base, **compare(head, base)}
