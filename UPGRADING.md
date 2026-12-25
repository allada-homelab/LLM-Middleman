# Upgrading

This project was generated from
[allada-homelab/python-template](https://github.com/allada-homelab/python-template)
with [Copier](https://copier.readthedocs.io/). Pull template improvements with
`copier update --trust`.

## How it works

`.copier-answers.yml` (committed, **never hand-edited**) records the answers and the
template version this project was rendered from. `copier update` re-renders against a
newer template version using those answers and three-way-merges the result into your
working tree.

## Routine update

```bash
# Make sure the working tree is clean and committed first.
copier update --trust
```

- `--trust` is required because the template runs post-generation tasks (`uv sync`,
  `ruff format`). Without it copier aborts rather than
  skipping them.
- If `pyproject.toml` changed, re-lock before running the gate: `uv sync --all-groups
  --all-extras` (the update merges the manifest but `uv.lock` is `_skip_if_exists`, so it
  is left as-is and can be stale).
- Review the diff, run the gate (`just lint && just typecheck && just test`), commit.

## Re-answering questions

`copier update` re-asks every question by default, pre-filled with your stored answer —
press enter to keep one. There is no `--defaults=false`; the switches are:

```bash
copier update --trust                     # re-prompt everything (pre-filled)
copier update --trust --skip-answered     # keep every stored answer, no prompts
copier update --trust --skip-answered --ask 'include_*'  # re-ask only matching questions
```

## Conflicts

Files you've edited that the template also changed produce standard merge conflicts
(or `.rej` reject files for non-mergeable hunks). Resolve them as you would a git
merge, delete any `.rej` files, then commit. Files listed under the template's
`_skip_if_exists` (e.g. `uv.lock`, `README.md`, `CHANGELOG.md`, `LICENSE`) are never
overwritten.

## Heavy escape hatch

```bash
copier recopy --trust   # re-render from scratch with current answers (overwrites)
```

Use only when an update is too tangled to merge — it discards template-side history
for the affected files.

## Breaking changes

Template releases that require manual steps (renames, moved files) are called out in
the template's release notes / CHANGELOG. Some are automated via Copier `_migrations`
and run during `copier update`; the rest are documented per release.

### v0.32.6

- No library-facing changes.

### v0.33.0

- pytest moves to pytest 9's native `[tool.pytest]` table with `strict = true`.
  Duplicate parametrize ids now fail collection: give those cases explicit `ids=`.

### v0.34.0

- ty is the editor language server and a non-blocking CI step; basedpyright stays
  the gate. If `uv run ty check` reports findings the project already had, record
  them so the step only shows new ones: add `baseline = "ty-baseline.json"` under
  `[tool.ty]`, run `uv run ty check --update-baseline`, and add
  `/ty-baseline.json linguist-generated=true` to `.gitattributes`. Re-run
  `--update-baseline` after fixing or renaming baselined code (preview feature).

### v0.35.0

- `ty check` now blocks CI and runs in `just typecheck`, next to basedpyright.
  Before updating, clear the project's ty findings, or keep a `ty-baseline.json`
  (see v0.34.0) so only new findings fail. Fix code first; mirror basedpyright's
  excludes, `extraPaths` and per-path rule settings in `[tool.ty.*]` rather than
  turning rules off. ty ignores code-qualified `# type: ignore[x]`: add
  `# ty: ignore[rule]` beside it. Re-run basedpyright after `ty check --fix`,
  which can remove a `cast` basedpyright still needs.

### v0.36.0

- pre-commit runs `ty check` on commit (a local hook, like ruff). A project whose
  ty CI step already passes needs nothing else.

### v0.38.0

- ty turns on eight off-by-default rules (`[tool.ty.rules]`) and fails on
  warnings (`[tool.ty.terminal] error-on-warning`), and ruff adds `ANN001`-`ANN003`,
  `ANN201`/`ANN205`/`ANN206`, `SLF001` (not in tests), `PGH003`, `ISC001`, `N804`
  and `N805`. Run `uv run ty check` and `uv run ruff check .` after updating and fix
  what they report; a project that deliberately runs basedpyright below strict can
  exempt paths from `ANN` in `per-file-ignores` instead.
