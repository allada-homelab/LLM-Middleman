---
name: update-project
description: Update this project to the latest version of the Copier template it was generated from (copier update). Use when the user wants to pull template improvements/upgrades into this project, sync with the upstream template, or run copier update. See UPGRADING.md for details.
---

# Update this project from its template

This project was generated with [Copier](https://copier.readthedocs.io/); `.copier-answers.yml`
records the source template, the answers, and the version. `copier update` re-renders against a
newer template version and three-way-merges the result into the working tree. Requires `copier`
(`uv tool install copier` or `uvx copier`).

## Steps

1. **Clean tree first.** `git status` — commit or stash any changes. `copier update` refuses to run
   on a dirty tree, and a clean baseline makes the merge reviewable.
2. **Update.** Run this step on the host: the template repository is private, and the dev container
   has neither copier nor a GitHub login. To run it in there, use `uvx copier` after `gh auth login`
   and `gh auth setup-git`.
   ```bash
   copier update --trust --defaults
   ```
   - `--defaults` is required for non-interactive (agent) runs — without it copier prompts for any
     unanswered question and fails on a non-TTY stdin. A human in a real terminal may omit it.
   - `--trust` is required because the template declares tasks/migrations (Copier blocks them
     otherwise). The `_tasks` themselves only run on first copy, not on update (see step 4).
   - To re-answer the questions, run it in a terminal without `--defaults`; to skip ones already
     answered, add `--skip-answered` (`-A`). To change one answer without prompts, add
     `-d include_docs_site=true` to the command above.
3. **Resolve conflicts.** Edited files that the template also changed produce normal merge
   conflicts or `.rej` reject files — resolve them like a git merge, then delete any `.rej` files.
   Files in the template's `_skip_if_exists` (`uv.lock`, `README.md`, `CHANGELOG.md`, `LICENSE`)
   are left untouched.
   - In files the template owns (hooks, workflows, config), take the template side, then add this
     project's own lines back. In `pyproject.toml`, keep this project's dependencies.
   - Check for what a merge gets wrong without a conflict marker: explain every dependency line
     that `git diff HEAD -- pyproject.toml` removes, and look for a repeated hook id in
     `.pre-commit-config.yaml` (only `gitleaks` is there twice on purpose) and a repeated table in
     `pyproject.toml`.
   - `git diff HEAD -- .copier-answers.yml` should show only `_commit` and new questions. `--defaults`
     replaces a stored answer that the template no longer accepts with the default, without a word.
     Then restore the tree and repeat step 2 with a valid answer (`-d question=value`).
4. **Re-lock, re-sync and reinstall the git hooks.** Post-generation tasks (e.g. `uv sync`) only run
   on first copy, not on update, and an update never touches the hooks in `.git/hooks`:
   ```bash
   uv lock && just install
   ```
5. **Run the gate** before committing:
   ```bash
   just lint && just typecheck && just test
   ```
6. **Commit** the update (the bumped `.copier-answers.yml` plus merged changes).
7. **Recreate the dev container** if `.devcontainer/` changed (`devcontainer up
   --workspace-folder . --remove-existing-container`): an existing one keeps its old settings.
   Read the new entries in `UPGRADING.md` first; some name a step to do before.

## Escape hatch

If an update is too tangled to merge, `copier recopy --trust --defaults --overwrite` re-renders from
scratch with the current answers (overwrites template-managed files) — use sparingly, then reconcile.

## Breaking changes

`UPGRADING.md` lists the releases that need a manual step. Moved files are handled by Copier
`_migrations` during `copier update`.
