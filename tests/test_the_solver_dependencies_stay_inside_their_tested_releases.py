# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""sympy and z3-solver are admitted only at the releases the test suite
has been run on: sympy 1.12 to 1.14, and z3-solver 4.12 to 5.4 through
the `smt` extra. The workflows install this package without its
dependencies, so every workflow line that installs either one states the
same bound, except the dependency canary, which installs the latest
release on purpose."""
import pathlib
import re

try:
    import tomllib
except ModuleNotFoundError:      # Python 3.10 predates tomllib
    import tomli as tomllib

import pytest
from packaging.requirements import Requirement

_ROOT = pathlib.Path(__file__).resolve().parent.parent

# (where the requirement is stated, package, admitted, excluded)
_BOUNDS = [
    ("dependencies", "sympy", ["1.12", "1.13.3", "1.14.0"],
     ["1.11.1", "1.15.0", "2.0"]),
    ("smt", "z3-solver", ["4.12.1.0", "5.4.1.0", "5.4.2.0"],
     ["4.11.2.0", "5.5.0.0", "6.0.0.0"]),
]


def _requirement(section: str, package: str) -> Requirement:
    with open(_ROOT / "pyproject.toml", "rb") as fh:
        project = tomllib.load(fh)["project"]
    specs = (project["dependencies"] if section == "dependencies"
             else project["optional-dependencies"][section])
    found = [Requirement(s) for s in specs
             if Requirement(s).name == package]
    assert len(found) == 1, (section, package, specs)
    return found[0]


@pytest.mark.parametrize("section, package, admitted, excluded", _BOUNDS)
def test_a_solver_dependency_admits_only_its_tested_releases(
        section, package, admitted, excluded):
    specifier = _requirement(section, package).specifier
    for version in admitted:
        assert specifier.contains(version), (package, version, specifier)
    for version in excluded:
        assert not specifier.contains(version), (package, version, specifier)


def _installs(package: str) -> list[tuple[str, str]]:
    """Every `pip install` argument naming `package` in a workflow, as
    (workflow file, argument without quotes)."""
    found = []
    for path in sorted((_ROOT / ".github" / "workflows").glob("*.yml")):
        if path.name == "dependency-canary.yml":
            continue
        for line in path.read_text().splitlines():
            if "pip install" not in line:
                continue
            for arg in re.findall(r'"[^"]*"|\S+', line):
                arg = arg.strip('"')
                if re.match(rf"{re.escape(package)}\b(?![-.\w])", arg):
                    found.append((path.name, arg))
    return found


@pytest.mark.parametrize("section, package", [(s, p) for s, p, _, _ in _BOUNDS])
def test_a_workflow_installs_a_solver_dependency_inside_its_bound(
        section, package):
    stated = _requirement(section, package).specifier
    for workflow, arg in _installs(package):
        assert Requirement(arg).specifier == stated, (workflow, arg, stated)
