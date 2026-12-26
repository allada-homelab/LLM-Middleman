# No `set dotenv-load`: pydantic-settings and compose read .env themselves, and just
# also loads an ancestor's .env, so a nested worktree inherited its parent checkout's.

# List available recipes.
default:
    @just --list

# Install deps (all groups + extras) and git hooks.
install: && install-hooks
    uv sync --locked --all-groups --all-extras

# The host, every dev container and every worktree share the hooks, so they start through uv:
# the interpreter that pre-commit writes into them exists on one side only.
# Install the git hooks.
install-hooks:
    #!/usr/bin/env bash
    set -euo pipefail
    uv run --frozen pre-commit install -t pre-commit -t post-checkout -t post-merge
    # A git client started from the desktop has a short PATH, so add the folders uv installs to.
    start='PATH="$PATH:$HOME/.local/bin:$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin"; command -v uv > /dev/null && exec uv run --frozen pre-commit "${ARGS[@]}"; echo "git hook: uv is not on PATH" >&2'
    for name in pre-commit post-checkout post-merge; do
        hook=$(git rev-parse --git-path "hooks/$name")
        text=$(line="$start" awk '/^if \[ -x "\$INSTALL_PYTHON" \]/ { print ENVIRON["line"] } { print }' "$hook")
        grep -q 'exec uv run' <<<"$text" || { echo "pre-commit changed its hook script: $hook" >&2; exit 1; }
        printf '%s\n' "$text" > "$hook"
    done

# Sync deps to the lockfile.
sync:
    uv sync --locked --all-groups --all-extras

# Run unit tests.
test:
    uv run pytest

# Run tests with coverage and the configured fail-under gate.
coverage:
    uv run coverage run -m pytest
    uv run coverage report

# Lint.
lint:
    uv run ruff check .

# Lint and autofix.
lint-fix:
    uv run ruff check --fix .

# Format.
fmt:
    uv run ruff format .

# Check formatting without writing.
fmt-check:
    uv run ruff format --check .

# Verify the lockfile is current.
lock-check:
    uv lock --check

# Type-check.
typecheck:
    uv run basedpyright
    uv run ty check

# Run all pre-commit hooks.
pre-commit:
    SKIP="no-commit-to-branch,${SKIP:-}" uv run pre-commit run --all-files
