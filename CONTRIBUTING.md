# Contributing to LLM Middleman

Thanks for contributing. This guide covers local setup, the quality gates, and the
release and ADR policies.

## Development setup

This project uses [uv](https://docs.astral.sh/uv/) for dependency management and
[just](https://just.systems/) as the task runner.

```bash
just install     # uv sync --locked --all-groups --all-extras + install git hooks (pre-commit, post-checkout, post-merge)
```

If you don't have `just`, run the underlying commands from the `justfile`.

### Dev container

Open the repo in the dev container (VS Code: *Reopen in Container*) for the full
toolchain without installing anything on the host. It works from a linked `git
worktree` as well as the main checkout — see [docs/devcontainer.md](docs/devcontainer.md)
for what makes that work and the rest of the container's contract.

From the terminal, drive it with the `@devcontainers/cli` (no editor needed):

```bash
npx -y @devcontainers/cli@0.93.0 up --workspace-folder .
npx -y @devcontainers/cli@0.93.0 exec --workspace-folder . -- just test
```

Pass the **host** path to `--workspace-folder`; never prefix these with
`DOCKER_HOST=…` — the container needs the rootful daemon, which is the default.

Git over SSH in the container goes through your **host's SSH agent**; no key
file is mounted. VS Code forwards the agent itself, and for the CLI
`devcontainer.json` mounts the socket named by `SSH_AUTH_SOCK` when the container
is created — see [docs/devcontainer.md](docs/devcontainer.md#ssh). So start the
agent (with your key loaded) **before** `up`. If none is running, use the script
for your platform. The macOS / Linux one must be *sourced*, so the agent's
environment reaches your shell:

```bash
. host_setup_scripts/start-host-ssh-agent-mac-linux.sh     # macOS / Linux
powershell -ExecutionPolicy Bypass -File host_setup_scripts/start-host-ssh-agent-windows.ps1  # Windows
```

Both take the path of a key to add (first argument; `-KeyPath` on Windows). Keys that the
macOS / Linux script adds leave the agent after an hour: source it again, or set
`SSH_AGENT_LIFETIME` (seconds) before.


## Quality gates

Run these locally before pushing — CI runs the same checks:

```bash
just lint        # ruff check
just fmt-check   # ruff format --check
just typecheck   # basedpyright (strict) + ty
just coverage    # pytest + the coverage floor, as CI runs it
just test        # pytest
```

Autofix and format in place:

```bash
just lint-fix    # ruff check --fix
just fmt         # ruff format
```

If your machine uses another package index than `uv.lock` records, `uv run` rewrites every URL in
the lock file. `UV_FROZEN=1 just test` prevents that. Don't export the variable: with uv 0.11 and
the first 0.12 releases `just install` then fails.

`git bisect` stops at a commit where the post-checkout hook fails. Run it as
`git -c core.hooksPath=/dev/null bisect …`.

Run the full pre-commit suite (the same hooks CI enforces):

```bash
just pre-commit  # pre-commit run --all-files
```

## Releasing

This is a HACS custom integration — there is no build backend and no PyPI
publish. Releases are SemVer and tag-based (HACS surfaces GitHub tags/releases
as installable versions).

1. In a PR, bump `version` in `custom_components/llm_middleman/manifest.json` and
   `pyproject.toml` together (`tests/test_versions.py` fails if they differ), and add a
   matching `## [X.Y.Z] - YYYY-MM-DD` section to `CHANGELOG.md`; merge the PR to land it
   on the default branch.
2. Tag the release commit with a matching `vX.Y.Z` tag and push it:

   ```bash
   git tag vX.Y.Z && git push origin vX.Y.Z
   ```

Keep the tag in sync with the `manifest.json` version. The `Release` workflow checks the
tag against `manifest.json` and `CHANGELOG.md`, then creates the GitHub release with that
changelog section as the notes (skipped if the release already exists).

## Tests

Write tests test-first when fixing a bug (a failing test that reproduces it, then
the fix). Keep new code fully type-annotated — `basedpyright` runs in strict mode
and untyped defs will fail the gate. CI and `just typecheck` also run `ty check` (the editor's language
server), which must pass too; its findings appear as PR annotations.

## Pull requests

- Branch off the default branch (`feat/…`, `fix/…`, `chore/…`); never push to it
  directly.
- PR titles follow [Conventional Commits](https://www.conventionalcommits.org/)
  (`type(scope): summary`).
- The full gate (lint, format, typecheck, test) must pass before merge.

## Architecture Decision Records (ADRs)

Material decisions about the project, its workflow, or its architecture are
recorded as ADRs under [`docs/adr/`](docs/adr/). Before re-litigating a past
decision, read the relevant ADR first.

- Write a new ADR when a decision constrains future work, closes a question
  someone might re-open, or picks among plausible alternatives.
- ADRs are **append-only**: supersede with a new ADR rather than rewriting an
  accepted one.
- Copy [`docs/adr/template.md`](docs/adr/template.md) to start. See
  [`docs/adr/README.md`](docs/adr/README.md) for numbering and status conventions.
