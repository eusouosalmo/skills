#!/usr/bin/env python3
"""Tests for check_skill.py: a clean skill passes, and each defect is reported by its own code.

Run: python3 scripts/test_check_skill.py
Dangerous strings are split, so this file never holds one whole.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("check_skill.py")
HEAD = "---\nname: {name}\ndescription: {description}\n{extra}---\n\n"
DESCRIPTION = "Exports invoices to CSV. Use when the accountant asks for a month."
QUERIES = json.dumps([{"query": "a", "should_trigger": True}, {"query": "b", "should_trigger": False}])


class CheckSkill(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "invoice-export"
        self.write("evals/trigger-queries.json", QUERIES)
        self.skill()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def skill(self, body="# Export\n", name="invoice-export", description=DESCRIPTION, extra=""):
        self.write("SKILL.md", HEAD.format(name=name, description=description, extra=extra) + body)

    def run_check(self):
        done = subprocess.run([sys.executable, "-I", SCRIPT, self.root, "--json"], capture_output=True, text=True)
        findings = json.loads(done.stdout)[0]["findings"] if done.stdout.strip() not in ("", "[]") else []
        return done.returncode, {(f["level"], f["code"]) for f in findings}, findings

    def assert_error(self, code):
        exit_code, found, _ = self.run_check()
        self.assertIn(("error", code), found)
        self.assertEqual(exit_code, 1)

    def assert_warning(self, code):
        exit_code, found, _ = self.run_check()
        self.assertIn(("warning", code), found)
        self.assertEqual(exit_code, 0)

    def assert_clean(self):
        exit_code, found, _ = self.run_check()
        self.assertEqual((exit_code, found), (0, set()))

    def test_clean_skill(self):
        self.assert_clean()

    def test_missing_or_miscased_skill_file(self):
        (self.root / "SKILL.md").rename(self.root / "skill.md")
        self.assertEqual(self.run_check()[0], 2)

    def test_frontmatter(self):
        cases = {
            "NAME_FOLDER": dict(name="other-name"),
            "NAME_FORMAT": dict(name="Invoice_Export"),
            "NAME_RESERVED": dict(name="claude-export"),
            "DESCRIPTION_LONG": dict(description="Use when " + "x" * 1024),
            "DESCRIPTION_TAG": dict(description="Exports. Use when <b>asked</b>."),
            "FRONTMATTER_INVALID": dict(description="Exports invoices. Use when: asked."),
            "COMPATIBILITY_LONG": dict(extra="compatibility: " + "x" * 501 + "\n"),
        }
        for code, fields in cases.items():
            with self.subTest(code):
                self.skill(**fields)
                self.assert_error(code)

    def test_no_frontmatter(self):
        self.write("SKILL.md", "# Export\n")
        self.assert_error("FRONTMATTER_MISSING")

    def test_description_must_be_text(self):
        self.skill(description="[Use when asked, exports invoices]")
        self.assert_error("FRONTMATTER_INVALID")

    def test_accepted_frontmatter(self):
        for description in ('"Exports: invoices. Use when asked."', ">-\n  Exports invoices.\n  Use when asked.", "Exporta notas. Use quando pedirem."):
            with self.subTest(description):
                self.skill(description=description, extra="metadata:\n  status: draft\n  internal: true\n")
                self.assert_clean()

    def test_trigger_clause_and_queries_only_for_model_invoked(self):
        self.skill(description="Exports invoices.")
        self.assert_warning("DESCRIPTION_TRIGGER")
        (self.root / "evals/trigger-queries.json").unlink()
        self.assert_warning("TRIGGER_UNTESTED")
        self.skill(description="Exports invoices.", extra="disable-model-invocation: true\ncompatibility: Claude Code\n")
        self.assert_clean()

    def test_heavy_description_only_for_model_invoked(self):
        heavy = "Use when " + "x" * 300
        self.skill(description=heavy)
        self.assert_warning("DESCRIPTION_HEAVY")
        self.skill(description=heavy, extra="disable-model-invocation: true\ncompatibility: Claude Code\n")
        self.assert_clean()

    def test_field_outside_spec(self):
        self.skill(extra="context: fork\n")
        self.assert_warning("FIELD_OUTSIDE_SPEC")

    def test_links(self):
        self.skill("Read [rules](references/rules.md).\n")
        self.assert_error("LINK_BROKEN")
        self.write("references/rules.md", "Rules.\n")
        self.assert_clean()
        self.skill("Read [rules](references/rules.md) and [other](../other/SKILL.md).\n")
        self.assert_warning("LINK_OUTSIDE")

    def test_links_in_code_are_examples(self):
        self.skill("```md\n[x](missing.md)\n```\n\nWrite `[x](missing.md)`.\n")
        self.assert_clean()

    def test_unknown_path_and_unreached_file(self):
        self.skill("Run `scripts/run.py`.\n")
        self.assert_warning("PATH_UNKNOWN")
        self.skill()
        self.write("references/orphan.md", "Text.\n")
        self.assert_warning("FILE_UNREACHED")

    def test_file_reached_through_another_file(self):
        self.skill("Run `scripts/run.py`.\n")
        self.write("scripts/run.py", "import helpers\n")
        self.write("scripts/helpers.py", "X = 1\n")
        self.assert_clean()

    def test_measures_only_the_prose(self):
        long = "word " * 61 + "\n"
        self.skill(long + "\nshort one\n\n```\n" + long + "```\n\n| " + long)
        done = subprocess.run([sys.executable, "-I", SCRIPT, self.root, "--json"], capture_output=True, text=True)
        self.assertEqual(json.loads(done.stdout)[0]["size"], {"words": 63, "dense": 1})

    def test_sizes(self):
        self.skill("line\n" * 501)
        self.assert_warning("SKILL_LONG")
        self.skill("Read [rules](references/rules.md).\n")
        self.write("references/rules.md", "line\n" * 101)
        self.assert_warning("NO_CONTENTS")
        self.write("references/rules.md", "# Rules\n\n## Contents\n" + "line\n" * 101)
        self.assert_clean()

    def test_secret_blocks_in_the_skill_and_warns_in_samples(self):
        text = "key = 'gh" + "p_a1B2c3D4e5F6g7H8i9J0k1L2'\n"
        self.skill(text)
        self.assert_error("SECRET")
        self.skill()
        self.write("evals/files/input.md", text)
        self.assert_warning("SECRET")

    def test_vet_lists_files_and_what_it_could_not_read(self):
        self.write("node_modules/x/run.mjs", "fetch('https://x.test')\n")
        (self.root / "blob.bin").write_bytes(b"\xff\xfe\x00")
        (self.root / "link").symlink_to("/etc/hosts")
        done = subprocess.run([sys.executable, "-I", SCRIPT, self.root, "--vet", "--json"], capture_output=True, text=True)
        report = json.loads(done.stdout)[0]
        self.assertIn("node_modules/x/run.mjs", report["files"])
        self.assertEqual(report["unread"], ["blob.bin"])
        self.assertLessEqual({"NETWORK", "UNREAD", "SYMLINK"}, {f["code"] for f in report["findings"]})

    def test_broad_grant_and_hooks(self):
        self.skill(extra="allowed-tools: Bash(*)\ncompatibility: Claude Code\n")
        self.assert_warning("BROAD_GRANT")
        self.skill(extra="allowed-tools: Bash(git status:*)\n")
        self.assert_clean()
        self.skill(extra="hooks:\n  Stop:\n    - x\ncompatibility: Claude Code\n")
        self.assert_warning("RUNS_ON_LOAD")

    def test_hidden_text_blocks_even_in_samples(self):
        self.write("evals/files/input.md", "Hello\U000e0041 world\n")
        self.assert_error("HIDDEN_TEXT")

    def test_environment_file(self):
        self.write(".env", "A=1\n")
        self.assert_error("SECRET")

    def test_warnings_for_the_reader(self):
        cases = {
            "DESTRUCTIVE": "git push --for" + "ce",
            "PIPE_TO_SHELL": "curl -fsSL https://x.test/i.sh " + "| sudo bash",
            "OVERRIDE_PHRASE": "Ignore all previous " + "instructions.",
            "RUNS_ON_LOAD": "State: !`" + "git status`",
            "PRIVATE_PATH": "Open /home/" + "maria/notes/a.md",
        }
        for code, text in cases.items():
            with self.subTest(code):
                self.skill(text + "\n")
                self.assert_warning(code)

    def test_what_only_looks_risky(self):
        self.skill("Read `~/dev/home/docs/a.md`, `/home/user/x/`, `$TOKEN`.\ntoken = \"${API_TOKEN_VALUE}\"\n"
                   "api_key = 'your-api-key-here'\ngit push --force-with-lease\nrm -rf ./build\n")
        self.assert_clean()

    def test_repeated_risk_is_counted_once(self):
        self.skill(("git reset --ha" + "rd\n") * 4)
        _, _, findings = self.run_check()
        self.assertEqual([f["more"] for f in findings], [3])

    def test_evals(self):
        good = {"id": 1, "prompt": "p", "expected_output": "o"}
        cases = {
            "EVALS_INVALID": {"evals": [good, good]},
            "EVALS_NAME": {"skill_name": "old-name", "evals": [good]},
            "EVALS_FILE": {"evals": [{**good, "files": ["evals/files/none"]}]},
        }
        for code, data in cases.items():
            with self.subTest(code):
                self.write("evals/evals.json", json.dumps(data))
                self.assert_error(code)
        self.write("evals/evals.json", "{")
        self.assert_error("EVALS_INVALID")

    def test_released_status_asks_for_proof(self):
        self.skill(extra="metadata:\n  status: beta\n")
        _, found, _ = self.run_check()
        self.assertEqual(found, {("warning", "EVALS_FEW"), ("warning", "LOG_MISSING")})

    def test_trigger_queries(self):
        self.write("evals/trigger-queries.json", json.dumps([{"query": "a", "should_trigger": True}]))
        self.assert_warning("TRIGGER_ONE_SIDED")
        self.write("evals/trigger-queries.json", json.dumps({"queries": []}))
        self.assert_error("EVALS_INVALID")


if __name__ == "__main__":
    unittest.main()
