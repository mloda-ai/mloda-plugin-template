# Getting Started

There are two ways to create your own mloda plugin from this template.

## Option 1: Use as Template (Recommended)

GitHub's template feature creates a new repository with all files but a clean commit history.

1. Click the green **"Use this template"** button on the [repository page](https://github.com/mloda-ai/mloda-plugin-template)
2. Choose **"Create a new repository"**
3. Name your repository (e.g., `acme-features`, `acme-data-plugins`, or `mycompany-feature-groups`)

   > **Note:** Please don't use "mloda" in your package or repository name. However, you can use formulations like "for mloda" or "mloda-compatible" in descriptions.

4. Choose public or private visibility
5. Click **"Create repository"**

**Advantages:**
- Clean commit history (starts fresh)
- No fork relationship to maintain
- Your repo is completely independent
- One-click setup in GitHub UI

## Option 2: Fork

Forking creates a copy that maintains a connection to the original repository.

1. Click the **"Fork"** button on the [repository page](https://github.com/mloda-ai/mloda-plugin-template)
2. Choose your account or organization
3. Name your forked repository
4. Click **"Create fork"**

**Advantages:**
- Can pull updates from the original template
- Familiar workflow for open source contributors

**Disadvantages:**
- Maintains fork relationship (shows "forked from" on your repo)
- Copies entire commit history
- GitHub may suggest contributing back to the original

## After Creating Your Repository

Regardless of which option you chose, follow the setup steps in the [README](../README.md#setup-your-plugin) to customize the template:

1. Clone your new repository locally
2. Run `./bin/customize.sh <your-package-name>` with `--dist-name`, `--author`, `--email`, `--description` and `--repository-url` (full command and name rules in the README); fields you omit keep template values you must edit by hand. The run also removes the template-only files (this guide included) and docs sections. Then add your domain terms to `keywords` in `pyproject.toml`
3. Verify with `uv venv && source .venv/bin/activate && uv sync --all-extras && tox`, then `tox -e placeholders`
4. Keep `CODE_OF_CONDUCT.md`, `SECURITY.md`, `AGENTS.md`, `CLAUDE.md`, and `.github/ISSUE_TEMPLATE/` as inherited baselines; update the contact emails and the response goals in `SECURITY.md`, and tune the toolchain bullets if you want
5. Configure repository settings on GitHub: see [github-repository-settings.md](github-repository-settings.md) for the secrets, branch protection, required checks, dependabot reviewer, and private vulnerability reporting that the inherited workflows expect

## Plugin discovery

Once installed, your plugins are auto-discovered by mloda through entry points, so users reach them
via `PluginLoader.all()` with no manual import. The setup script rewrites the `[project.entry-points."mloda.*"]`
manifest paths for you. When you add plugins, append the class to the matching `manifest.py` list; see
[Plugin discovery](../README.md#plugin-discovery) for how to declare a plugin that needs an optional
backend.
