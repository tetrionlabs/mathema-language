# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""The workflow steps that pipe a command into `tee` end with that
command's status. Each step's `run:` script is read out of the
workflow and run the way GitHub runs it for its `shell:` setting: no
setting is `bash -e {0}`, `shell: bash` is
`bash --noprofile --norc -eo pipefail {0}`. A stand-in `mathema` on
PATH writes the prepared inputs; the scripts under `.github/scripts`
are the real ones."""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "mathema-verify.yml"
GATE = ROOT / ".github" / "scripts" / "review_gate.py"

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")

EXPRESSIONS = {"github.base_ref": "main"}


def _change(key: str, **fields: list[str]) -> dict:
    change = {"key": key, "added": [], "removed": [], "flipped": [], "newly_falsified": []}
    change.update(fields)
    return change


def _report(*changes: dict) -> dict:
    summary = {
        "newly_falsified": sum(len(c["newly_falsified"]) for c in changes),
        "retired_dropped": sum(len(c.get("retired_dropped", [])) for c in changes),
        "removed": sum(len(c["removed"]) for c in changes),
    }
    return {"base": "origin/main", "summary": summary, "changes": list(changes)}


BLOCKING = {
    "removed": _report(_change("shop.text.slug", removed=["slug_is_ascii"])),
    "retired_dropped": _report(
        _change("shop.text.slug", retired_dropped=["slug_is_short: superseded"])),
    "newly_falsified": _report(
        _change("shop.text.slug", newly_falsified=["slug_is_ascii"])),
}
CLEAN = {
    "added": _report(_change("shop.text.slug", added=["slug_is_lower"])),
    "no change": _report(),
}


def _step(job: str, name: str) -> tuple[str, list[str]]:
    """The step's script and the command GitHub runs it with."""
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"][job]["steps"]
    (step,) = [s for s in steps if s.get("name") == name]
    shell = (step.get("shell")
             or workflow["jobs"][job].get("defaults", {}).get("run", {}).get("shell")
             or workflow.get("defaults", {}).get("run", {}).get("shell"))
    commands = {
        None: ["bash", "-e"],
        "bash": ["bash", "--noprofile", "--norc", "-eo", "pipefail"],
    }
    assert shell in commands, f"no reading of shell {shell!r}"

    def substitute(match: re.Match) -> str:
        expression = match.group(1).strip()
        assert expression in EXPRESSIONS, f"no value for ${{{{ {expression} }}}}"
        return EXPRESSIONS[expression]

    script = re.sub(r"\$\{\{(.*?)\}\}", substitute, step["run"])
    return script, commands[shell]


def _executable(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _run(job: str, name: str, work: Path, mathema: str) -> tuple[int, str]:
    """Run the step in `work` and return its status and summary file."""
    scripts = work / ".github" / "scripts"
    scripts.mkdir(parents=True)
    for script in (ROOT / ".github" / "scripts").glob("*.py"):
        (scripts / script.name).symlink_to(script)
    bin_dir = work / "bin"
    bin_dir.mkdir()
    _executable(bin_dir / "mathema", "#!/usr/bin/env bash\n" + mathema)
    _executable(bin_dir / "python", f'#!/usr/bin/env bash\nexec "{sys.executable}" "$@"\n')
    summary = work / "step_summary.md"
    summary.write_text("", encoding="utf-8")
    script, command = _step(job, name)
    script_file = work / "step.sh"
    script_file.write_text(script, encoding="utf-8")
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
           "GITHUB_STEP_SUMMARY": str(summary)}
    done = subprocess.run([*command, str(script_file)], cwd=work, env=env,
                          capture_output=True, text=True, timeout=120)
    return done.returncode, summary.read_text(encoding="utf-8")


def _review_step(tmp_path: Path, report: dict) -> tuple[int, str]:
    prepared = tmp_path / "prepared.json"
    prepared.write_text(json.dumps(report), encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    # writes the prepared report to the path after --output
    mathema = (
        'while [ $# -gt 0 ]; do\n'
        '  if [ "$1" = "--output" ]; then cp "' + str(prepared) + '" "$2"; exit 0; fi\n'
        '  shift\n'
        'done\n'
        'exit 2\n'
    )
    return _run("evidence", "the claim-level delta since the base", work, mathema)


def _gate_directly(tmp_path: Path, report: dict) -> int:
    review = tmp_path / "direct.json"
    review.write_text(json.dumps(report), encoding="utf-8")
    return subprocess.run([sys.executable, str(GATE), str(review)],
                          capture_output=True, text=True).returncode


@pytest.mark.parametrize("kind", sorted(BLOCKING))
def test_a_blocking_delta_blocks_the_gate_itself(tmp_path, kind):
    assert _gate_directly(tmp_path, BLOCKING[kind]) == 1


@pytest.mark.parametrize("kind", sorted(CLEAN))
def test_a_clean_delta_passes_the_gate_itself(tmp_path, kind):
    assert _gate_directly(tmp_path, CLEAN[kind]) == 0


@pytest.mark.parametrize("kind", sorted(BLOCKING))
def test_a_blocking_delta_fails_the_review_step(tmp_path, kind):
    status, summary = _review_step(tmp_path, BLOCKING[kind])
    assert status != 0
    assert "**Blocked**" in summary


@pytest.mark.parametrize("kind", sorted(CLEAN))
def test_a_clean_delta_passes_the_review_step(tmp_path, kind):
    status, summary = _review_step(tmp_path, CLEAN[kind])
    assert status == 0
    assert summary.startswith("### mathema evidence (against `origin/main`)")


def _score_step(tmp_path: Path, badge: dict | None) -> tuple[int, Path]:
    work = tmp_path / "work"
    (work / ".mathema" / "badges").mkdir(parents=True)
    if badge is not None:
        (work / ".mathema" / "badges" / "implementation.json").write_text(
            json.dumps(badge), encoding="utf-8")
    status, _ = _run("measure", "score", work, "exit 0\n")
    return status, work / "coverage.txt"


def test_a_missing_implementation_badge_fails_the_score_step(tmp_path):
    status, _ = _score_step(tmp_path, None)
    assert status != 0


def test_the_score_step_writes_the_implementation_score(tmp_path):
    status, coverage = _score_step(tmp_path, {"message": "87%"})
    assert status == 0
    assert coverage.read_text(encoding="utf-8") == "implementation coverage: 87%\n"
