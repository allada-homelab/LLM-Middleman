---
name: setup-worktree
description: Create an isolated git worktree + branch for feature work
argument-hint: "[branch-name]"
user-invocable: true
disable-model-invocation: true
---

<!-- portable-ok: harnesses that don't substitute $ARGUMENTS leave it literal, which the "else infer it" fallback covers. -->
Set up an isolated worktree for new work (branch name from `$ARGUMENTS`, else infer it):

1. Confirm the current tree is clean (`git status`); stash or commit first if not.
2. Choose a branch name with a `feat/`, `fix/`, or `chore/` prefix. Never use `main`.
3. Run `git fetch origin main`, so the branch starts from the current `main` and not from
   what is checked out here. Then create a **sibling** worktree (outside this repo dir),
   replacing `/` in the branch name with `-` so it stays flat:
   `git worktree add "$(git rev-parse --show-toplevel)-${branch//\//-}" -b "$branch" --no-track origin/main`
4. `cd` into it and install: `just install` (or `uv sync --locked --all-groups --all-extras`).
5. Report the worktree path and branch.

In the dev container the sibling folder is not on the host: recreating the container deletes
it with every uncommitted change. Commit before that, or create the worktree on the host.

Do not create the worktree inside the repo. Remove it when done with
`git worktree remove <path>`.
