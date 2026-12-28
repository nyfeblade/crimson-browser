# Phase 10 development checkpoint

The baseline is `8b9c7a7`. This checkpoint adds browser features and a repeatable JavaScript regression check. The results below come from a local macOS arm64 build with Blood 0.0.25.

## What works

- The CLI and desktop host parse the document once for script and stylesheet discovery. They retain a response slot for failed downloads so later scripts execute in order. Classic scripts can repeat, deferred scripts run after ordinary scripts, and dynamically attached classic scripts can load further scripts. The host checks request policy on initial URLs and HTTP redirects.
- `Page.browsing_contexts()` creates a snapshot with separate nested documents for `srcdoc` and `about:blank`. The engine checks origins, invalidates stale handles on navigation, and queues string messages. The CLI exposes the tree as JSON with `./bin/crimson-cli frames <url>`.
- The desktop browser supports drag selection, highlights, copy and paste shortcuts, and Unicode text input. Paste appends to a focused editable field and respects its length limit. Closing a tab preserves the other tabs and their JavaScript state.
- The JavaScript VM handles sparse array callbacks, inherited indices, callback receivers, mutations during iteration and more primitive conversions. The upstream sample measures three specific areas.

| Upstream Test262 group | Baseline | Checkpoint | Cases |
| --- | ---: | ---: | ---: |
| Array.prototype.map | 39 | 185 | 216 |
| Array.prototype.filter | 61 | 199 | 242 |
| Addition | 31 | 41 | 48 |
| **Total** | **131** | **425** | **506** |

Each file runs once in default mode with the upstream harness. All 131 previous passes held. The sample still has 81 failures and does not measure overall ECMAScript compatibility.

## Verification

The local run passed all 1,487 memory-scrubbed workspace tests, 515 built-in checks, 18 CLI smoke checks and three offline host tests. Type checking and lint passed. Both release builds succeeded. The sandboxed CLI worker completed navigation, evaluation, rendering and shutdown. The desktop app opened for a one-frame smoke test. Clipboard handling was tested through the input code without modifying the operating system clipboard.

All 11 Crimson fixture PNGs matched the baseline byte for byte at 960 × 600. All 11 still had pixel differences against Chromium at tolerance 8. The built-in checks and the upstream sample are reported separately.

After the [release build](../README.md#quick-start), run the local checks from the repository root.

```sh
python3 tests/regressions/test_phase10.py
python3 tools/oracle/oracle.py smoke
python3 tools/conformance/scorecard.py --conformance
```

To reproduce the upstream sample, use a clean checkout of the pinned revision. Omit the clone step if the checkout already exists.

```sh
git clone --filter=blob:none --no-checkout https://github.com/tc39/test262.git vendor/test262
git -C vendor/test262 sparse-checkout init --cone
git -C vendor/test262 sparse-checkout set harness test/built-ins/Array/prototype/map test/built-ins/Array/prototype/filter test/language/expressions/addition
git -C vendor/test262 checkout --detach 3bdf15a6e251c469fea90cc613486b84272785a7
python3 -B tools/conformance/test262_sample.py --json-out out/test262-sample.json
```

CI checks each path in [the pass list](../tools/conformance/test262_sample_passes.txt). Losing one pass fails the run even if other files improve. After reviewing newly passing cases, run the sample with `--record` and commit the updated list. The recorder refuses to drop a passing case.

## Remaining work

1. Connect the frame tree to child rendering, host navigation and JavaScript `window.postMessage`. Remote children remain pending until a host supplies a document. Child scripts do not yet run. The tree is bounded to 32 slots and eight levels of nesting.
2. Implement asynchronous script scheduling and events, dynamic modules and XMLHttpRequest. The current loader fetches synchronously with limits of 16 distinct parser URLs, 64 external executions, 256 scheduled steps and eight dynamic requests per document.
3. Add dedicated web workers, live observer delivery, `getComputedStyle()` and CSSOM restyling. The existing sandboxed CLI worker exercises process isolation, a separate feature.
4. Exercise native clipboard round trips on supported desktops. Expand real-page, SVG and upstream WPT coverage, and reduce the remaining Test262 and Chromium differences.
