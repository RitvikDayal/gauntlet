"""Detect how to test a repo, what a change touches, and which reviewers are already around."""
import json
import os
import re
import shutil
import subprocess

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", "target", ".next", "__pycache__",
             ".tox", "vendor", ".gauntlet", "coverage"}
FRONTEND_EXT = {".tsx", ".jsx", ".vue", ".svelte", ".css", ".scss", ".sass", ".less", ".html", ".astro"}
FRONTEND_DIRS = re.compile(r"(^|/)(components|pages|app|views|screens|ui|frontend|web|client|public|styles)/")
FRONTEND_DEPS = ("react", "vue", "svelte", "@angular/core", "next", "nuxt", "solid-js", "preact", "astro", "lit")
KNOWN_BOTS = {
    "coderabbitai[bot]": "CodeRabbit", "copilot-pull-request-reviewer[bot]": "GitHub Copilot",
    "Copilot": "GitHub Copilot", "claude[bot]": "Claude", "greptile-apps[bot]": "Greptile",
    "sourcery-ai[bot]": "Sourcery", "deepsource-io[bot]": "DeepSource", "sonarqubecloud[bot]": "SonarCloud",
    "sonarcloud[bot]": "SonarCloud", "codecov[bot]": "Codecov", "ellipsis-dev[bot]": "Ellipsis",
    "qodo-merge-pro[bot]": "Qodo", "gemini-code-assist[bot]": "Gemini Code Assist",
    "cursor[bot]": "Cursor Bugbot", "graphite-app[bot]": "Graphite", "aikido-security[bot]": "Aikido",
    "snyk-bot": "Snyk", "github-advanced-security[bot]": "GitHub code scanning",
}
LOCAL_REVIEWERS = {"codex": "codex exec review --base <base>", "coderabbit": "coderabbit review --plain",
                   "gemini": "gemini -p", "cursor-agent": "cursor-agent -p"}


def _walk(root, depth=3):
    root = os.path.abspath(root)
    for dirpath, dirs, files in os.walk(root):
        rel = os.path.relpath(dirpath, root)
        level = 0 if rel == "." else rel.count(os.sep) + 1
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".") or d == ".github"]
        if level >= depth:
            dirs[:] = []
        for f in files:
            yield os.path.join(rel, f) if rel != "." else f


def _read(root, rel):
    try:
        with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def _node(root, rel):
    try:
        pkg = json.loads(_read(root, rel) or "{}")
    except json.JSONDecodeError:
        return None
    d = os.path.dirname(rel) or "."
    files = set(os.listdir(os.path.join(root, d)))
    pm = "pnpm" if "pnpm-lock.yaml" in files else "yarn" if "yarn.lock" in files else \
        "bun" if files & {"bun.lockb", "bun.lock"} else "npm"
    scripts = pkg.get("scripts", {})
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    run = lambda s: f"{pm} run {s}" if pm != "npm" or s not in ("test", "start") else f"npm {s}"
    out = {"dir": d, "kind": "node", "package_manager": pm, "commands": {}}
    c = out["commands"]
    if "test" in scripts:
        c["test"] = run("test")
    for name in ("test:unit", "test:integration", "test:e2e", "e2e", "lint", "typecheck", "type-check", "build", "dev", "start"):
        if name in scripts:
            key = {"test:unit": "test", "test:integration": "integration", "test:e2e": "e2e",
                   "type-check": "typecheck", "start": "dev_server", "dev": "dev_server"}.get(name, name)
            c.setdefault(key, run(name))
    if "typecheck" not in c and "typescript" in deps:
        c["typecheck"] = "npx tsc --noEmit"
    if "e2e" not in c and "@playwright/test" in deps:
        c["e2e"] = "npx playwright test"
    if "e2e" not in c and "cypress" in deps:
        c["e2e"] = "npx cypress run"
    if "vitest" in deps:
        c["coverage"] = "npx vitest run --coverage --coverage.reporter=lcov"
    elif "jest" in deps or "jest" in json.dumps(scripts):
        c["coverage"] = "npx jest --coverage --coverageReporters=lcov"
    out["frontend"] = next((dep for dep in FRONTEND_DEPS if dep in deps), None)
    return out


def _python(root, rel):
    d = os.path.dirname(rel) or "."
    files = set(os.listdir(os.path.join(root, d)))
    text = "".join(_read(root, os.path.join(d, f)) for f in
                   ("pyproject.toml", "setup.cfg", "requirements.txt", "requirements-dev.txt", "tox.ini", "pytest.ini")
                   if f in files)
    prefix = "uv run " if "uv.lock" in files else "poetry run " if "poetry.lock" in files else \
        "pdm run " if "pdm.lock" in files else ""
    c = {}
    if "pytest" in text or "pytest.ini" in files or "conftest.py" in files or os.path.isdir(os.path.join(root, d, "tests")):
        c["test"] = f"{prefix}python3 -m pytest -q -rfE"
        c["coverage"] = (f"{prefix}python3 -m pytest -q --cov --cov-report=json:coverage.json" if "pytest-cov" in text
                         else f"{prefix}python3 -m coverage run -m pytest -q && {prefix}python3 -m coverage json -o coverage.json")
    else:
        c["test"] = f"{prefix}python3 -m unittest discover -v"
        c["coverage"] = f"{prefix}python3 -m coverage run -m unittest discover && {prefix}python3 -m coverage json -o coverage.json"
    if "mypy" in text:
        c["typecheck"] = f"{prefix}mypy ."
    if "ruff" in text:
        c["lint"] = f"{prefix}ruff check ."
    return {"dir": d, "kind": "python", "commands": c}


def stack(root="."):
    projects, ci, integration_hints, python_tests = [], [], [], False
    for rel in _walk(root):
        base = os.path.basename(rel)
        python_tests = python_tests or bool(re.match(r"(test_.+|.+_test)\.py$", base))
        if base == "package.json":
            p = _node(root, rel)
            if p:
                projects.append(p)
        elif base in ("pyproject.toml", "setup.py") and not any(p["dir"] == (os.path.dirname(rel) or ".")
                                                               and p["kind"] == "python" for p in projects):
            projects.append(_python(root, rel))
        elif base == "go.mod":
            d = os.path.dirname(rel) or "."
            projects.append({"dir": d, "kind": "go", "commands": {
                "test": "go test ./...", "coverage": "go test -coverprofile=cover.out ./...", "build": "go build ./...",
                "lint": "go vet ./..."}})
        elif base == "Cargo.toml":
            projects.append({"dir": os.path.dirname(rel) or ".", "kind": "rust", "commands": {
                "test": "cargo test", "build": "cargo build", "lint": "cargo clippy",
                "coverage": "cargo llvm-cov --lcov --output-path lcov.info"}})
        elif base in ("pom.xml", "build.gradle", "build.gradle.kts"):
            tool = "mvn -q test" if base == "pom.xml" else "./gradlew test"
            projects.append({"dir": os.path.dirname(rel) or ".", "kind": "jvm", "commands": {"test": tool}})
        elif base == "Gemfile":
            projects.append({"dir": os.path.dirname(rel) or ".", "kind": "ruby",
                             "commands": {"test": "bundle exec rspec" if "rspec" in _read(root, rel) else "bundle exec rake test"}})
        elif base == "Makefile":
            targets = set(re.findall(r"^([\w-]+):", _read(root, rel), re.M))
            mk = {t: f"make {t}" for t in ("test", "integration", "e2e", "lint", "build") if t in targets}
            if mk:
                projects.append({"dir": os.path.dirname(rel) or ".", "kind": "make", "commands": mk})
        if rel.startswith(".github/workflows/") or base in (".gitlab-ci.yml", "Jenkinsfile", ".circleci"):
            ci.append(rel)
        if base in ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"):
            integration_hints.append(rel)
        if re.search(r"(^|/)(integration|e2e|functional)(_tests?|-tests?)?/", rel):
            integration_hints.append(os.path.dirname(rel))
    if not any(p["kind"] in ("python", "make") for p in projects) and python_tests:
        # Bare Python repo: test files but no manifest.
        runner = "-m pytest -q -rfE" if shutil.which("pytest") else "-m unittest discover -v"
        projects.append({"dir": ".", "kind": "python", "commands": {
            "test": f"python3 {runner}",
            "coverage": f"python3 -m coverage run {runner} && python3 -m coverage json -o coverage.json"}})
    return {"projects": projects, "ci": sorted(set(ci)), "integration_hints": sorted(set(integration_hints))[:20],
            "frontend": sorted({p["frontend"] for p in projects if p.get("frontend")})}


def classify(paths):
    groups = {"frontend": [], "backend": [], "tests": [], "migrations": [], "deps": [], "ci": [], "docs": [], "config": []}
    for p in paths:
        ext = os.path.splitext(p)[1].lower()
        base = os.path.basename(p)
        if re.search(r"(^|/)(tests?|__tests__|spec|e2e)/|(_test|\.test|\.spec|_spec)\.\w+$|(^|/)test_", p):
            groups["tests"].append(p)
        elif re.search(r"(^|/)(migrations?|alembic|db/migrate)/", p) or ext == ".sql":
            groups["migrations"].append(p)
        elif base in ("package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock", "uv.lock",
                      "requirements.txt", "go.mod", "go.sum", "Cargo.toml", "Cargo.lock", "Gemfile.lock", "pyproject.toml"):
            groups["deps"].append(p)
        elif p.startswith(".github/") or base in (".gitlab-ci.yml", "Jenkinsfile", "Dockerfile"):
            groups["ci"].append(p)
        elif ext in (".md", ".rst", ".txt", ".adoc"):
            groups["docs"].append(p)
        elif ext in FRONTEND_EXT or (ext in (".ts", ".js") and FRONTEND_DIRS.search(p)):
            groups["frontend"].append(p)
        elif ext in (".yml", ".yaml", ".toml", ".ini", ".json", ".env", ".cfg"):
            groups["config"].append(p)
        else:
            groups["backend"].append(p)
    return {k: v for k, v in groups.items() if v}


def _gh(args, cwd):
    if not shutil.which("gh"):
        return None
    r = subprocess.run(["gh", *args], cwd=cwd, capture_output=True, text=True, timeout=60)
    return r.stdout if r.returncode == 0 else None


def reviewers(pr=None, cwd="."):
    local = {name: hint for name, hint in LOCAL_REVIEWERS.items() if shutil.which(name)}
    out = {"local_cli": local, "pr_bots": {}, "pr_humans": [], "checks": []}
    if not pr:
        return out
    raw = _gh(["pr", "view", str(pr), "--json", "comments,reviews,statusCheckRollup"], cwd)
    if raw is None:
        out["error"] = "gh unavailable, not authenticated, or PR not found"
        return out
    data = json.loads(raw)
    authors = [c.get("author", {}).get("login", "") for c in data.get("comments", [])] + \
              [r.get("author", {}).get("login", "") for r in data.get("reviews", [])]
    inline = _gh(["api", f"repos/{{owner}}/{{repo}}/pulls/{pr}/comments", "--paginate", "--jq", ".[].user.login"], cwd)
    if inline:
        authors += inline.split()
    for login in authors:
        name = KNOWN_BOTS.get(login) or (login if login.endswith("[bot]") else None)
        if name:
            out["pr_bots"][login] = out["pr_bots"].get(login, 0) + 1
        elif login and login not in out["pr_humans"]:
            out["pr_humans"].append(login)
    for c in data.get("statusCheckRollup", []):
        out["checks"].append({"name": c.get("name") or c.get("context"),
                              "state": c.get("conclusion") or c.get("state") or c.get("status")})
    return out
