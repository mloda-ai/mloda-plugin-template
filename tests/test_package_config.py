from __future__ import annotations

import re
import tomllib
from fnmatch import fnmatchcase
from importlib.metadata import metadata
from pathlib import Path
from typing import Any

from mloda.testing.import_isolation import assert_imports_with_base_deps, base_import_names
from packaging.specifiers import SpecifierSet  # pytest already depends on packaging.

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_pyproject() -> dict[str, Any]:
    return tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def _find_config() -> dict[str, list[str]]:
    setuptools = _load_pyproject()["tool"]["setuptools"]
    assert setuptools["include-package-data"] is False
    find: dict[str, list[str]] = setuptools["packages"]["find"]
    return find


def _package_name() -> str:
    # Derived from `include`, not spelled out, so it holds under any package name.
    return _find_config()["include"][0].rstrip("*")


def test_package_discovery_excludes_all_test_packages() -> None:
    find = _find_config()
    package_root = REPO_ROOT / _package_name()
    test_packages = [
        ".".join(d.relative_to(REPO_ROOT).parts)
        for d in package_root.glob("*/*/tests")
        if (d / "__init__.py").is_file()
    ]
    assert test_packages, f"no tests packages found under {package_root}; this test would pass vacuously"

    # setuptools filters discovered package names with fnmatchcase, where `*` spans dots too.
    for package in test_packages:
        assert any(fnmatchcase(package, pattern) for pattern in find["include"]), package
        assert any(fnmatchcase(package, pattern) for pattern in find["exclude"]), package


def test_every_module_imports_with_base_dependencies_only() -> None:
    # A module-level import of an extra-only package fails here. A module that needs an extra
    # (an optional backend) goes into exclude={f"{_package_name()}.<subpackage>"}.
    assert_imports_with_base_deps(_package_name(), base_import_names(_load_pyproject()["project"]["name"]))


def test_exclude_newer_package_pins_are_not_bare_dates() -> None:
    # CI runs in UTC, so only this test catches a bare-date pin that breaks `uv sync --locked` elsewhere.
    pins = _load_pyproject()["tool"]["uv"]["exclude-newer-package"]
    assert pins, "no exclude-newer-package pins found; this test would pass vacuously"
    for package, value in pins.items():
        assert not (isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)), (
            f"{package} = {value!r}: uv reads a bare date in local time; use YYYY-MM-DDT00:00:00Z"
        )


def test_lock_records_the_exclude_newer_package_pins() -> None:
    # `uv lock --check` accepts a lock whose cutoff is older than pyproject's; force the rewrite with
    # `uv lock --upgrade-package mloda-registry`.
    lock = tomllib.loads((REPO_ROOT / "uv.lock").read_text(encoding="utf-8"))
    assert lock["options"]["exclude-newer-package"] == _load_pyproject()["tool"]["uv"]["exclude-newer-package"]


def test_supported_pythons_match_ci_and_mloda() -> None:
    # A Python we allow but mloda rejects fails the install with an error that blames mloda; test.yml covers our range.
    # mypy is pinned to the requires-python floor so a local run on a newer Python still catches floor-only typing errors.
    pyproject = _load_pyproject()
    supported = SpecifierSet(pyproject["project"]["requires-python"])
    workflow = (REPO_ROOT / ".github" / "workflows" / "test.yml").read_text(encoding="utf-8")
    matrix = re.search(r"python-version: \[([^\]]+)\]", workflow)
    minors = sorted(int(minor) for minor in re.findall(r"\b3\.(\d+)\b", matrix.group(1))) if matrix else []
    assert minors, "no python-version matrix found in test.yml"
    assert minors == list(range(minors[0], minors[-1] + 1)), minors
    mypy_version, floor = pyproject["tool"]["mypy"].get("python_version"), f"3.{minors[0]}"
    assert mypy_version == floor, (mypy_version, floor)
    # No Requires-Python means any Python.
    runtime = {
        pkg: SpecifierSet(",".join(metadata(pkg).get_all("Requires-Python") or []))
        for pkg in ("mloda", "mloda-testing")
    }
    for minor in range(minors[0] - 1, minors[-1] + 2):
        version = f"3.{minor}"
        assert (version in supported) == (minors[0] <= minor <= minors[-1]), version
        for package, package_range in runtime.items():
            assert version not in supported or version in package_range, (package, version)
