# GitHub Workflows

This project uses GitHub Actions workflows to automate testing, releases, and publishing to PyPI.

Dependency CVE scanning is left to GitHub's native Dependabot security alerts (enable them under **Settings > Code security**), with `tox -e security` (`pip-audit`) available for on-demand local scans. Pulling later template changes into a scaffolded repo is a deliberate, manual step (fetch the template remote and cherry-pick), not an automated job; see [pulling-template-updates.md](pulling-template-updates.md) for the commands and the two conflicts you should expect.

## Test Workflow

**File:** `.github/workflows/test.yml`

**Triggers:**
- Push to any branch
- Pull request to `main`

**Purpose:** Runs the full test suite using tox across multiple Python versions (3.11, 3.12, 3.13, 3.14). This includes pytest, ruff linting, mypy type checking, and bandit security analysis.

**Requirements:** None. This workflow uses only public GitHub Actions and requires no secrets.
<!-- template-only:start -->

## Scaffold Rename Workflow

**File:** `.github/workflows/scaffold-test.yml`

**Triggers:**
- Push to `main`
- Pull request to `main`
- Manual dispatch

**Purpose:** Copies the template to a scratch directory, runs `bin/customize.sh` against the copy, checks that no template-only references are left, and runs tox on the renamed scaffold. This proves the customize step still produces a green plugin end to end. It emits a per-PR check named `scaffold`. A `customize-windows` job also runs `tests/test_customize_script.py` on `windows-latest` with Git for Windows defaults (`core.autocrlf=true`).

**Requirements:** None. Uses only public GitHub Actions and requires no secrets.
<!-- template-only:end -->

## Release Workflow

**File:** `.github/workflows/release.yaml`

**Triggers:**
- Manual dispatch only

**Purpose:** Automates semantic versioning and publishing. The workflow:
1. Analyzes commits using [semantic-release](https://semantic-release.gitbook.io/) to determine the next version
2. Creates a GitHub release with changelog
3. Updates version in `pyproject.toml`
4. Builds the wheel and sdist once from the release tag and checks the wheel holds no test-only modules
5. Publishes them to [TestPyPI](https://test.pypi.org/)
6. Installs the wheel TestPyPI serves, imports the package and loads its mloda entry points (smoke test)
7. Attaches the smoke-tested files to the GitHub release

It does not publish to PyPI; the Publish to PyPI workflow below does that. Neither workflow names the package: they read it from the built wheel, so they keep working under any package name.

**Requirements:**
- `SEMANTIC_RELEASE_TOKEN` - GitHub Personal Access Token with `repo` write permissions
- A `testpypi` environment and a TestPyPI Trusted Publisher (no secret), see [Trusted Publishing](#trusted-publishing-pypi-and-testpypi)

**Prerequisites:** Commits must follow the [Conventional Commits](https://www.conventionalcommits.org/) format for semantic-release to determine version bumps:
- `fix:` - Patch release (0.0.x)
- `feat:` - Minor release (0.x.0)
- `feat!:` or `BREAKING CHANGE:` - Major release (x.0.0)

## Publish to PyPI Workflow

**File:** `.github/workflows/publish-pypi.yaml`

**Triggers:**
- Manual dispatch from `main`, with the released `version` (e.g. `0.6.0`) as input

**Purpose:** Downloads the files the Release workflow attached to the GitHub release, checks that they match what TestPyPI serves, and uploads them to PyPI. Nothing reaches PyPI without passing the TestPyPI smoke test first, and PyPI gets the same files TestPyPI got. Set `skip_testpypi_check` only when TestPyPI is down.

**Requirements:**
- A `pypi` environment and a PyPI Trusted Publisher (no secret), see [Trusted Publishing](#trusted-publishing-pypi-and-testpypi)

## Setting Up Secrets

To configure the required secrets for the release workflow:

### SEMANTIC_RELEASE_TOKEN

1. Go to GitHub **Settings** > **Developer settings** > **Personal access tokens** > **Tokens (classic)**
2. Click **Generate new token (classic)**
3. Give it a descriptive name (e.g., "semantic-release")
4. Select the `repo` scope (full control of private repositories)
5. Click **Generate token** and copy the token
6. In your repository, go to **Settings** > **Secrets and variables** > **Actions**
7. Click **New repository secret**
8. Name: `SEMANTIC_RELEASE_TOKEN`
9. Value: Paste the token
10. Click **Add secret**

### Trusted Publishing (PyPI and TestPyPI)

Uploads use [Trusted Publishing](https://docs.pypi.org/trusted-publishers/) (OIDC): each run trades a short-lived token bound to the repository, workflow and environment for an upload token, so no PyPI API token is stored. A repository created from the template does not inherit environments, so do this once per plugin repository.

1. In the repository, go to **Settings** > **Environments** and create `testpypi` and `pypi`. Recommended for both: **Required reviewers** with yourself (leave **Prevent self-review** off if you are the only reviewer, or your own runs wait forever), and **Deployment branches and tags** limited to the `main` branch.
2. On [TestPyPI](https://test.pypi.org/), add a GitHub publisher (a *pending* publisher under **Your account** > **Publishing** if the project does not exist there yet): your GitHub owner and repository, workflow `release.yaml`, environment `testpypi`.
3. On [PyPI](https://pypi.org/), add a GitHub publisher (pending if the project is new, otherwise under the project's **Manage** > **Publishing**): the same owner and repository, workflow `publish-pypi.yaml`, environment `pypi`.
4. If your organization restricts which actions may run, allow `pypa/gh-action-pypi-publish`, `actions/upload-artifact` and `actions/download-artifact`.

The project name on both indexes is `name` from `pyproject.toml`. The workflow field takes the file name only (`release.yaml`, not `.github/workflows/release.yaml`), and the environment names must match exactly.

If the repository used the older token upload, delete the `PYPI_API_TOKEN` repository secret and revoke the token on PyPI once the first release has gone through.
