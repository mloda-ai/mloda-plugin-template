"""The release workflows read the package name from the built wheel, so they must never spell it out.

bin/customize.sh does not rewrite .github/workflows/, so a hardcoded name would make a scaffolded plugin
smoke-test or link to the template's project instead of its own. Rename-safe: the package name is read
from pyproject.toml, never written here.
"""

import re
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = REPO_ROOT / ".github" / "workflows"
RELEASE_WORKFLOWS = ["release.yaml", "publish-pypi.yaml"]


def _package_names() -> list[str]:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dist_name: str = pyproject["project"]["name"]
    import_name: str = pyproject["tool"]["setuptools"]["packages"]["find"]["include"][0].rstrip("*")
    # Every spelling of the distribution name a workflow could use: as written, PEP 503 normalized, wheel file.
    normalized = re.sub(r"[-_.]+", "-", dist_name).lower()
    return sorted({dist_name, normalized, normalized.replace("-", "_"), import_name})


@pytest.mark.parametrize("workflow", RELEASE_WORKFLOWS)
def test_release_workflow_does_not_name_the_package(workflow: str) -> None:
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    for name in _package_names():
        assert not re.search(rf"\b{re.escape(name)}\b", text), f"{workflow} hardcodes the package name {name!r}"


@pytest.mark.parametrize("workflow", RELEASE_WORKFLOWS)
def test_release_workflow_uses_trusted_publishing(workflow: str) -> None:
    """Uploads go through OIDC Trusted Publishing; no long-lived PyPI token is read."""
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    assert "PYPI_API_TOKEN" not in text
    assert "twine upload" not in text
    assert "id-token: write" in text
