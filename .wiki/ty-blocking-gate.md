---
type: convention
title: "ty is a blocking gate: pair its ignores with pyright's or restructure"
description: "Suppressing a type error here needs `# ty: ignore[<rule>]` beside any `pyright: ignore[...]` — ty is a blocking gate with its own rules; prefer restructure (cast, widened annotation)."
tags: [ci, maintenance]
generated: {by: okf-wiki/unknown, at: 2026-12-04T20:40:34Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:40:32Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/unknown, at: 2026-12-04T20:40:34Z, commit: 11fb9b32c7c1}
sources:
  - {id: commit-549e183, kind: commit, resource: 549e183 Make ty a blocking type check (#148), note: "Deleted [tool.ty] baseline and ty-baseline.json; removed continue-on-error from lint.yml; added `uv run ty check` to `just typecheck`."}
  - {id: ty-version, kind: note, resource: version not recorded, note: Brief did not record the ty version the behaviour was observed on.}
---

# ty is a blocking gate: pair its ignores with pyright's or restructure

## Rule

`uv run ty check` is a blocking gate in CI and in `just typecheck`, alongside
strict basedpyright. ty uses its own rule names, so a `pyright: ignore[...]`
does not silence it: when a suppression is unavoidable, put `# ty: ignore[<rule>]`
on the same line. Prefer restructuring — `cast()`, a widened annotation — over a
second ignore.

## Why

Commit 549e183 (PR #148) made ty blocking: it deleted the `[tool.ty]` baseline and
`ty-baseline.json`, removed `continue-on-error: true` from `.github/workflows/lint.yml`,
and added `uv run ty check` to `just typecheck`.[^commit-549e183] New ty findings now
fail the build, so a pyright-only suppression leaves the ty gate red.

Doc to fix (do not edit under this concept): CONTRIBUTING.md still calls ty
"non-blocking" ("its findings appear as PR annotations"), stale since 549e183.

## Example

Paired ignores, `tests/conftest.py`:[^commit-549e183]

```python
return conversation.ToolResultContent(  # pyright: ignore[reportCallIssue]  # ty: ignore[missing-argument]
    tool_result=data,  # pyright: ignore[reportCallIssue]  # ty: ignore[unknown-argument]
```

When even ty's own model rejects valid code, `tests/test_config_flow.py` pairs ignores
with an explanatory comment: "ty cannot subclass a `type[X]` returned by a factory call;
the class is valid at runtime."` — `# type: ignore[misc]  # ty: ignore[unsupported-base]`.

Restructure instead: `tests/test_backends_base.py` replaced
`_MissingStreamAdapter(hass, session, {})  # type: ignore[abstract]` with
`cast("Any", _MissingStreamAdapter)(hass, session, {})` — no second ignore needed.

## Verify

- `tests/conftest.py` :: `ty: ignore`
