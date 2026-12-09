#!/usr/bin/env bash
# Rename the placeholder scaffold to your plugin's package name.
# Run once on a fresh clone of the template; it removes itself and the other template-only files.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: bin/customize.sh <package-name> [options]

Renames the placeholder/ package to <package-name>, updates all
references in pyproject.toml, .releaserc.yaml, and Python imports, then
removes the template-only files and docs sections (this script included).

Arguments:
  <package-name>              Lowercase Python identifier (e.g. acme, my_org)

Options:
  --author "Your Name"        Set authors[].name in pyproject.toml
  --email you@example.com     Set authors[].email in pyproject.toml
  --description "..."         Set project.description in pyproject.toml
  --repository-url URL        Set repositoryUrl in .releaserc.yaml
  --dist-name NAME            Set project.name in pyproject.toml (default: <package-name>-my-plugin)
  -h, --help                  Show this message

After running, verify with:
  uv venv && source .venv/bin/activate && uv sync --all-extras && tox
  tox -e placeholders
EOF
}

if [[ $# -eq 0 ]]; then
  usage
  exit 2
fi

PACKAGE=""
AUTHOR=""
EMAIL=""
DESCRIPTION=""
REPOSITORY_URL=""
DIST_NAME=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help) usage; exit 0 ;;
    --author|--email|--description|--repository-url|--dist-name)
      if [[ $# -lt 2 ]]; then
        echo "Error: $1 requires a value." >&2
        usage >&2
        exit 2
      fi
      case "$1" in
        --author) AUTHOR="$2" ;;
        --email) EMAIL="$2" ;;
        --description) DESCRIPTION="$2" ;;
        --repository-url) REPOSITORY_URL="$2" ;;
        --dist-name) DIST_NAME="$2" ;;
      esac
      shift 2
      ;;
    --*) echo "Error: unknown option: $1" >&2; usage >&2; exit 2 ;;
    *)
      if [[ -z "$PACKAGE" ]]; then
        PACKAGE="$1"
        shift
      else
        echo "Error: unexpected positional argument: $1" >&2
        usage >&2
        exit 2
      fi
      ;;
  esac
done

if [[ -z "$PACKAGE" ]]; then
  echo "Error: <package-name> is required." >&2
  usage >&2
  exit 2
fi

if [[ "$PACKAGE" == "placeholder" ]]; then
  echo "Error: package name cannot be 'placeholder'." >&2
  exit 2
fi

if [[ "$PACKAGE" == "mloda" || "$PACKAGE" == "mloda_plugins" ]]; then
  echo "Error: package name '$PACKAGE' is reserved by the mloda namespace." >&2
  echo "The core mloda package is a shared PEP 420 namespace; a plugin that ships" >&2
  echo "mloda/__init__.py would make mloda unimportable for everyone who installs it." >&2
  echo "Choose a name unique to your organization (e.g. acme, my_org)." >&2
  exit 2
fi

if ! [[ "$PACKAGE" =~ ^[a-z][a-z0-9_]*$ ]]; then
  echo "Error: package name must be lowercase letters/digits/underscores, starting with a letter." >&2
  echo "Got: $PACKAGE" >&2
  exit 2
fi

# Lowercase hard keywords of keyword.kwlist; hardcoded to keep this script free of Python.
case "$PACKAGE" in
  and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)
    echo "Error: package name '$PACKAGE' is a Python keyword." >&2
    echo "Every rewritten import would be a SyntaxError. Choose another name (e.g. acme, my_org)." >&2
    exit 2
    ;;
esac

for opt_pair in "--author:$AUTHOR" "--email:$EMAIL" "--description:$DESCRIPTION" "--repository-url:$REPOSITORY_URL"; do
  opt_name="${opt_pair%%:*}"
  opt_value="${opt_pair#*:}"
  # Raw control characters break the TOML/YAML output; tab is legal there but never wanted in these values.
  if [[ "$opt_value" == *[[:cntrl:]]* ]]; then
    echo "Error: ${opt_name} must not contain a control character (newline, carriage return, tab, ...)." >&2
    exit 2
  fi
done
unset opt_pair opt_name opt_value

if [[ -z "$DIST_NAME" ]]; then
  echo "Warning: no --dist-name given; project.name defaults to ${PACKAGE}-my-plugin, which tox -e placeholders flags." >&2
fi
DIST_NAME="${DIST_NAME:-${PACKAGE}-my-plugin}"
# PEP 508 project name.
DIST_NAME_RE='^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$'
if ! [[ "$DIST_NAME" =~ $DIST_NAME_RE ]]; then
  echo "Error: --dist-name must be letters, digits, '.', '_' or '-', starting and ending with a letter or digit." >&2
  echo "Got: $DIST_NAME" >&2
  exit 2
fi

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

if [[ ! -d placeholder ]]; then
  echo "Error: placeholder/ directory not found at $REPO_ROOT." >&2
  echo "This template appears to be already customized (or you ran the script from the wrong directory)." >&2
  exit 1
fi

if [[ -e "$PACKAGE" ]]; then
  echo "Error: '$PACKAGE' already exists in the repository root." >&2
  echo "The rename below is 'mv placeholder $PACKAGE', and mv moves the source *inside*" >&2
  echo "an existing directory rather than failing, which would leave the package at" >&2
  echo "$PACKAGE/placeholder/ while every rewritten path points at $PACKAGE/." >&2
  echo "Choose a name that is not already taken (e.g. acme, my_org)." >&2
  exit 2
fi

# Portable in-place sed: works on both GNU and BSD sed.
sed_inplace() {
  local pattern="$1"
  local file="$2"
  sed -i.bak "$pattern" "$file"
  rm -f "${file}.bak"
}

# Prints Markdown file $1 without its template-only blocks; exits 3 on an unbalanced marker.
strip_template_only() {
  awk '
    /^[ \t]*<!-- template-only:start -->[ \t\r]*$/ { if (inside) exit 3; inside = 1; next }
    /^[ \t]*<!-- template-only:end -->[ \t\r]*$/ { if (!inside) exit 3; inside = 0; next }
    !inside { print }
    END { if (inside) exit 3 }
  ' "$1"
}

# Markdown files holding template-only markers, one per line.
MARKED_DOCS="$(grep -rlE --include='*.md' \
  --exclude-dir=.git --exclude-dir=.venv --exclude-dir=venv --exclude-dir=.tox \
  --exclude-dir=.pytest_cache --exclude-dir=node_modules --exclude-dir=build --exclude-dir=dist \
  '^[[:space:]]*<!-- template-only:(start|end) -->[[:space:]]*$' . || true)"

# Checked before the rename so a broken marker leaves the tree untouched.
while IFS= read -r doc; do
  [[ -n "$doc" ]] || continue
  if ! strip_template_only "$doc" > /dev/null; then
    echo "Error: unbalanced template-only markers in ${doc#./}." >&2
    exit 1
  fi
done <<< "$MARKED_DOCS"

# Escape a value for a double-quoted TOML/YAML string (they share the '\' escape),
# then for a sed replacement: '&' expands to the matched line, '|' is the delimiter.
escape_replacement() {
  printf '%s' "$1" | sed -e 's/[\\"]/\\&/g' -e 's/[\\&|]/\\&/g'
}

echo "==> Renaming placeholder/ to ${PACKAGE}/"
mv placeholder "$PACKAGE"

echo "==> Updating pyproject.toml"
sed_inplace "s/^name = \"placeholder-my-plugin\"\$/name = \"${DIST_NAME}\"/" pyproject.toml
sed_inplace "s/^include = \[\"placeholder\\*\"\]\$/include = [\"${PACKAGE}*\"]/" pyproject.toml
sed_inplace "s/^testpaths = \[\"placeholder\", \"tests\"\]\$/testpaths = [\"${PACKAGE}\", \"tests\"]/" pyproject.toml
# Entry-point tables: rewrite both the label and the dotted manifest path
# (e.g. 'placeholder = "placeholder.feature_groups.manifest:...' -> '${PACKAGE} = "${PACKAGE}.feature_groups.manifest:...').
sed_inplace "s|^placeholder = \"placeholder\\.|${PACKAGE} = \"${PACKAGE}.|" pyproject.toml
# Keywords stay commented in the template so the published name-reservation package has none.
sed_inplace "s|^# keywords = \(\[.*]\)  #.*\$|keywords = \1  # add your plugin's domain keywords|" pyproject.toml

if [[ -n "$AUTHOR" || -n "$EMAIL" ]]; then
  AUTHOR_NAME="$(escape_replacement "${AUTHOR:-Your Name placeholder}")"
  AUTHOR_EMAIL="$(escape_replacement "${EMAIL:-placeholder@placeholder.com}")"
  sed_inplace "s|^authors = .*|authors = [{ name = \"${AUTHOR_NAME}\", email = \"${AUTHOR_EMAIL}\" }]|" pyproject.toml
fi

if [[ -n "$DESCRIPTION" ]]; then
  sed_inplace "s|^description = .*|description = \"$(escape_replacement "$DESCRIPTION")\"|" pyproject.toml
fi

echo "==> Updating .releaserc.yaml"
sed_inplace "s|chore(release mloda-plugin-template):|chore(release ${DIST_NAME}):|" .releaserc.yaml
if [[ -n "$REPOSITORY_URL" ]]; then
  sed_inplace "s|^repositoryUrl: .*|repositoryUrl: \"$(escape_replacement "$REPOSITORY_URL")\"|" .releaserc.yaml
fi

ISSUE_TEMPLATE=".github/ISSUE_TEMPLATE/issue.yml"
if [[ -f "$ISSUE_TEMPLATE" ]]; then
  echo "==> Updating ${ISSUE_TEMPLATE}"
  # Only 'placeholder/' path prefixes. The form's own field key is spelled
  # 'placeholder:', so a bare word rewrite here would rename every YAML key
  # and break the issue form.
  sed_inplace "s|placeholder/|${PACKAGE}/|g" "$ISSUE_TEMPLATE"
fi

echo "==> Updating Python imports under ${PACKAGE}/"
find "$PACKAGE" -type f -name '*.py' -print0 | while IFS= read -r -d '' f; do
  sed_inplace "s/from placeholder\\./from ${PACKAGE}./g; s/import placeholder\\./import ${PACKAGE}./g" "$f"
done

echo "==> Checking for stale 'placeholder' references"
STALE="$(grep -rn 'placeholder' "$PACKAGE" pyproject.toml .releaserc.yaml || true)"
# The author/email and description options are intentionally optional. When a
# caller omits one of them, the corresponding template default remains until
# the generated plugin is edited; those expected defaults are not stale paths.
if [[ -z "$AUTHOR" || -z "$EMAIL" ]]; then
  STALE="$(printf '%s\n' "$STALE" | grep -vE 'pyproject\.toml:[0-9]+:authors =' || true)"
fi
if [[ -z "$DESCRIPTION" ]]; then
  STALE="$(printf '%s\n' "$STALE" | grep -vE 'pyproject\.toml:[0-9]+:description =' || true)"
fi
# The issue form is checked for stale paths only: 'placeholder:' is one of its
# own field keys and must survive.
if [[ -f "$ISSUE_TEMPLATE" ]]; then
  STALE="$(printf '%s\n%s\n' "$STALE" "$(grep -Hn 'placeholder/' "$ISSUE_TEMPLATE" || true)")"
  STALE="$(printf '%s\n' "$STALE" | grep -v '^$' || true)"
fi
if [[ -n "$STALE" ]]; then
  echo "Error: stale 'placeholder' references found in customized files:" >&2
  printf '%s\n' "$STALE" >&2
  exit 1
fi

echo "==> Removing template-only docs sections"
while IFS= read -r doc; do
  [[ -n "$doc" ]] || continue
  # Collected before the rename.
  doc="${doc/#.\/placeholder\//./${PACKAGE}/}"
  stripped="$(strip_template_only "$doc")"
  # Rewrite in place so the file keeps its permissions.
  printf '%s\n' "$stripped" > "$doc"
done <<< "$MARKED_DOCS"
for doc in README.md CLAUDE.md AGENTS.md; do
  if [[ -f "$doc" ]]; then
    sed_inplace "s|placeholder/|${PACKAGE}/|g" "$doc"
  fi
done
if [[ -f README.md ]]; then
  sed_inplace "s|^# mloda-plugin-template\$|# ${DIST_NAME}|" README.md
fi

echo "==> Removing template-only files"
rm -f CONTRIBUTING.md docs/getting-started.md tests/test_customize_script.py .github/workflows/scaffold-test.yml

cat <<EOF

Customization complete. Template-only files and docs sections were removed, this script included.

Next steps:
  1. Verify the build:
       uv venv && source .venv/bin/activate && uv sync --all-extras && tox
       tox -e placeholders
  2. Add your plugin's domain terms to keywords in pyproject.toml and describe the plugin in README.md.
  3. Update the contacts in SECURITY.md and CODE_OF_CONDUCT.md, and the response goals in SECURITY.md.
  4. Configure the repository on GitHub: see docs/github-repository-settings.md.
EOF

# Last: bash keeps reading this script from its open file descriptor.
rm -f bin/customize.sh || echo "Delete bin/customize.sh by hand." >&2
rmdir bin 2>/dev/null || true
