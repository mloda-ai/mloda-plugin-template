<!-- template-only:start -->
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://github.com/mloda-ai/mloda-plugin-template/blob/main/LICENSE)
[![Tests](https://github.com/mloda-ai/mloda-plugin-template/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/mloda-ai/mloda-plugin-template/actions/workflows/test.yml?query=branch%3Amain)
[![Scaffold](https://github.com/mloda-ai/mloda-plugin-template/actions/workflows/scaffold-test.yml/badge.svg?branch=main)](https://github.com/mloda-ai/mloda-plugin-template/actions/workflows/scaffold-test.yml?query=branch%3Amain)
<!-- template-only:end -->
[![mloda](https://img.shields.io/badge/built%20with-mloda-blue.svg)](https://github.com/mloda-ai/mloda)
[![Python](https://img.shields.io/badge/python-3.11--3.14-blue.svg)](https://www.python.org/)

# mloda-plugin-template
<!-- template-only:start -->

> **A GitHub template for creating standalone mloda plugins.** Part of the [mloda](https://github.com/mloda-ai/mloda) ecosystem for open data access. Visit [mloda.ai](https://mloda.ai) for an overview and business context, the [GitHub repository](https://github.com/mloda-ai/mloda) for technical context, or the [documentation](https://mloda-ai.github.io/mloda/) for detailed guides.

Create your own FeatureGroups, ComputeFrameworks, and Extenders as standalone packages. This repository serves two audiences:

- **Plugin authors**: click *Use this template* on GitHub to scaffold a new plugin repository, then follow the [Use this template](#use-this-template) section below.
- **Template contributors**: improving the scaffold itself? See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Contribute to this template](#contribute-to-this-template) section.
<!-- template-only:end -->

## Related Repositories

- **[mloda](https://github.com/mloda-ai/mloda)**: The core library for open data access. Declaratively define what data you need, not how to get it. mloda handles feature resolution, dependency management, and compute framework abstraction automatically.

- **[mloda-registry](https://github.com/mloda-ai/mloda-registry)**: The central hub for discovering and sharing mloda plugins. Browse community-contributed FeatureGroups, find integration guides, and publish your own plugins for others to use.
<!-- template-only:start -->

## Use this template

Click *Use this template* on GitHub to scaffold a new plugin repository. See [docs/getting-started.md](docs/getting-started.md) for the GitHub template-creation walkthrough; once your repository is in place, follow the steps below to customize the scaffold for your organization.

### Setup Your Plugin

#### 1. Run the customization script

```bash
./bin/customize.sh <your-package-name> \
  --dist-name <your-distribution-name> \
  --author "Your Name" \
  --email you@example.com \
  --description "Your plugin description" \
  --repository-url https://github.com/<your-org>/<your-repo>
```

This renames `placeholder/` to `<your-package-name>/`, updates `pyproject.toml` (`name`, `authors`, `description`, `keywords`, `packages.find.include`, `pytest.testpaths`), updates `.releaserc.yaml` (`message`, `repositoryUrl`), rewrites the `[project.entry-points."mloda.*"]` manifest paths, and rewrites `from placeholder.` imports across the package. `--dist-name` is the name you publish to PyPI (e.g. `acme-features`). Then add your plugin's domain terms to `keywords` so it shows up in PyPI search.

The package name must be a valid Python identifier (lowercase letters, digits, underscores; must start with a letter) and not a Python keyword such as `class`, which `bin/customize.sh` rejects. The names `mloda` and `mloda_plugins` are reserved: the core `mloda` package is a shared PEP 420 namespace, so a plugin that shipped `mloda/__init__.py` would make mloda unimportable for everyone who installs it. Both `bin/customize.sh` and a `tox`/CI check reject these names. All option flags are optional; if you omit them you can edit the corresponding fields by hand later.

The same run removes everything that only serves the template: `CONTRIBUTING.md`, `docs/getting-started.md`, `.github/workflows/scaffold-test.yml`, `tests/test_customize_script.py`, the script itself, and the template-only sections of the Markdown docs (this one, the `## First-time setup` section of `CLAUDE.md` and `AGENTS.md`, and the template notes in `SECURITY.md` and the `docs/`).

#### 2. Verify setup

```bash
uv venv && source .venv/bin/activate && uv sync --all-extras && tox
```

After `tox` passes, confirm `pyproject.toml` and `.releaserc.yaml` no longer contain the template's placeholder values:

```bash
tox -e placeholders
```

This is also enforced in CI: the `test.yml` workflow fails on scaffolded plugins until the template's placeholder values are removed. The check covers the placeholder-bearing fields from step 1: in `pyproject.toml`, `name` (including the default `<your-package-name>-my-plugin`), `authors` (name and email), `description`, `tool.setuptools.packages.find.include`, and `tool.pytest.ini_options.testpaths`; in `.releaserc.yaml`, a `repositoryUrl` that still points at the template repository (set by `--repository-url`). It is skipped on the `mloda-ai/mloda-plugin-template` repository itself, where the placeholders are intentional.

#### 3. Review the inherited files

These baseline files apply to your plugin out of the box and can be edited to match your conventions:

- `AGENTS.md` and `CLAUDE.md`: toolchain and project practices for the same `tox`/ruff/mypy/bandit pipeline you inherit. Tune the bullets if you change the toolchain.
- `CODE_OF_CONDUCT.md` and `SECURITY.md`: plain-English baselines. Update their contacts (`conduct@mloda.ai`, `security@mloda.ai`) to your own addresses, and set `SECURITY.md`'s response goals to ones you can meet.
- `.github/ISSUE_TEMPLATE/issue.yml`: unified issue form, with its example file paths already pointing at your renamed package.
- `README.md`: describe your plugin here.
<!-- template-only:end -->

## Developing your plugin

### Structure

```
placeholder/
├── feature_groups/
│   ├── manifest.py               # Entry-point manifest: FEATURE_GROUPS list
│   └── my_plugin/
│       ├── __init__.py           # Package exports
│       ├── my_feature_group.py   # Example FeatureGroup implementation
│       └── tests/
│           └── test_my_feature_group.py
├── compute_frameworks/
│   ├── manifest.py               # Entry-point manifest: COMPUTE_FRAMEWORKS list
│   └── my_plugin/
│       ├── __init__.py
│       ├── my_compute_framework.py
│       └── tests/
│           └── test_my_compute_framework.py
└── extenders/
    ├── manifest.py               # Entry-point manifest: EXTENDERS list
    └── my_plugin/
        ├── __init__.py
        ├── my_extender.py
        └── tests/
            └── test_my_extender.py
```

Each plugin kind ships an example test next to its implementation, put yours in the same
place.

### Plugin discovery

mloda auto-discovers installed plugins via `PluginLoader.all()`, no manual import needed. Each
`manifest.py` lists its concrete classes (`FEATURE_GROUPS`, `COMPUTE_FRAMEWORKS`, `EXTENDERS`) and
`pyproject.toml` wires them up under `[project.entry-points."mloda.*"]`. Add a plugin by appending
it to the relevant list.

For an optional backend, do not wrap manifest imports in try/except. Give each optional extra its own
manifest and entry point, keep the base manifest free of optional imports, and add a
`mloda.optional_dependencies` marker entry named like the entry it protects (needed unless the backend
is one of core's built-in roots, such as pandas or polars). The marker module must import without the
backend. mloda then skips the entry when the backend is missing, lists it in
`PluginLoader.skipped_plugins()`, and still raises on your plugin's own import errors. See
[guide 04: Optional Backends](https://github.com/mloda-ai/mloda-registry/blob/main/docs/guides/04-create-plugin-package.md#optional-backends).
`tests/test_package_config.py` imports every module with base dependencies only, so add the optional
backend's subpackage to its `exclude`.

### Key files

- `placeholder/` - Root namespace of the plugin package
- `pyproject.toml` - Package config (edit directly, not auto-generated)
- `.github/workflows/test.yml` - CI workflow running pytest

### Where to next

- **[mloda-registry/docs/guides/](https://github.com/mloda-ai/mloda-registry/tree/main/docs/guides/)**: full plugin development walkthrough (FeatureGroups, ComputeFrameworks, Extenders, packaging, publishing).
- **[mloda](https://github.com/mloda-ai/mloda)**: core framework reference.
- **[Claude Code skills](https://github.com/mloda-ai/mloda-registry/tree/main/.claude/skills/)**: pattern guidance and best practices for AI-assisted plugin development.
- **[docs/github-workflows.md](docs/github-workflows.md)**: CI/CD setup, required secrets, and Trusted Publishing to TestPyPI and PyPI for the included workflows.
- **[docs/github-repository-settings.md](docs/github-repository-settings.md)**: repository-side settings (secrets, publishing environments, branch protection, required checks, dependabot reviewer, private vulnerability reporting) you should configure after scaffolding.
- **[docs/pulling-template-updates.md](docs/pulling-template-updates.md)**: how to pull a later template fix into an already-scaffolded repo, and how to resolve the conflicts scaffolding causes.
<!-- template-only:start -->

## Contribute to this template

This section is for people improving the scaffold itself (CI workflows, dev tooling, docs, examples). See [CONTRIBUTING.md](CONTRIBUTING.md) for the full contributor guide. Quick pointers:

- [Code of Conduct](CODE_OF_CONDUCT.md)
- [AGENTS.md](AGENTS.md): agent guidance, project practices, issue creation
- [Issue template](.github/ISSUE_TEMPLATE/issue.yml)
<!-- template-only:end -->
