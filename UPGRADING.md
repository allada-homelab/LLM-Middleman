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

- `--trust` is required because the template declares tasks and migrations; without it
  copier aborts. An update runs only the migrations. The tasks run once, on first copy.
- Run it on the host. The template repository is private and the dev container has no GitHub
  login, so in there it stops at the fetch, before it changes anything.
- Re-lock and reinstall before running the gate: `uv lock && just install`. The update
  merges `pyproject.toml` but leaves `uv.lock` as it is (`_skip_if_exists`), so it can be
  stale; the git hooks in `.git/hooks` are not part of the update either.
- `git diff .copier-answers.yml` should show only `_commit` and new questions. `--defaults`
  replaces a stored answer that the template no longer accepts with the default, without a word.
  Then start again and pass a valid answer with `-d`.
- Review the diff, run the gate (`just lint && just typecheck && just test`), commit.

## Re-answering questions

`copier update` re-asks every question by default, pre-filled with your stored answer —
press Enter to keep one. The switches are:

```bash
copier update --trust                     # re-prompt everything (pre-filled)
copier update --trust --skip-answered     # prompt only for new questions and invalid answers
copier update --trust --skip-answered --ask 'include_*'  # re-ask only matching questions
copier update --trust --defaults          # no prompts; new questions get their default
copier update --trust --defaults -d include_docs_site=true  # change one answer, no prompts
```

Some answers need more than the update:

- **Turning a feature off** deletes the files it shipped, your edits included, without a
  conflict. Before you commit, list them with `git diff --diff-filter=D --name-only` and
  `git restore <file>` what you still need.
- **`pkg_dist_name`**: your edits and your own modules do not follow to the new package. Rename
  first (`git mv`, search and replace), commit, then change the answer.
- **`license`**: an existing `LICENSE` is never overwritten. Delete it and commit, then change
  the answer, and fix the badge in `README.md` by hand.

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

Use only when an update is too tangled to merge: it replaces your edits to template-managed
files, uncommitted ones included. Commit first, then restore what you need from git.

## Breaking changes

Releases that need a manual step are listed below. The notes of every release are the message
of its [tag](https://github.com/allada-homelab/python-template/tags). Copier `_migrations`
handle moved files during `copier update`.

### v0.32.6

- `python_min` no longer offers 3.11. A project that chose it moves to 3.13; pass
  `-d python_min=3.12` to the update to keep a lower minimum.

### v0.33.0

- The agent guard hook blocks commits on `main` and pushes to it.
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

### v0.42.0

**Before you update**

- The step that moved `CLAUDE.md` to `AGENTS.md` is gone. A project from before v0.29.0
  updates to v0.41.0 first (`copier update --trust --vcs-ref v0.41.0`), commits, and then
  updates again. A direct update can delete `CLAUDE.md`, edits included, without a warning;
  the file is then still in your git history.
- The template refuses more answers: a `pkg_dist_name` that is `tests` or a common standard library
  module, an `author_email` that is not a bare address, a `description` that is empty or longer
  than 600 characters. An update with `--defaults` replaces such an answer with the default, so pass
  a valid one with `-d`. For a new `pkg_dist_name`, first do the rename step under "Re-answering
  questions".

**Right after the update, in this order**

- The update can report a conflict around the `ty` hook in `.pre-commit-config.yaml`, if you
  added that hook yourself before v0.36.0. Delete your `ty` hook and keep the template's,
  which has `--all-extras`; keep any other hook of yours inside the markers. Earlier updates
  could leave both in the file without a conflict, so delete a second `id: ty` there too.
- If the update reports a conflict in `.claude/hooks/deny-guardrails.sh`, take the template's
  version, add your own rules back, and run your tests of the hook. With your side kept, the
  hook can stop with an error, and then it refuses nothing.
- The hooks now need a `uv.lock` that uv can read. While it is missing, or has conflict markers
  in it, every commit stops with uv's message. Resolve `pyproject.toml` first, then run
  `git show HEAD:uv.lock > uv.lock && uv lock` (only `uv lock` if the file was never there),
  add the file and commit again. A lock that is only out of date does not stop a commit.
- Run `just install` once: the git hooks now start through `uv run --frozen pre-commit`, so
  they work on the host, in every dev container and in every worktree, wherever `uv` is on
  `PATH` or in one of its usual folders. Until then the old hooks stay, and a commit can fail
  with "`pre-commit` not found".
- pre-commit now finds the conflict markers that `copier update` leaves, and duplicate keys in
  YAML files and in `.claude/settings.json`, where the update can leave two `permissions`
  blocks. Run `uv run --frozen pre-commit run --all-files` after updating. Two things that
  passed before now fail, and need an `exclude` on the hook: a line of exactly seven `=`
  (`check-merge-conflict`), and a YAML file with several documents or with custom tags such as
  Compose's `!reset` (`check-yaml`).
- The pinned CI images moved from `.github/*.Dockerfile` to `ci-images/*.Dockerfile`:
  GitHub refuses Dependabot's docker pull requests for files under `.github/`. The update
  carries your edits along. Change any workflow of your own that reads an old path.
  `copier recopy` does not carry them: copy your edits to the new files and delete the
  old ones.
- The discussion form moved the same way, from `questions.yml` to `q-a.yml`. GitHub shows a
  form only in the category whose slug is the file's name, and no default category is
  called `questions`.

**What can turn red**

- ruff now accepts `–`, `‘`, `’` and `×` in text. A `noqa: RUF001` written for one of them is
  unused and fails the lint step: `uv run ruff check --fix .` removes it.
- The secret scan in CI now reads merge commits, old ones too. If it reports a secret, rotate it
  first, then add the printed fingerprint to `.gitleaksignore`. The scan now also fails when git
  prints a message, such as a warning about `.gitattributes`: fix what the message names.
- `UV_FROZEN: "1"` is now set in `ci.yml`: `uv run`
  no longer resolves again. A step of your own that runs `uv lock` needs `UV_FROZEN: "0"` in its
  `env`. From uv 0.14 on, so does `uv run --script` for a script without a lock file.
- `tests/test_packaging.py` fails when the wheel leaves out a package under `src/`, and names
  the lists to change. Delete it if you build with another tool than hatchling.

**On your machine**

- Recreate the dev container (`devcontainer up --remove-existing-container`), because an
  existing one does not take the new settings. If you use Claude Code in it, first run
  `cp ~/.claude.json ~/.claude/.claude.json` in the old container: that keeps your account,
  MCP servers and folder trust. Later rebuilds keep them without this step.
- The dev container no longer gets tokens, passwords, or URLs with a login in them from the
  host's git config (the rules are in `docs/devcontainer.md`). If git in the container relied
  on one of them, use SSH, or run `gh auth login` in the container.
- If your git config is `~/.config/git/config`, an earlier version may have left an empty
  `~/.gitconfig` on the host, which hides your file from `git config --global`. The dev
  container reads the right file now. Delete the empty one to repair the host too.

**Coding agents**

- On a `main` checkout the guard hook now also refuses the usual pushes that name no
  branch: `git push -q`, `git push origin HEAD`, `git push 2>&1 | tail`. Create a branch
  first, in a command of its own. `git push --tags` still works. A few forms still get
  through, such as `git push -o ci.skip origin` and
  `git push origin "$(git branch --show-current)"`, so protect `main` on GitHub as well.
- The hook no longer refuses a command because of what a quoted text, a heredoc or a
  comment says, unless the command also names something that can run a text: a shell, `ssh`,
  `eval`, `source`, `.` or `trap`. It needs `jq`, and `awk` to tell text from commands:
  without `awk` a mere mention counts too, on `main` more often than before. It stops slips
  and is no sandbox: a command in a script, in a variable or in `python3 -c "…"` gets through.
- `.claude/settings.json` now also refuses `cat`, `head` and `tail` on `.env*` in any
  folder and `grep` on `.env*` in the current one, and lets agents read and edit
  `.env.example` again. Deny rules can't stop every way to read `.env`
  (`grep KEY config/.env`, `grep -r KEY .`, `cat .e*`, `nl .env*`); only Claude Code's
  sandbox can.
- `.claude/settings.json` no longer allows all of `git diff`, `git log` and `git show`,
  because `--output=<file>` writes any file. Claude Code runs read-only git without a
  rule, but asks for a few forms, such as an unquoted `*.py`.

**Once per repository**

- A setup step that an update cannot add to your `README.md`: turn on Dependabot alerts and
  security updates (Settings → Advanced Security). Without them Dependabot opens version bumps
  but no security fixes.

### v0.43.0

- `python_min` now offers 3.14. If you raised `requires-python` to 3.14 by hand, pass
  `-d python_min=3.14` to the update, and later updates keep it.
- The git hooks refuse a commit on `main` or `master`. Create a branch first, or run
  `SKIP=no-commit-to-branch git commit …` for the rare commit that has to go there. A script of
  yours that commits on `main`, or runs `pre-commit run --all-files` there, needs that `SKIP` too.
- The dev container's scripts for native Windows are gone: `.devcontainer/initialize.cmd` and
  `host_setup_scripts/start-host-ssh-agent-windows.ps1`. They were never tested on Windows. The
  update deletes both, with any edits you made to them. On Windows, clone the project inside
  WSL and start the container from there.

### v0.44.0

- The git hooks now also run ShellCheck on shell scripts. Only an error fails, not a warning. If
  you already have a `shellcheck` hook, the file now has two: delete one.
- A test that takes longer than 5 minutes now ends the whole test run, also while it waits at a
  breakpoint in an editor. If you need more, raise `faulthandler_timeout` in `pyproject.toml`.
- `.claude/settings.json` now also refuses to read `.env` and `.env.local` outside the project,
  for example in the main checkout of a worktree, and any `*.pem` or `*.key` in the project. For
  one that agents may read, such as a public CA certificate, add `"Read(!certs/ca.pem)"` below
  those lines.
- The entries under `[tool.hatch.build.targets.sdist]` now start with `/`. Without it, `README.md`
  also packs the one of every other folder. If you added entries, the update stops with a conflict
  there: keep yours, and put a `/` in front of them.

### v0.45.0

- ruff adds the `ASYNC` rules, without `ASYNC109`. They report calls that block the event loop in an
  `async` function, such as `time.sleep`, `subprocess.run` or `Path.read_text`. Run
  `uv run ruff check .` after updating. To fix a report, use the async version, such as
  `await asyncio.sleep(1)`, or move the call to a thread: `await asyncio.to_thread(path.read_text)`.
  Where blocking does no harm, as in many tests, scripts and benchmarks, add `"ASYNC"` to the entry of
  those files under `[tool.ruff.lint.per-file-ignores]`, or `# noqa: ASYNC240`, with the reported
  code, to one line.
- ruff also adds rules that find bugs: `DTZ`, `FAST003`, `PLE`, `PLW1510` and 20 single ones, listed
  under `select` in `pyproject.toml`. `B008` is no longer ignored. `uv run ruff rule <code>` explains a
  report. These can turn up in working code:
  - `PLW1510`: `subprocess.run` without `check=`, so the script goes on when the command fails. Pass
    `check=True`, which raises an error. Pass `check=False`, which is what ruff suggests, only where
    the code reads `returncode` or a failure does no harm. Don't ignore the rule for the whole project
    or a whole folder: that hides the commands whose failure nobody notices.
  - `DTZ`: a date without a time zone, such as `datetime.now()`. Use `datetime.now(UTC)`. Python can't
    compare a date that has a zone with one that has none, so change both sides.
  - `FAST003`: the route has `{thread_id}`, but the function has no parameter of that name, so FastAPI
    can answer every call with a 422. Give the parameter the name in the route. If the function does
    not use it, add `# noqa: ARG001` instead of an underscore.
  - `B008`: a call as a default, such as `at=datetime.now(UTC)`, runs only once, at import. Use `None`
    as the default and make the call in the function. FastAPI's own, such as `Depends()`, are allowed.
    For another framework that works this way, add the call, such as `"typer.Option"`, to
    `extend-immutable-calls` in `pyproject.toml`.
- ruff no longer reports `S603` (a `subprocess` call with a variable in it), nor `S607` (a program
  without its full path) in `tests/`. A `# noqa` for one of them is now reported as unused:
  `uv run ruff check --fix .` removes it, with any reason written behind it.
- ty adds three rules. They need ty 1.5: with an older one, `ty check` fails with
  ``Unknown rule `non-exhaustive-match` ``. `uv lock` alone keeps the old version, so run
  `uv lock --upgrade-package ty`. Then run `uv run ty check` and fix what it reports:
  - `division-by-zero`: the code divides by an integer that is 0, such as a counter that no line
    raises. Raise the counter, or check for 0 first. The report can be wrong when a method raises the
    counter, as in `self.n = 0; self.fill(); return 1 / self.n`: ty does not look into `fill`. If 0
    can't happen there, or the division by zero is on purpose, add `# ty: ignore[division-by-zero]` to
    the line.
  - `non-exhaustive-match`: no `case` handles one of the possible values, for example a new member of an
    enum. Add the `case`, or `case _: pass` if nothing should happen for the rest.
  - `mismatched-enum-name`: in `Shade = Enum("Shadow", "LIGHT DARK")` the two names differ, and
    `pickle` can't save a member of such an enum. Use the same name twice.
- `[tool.ty.terminal]` is gone from `pyproject.toml`. ty fails on warnings without it.
