---
type: reference
title: "HACS: one integration per repository; a two-domain monorepo is manual-install-only"
description: "Planning a second HACS integration or a co-located backend service: HACS manages exactly one integration per repo (only the first domain), so a two-domain monorepo is manual-install-only."
tags: [hacs, home-assistant, maintenance]
generated: {by: okf-wiki/pi, at: 2026-12-04T20:45:03Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:42:11Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/unknown, at: 2026-12-04T20:42:15Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/pi, at: 2026-12-04T20:45:03Z, commit: 11fb9b32c7c1}
sources:
  - {id: s1, resource: docs/knowledge/05-architecture-decisions-and-tradeoffs.md, title: Decision 4 — Two repos / one integration per repo (HACS reality)}
  - {id: s2, resource: docs/knowledge/03-the-shim.md, title: HACS note (why its own repo)}
  - {id: s3, resource: docs/knowledge/06-glossary-and-references.md, title: References — HACS integration publishing docs URL}
---

# HACS: one integration per repository; a two-domain monorepo is manual-install-only

## What

HACS enforces exactly one integration per repository: the publish docs state verbatim *"There must
only be one integration per repository … only the first one will be managed"* as quoted in
Decision 4 of the architecture log [^s1]. A HA integration must also live at
`custom_components/<domain>/`, which a backend service (e.g. a FastAPI app) cannot be, so a
second agent type folded into an existing integration's repo cannot ride HACS. Consequence
(Deprecated Decision 4 option (a)): a two-domain monorepo is **not viable for HACS** — only the
first domain is managed — and works only for manual installs [^s1].

## Where

- `docs/knowledge/05-architecture-decisions-and-tradeoffs.md` — Decision 4: the shim got its own
  HACS repo (`LLM-Middleman`) because of this rule; folding it into `LLM-Home-Controller` as a
  second passthrough agent type was rejected on this ground (product identity was the deciding
  factor, mechanics secondary).
- `docs/knowledge/03-the-shim.md` — repeats the rule (its own-HACS-repo note); the
  https://www.hacs.xyz/docs/publish/integration/ URL itself is cited in
  `docs/knowledge/06-glossary-and-references.md` [^s3].

## Caveats

- Version not recorded: the HACS rule is quoted from repo docs, not re-fetched live from
  hacs.xyz; assume it still holds but re-check before acting on it.
- No statement of this constraint appears in README.md, AGENTS.md, CONTRIBUTING.md or
  docs/implementation/ — the knowledge docs are the only in-repo record.

## Verify

- `docs/knowledge/05-architecture-decisions-and-tradeoffs.md` :: `one integration per repository`
