---
type: gotcha
title: "Dependabot Updates red: drop the template's docker entry (no Dockerfiles in .github)"
description: "Dependabot Updates goes red with `No Dockerfiles nor Kubernetes YAML found in /.github`: a python-template update re-added the docker entry; drop it, because this HACS repo has no Dockerfiles."
tags: [ci, maintenance, python-template]
generated: {by: okf-wiki/sonnet, at: 2026-12-04T21:41:27Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:41:48Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/sonnet, at: 2026-12-04T21:41:27Z, commit: a4bba55f3eeb}
sources:
  - {id: s1, resource: https://github.com/allada-homelab/LLM-Middleman/pull/137, title: "red-main: drop docker dependabot entry for /.github (Dependabot Updates)"}
  - {id: s2, resource: https://github.com/allada-homelab/LLM-Middleman/pull/129, title: "chore: update to python-template v0.32.0"}
---

# Dependabot Updates red: drop the template's docker entry (no Dockerfiles in .github)

## Symptom

The weekly Dependabot Updates scheduled run fails with
`dependency_file_not_found: "No Dockerfiles nor Kubernetes YAML found in /.github"`[^s1].
Seen on python-template v0.32.4 (the config it shipped).

## What fails

A `package-ecosystem: "docker"` entry with `directory: "/.github"` in
`.github/dependabot.yml` — inherited from python-template, where consumer repos keep CI
image pins in `.github/*.Dockerfile`. This repo has no Dockerfiles in `.github/`, so every
weekly run errors on the entry and the workflow goes red[^s1].

## What works

Drop that one entry. The `uv`, `github-actions`, `pre-commit` and `devcontainers` entries
remain, so dependency coverage is unchanged[^s1].

## Why

PR #129's conflict notes called the entry "inert here (no `.github/*.Dockerfile`)" and kept
the template side[^s2]; PR #137 proved it is not inert — Dependabot errors when the manifest
file is missing[^s1]. The current `.github/dependabot.yml` has no docker entry and no comment
recording why, so a template update that ships the entry (v0.32.0 did, PR #129) brings it back. Re-delete it
during the update ([the update runbook](./copier-update-for-hacs-integration.md)).

## Verify

- `.github/dependabot.yml` :: /package-ecosystem: "docker"/ => 0
