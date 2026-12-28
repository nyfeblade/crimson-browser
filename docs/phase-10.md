# Phase 10 development milestone

The integration branch started at `8b9c7a7`. Local release builds use Blood 0.0.25 on macOS arm64. This milestone measures the engine before the separate extension host work.

## Upstream checks

| Pinned Test262 group | Phase 9 | First checkpoint | Phase 10 | Cases |
| --- | ---: | ---: | ---: | ---: |
| Array.prototype.map | 39 | 185 | 216 | 216 |
| Array.prototype.filter | 61 | 199 | 242 | 242 |
| Addition | 31 | 41 | 48 | 48 |
| **Total** | **131** | **425** | **506** | **506** |

All 81 outstanding cases from the first checkpoint now pass. Each file runs once in default mode with the upstream harness. Four files use the host realm bridge. The changes cover constructor and species semantics, sparse arrays, primitive conversion, BigInt, resizable views, and reference errors. The results apply to these files and this mode only.

The separate WPT sample checks 184 HTML trees from `blocks`, `comments01`, `entities01`, `entities02` and `tables01`. It also compares 13 flexbox `align-self` pages with their references at 800 × 600, 1× and zero pixel tolerance. All 197 pass. The CI pass lists protect individual cases in both suites.

## Browser behavior and limits

- The shared host loads classic, deferred, asynchronous and dynamic scripts, resolves bounded module graphs and dispatches load/error events. Cross-origin modules require anonymous HTTPS, a permitted CORS response and a JavaScript MIME type. Cross-origin redirects and credentialed cross-origin modules are blocked. I/O within a host turn is synchronous. The loader bounds distinct parser URLs at 16 and dynamic requests at eight. XHR supports asynchronous text and JSON responses, cancellation and same-origin policy.
- Nested browsing contexts support rendered child documents, navigation, input, script execution, sandbox checks and origin-checked messages. The limit is 32 slots and eight levels. Run `./bin/crimson-cli frames <url>` to inspect the frame tree.
- Up to eight dedicated workers use separate JS heaps, cooperative turns and JSON-compatible messages. Shared workers, transferable objects and parallel OS threads remain outside this implementation.
- Layout drives observer delivery and computed style updates. CSSOM edits trigger restyling. Computed-property coverage remains partial. Flex alignment, baseline layout, named colors, SVG sizing and child clipping have regression tests.
- Desktop selection and clipboard operations validate the current layout. Hidden or detached inputs, including those in child documents, cannot retain paste access. Native clipboard testing used a private macOS pasteboard. Full keyboard and clipboard round trips on other desktops still need testing.
- The numeric loop tier specializes eligible hot loops and falls back to the interpreter. In 21 alternating release CLI pairs including startup, the median numeric `for` case fell from 23.925 ms to 6.805 ms, and the numeric `while` case fell from 13.261 ms to 6.459 ms. A callback fallback rose from 16.372 ms to 16.738 ms. These are isolated workloads.
- IndexedDB and localStorage exist in the JavaScript session. The HTTP resource cache is in memory. A disk-backed storage component exists, but ordinary desktop browsing does not yet restore these stores after restart. Cache Storage and sessionStorage remain future work.

## Generated rendering cases

Build the release CLI and set `CHROME` to a local Chromium executable. Each run needs a fresh output directory.

```sh
python3 -B tools/oracle/combinations.py --out out/quick --pairwise
python3 -B tools/oracle/combinations.py --out out/full --jobs 3
python3 -B tools/oracle/combinations.py --out out/replay --case plain-grid-class-wide
python3 -B tools/oracle/combinations.py --out out/next --baseline out/full/report.json
```

Five HTML structures, six CSS variants, four script modes and two viewport sizes produce 240 standalone pages. The quick run covers all 104 pairs of settings in 30 pages. Keep the full run for interactions across three or more factors. Each case saves HTML and both PNGs. A match allows up to eight levels per channel at every pixel by default. A lost baseline match, an execution error or a timeout fails the run. Use `--strict` to fail on any out-of-tolerance difference. Compare on the same machine with the same fonts, browser and tolerance. A `smallestMismatch` points to a measured simpler variant at that viewport. It may have a different cause.

On macOS arm64 with Chrome for Testing 161.0.8219.4, **192 of 240** pages matched. Of those, 184 were identical and eight more passed at tolerance 8. All 48 text cases still differed. No cases errored or lost a previous match. The pairwise run matched 24 of 30.

| Rendering checkpoint | Matches | Differences |
| --- | ---: | ---: |
| Before grid sizing (`b085212`) | 85 | 155 |
| Automatic grid tracks (`93b3365`) | 101 | 139 |
| Inline baselines, margins, font metrics and paint edges | 192 | 48 |

The default serif face has separate measurements and glyph cache entries. The software renderer positions outline glyphs at quarter-pixel horizontal intervals. The glyph cache includes that position in its key and retains its 2,048-entry default limit. Compared with `5ee8b6e`, pixels outside tolerance fell from 15,372 to 11,042 across the 48 text pages and from 477,582 to 445,580 across the 11 broader fixtures. All 59 improved at the same tolerance. None became a match.

The generated pages only cover initial rendering. They do not estimate live site compatibility. Animation timing and interaction after load still need broader comparisons.

To check grid item positions independently of text rasterization, run the following command.

```sh
python3 -B tools/oracle/grid_tracks.py --out out/grid-tracks.json
```

The sizing model and Chromium agreed on 792 row and 792 column layouts within 0.05 CSS pixels. Crimson matched 1,152 of 1,584 before the grid change and all 1,584 afterward. The model uses fixed-size items, one per track, and excludes overflow. It varies track sizing, gap, alignment and available space.

Compare two release binaries on the same machine. The script checks the loaded file and byte count, alternates run order, and saves the raw pairs and both binary hashes. The four workloads cover 32 grids with 384 items, `about:crimson`, the typography article and the financial table.

```sh
python3 -B tools/oracle/compare_speed.py /path/to/old/crimson-cli bin/crimson-cli --pairs 40 --out out/speed.json
```

For each workload, `total1xUs` measures page processing plus 1× paint after warming the glyph cache. The median paired percentage is negative when the second build is faster. It excludes process startup, font loading, network time and PNG encoding.

To profile a single case with Blood 0.0.25, run the command below. It measures the entire CLI process including startup, rasterization and PNG encoding.

```sh
blood profile --bin "$PWD/bin/crimson-cli" --alloc --runs 1 --warmup 0 -- render out/replay/plain-grid-class-wide/case.html out/profile.png 960 480 1
```

## Image loading

The CLI and desktop load ordinary images and CSS backgrounds eagerly. For `<img loading="lazy">`, Crimson looks ahead one viewport beyond each edge. The desktop checks again after scrolling, resizing and live layout changes. The 48-attempt limit covers the whole document, including blocked and failed requests. The CLI processes requests synchronously before capturing the initial viewport.

The desktop fetches and decodes images on two Blood workers. The event loop can paint and handle input while both slots are busy. Switching tabs preserves work for the original document. Closing or reloading a tab drops late results, including cookie and cache updates. Those jobs can still occupy their slots until they finish. The initial document, stylesheets, fonts and scripts can still block the UI.

Run the offline regressions with `BLOOD_RT_SCRUB=1 blood test pkg/net/ pkg/engine/ apps/crimson-host/ apps/crimson-browser/`. They check both directions of scrolling, fixed ancestors, shared sources, `srcset`, changes to page styles and sources, the request limit, policy denial, stale replies, the cache byte budget and the pixels painted after a late decode. These checks cover native images. They do not measure script-driven galleries or lazy iframes.

Layout checks preceding `<picture>` sources in order, skipping unsupported MIME types and media conditions that do not match. It resolves width descriptors against `sizes` or the viewport width. Lazy images can use their laid-out width with `sizes="auto"`. Resizing reruns selection before request discovery. The density target remains fixed at 2×, independent of raster scale. A higher-density embedded candidate can satisfy the request without a network fetch. Selection cannot inspect the host's HTTP cache.

With Chrome for Testing 161.0.8219.4 at 2×, ten examples at 320, 640 and 1,024 CSS pixels yielded 30/30 matching source choices for local files and 30/30 for embedded SVGs, up from 11/30 and 7/30 at `b85ae03`. Sixteen additional combinations of external and embedded sources also matched. These checks identify the chosen source from the rendered color and Chromium's `currentSrc`. They are separate from the 240 generated pages.

### Image dimensions after decoding

Crimson uses the selected image's natural dimensions and density when CSS leaves a dimension automatic. HTML width and height supply defaults that CSS can override. Before decoding, an image can still occupy a provisional box. For example, a 120 × 40 SVG displayed at a width of 180 CSS pixels previously kept a height of 135. It now takes 60 pixels, moving the next block and its hit target up 75 pixels. Adjacent solid backgrounds and image edges round in CSS pixels before display scaling. Layout keeps fractional coordinates.

An offline comparison against Chrome for Testing 161.0.8219.4 covered 20 sizing examples, PNG and SVG, and viewport widths of 320 and 480 CSS pixels. Each scale uses the same 80 combinations. The geometry check compares the image rectangle and the next block's top edge within 0.05 CSS pixels. The screenshot check allows a maximum difference of 8 per channel. These simple solid-color cases are separate from the generated pages above.

| Display scale | Geometry at `74c9efc` | Geometry now | Screenshots at `74c9efc` | Screenshots now | Exact now |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1× | 16/80 | 80/80 | 14/80 | 80/80 | 76/80 |
| 2× | 16/80 | 80/80 | 14/80 | 80/80 | 75/80 |

## Local verification

All 1,722 memory-scrubbed tests, 515 built-in checks, 18 CLI smoke checks, 10 host tests and 12 extension tests passed. Type checking, zero-finding lint, both release builds and the sandboxed CLI renderer round trip passed. All 11 broader fixtures at 960 × 600 still differ from Chromium at tolerance 8. Each had fewer differing pixels than at `b085212`. The total fell from 951,720 to 445,580 across those 11 images. The reference images in the upstream sample exercise different cases.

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

To run the pinned WPT sample, use the same revision and sparse checkout as CI.

```sh
git clone --filter=blob:none --no-checkout https://github.com/web-platform-tests/wpt.git vendor/wpt
git -C vendor/wpt sparse-checkout init --no-cone
git -C vendor/wpt sparse-checkout set --no-cone '/html/syntax/parsing/resources/*.dat' '/css/css-flexbox/align-self-*.html' '/css/css-flexbox/reference/align-self-015-ref.html' '/css/reference/ref-filled-green-100px-square.xht' '/css/reference/ref-filled-green-200px-square.html'
git -C vendor/wpt checkout --detach 66e15b9aa6c1b32b58fcc693237ea83a25262b27
python3 -B tools/conformance/wpt_sample.py --json-out out/wpt-sample.json
```
