#!/usr/bin/env bash
# SessionStart hook — generic project grounding.
#
# stdout is injected as session context. Bootstraps the environment if needed
# and prints a one-line git status. Fails OPEN everywhere — every probe degrades
# to a no-op or warning, never aborts the session.

set -euo pipefail

root=$(git rev-parse --show-toplevel 2>/dev/null || echo "")
[ -z "$root" ] && exit 0

# deny-guardrails.sh allows everything when jq is missing, so say that it is off.
command -v jq >/dev/null 2>&1 \
    || echo "- WARNING: jq is not installed, so .claude/hooks/deny-guardrails.sh blocks nothing. Tell the user to install jq."

# Bootstrap deps on first run (fail-open: a sync failure must not block the session). Look
# for a dev tool, not for .venv: a failed sync leaves .venv behind without them.
if [ ! -x "$root/.venv/bin/ruff" ] && command -v uv >/dev/null 2>&1; then
    # --all-extras matters: CI and basedpyright both assume extras are installed, so a
    # bare --all-groups sync leaves strict type-checking red on optional-extra imports.
    # --locked avoids silently rewriting uv.lock on session start.
    echo "- .venv missing or incomplete — running 'uv sync --locked --all-groups --all-extras'..."
    uv sync --locked --all-groups --all-extras --project "$root" >/dev/null 2>&1 || echo "  WARNING: uv sync failed; run 'just install' manually."
fi

# Seed .env and local dev secret from their committed examples if not yet created.
if [ -f "$root/.env.example" ] && [ ! -f "$root/.env" ]; then
    if cp "$root/.env.example" "$root/.env" 2>/dev/null; then
        echo "- Seeded .env from .env.example."
    fi
fi
if [ -f "$root/secrets/app_secret.txt.example" ] && [ ! -f "$root/secrets/app_secret.txt" ]; then
    if cp "$root/secrets/app_secret.txt.example" "$root/secrets/app_secret.txt" 2>/dev/null; then
        echo "- Seeded secrets/app_secret.txt from secrets/app_secret.txt.example."
    fi
fi

# One-line git status: branch + dirty-file count.
branch=$(git -C "$root" branch --show-current 2>/dev/null || true)
dirty=$( { git -C "$root" status --porcelain 2>/dev/null || true; } | wc -l | tr -d ' ')
echo "- git: branch '${branch:-(detached)}', $dirty uncommitted file(s)."

exit 0
