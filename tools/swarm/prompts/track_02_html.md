# Crimson Phase 4 — Track 02: Complete WHATWG HTML5 Tree-Builder & html5lib

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t02-html` (branch `swarm/t02-html`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t02-html`
- You OWN ONLY: `pkg/html/**`
- NEVER touch any file outside `pkg/html/**`. Keep `caps: []` and zero `unsafe` / FFI.

## Mission: 100% WHATWG HTML5 & `html5lib-tests` Conformance
Read `AGENTS.md` and `pkg/html/src/*`.
1. Complete full WHATWG tokenizer states (all comment/bogus-comment/CDATA/DOCTYPE/character-reference/attribute states, zero quadratic backtracking on adversarial inputs).
2. Complete full WHATWG tree-construction insertion modes: foster parenting inside `<table>`, full active formatting element adoption agency algorithm (inner/outer loop bounds per spec), `<template>` content isolation, `<select>` / `<colgroup>` / `<caption>` / `<frameset>` / `<noscript>` modes, full SVG/MathML foreign-content integration points and attribute case tables.
3. Expand `entities.blood` to the full WHATWG named character reference table (2,125 entries via compact binary-searched table, zero runtime startup cost).
4. Gate against `python3 tools/conformance/run_html5lib.py` (clone `html5lib/html5lib-tests` into `vendor/html5lib-tests`) and add comprehensive unit tests in `pkg/html/src/html_tests.blood`.

## Commit Gate
```sh
blood check --db /tmp/crimson-t02-html
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t02-html
blood lint --db /tmp/crimson-t02-html
```
