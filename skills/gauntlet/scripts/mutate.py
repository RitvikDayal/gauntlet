"""Mutation check: break one line on purpose, run the tests, restore the file.

A guard or fix whose mutation leaves every test green is unverified.
"""
import os
import re
import subprocess

# Longest tokens first so ">=" is not read as ">".
SWAPS = [("===", "!=="), ("!==", "==="), ("==", "!="), ("!=", "=="), (">=", "<"), ("<=", ">"),
         (" and ", " or "), (" or ", " and "), ("&&", "||"), ("||", "&&"),
         ("True", "False"), ("False", "True"), ("true", "false"), ("false", "true"),
         (">", "<="), ("<", ">=")]


BOUNDARY = [(">=", ">"), ("<=", "<"), (">", ">="), ("<", "<=")]
COMPILE_ERROR = re.compile(r"SyntaxError|IndentationError|error TS\d+|ParseError|syntax error|cannot find symbol|"
                           r"expected expression|compilation failed|error\[E\d+\]|undefined: \w+")


def _find(line, old):
    """First index of old, skipping arrows (=>, ->, <-) when old is a bare < or >."""
    i = line.find(old)
    while i != -1 and old in "<>":
        prev, nxt = line[i - 1:i], line[i + 1:i + 2]
        if prev not in ("=", "-") and nxt not in ("=", "-"):
            break
        i = line.find(old, i + 1)
    return i


def _swap(line, pairs):
    best = None
    for old, new in pairs:
        i = _find(line, old)
        if i != -1 and (best is None or i < best[0] or (i == best[0] and len(old) > len(best[1]))):
            best = (i, old, new)
    return best


def boundary(line):
    """Off-by-one: >= <-> >, <= <-> <."""
    best = _swap(line, BOUNDARY)
    if best is None:
        raise ValueError("no comparison on this line")
    i, old, new = best
    return line[:i] + new + line[i + len(old):]


def negate(line):
    best = _swap(line, SWAPS)
    if best is None:
        m = re.search(r"\b(if|while|elif)\s+", line)
        if not m:
            raise ValueError("no operator or condition to negate on this line")
        return line[:m.end()] + "not " + line[m.end():]
    i, old, new = best
    return line[:i] + new + line[i + len(old):]


def mutate(path, line_no, op, cmd, cwd, replacement=None, timeout=1800):
    with open(path, "rb") as fh:
        original = fh.read()
    lines = original.decode().splitlines(keepends=True)
    if not 1 <= line_no <= len(lines):
        raise ValueError(f"{path} has {len(lines)} lines; asked for {line_no}")
    target = lines[line_no - 1]
    eol = target[len(target.rstrip("\r\n")):]
    body = target.rstrip("\r\n")
    if op == "negate":
        mutated = negate(body) + eol
    elif op == "boundary":
        mutated = boundary(body) + eol
    elif op == "delete":
        mutated = ""
    elif op == "replace":
        if replacement is None:
            raise ValueError("replace needs --with")
        mutated = replacement + eol
    else:
        raise ValueError(f"unknown op {op}")
    lines[line_no - 1] = mutated
    source = "".join(lines)
    result = None
    try:
        if path.endswith(".py"):
            try:
                compile(source, path, "exec")
            except SyntaxError as e:
                result, code, out = "invalid", None, f"mutation does not compile: {e}"
        if result is None:
            with open(path, "w") as fh:
                fh.write(source)
            try:
                r = subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True, timeout=timeout,
                                   env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
                code, out = r.returncode, r.stdout + r.stderr
            except subprocess.TimeoutExpired:
                code, out = 124, "timed out"
            # A kill caused by a compile error says nothing about the tests.
            result = ("survived" if code == 0 else "did-not-run" if code in (126, 127)
                      else "invalid" if COMPILE_ERROR.search(out) else "killed")
    finally:
        with open(path, "wb") as fh:
            fh.write(original)
    with open(path, "rb") as fh:
        restored = fh.read() == original
    return {"file": path, "line": line_no, "op": op, "before": body, "after": mutated.rstrip("\r\n"),
            "result": result, "exit": code, "restored": restored,
            "tail": "\n".join(out.splitlines()[-15:])}
