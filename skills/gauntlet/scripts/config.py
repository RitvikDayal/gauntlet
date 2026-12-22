"""Config: built-in defaults < user config < repo config. TOML, read with stdlib tomllib."""
import copy
import os
import tomllib

EFFORTS = ("quick", "standard", "deep", "full")
MODES = ("solo", "multi", "auto", "off")
STAGES = ("approach", "review", "break", "ux", "slop", "verify")

DEFAULTS = {
    "review": {
        "effort": "ask",          # ask | quick | standard | deep | full
        "post": "local",          # local | pending-review
        "nits_on_others": False,
        "max_findings": 15,
    },
    "agents": {
        # solo: the main agent runs the stage, then attacks its own result.
        # multi: fresh subagents with no access to your conclusions.
        # auto: multi when subagents exist and (effort is deep/full or the diff has 400+ changed lines).
        "approach": "auto", "review": "auto", "break": "auto",
        "ux": "solo", "slop": "solo", "verify": "auto",
        "max_seats": 4,
        "external": ["codex", "coderabbit", "gemini"],
    },
    "bots": {"defer": []},
    "commands": {"test": "", "integration": "", "e2e": "", "coverage": "", "coverage_report": "",
                 "build": "", "lint": "", "typecheck": "", "dev_server": "", "dev_url": ""},
    "guidelines": {"files": ["CONTRIBUTING.md", "AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md",
                             "docs/CONTRIBUTING.md", "STYLE.md"]},
    "browser": {"prefer": ["claude-in-chrome", "playwright-mcp", "chrome-devtools-mcp", "playwright-cli"],
                "viewports": ["1440x900", "390x844"]},
}


def user_dir():
    if os.environ.get("GAUNTLET_HOME"):
        return os.environ["GAUNTLET_HOME"]
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "gauntlet")


def _merge(into, src, path=""):
    warnings = []
    for k, v in src.items():
        if k not in into:
            warnings.append(f"unknown key {path}{k}")
            into[k] = v
        elif isinstance(v, dict) and isinstance(into[k], dict):
            warnings += _merge(into[k], v, f"{path}{k}.")
        else:
            into[k] = v
    return warnings


def load(repo="."):
    cfg, sources, warnings = copy.deepcopy(DEFAULTS), [], []
    for path in (os.path.join(user_dir(), "config.toml"), os.path.join(repo, ".gauntlet.toml")):
        if os.path.isfile(path):
            with open(path, "rb") as fh:
                warnings += _merge(cfg, tomllib.load(fh))
            sources.append(path)
    if cfg["review"]["effort"] not in ("ask", *EFFORTS):
        warnings.append(f"review.effort must be ask or one of {EFFORTS}")
    for stage in STAGES:
        if cfg["agents"].get(stage) not in MODES:
            warnings.append(f"agents.{stage} must be one of {MODES}")
    if cfg["review"]["post"] not in ("local", "pending-review"):
        warnings.append("review.post must be local or pending-review")
    return {"config": cfg, "sources": sources, "warnings": warnings}
