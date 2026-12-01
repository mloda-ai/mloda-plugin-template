"""End-to-end tests for the template customization script."""

from __future__ import annotations

import configparser
import json
import keyword
import os
import shlex
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
# Bare "bash" on Windows finds the System32 WSL launcher first; use Git Bash from PATH (run pytest from Git Bash).
_BASH = shutil.which("bash") or "bash"
ISSUE_TEMPLATE = Path(".github/ISSUE_TEMPLATE/issue.yml")
# True/False/None are capitalized and already fail the lowercase check.
_HARD_KEYWORDS = [k for k in keyword.kwlist if k.islower()]

# A minimal stand-in for .github/ISSUE_TEMPLATE/issue.yml, not a copy of the
# real file. The CI "scaffold" job runs bin/customize.sh for real against a
# full copy of this repo before running the test suite against the result,
# so by the time these tests run, REPO_ROOT's own issue template may already
# have had its 'placeholder/' paths rewritten. A fixture copied from
# REPO_ROOT at test time would silently stop exercising the rewrite in that
# case; a fixed fixture always contains 'placeholder/' to rewrite.
_ISSUE_TEMPLATE_FIXTURE = """\
name: Issue
body:
  - type: textarea
    id: pointers
    attributes:
      label: Code pointers (optional)
      placeholder: e.g. placeholder/feature_groups/my_plugin/my_feature_group.py:42
  - type: textarea
    id: dod
    attributes:
      label: Definition of done (optional)
      placeholder: Behavior, tests, docs.
  - type: input
    id: environment
    attributes:
      label: Environment (optional, bugs only)
      placeholder: Python 3.12, Linux, mloda 0.10.0
  - type: textarea
    id: summary
    attributes:
      label: Summary
      placeholder: One-sentence description.
  - type: textarea
    id: details
    attributes:
      label: Reproduction or motivation
      placeholder: Steps to reproduce.
"""


def _make_scaffold(tmp_path: Path, extra_pyproject: str = "") -> Path:
    root = tmp_path / "scaffold"
    (root / "bin").mkdir(parents=True)
    (root / "placeholder").mkdir()
    (root / "placeholder" / "module.py").write_text(
        "from placeholder.feature_groups import manifest\n", encoding="utf-8"
    )
    shutil.copy2(REPO_ROOT / "bin" / "customize.sh", root / "bin" / "customize.sh")
    shutil.copy2(REPO_ROOT / "pyproject.toml", root / "pyproject.toml")
    shutil.copy2(REPO_ROOT / ".releaserc.yaml", root / ".releaserc.yaml")
    (root / ISSUE_TEMPLATE).parent.mkdir(parents=True)
    (root / ISSUE_TEMPLATE).write_text(_ISSUE_TEMPLATE_FIXTURE, encoding="utf-8")
    if extra_pyproject:
        pyproject = root / "pyproject.toml"
        pyproject.write_text(
            pyproject.read_text(encoding="utf-8") + extra_pyproject,
            encoding="utf-8",
        )
    return root


def _line_starting_with(path: Path, prefix: str) -> str:
    """The single line of ``path`` starting with ``prefix``, stripped."""
    matches = [line.rstrip() for line in path.read_text(encoding="utf-8").splitlines() if line.startswith(prefix)]
    assert len(matches) == 1, f"expected exactly one {prefix!r} line in {path.name}, got {matches}"
    return matches[0]


def _project_table(root: Path) -> dict[str, Any]:
    project: dict[str, Any] = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    return project


def _read_template() -> str:
    """The fixture issue form content installed by ``_make_scaffold``."""
    return _ISSUE_TEMPLATE_FIXTURE


def _git_bash_quote(arg: str) -> str:
    # Git Bash re-parses a Windows command line and honors \\ and \" only inside quotes (not in a value starting X:).
    return '"' + arg.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _run_customize(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    script_args = ["bin/customize.sh", *args]
    command: str | list[str] = [_BASH, *script_args]
    if os.name == "nt":
        # list2cmdline quotes only args with whitespace, so an unquoted a"b would reach the script as a\b.
        command = " ".join([subprocess.list2cmdline([_BASH]), *map(_git_bash_quote, script_args)])
    return subprocess.run(
        command,
        cwd=root,
        capture_output=True,
        check=False,
        text=True,
    )


@pytest.mark.parametrize("path", ["bin/customize.sh", "pyproject.toml", ".releaserc.yaml"])
def test_files_customize_reads_are_checked_out_with_lf(path: str) -> None:
    """A CRLF checkout (Windows autocrlf) breaks bash and the line-anchored sed rewrites."""
    result = subprocess.run(
        ["git", "check-attr", "eol", "--", path],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
        text=True,
    )

    assert result.stdout.strip() == f"{path}: eol: lf"
    assert b"\r" not in (REPO_ROOT / path).read_bytes(), (
        f"{path} has CRLF line endings; re-checkout with `git rm --cached -r .` then `git reset --hard`"
    )


def test_optional_fields_can_be_left_for_manual_editing(tmp_path: Path) -> None:
    """Omitting optional flags does not make the scaffold command fail."""
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "acme")

    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / "acme").is_dir()


def _assert_rejected(result: subprocess.CompletedProcess[str], root: Path, fragment: str) -> None:
    """A rejected run exits 2, explains itself, and leaves the tree untouched."""
    assert result.returncode == 2, result.stdout + result.stderr
    assert fragment in result.stdout + result.stderr
    assert (root / "placeholder").is_dir(), "a rejected run must not half-rename the scaffold"


def test_no_arguments_prints_usage(tmp_path: Path) -> None:
    root = _make_scaffold(tmp_path)

    result = _run_customize(root)

    _assert_rejected(result, root, "Usage: bin/customize.sh <package-name>")


def test_help_exits_zero_without_touching_the_tree(tmp_path: Path) -> None:
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "--help")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "Usage: bin/customize.sh <package-name>" in result.stdout
    assert (root / "placeholder").is_dir()


def test_missing_package_name_is_rejected(tmp_path: Path) -> None:
    """Options without a positional package name do not reach the rename."""
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "--author", "Your Name")

    _assert_rejected(result, root, "<package-name> is required")


def test_placeholder_as_package_name_is_rejected(tmp_path: Path) -> None:
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "placeholder")

    _assert_rejected(result, root, "package name cannot be 'placeholder'")


@pytest.mark.parametrize("reserved", ["mloda", "mloda_plugins"])
def test_reserved_namespace_names_are_rejected(tmp_path: Path, reserved: str) -> None:
    """The safety-critical guard: shipping mloda/__init__.py breaks the namespace.

    See tests/test_reserved_namespace.py for why these two names matter.
    """
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, reserved)

    _assert_rejected(result, root, f"package name '{reserved}' is reserved by the mloda namespace")


@pytest.mark.parametrize("existing", ["bin", "docs"])
def test_package_name_colliding_with_an_existing_path_is_rejected(tmp_path: Path, existing: str) -> None:
    """A name that already exists must fail fast rather than nest placeholder/ inside it.

    The rename is a plain ``mv placeholder "$PACKAGE"``, and mv moves the source
    *into* an existing destination directory instead of erroring. Without this
    guard, ``customize.sh docs`` produced ``docs/placeholder/`` while every path
    the script rewrote pointed at ``docs/``.
    """
    root = _make_scaffold(tmp_path)
    (root / existing).mkdir(exist_ok=True)

    result = _run_customize(root, existing)

    _assert_rejected(result, root, f"'{existing}' already exists in the repository root")
    assert not (root / existing / "placeholder").exists(), "the scaffold must not be nested inside the existing path"


def test_collision_is_detected_from_any_working_directory(tmp_path: Path) -> None:
    """The collision guard must test the repository root, not the caller's cwd.

    Every other test invokes the script with ``cwd=root``, where the two
    directories happen to coincide. Run from anywhere else, a guard placed
    before the script's own ``cd "$REPO_ROOT"`` would check the wrong tree:
    it would miss a real collision and nest the scaffold anyway, and would
    reject a valid name whose directory merely exists next to the caller.
    """
    root = _make_scaffold(tmp_path)
    (root / "docs").mkdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()

    result = subprocess.run(
        [_BASH, str(root / "bin" / "customize.sh"), "docs"],
        cwd=elsewhere,
        capture_output=True,
        check=False,
        text=True,
    )

    _assert_rejected(result, root, "'docs' already exists in the repository root")
    assert not (root / "docs" / "placeholder").exists(), "the scaffold must not be nested inside the existing path"


def test_a_free_name_is_not_rejected_by_an_unrelated_caller_directory(tmp_path: Path) -> None:
    """A directory next to the caller must not shadow a name that is free in the repo."""
    root = _make_scaffold(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    (elsewhere / "acme").mkdir(parents=True)

    result = subprocess.run(
        [_BASH, str(root / "bin" / "customize.sh"), "acme"],
        cwd=elsewhere,
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / "acme").is_dir()
    assert not (root / "placeholder").exists()


@pytest.mark.parametrize(
    "name",
    ["9acme", "Acme", "my-plugin", "_acme", "acme.plugin", "acme plugin"],
    ids=["leading-digit", "uppercase", "hyphen", "leading-underscore", "dot", "space"],
)
def test_malformed_package_names_are_rejected(tmp_path: Path, name: str) -> None:
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, name)

    _assert_rejected(result, root, "lowercase letters/digits/underscores")


@pytest.mark.parametrize("name", _HARD_KEYWORDS)
def test_python_keywords_are_rejected(tmp_path: Path, name: str) -> None:
    """Driven by keyword.kwlist, so a keyword added in a new Python fails until the script's list catches up."""
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, name)

    _assert_rejected(result, root, f"package name '{name}' is a Python keyword")


@pytest.mark.parametrize("name", ["match", "classy"], ids=["soft-keyword", "contains-keyword"])
def test_names_resembling_keywords_are_accepted(tmp_path: Path, name: str) -> None:
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, name)

    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / name).is_dir()


@pytest.mark.parametrize("option", ["--author", "--email", "--description", "--repository-url"])
def test_option_missing_its_value_is_rejected(tmp_path: Path, option: str) -> None:
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "acme", option)

    _assert_rejected(result, root, f"{option} requires a value")


@pytest.mark.parametrize(
    "value",
    ["Line one\nLine two", "ends in newline\n", "Line one\rLine two", "ends in cr\r", "tab\tsep", "del\x7fchar"],
    ids=["newline", "trailing-newline", "carriage-return", "trailing-cr", "tab", "del"],
)
@pytest.mark.parametrize("option", ["--author", "--email", "--description", "--repository-url"])
def test_option_value_with_a_control_character_is_rejected(tmp_path: Path, option: str, value: str) -> None:
    """Raw control characters make the TOML/YAML output invalid, so they are refused before the rename."""
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "acme", option, value)

    _assert_rejected(result, root, f"{option} must not contain a control character")


def test_non_ascii_option_values_are_accepted(tmp_path: Path) -> None:
    """Multibyte letters, even with bytes in 0x80-0x9F, are not control characters."""
    root = _make_scaffold(tmp_path)
    author = "Œuvre Ā"

    result = _run_customize(root, "acme", "--author", author, "--email", "you@example.com")

    assert result.returncode == 0, result.stdout + result.stderr
    assert _project_table(root)["authors"][0]["name"] == author


def test_unknown_option_is_rejected(tmp_path: Path) -> None:
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "acme", "--nope")

    _assert_rejected(result, root, "unknown option: --nope")


def test_second_positional_argument_is_rejected(tmp_path: Path) -> None:
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "acme", "extra")

    _assert_rejected(result, root, "unexpected positional argument: extra")


@pytest.mark.parametrize(
    "author",
    [
        "Ben & Jerry",
        "A|B",
        r"Back\slash",
        "Ampersand & pipe | together",
        'The "Ace" Team',
        r'Say "hi" \ there',
        "Ends with \\",
    ],
    ids=["ampersand", "pipe", "backslash", "both", "quote", "quote-and-backslash", "trailing-backslash"],
)
def test_author_survives_special_characters(tmp_path: Path, author: str) -> None:
    """pyproject.toml still parses, and the author reads back exactly as given."""
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "acme", "--author", author, "--email", "you@example.com")

    assert result.returncode == 0, result.stdout + result.stderr
    assert _project_table(root)["authors"] == [{"name": author, "email": "you@example.com"}]


@pytest.mark.parametrize(
    "email",
    ["a&b|c@example.com", '"a b"@example.com', r"a\b@example.com"],
    ids=["sed-metacharacters", "quote", "backslash"],
)
def test_email_survives_special_characters(tmp_path: Path, email: str) -> None:
    """--email goes through the same replacement and needs the same escaping."""
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "acme", "--email", email)

    assert result.returncode == 0, result.stdout + result.stderr
    assert _project_table(root)["authors"] == [{"name": "Your Name placeholder", "email": email}]


@pytest.mark.parametrize(
    "description",
    ["Reads A & B", "Reads A|B", r"Escapes \n literally", 'The "best" plugin'],
    ids=["ampersand", "pipe", "backslash", "quote"],
)
def test_description_survives_special_characters(tmp_path: Path, description: str) -> None:
    """pyproject.toml still parses, and the description reads back exactly as given."""
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "acme", "--description", description)

    assert result.returncode == 0, result.stdout + result.stderr
    assert _project_table(root)["description"] == description


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/repo?a=1&b=2",
        "https://example.com/a|b",
        'https://example.com/a"b',
        "https://example.com/a'b",
        r"https://example.com/a\b",
        r"https://example.com/a\\b",
        "https://example.com/a\\",
    ],
    ids=["ampersand", "pipe", "quote", "apostrophe", "backslash", "double-backslash", "trailing-backslash"],
)
def test_repository_url_survives_special_characters(tmp_path: Path, url: str) -> None:
    """--repository-url reads back exactly as given from .releaserc.yaml."""
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "acme", "--repository-url", url)

    assert result.returncode == 0, result.stdout + result.stderr
    line = _line_starting_with(root / ".releaserc.yaml", "repositoryUrl: ")
    # A YAML double-quoted scalar escaping only '\' and '"' is also a JSON string; no YAML parser is a direct dependency.
    assert json.loads(line.removeprefix("repositoryUrl: ")) == url


def _run_placeholders_check(root: Path) -> subprocess.CompletedProcess[str]:
    """Run the placeholders env commands in ``root``, stopping at the first failure."""
    tox = configparser.ConfigParser(interpolation=None)
    tox.read(REPO_ROOT / "tox.ini", encoding="utf-8")
    commands = [line for line in tox["testenv:placeholders"]["commands"].splitlines() if line.strip()]
    assert commands, "no commands found in [testenv:placeholders]"
    for command in commands:
        result = subprocess.run(shlex.split(command), cwd=root, capture_output=True, check=False, text=True)
        if result.returncode != 0:
            break
    return result


_PYPROJECT_OPTIONS = ("--author", "Acme", "--email", "a@example.com", "--description", "Acme plugin")
_URL_OPTION = ("--repository-url", "https://github.com/acme/acme-my-plugin")


@pytest.mark.parametrize(
    ("options", "drop_releaserc", "error"),
    [
        (_PYPROJECT_OPTIONS, False, "ERROR: .releaserc.yaml still releases to the template repository."),
        (_PYPROJECT_OPTIONS + _URL_OPTION, False, None),
        (
            _PYPROJECT_OPTIONS + ("--repository-url", "https://github.com/mloda-ai/mloda-plugin-template-acme"),
            False,
            None,
        ),
        (_PYPROJECT_OPTIONS, True, None),
        (_URL_OPTION, False, "ERROR: pyproject.toml still contains template placeholder strings."),
    ],
    ids=["template-url", "own-url", "own-url-with-template-prefix", "no-releaserc", "pyproject-placeholders"],
)
def test_placeholders_check(tmp_path: Path, options: tuple[str, ...], drop_releaserc: bool, error: str | None) -> None:
    """The placeholders env flags template values left in pyproject.toml or .releaserc.yaml, one at a time."""
    root = _make_scaffold(tmp_path)
    assert _run_customize(root, "acme", *options).returncode == 0
    if drop_releaserc:
        (root / ".releaserc.yaml").unlink()

    result = _run_placeholders_check(root)

    output = result.stdout + result.stderr
    assert result.returncode == (0 if error is None else 1), output
    assert [line for line in output.splitlines() if line.startswith("ERROR:")] == ([error] if error else [])


def test_keywords_are_enabled_only_in_the_scaffold(tmp_path: Path) -> None:
    """The template has no keywords; a scaffold gets them."""
    root = _make_scaffold(tmp_path)
    before = _project_table(root)
    assert "keywords" not in before

    result = _run_customize(root, "acme")

    assert result.returncode == 0, result.stdout + result.stderr
    after = _project_table(root)
    assert after["keywords"] == ["mloda", "mloda-plugin"]
    assert after["classifiers"] == before["classifiers"]
    assert "Operating System :: OS Independent" in after["classifiers"]
    assert not any(c.startswith("License ::") for c in after["classifiers"])


def test_issue_template_paths_are_repointed(tmp_path: Path) -> None:
    """The scaffolded issue form must not keep pointing at placeholder/."""
    root = _make_scaffold(tmp_path)
    before = (root / ISSUE_TEMPLATE).read_text(encoding="utf-8")
    assert "placeholder/" in before, "fixture no longer exercises the rewrite"

    result = _run_customize(root, "acme")

    assert result.returncode == 0, result.stdout + result.stderr
    after = (root / ISSUE_TEMPLATE).read_text(encoding="utf-8")
    assert "placeholder/" not in after
    assert "acme/feature_groups/my_plugin/my_feature_group.py:42" in after


def test_issue_template_field_keys_survive_the_rewrite(tmp_path: Path) -> None:
    """'placeholder:' is one of the form's own field keys and must be left alone.

    Both the rewrite and the stale-reference check are scoped to 'placeholder/'
    for this reason: a bare-word rewrite would rename every key and break the
    form, and a bare-word check would abort every single run.
    """
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "acme")

    assert result.returncode == 0, result.stdout + result.stderr
    after = (root / ISSUE_TEMPLATE).read_text(encoding="utf-8")
    assert after.count("placeholder:") == _read_template().count("placeholder:")
    for field_id in ("summary", "details", "pointers", "dod", "environment"):
        assert f"id: {field_id}" in after


def test_customize_runs_without_an_issue_template(tmp_path: Path) -> None:
    """A scaffold that has already dropped the form still customizes cleanly."""
    root = _make_scaffold(tmp_path)
    (root / ISSUE_TEMPLATE).unlink()

    result = _run_customize(root, "acme")

    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / "acme").is_dir()


def test_unexpected_entry_point_placeholder_still_fails(tmp_path: Path) -> None:
    """The stale-reference check still rejects a missed entry-point rename."""
    root = _make_scaffold(
        tmp_path,
        '\n[project.entry-points."mloda.feature_groups.extra"]\nleftover = "placeholder.unrelated:FEATURE_GROUPS"\n',
    )

    result = _run_customize(root, "acme")

    assert result.returncode == 1
    assert "stale 'placeholder' references" in result.stderr


def test_printed_cleanup_hint_matches_the_readme(tmp_path: Path) -> None:
    """The hint the script prints must name the same files the README does.

    The script prints its cleanup command on screen the moment scaffolding
    finishes, which is when people actually run it, so a hint that drifts from
    the docs is the version that gets followed. It once said
    ``rm CONTRIBUTING.md bin/customize.sh`` while the docs had already learned
    to drop tests/test_customize_script.py too, and following it broke tox for
    every scaffolded plugin. Nothing else covers this: the scaffold CI job runs
    the documented command rather than the printed one.
    """
    documented = _line_starting_with(REPO_ROOT / "README.md", "rm CONTRIBUTING.md")
    root = _make_scaffold(tmp_path)

    result = _run_customize(root, "acme")

    assert result.returncode == 0, result.stdout + result.stderr
    printed = [line.strip() for line in result.stdout.splitlines() if line.strip().startswith("rm ")]
    assert printed == [documented], f"script prints {printed}, README documents {documented!r}"
