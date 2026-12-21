import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "skills", "gauntlet", "scripts")
CLI = os.path.join(SCRIPTS, "gauntlet.py")
sys.path.insert(0, SCRIPTS)

import diffcov  # noqa: E402
import gate  # noqa: E402
import gitdiff  # noqa: E402
import mutate  # noqa: E402
import slop  # noqa: E402


def sh(cmd, cwd):
    subprocess.run(cmd, cwd=cwd, shell=True, check=True, capture_output=True)


def write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(textwrap.dedent(text))


def cli(*args, cwd=None, env=None):
    r = subprocess.run([sys.executable, CLI, *args], cwd=cwd, capture_output=True, text=True,
                       env={**os.environ, **(env or {})})
    if r.returncode != 0:
        raise AssertionError(f"gauntlet {args[0]} exited {r.returncode}: {r.stderr}")
    return json.loads(r.stdout)


class Repo(unittest.TestCase):
    """A two-commit repo: base on main, a change on branch pr."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        sh("git init -q -b main && git config user.email t@t && git config user.name t && git config commit.gpgsign false", self.root)
        write(self.root, "calc.py", """\
            def discount(total):
                if total > 100:
                    return total * 0.9
                return total
            """)
        write(self.root, "test_calc.py", """\
            import unittest
            from calc import discount

            class T(unittest.TestCase):
                def test_big(self):
                    self.assertEqual(discount(200), 180)

                def test_small(self):
                    self.assertEqual(discount(50), 50)
            """)
        sh("git add -A && git commit -qm base", self.root)
        sh("git checkout -qb pr", self.root)
        write(self.root, "calc.py", """\
            def discount(total):
                # Check if the total is big enough
                if total >= 100:
                    return total * 0.9
                return total


            def shipping(total):
                try:
                    return 0 if total > 50 else 5
                except Exception:
                    pass
            """)
        sh("git add -A && git commit -qm change", self.root)

    def tearDown(self):
        self.tmp.cleanup()


class DiffTests(Repo):
    def test_added_and_hunk_lines(self):
        files = gitdiff.diff("main", "pr", cwd=self.root)
        self.assertEqual(set(files), {"calc.py"})
        added = files["calc.py"]["added"]
        self.assertEqual(added[3].strip(), "if total >= 100:")
        self.assertNotIn(1, added)                   # unchanged def line
        self.assertIn(1, files["calc.py"]["hunk"])   # but shown as context

    def test_anchor_reports_nearest_line_outside_diff(self):
        sh("git checkout -q main", self.root)
        write(self.root, "long.py", "".join(f"x{i} = {i}\n" for i in range(40)))
        sh("git add -A && git commit -qm long && git checkout -q pr && git merge -q main -m m", self.root)
        write(self.root, "long.py", "".join(f"x{i} = {i if i != 30 else 99}\n" for i in range(40)))
        out = cli("anchor", "--repo", self.root, "--base", "pr", "long.py:31", "long.py:5")
        self.assertTrue(out[0]["in_diff"] and out[0]["added"])
        self.assertFalse(out[1]["in_diff"])
        self.assertEqual(out[1]["nearest"], 28)      # first context line of the hunk


class GateTests(Repo):
    def test_new_failure_is_attributed_to_the_change(self):
        with tempfile.TemporaryDirectory() as wt:
            out = cli("worktrees", "--repo", self.root, "--base", "main", "--head", "pr", "--into", wt)
            res = cli("gate", "--cmd", f"{sys.executable} -m pytest -q -rfE -p no:cacheprovider",
                      "--head-dir", out["head"], "--base-dir", out["base"])
            write(out["head"], "scratch_gauntlet_breaking_test.py", "x = 1\n")
            r = subprocess.run([sys.executable, CLI, "worktrees", "--repo", self.root, "--base", "main",
                                "--head", "main", "--into", wt], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)          # head moved: refuse to reuse the stale checkout
            self.assertIn("run with --clean first", r.stderr)
            seat = cli("worktrees", "--repo", self.root, "--base", "main", "--head", "pr", "--into", wt,
                       "--seat", "breaker")["seats"]["breaker"]
            write(seat["head"], "b_gauntlet_breaking_test.py", "y = 2\n")
            self.assertFalse(os.path.exists(os.path.join(out["head"], "b_gauntlet_breaking_test.py")))
            cleaned = cli("worktrees", "--repo", self.root, "--into", wt, "--clean")
        self.assertEqual(len(cleaned["removed"]), 4)
        self.assertEqual(cleaned["discarded_changes"], {"head": ["?? scratch_gauntlet_breaking_test.py"],
                                                        "seats/breaker/head": ["?? b_gauntlet_breaking_test.py"]})
        self.assertNotIn(wt, subprocess.run(["git", "worktree", "list"], cwd=self.root, capture_output=True,
                                            text=True).stdout)
        # discount(100) is unchanged by existing tests, so both pass: the gate must say so.
        self.assertEqual(res["verdict"], "pass", res["head"]["tail"])
        self.assertEqual(res["base"]["counts"].get("passed"), 2)

    def test_compare_classifies_runs(self):
        head = {"exit": 1, "failures": ["t::a", "t::b"]}
        base = {"exit": 1, "failures": ["t::b", "t::c"]}
        res = gate.compare(head, base)
        self.assertEqual((res["verdict"], res["new_failures"], res["fixed"]), ("new-failures", ["t::a"], ["t::c"]))
        self.assertEqual(gate.compare({"exit": 2, "failures": []}, {"exit": 0, "failures": []})["verdict"],
                         "head-broken-unparsed")
        self.assertEqual(gate.compare({"exit": 1, "failures": ["x"]}, {"exit": 1, "failures": ["x"]})["verdict"],
                         "inherited-failures")
        # Command not found on both sides must never read as "already broken at base".
        nf = {"exit": 127, "failures": [], "counts": {}}
        self.assertEqual(gate.compare(nf, dict(nf))["verdict"], "did-not-run")
        self.assertEqual(gate.compare({"exit": 127, "failures": [], "counts": {}}, {"exit": 0, "failures": [], "counts": {}})
                         ["did_not_run"], ["head"])
        self.assertEqual(gate.compare({"exit": 1, "failures": [], "counts": {}}, {"exit": 1, "failures": [], "counts": {}})
                         ["did_not_run"], ["head", "base"])

    def test_parses_common_runners(self):
        samples = {
            "FAILED tests/test_a.py::test_x - AssertionError\n3 passed, 1 failed in 0.1s": "tests/test_a.py::test_x",
            "  ● cart › applies discount\n\nTests: 1 failed, 4 passed": "cart › applies discount",
            "--- FAIL: TestDiscount (0.00s)\nFAIL\tpkg\t0.1s": "TestDiscount",
            "test cart::tests::discount ... FAILED": "cart::tests::discount",
            "FAIL: test_big (test_calc.T.test_big)\n----\nRan 2 tests in 0.001s\n\nFAILED (failures=1)":
                "test_big (test_calc.T.test_big)",
        }
        for text, want in samples.items():
            failures, _ = gate.parse(text)
            self.assertIn(want, failures, text)
        self.assertEqual(gate.parse("\x1b[32m5 passed\x1b[0m in 1s")[1], {"passed": 5})
        self.assertEqual(gate.parse("Ran 3 tests in 0.1s\n\nFAILED (failures=1, errors=1)")[1],
                         {"ran": 3, "failed": 1, "errors": 1})

    def test_unittest_regression_is_named(self):
        with tempfile.TemporaryDirectory() as wt:
            out = cli("worktrees", "--repo", self.root, "--base", "main", "--head", "pr", "--into", wt)
            write(out["head"], "test_calc.py", open(os.path.join(out["base"], "test_calc.py")).read() +
                  "\n\nclass B(unittest.TestCase):\n    def test_boundary(self):\n        self.assertEqual(discount(100), 100)\n")
            res = cli("gate", "--cmd", f"{sys.executable} -m unittest -v", "--head-dir", out["head"], "--base-dir", out["base"])
            cli("worktrees", "--repo", self.root, "--into", wt, "--clean")
        self.assertEqual((res["verdict"], res["new_failures"]), ("new-failures", ["test_boundary (test_calc.B.test_boundary)"]))


class MutateTests(Repo):
    def test_killed_survived_and_restored(self):
        path = os.path.join(self.root, "calc.py")
        with open(path, "rb") as fh:
            before = fh.read()
        cmd = f"{sys.executable} -m unittest -q test_calc"
        killed = mutate.mutate(path, 4, "replace", cmd, self.root, replacement="        return total")
        negated = mutate.mutate(path, 3, "negate", cmd, self.root)
        self.assertEqual((killed["result"], negated["result"]), ("killed", "killed"))
        self.assertEqual(negated["after"], "    if total < 100:")
        self.assertTrue(killed["restored"] and negated["restored"])
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), before)
        boundary = mutate.mutate(path, 3, "replace", cmd, self.root, replacement="    if total > 100:")
        self.assertEqual(boundary["result"], "survived")  # the >= change has no test: exactly the finding we want

    def test_missing_runner_is_not_a_kill(self):
        res = mutate.mutate(os.path.join(self.root, "calc.py"), 4, "replace", "nosuchrunner_gauntlet", self.root,
                            replacement="        return total")
        self.assertEqual((res["result"], res["restored"]), ("did-not-run", True))

    def test_compile_breaking_mutation_is_invalid_not_killed(self):
        path = os.path.join(self.root, "calc.py")
        cmd = f"{sys.executable} -m unittest -q test_calc"
        res = mutate.mutate(path, 3, "delete", cmd, self.root)  # removes the if line, leaving a stray indent
        self.assertEqual(res["result"], "invalid")
        self.assertTrue(res["restored"])
        off_by_one = mutate.mutate(path, 3, "boundary", cmd, self.root)
        self.assertEqual((off_by_one["after"].strip(), off_by_one["result"]), ("if total > 100:", "survived"))

    def test_negate_picks_operator_not_arrow(self):
        self.assertEqual(mutate.negate("const f = (a) => a >= 3"), "const f = (a) => a < 3")
        self.assertEqual(mutate.negate("if a and b:"), "if a or b:")
        self.assertEqual(mutate.negate("    if ready:"), "    if not ready:")
        self.assertEqual(mutate.negate("x = a < b"), "x = a >= b")
        with self.assertRaises(ValueError):
            mutate.negate("return total")
        self.assertEqual(mutate.boundary("if (n < limit) {"), "if (n <= limit) {")
        self.assertEqual(mutate.boundary("const f = () => a >= b"), "const f = () => a > b")


class SlopTests(Repo):
    def test_flags_planted_slop(self):
        out = cli("slop", "--repo", self.root, "--base", "main", "--head", "pr")
        kinds = out["code"]["counts"]
        self.assertEqual(kinds.get("narrating_comment"), 1)
        self.assertEqual(kinds.get("swallowed_error"), 1)

    def test_multiline_swallow(self):
        res = slop.code_slop({"a.py": {1: "try:", 2: "    go()", 3: "except ValueError:", 4: "    pass"},
                              "b.ts": {1: "} catch (e) {", 2: "}"},
                              "c.py": {1: "except ValueError:", 2: "    log(e)"}})
        self.assertEqual(sorted((h["path"], h["line"]) for h in res["hits"]), [("a.py", 3), ("b.ts", 1)])

    def test_slop_command_handles_doc_changes(self):
        write(self.root, "README.md", "It's worth noting this.\n")
        sh("git add -A", self.root)
        out = cli("slop", "--repo", self.root, "--base", "pr")
        self.assertEqual([h["kind"] for h in out["docs"]["hits"]], ["hedge"])

    def test_clean_change_has_no_hits(self):
        added = {"app/cart.py": {1: "def total(items):", 2: "    return sum(i.price for i in items)"}}
        res = slop.code_slop(added)
        self.assertEqual(res["hits"], [])
        narr = slop.code_slop({"a.py": {1: "# Add the coupon to the list", 2: "# keeps retries bounded under load"}})
        self.assertEqual([h["line"] for h in narr["hits"]], [1])
        self.assertEqual(res["band"], "low")

    def test_test_smells_and_duplicates(self):
        test_file = {1: "def test_a():", 2: "    assert True", 3: "@pytest.mark.skip", 4: "def test_b():",
                     5: "    run()"}
        block = {i: f"    v{i % 10} = compute({i % 10})" for i in [*range(1, 6), *range(11, 16)]}
        res = slop.code_slop({"tests/test_x.py": test_file, "src/a.py": block})
        self.assertIn("tautological_test", res["counts"])
        self.assertIn("skipped_test", res["counts"])
        self.assertIn("duplicate_block", res["counts"])

    def test_weak_assertions(self):
        res = slop.code_slop({"test_cart.py": {1: "    self.assertTrue(cart.total())", 2: "    self.assertTrue(ok)",
                                               3: "    self.assertEqual(cart.total(), 9)"}})
        self.assertEqual(res["counts"], {"weak_assertion": 2})

    def test_assertion_free_tests(self):
        res = slop.code_slop({"src/cart.test.ts": {1: "it('adds', () => {", 2: "  add(1)", 3: "})"}})
        self.assertEqual(res["counts"], {"assertion_free_test": 1})

    def test_prose(self):
        res = slop.prose_slop("This PR leverages a robust approach.\nIt's worth noting that tests pass.")
        self.assertEqual({h["kind"] for h in res["hits"]}, {"ai_vocabulary", "hedge"})
        self.assertEqual(slop.prose_slop("Fix the off-by-one in discount.")["hits"], [])


class DiffCovTests(Repo):
    def test_lcov_and_coveragepy(self):
        lcov = os.path.join(self.root, "lcov.info")
        write(self.root, "lcov.info", "SF:/abs/repo/calc.py\nDA:3,1\nDA:4,1\nDA:9,0\nDA:10,0\nDA:11,0\nDA:12,0\nend_of_record\n")
        out = cli("diffcov", "--repo", self.root, "--base", "main", "--head", "pr", "--report", lcov)
        self.assertEqual(out["files"][0]["uncovered_lines"], [9, 10, 11, 12])
        self.assertEqual(out["percent"], 20.0)  # line 4 is unchanged, so 1 of 5 changed lines ran
        cov = diffcov.parse_coveragepy_json({"meta": {}, "files": {"calc.py": {"executed_lines": [3], "missing_lines": [4]}}})
        res = diffcov.diff_coverage({"calc.py": [3, 4, 5]}, cov)
        self.assertEqual((res["percent"], res["files"][0]["uncovered_lines"]), (50.0, [4]))

    def test_other_formats(self):
        go = diffcov.parse_goprofile("mode: set\nexample.com/m/cart.go:3.10,5.2 2 1\nexample.com/m/cart.go:7.1,8.2 1 0\n")
        self.assertEqual(diffcov.diff_coverage({"cart.go": [4, 7]}, go)["files"][0]["uncovered_lines"], [7])
        cob = diffcov.parse_cobertura('<coverage><sources><source>/r</source></sources><packages><package><classes>'
                                      '<class filename="a.py"><lines><line number="1" hits="0"/></lines></class>'
                                      '</classes></package></packages></coverage>')
        self.assertEqual(diffcov.diff_coverage({"a.py": [1]}, cob)["percent"], 0.0)
        ist = diffcov.parse_istanbul({"/r/src/a.ts": {"path": "/r/src/a.ts", "statementMap": {"0": {
            "start": {"line": 2}, "end": {"line": 2}}}, "s": {"0": 3}}})
        self.assertEqual(diffcov.diff_coverage({"src/a.ts": [2]}, ist)["percent"], 100.0)
        self.assertEqual(diffcov.diff_coverage({"src/new.py": [1], "tests/test_new.py": [1]}, {})
                         ["changed_files_not_in_report"], ["src/new.py"])
        with_tests = diffcov.parse_lcov("SF:a.py\nDA:1,1\nend_of_record\nSF:test_a.py\nDA:1,0\nend_of_record\n")
        self.assertEqual(diffcov.diff_coverage({"a.py": [1], "test_a.py": [1]}, with_tests)["percent"], 100.0)


class DetectTests(unittest.TestCase):
    def test_node_and_python_projects(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "web/package.json", json.dumps({"scripts": {"test": "vitest", "dev": "vite", "test:e2e": "playwright test"},
                                                        "dependencies": {"react": "18"}, "devDependencies": {"vitest": "1", "typescript": "5"}}))
            write(root, "web/pnpm-lock.yaml", "")
            write(root, "api/pyproject.toml", "[tool.pytest.ini_options]\n[project]\ndependencies=['pytest-cov']\n")
            write(root, "api/uv.lock", "")
            out = cli("detect", "--repo", root)
            projects = {p["dir"]: p for p in out["stack"]["projects"]}
            self.assertEqual(projects["web"]["commands"]["test"], "pnpm run test")
            self.assertEqual(projects["web"]["commands"]["e2e"], "pnpm run test:e2e")
            self.assertEqual(projects["web"]["commands"]["typecheck"], "npx tsc --noEmit")
            self.assertEqual(projects["api"]["commands"]["test"], "uv run python3 -m pytest -q -rfE")
            self.assertEqual(out["stack"]["frontend"], ["react"])

    def test_bare_python_repo_gets_a_test_command(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "test_cart.py", "import unittest\n")
            out = cli("detect", "--repo", root)
            self.assertEqual(out["stack"]["projects"][0]["kind"], "python")
            self.assertIn("python3 -m", out["stack"]["projects"][0]["commands"]["test"])

    def test_reports_diff_size(self):
        with tempfile.TemporaryDirectory() as root:
            sh("git init -q -b main && git config user.email t@t && git config user.name t && git config commit.gpgsign false", root)
            write(root, "a.py", "x = 1\n")
            sh("git add -A && git commit -qm base", root)
            write(root, "a.py", "x = 1\ny = 2\nz = 3\n")
            self.assertEqual(cli("detect", "--repo", root, "--base", "main")["added_lines"], 2)

    def test_classify(self):
        import detect
        groups = detect.classify(["src/components/Cart.tsx", "api/cart.py", "api/tests/test_cart.py",
                                  "db/migrations/001.sql", "README.md", "package.json"])
        self.assertEqual(groups["frontend"], ["src/components/Cart.tsx"])
        self.assertEqual(groups["backend"], ["api/cart.py"])
        self.assertEqual(groups["tests"], ["api/tests/test_cart.py"])
        self.assertEqual(groups["migrations"], ["db/migrations/001.sql"])


class LearnAndConfigTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.repo = tempfile.TemporaryDirectory()
        self.env = {"GAUNTLET_HOME": self.home.name}

    def tearDown(self):
        self.home.cleanup()
        self.repo.cleanup()

    def test_config_layers_and_validation(self):
        write(self.home.name, "config.toml", '[review]\neffort = "deep"\n')
        write(self.repo.name, ".gauntlet.toml", '[review]\neffort = "quick"\n[agents]\nreview = "sometimes"\n')
        out = cli("config", "--repo", self.repo.name, env=self.env)
        self.assertEqual(out["config"]["review"]["effort"], "quick")
        self.assertEqual(len(out["sources"]), 2)
        self.assertTrue(any("agents.review" in w for w in out["warnings"]))

    def test_lessons_runs_and_suggestions(self):
        for i in range(3):
            cli("learn", "add", f"rule {i}", "--tag", "tests", "--repo", self.repo.name, env=self.env)
        cli("learn", "add", "repo rule", "--scope", "repo", "--repo", self.repo.name, env=self.env)
        lessons = cli("learn", "list", "--repo", self.repo.name, env=self.env)
        self.assertEqual([l["scope"] for l in lessons], ["user"] * 3 + ["repo"])
        run_file = os.path.join(self.repo.name, "run.json")
        for i in range(5):  # 5 runs: the reviewer seat reaches the 5-decided-findings threshold
            write(self.repo.name, "run.json", json.dumps({
                "id": f"r{i}", "repo": "shop", "effort": "deep", "bots": ["coderabbitai[bot]"],
                "findings": [{"id": "f0", "seat": "lean"}, {"id": "f1", "seats": ["lean", "reviewer"]}]}))
            cli("learn", "record", "--file", run_file, env=self.env)
            for j in range(2):
                cli("learn", "outcome", "--run", f"r{i}", "--finding", f"f{j}", "--verdict", "dismissed", env=self.env)
        sugg = cli("learn", "suggest", "--repo-name", "shop", "--repo", self.repo.name, env=self.env)
        self.assertEqual({s["kind"] for s in sugg}, {"effort-default", "seat-precision", "defer-bot", "promote-lessons"})
        seats = sorted(s["change"] for s in sugg if s["kind"] == "seat-precision")
        self.assertEqual(seats, ["retune or drop the lean seat", "retune or drop the reviewer seat"])

    def test_no_suggestions_without_history(self):
        self.assertEqual(cli("learn", "suggest", "--repo", self.repo.name, env=self.env), [])


if __name__ == "__main__":
    unittest.main()
