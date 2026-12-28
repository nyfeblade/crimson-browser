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

These 240 pages cover initial rendering. The separate background suite matched 63/63 images at tolerance 8, up from 9/63 on `c762b94`. Six images matched exactly.

### Rendering after scrolling

The scroll oracle uses Node with `playwright-core` and the Chromium executable selected by `CHROME`. It opens local HTML offline, waits for compositor frames, checks that two reference captures agree, then compares a fresh Crimson render at the same offset. The CLI can omit its host scrollbar for these comparisons. A match also requires reaching the requested offset. Provide a prior report as a second argument to reject a lost match or an incompatible reference.

```sh
python3 -B tools/oracle/combinations.py --backgrounds --strict --out out/backgrounds
node tools/oracle/scroll.cjs out/scroll
node tools/oracle/scroll.cjs out/scroll-pages --fixtures
node tools/oracle/scroll.cjs out/next-scroll out/scroll/report.json
./bin/crimson-cli render "$PWD/tests/fixtures/typography_article.html" article.png 320 240 1 140 --content-only
```

| Chromium 161, tolerance 8 | Previous matches | Current matches | Pixels outside tolerance, before → after |
| --- | ---: | ---: | ---: |
| 14 focused layouts × 2 widths × 5 positions | 92/140 | 140/140 | 1,168,166 → 0 |
| 11 broader pages × 2 widths × 3 positions | 0/66 | 0/66 | 1,384,502 → 650,280 |
| Below the top on the broader pages, included above | 0/44 | 0/44 | 1,018,612 → 586,196 |

The previous build used the `c762b94` engine with the same scroll and content capture options backported. Both widths use a 240 px viewport height. Focused offsets are 0, 140, 360, 720 and 1,100 px. The broader set uses the top, midpoint and end measured by Chromium. Against that baseline 56 broader views improved and 10 were unchanged. All 66 reached the requested position. The reports retain the requested and actual offset for every case.

### Flexible grid tracks

Run the offline [grid comparison](../tools/oracle/grid_fractions.py) with a local Chromium executable. It reads each direct child’s start and size on the tested axis. Every measurement must be within 0.05 CSS pixels. A failed comparison exits with a nonzero status and prints the first difference.

```sh
CHROME=/path/to/chromium python3 -B tools/oracle/grid_fractions.py --out out/grid-fractions.json
```

| Axis | `038313d` | Current |
| --- | ---: | ---: |
| Columns | 98/240 | 240/240 |
| Rows | 20/240 | 240/240 |

The 480 cases use container sizes of 160, 300 and 480 px, with gaps of 0 and 8 px. They exercise fixed and automatic minimums, fractional weights, competing constraints, nested content, overflow, padding, borders and margins. The matrix checks geometry on one axis at a time. It excludes text, spanning items and subgrid.

At `744ec41`, compared with `038313d`, the combined grid, font and inline changes reduced pixels outside tolerance from 1,127,833 to 791,151 across the 66 broader views. Below the top the count fell from 860,798 to 586,196. Of the 66 views, 36 improved and 30 held steady. Only one scroll offset differed, by 0.2 CSS pixels.

The following warm CLI timings compare `038313d` and `744ec41` on macOS arm64. Each row uses 40 alternating pairs. The medians include parsing, scripting, style, layout and 1× software paint. The percentage is the median change within each pair. Negative values mean less time. The two fractional grid stress tests use 32 grids of 12 items and ran again with longer batches. These small local documents exclude network time and desktop startup.

| Workload | Iterations per build per pair | Prior µs | `744ec41` µs | Paired change |
| --- | ---: | ---: | ---: | ---: |
| Nested cards | 12 | 619.5 | 595.5 | -4.91% |
| Grid areas | 12 | 893.0 | 872.5 | -3.87% |
| 384 fixed items | 12 | 1,529.5 | 1,552.5 | +1.11% |
| 384 text cards | 4 | 3,494.5 | 3,546.5 | +1.46% |
| 32 grids, 384 items | 16 | 1,176.5 | 1,184.5 | +0.41% |
| about:crimson | 24 | 1,993.0 | 1,822.5 | -8.43% |
| Typography article | 24 | 955.0 | 837.0 | -12.13% |
| Financial table | 24 | 821.5 | 774.0 | -5.17% |
| 384 fixed items (60 iterations) | 60 | 1,468.5 | 1,502.5 | +2.38% |
| 384 text cards (60 iterations) | 60 | 3,187.5 | 3,226.0 | +1.21% |

### Generated CSS content

Crimson now skips unused `::before` and `::after` tables. The release CLI at `a9ae6fa` produced byte-identical captures to `744ec41` for the 240 generated pages, 63 background cases, 140 focused scroll views and 66 broader views. The isolated desktop renderer also matched the CLI on all 66 broader views. None of those 66 matched Chromium at tolerance 8.

The memory comparison uses a local page containing 2,000 copies of `<p>item</p>` with zero margins. The four runs vary whether each paragraph generates a single character before its text, after it, both or neither. For each variant, `/usr/bin/time -l` measured peak resident memory for 10 alternating pairs of fresh CLI layout processes at 768 × 240. Each layout dump matched the previous build byte for byte. When both pseudo-elements generate content, the engine still allocates both tables.

| Generated content | Peak MiB at `744ec41`, median | Peak MiB at `a9ae6fa`, median |
| --- | ---: | ---: |
| None | 27.09 | 19.05 |
| Before | 27.37 | 23.15 |
| After | 27.27 | 23.18 |
| Both | 27.66 | 28.16 |

The timing comparison repeats the 40-pair method above. The last two rows compare directly with the build before the flexible grid changes. Both stress documents contain 32 grids of 12 items. The middle half of the paired changes shows how much timings varied across runs. The fixed grid still took 1.32% longer than before the grid correction.

| Workload | Baseline | Prior µs | `a9ae6fa` µs | Paired change | Middle 50% |
| --- | --- | ---: | ---: | ---: | ---: |
| Nested cards (12 iterations) | `744ec41` | 536.5 | 522.0 | -0.73% | -5.67% to +4.70% |
| Grid areas (12 iterations) | `744ec41` | 734.0 | 724.0 | -1.12% | -3.66% to +3.59% |
| 384 fixed items (12 iterations) | `744ec41` | 1,309.5 | 1,306.5 | -0.42% | -2.99% to +3.76% |
| 384 text cards (4 iterations) | `744ec41` | 3,056.5 | 2,708.0 | -9.77% | -17.06% to -5.79% |
| 32 grids, 384 items (16 iterations) | `744ec41` | 988.0 | 961.5 | -3.04% | -5.72% to -0.08% |
| about:crimson (24 iterations) | `744ec41` | 1,538.5 | 1,522.5 | -0.72% | -3.91% to +2.47% |
| Typography article (24 iterations) | `744ec41` | 723.5 | 715.5 | +0.41% | -3.04% to +3.47% |
| Financial table (24 iterations) | `744ec41` | 642.5 | 633.5 | -1.02% | -2.65% to +0.51% |
| 384 fixed items (60 iterations) | `038313d` | 1,215.0 | 1,231.0 | +1.32% | +0.12% to +2.32% |
| 384 text cards (60 iterations) | `038313d` | 2,592.5 | 2,479.0 | -4.99% | -5.83% to -3.31% |

To repeat the two 60-iteration jobs, use a saved release CLI from `038313d` and a fresh output path.

```sh
python3 -B tools/oracle/compare_speed.py --dense /path/to/old/crimson-cli bin/crimson-cli --pairs 40 --out out/dense.json
```

### Form controls and flex sizing

The [control comparison](../tools/oracle/controls.py) measures the x and y offsets, width and height of every direct child of a test container. At a tolerance of 0.05 CSS pixels, Chromium 161 and the macOS arm64 release CLI agreed on all 33 standalone controls, 96 percentage layouts and 24 button rows. At `a9ae6fa`, none of these 153 cases matched on all four measurements. The cases cover intrinsic sizing, inherited fonts, whitespace, gaps, line breaking and the [percentage cap choice](../ARCHITECTURE.md#control-sizing).

```sh
mkdir -p out
CHROME=/path/to/chrome-headless-shell python3 -B tools/oracle/controls.py --out out/controls.json
```

Against `a9ae6fa`, 14 broader views improved and 52 were unchanged. Pixels outside tolerance fell from 791,151 to 650,280 across all 66 views and from 586,196 to 476,369 in the 44 below the top. The six forms views went from 148,707 to 27,545. The six flex views went from 87,540 to 68,396. The 768 px flex page now reaches the requested 66 px instead of stopping at 65.8 px.

The desktop renderer matched the CLI exactly on all 66 views. All 128 retained scroll frames matched full redraws. In separate desktop checks at 1× and 2×, live edits matched fresh loads on 48 text and password captures and 48 textarea captures across resize and zoom. Matching a fresh Crimson frame checks consistency. Chromium still differs on all 66 broader views.

The table compares warm 1× CLI renders against `a9ae6fa` using 40 alternating pairs per workload. A negative paired change means less time. The range shows the middle half of paired changes. These measurements exclude network and startup time.

| Workload | Iterations per build per pair | Prior µs | Current µs | Paired change | Middle 50% |
| --- | ---: | ---: | ---: | ---: | ---: |
| forms ui | 24 | 643.0 | 631.5 | -2.49% | -7.78% to +2.20% |
| flex cascade | 24 | 415.0 | 400.0 | -3.27% | -9.42% to +4.13% |
| grid areas | 24 | 727.0 | 731.5 | +0.73% | -3.11% to +4.95% |
| es2025 dashboard | 24 | 495.0 | 491.0 | +0.32% | -6.92% to +3.84% |
| 32 grids, 384 items | 16 | 991.0 | 985.5 | -0.91% | -4.51% to +4.67% |
| about:crimson | 24 | 1,537.0 | 1,541.5 | -0.65% | -3.47% to +3.95% |
| Typography article | 24 | 720.0 | 712.5 | -0.36% | -2.85% to +2.33% |
| Financial table | 24 | 640.5 | 643.0 | +0.31% | -4.62% to +4.09% |
| 384 fixed items | 60 | 1,252.5 | 1,249.0 | +0.36% | -2.68% to +1.70% |
| 384 text cards | 60 | 2,530.0 | 2,536.0 | -0.06% | -0.99% to +1.70% |

### Text wrapping

The [shared line breaker](../ARCHITECTURE.md#line-breaking) uses the same opportunities for minimum widths and final layout. Run `BLOOD_RT_SCRUB=1 blood test pkg/layout/` for the compound word, negative number, no-wrap and spacing regressions.

The local comparison used 40 short ASCII strings in 16 px Arial at 1, 48, 76, 112, 156 and 340 px wide. It compared the trimmed text on each nonempty line with Chromium 161. Normal wrapping went from 186/240 at `7df1a42` to 240/240. No-wrap stayed at 240/240. This checks where lines break. It does not check glyph positions or full Unicode behavior.

From `7df1a42` to `7032257`, 15 broader scroll views improved, 44 were unchanged and seven worsened. The increases were on flex, nesting and typography. Together the 66 views went from 1,218,302 pixels outside tolerance to 1,127,833. The 44 views below the top went from 939,029 to 860,798. The shortfall at the end of the modern colors page narrowed from 53 to 15 px at 320 px wide in that comparison.

| Warm 1× render | Prior median | Current median | Paired change | Middle half of changes |
| --- | ---: | ---: | ---: | ---: |
| about:crimson | 1,640.5 µs | 1,647.5 µs | -0.09% | -2.77% to +2.52% |
| Typography article | 828.5 µs | 821.5 µs | +0.37% | -3.24% to +2.72% |
| Compound words | 1,847.0 µs | 1,842.0 µs | +0.02% | -1.82% to +2.34% |
| Ordinary words | 1,760.5 µs | 1,771.0 µs | +0.01% | -1.84% to +3.76% |

Each workload used 40 pairs of local release runs against `7df1a42` with alternating build order. The word pages repeated a short line in 160 blocks, 820 px wide with 14 px Arial and an 18 px line height. Each word sample averaged three iterations. The paired percentages and quartiles reflect run-to-run variation. These timings exclude startup and networking.

### List layout and numbering

The [list-item path](../ARCHITECTURE.md#list-items) handles nested lists, reversed numbering, explicit starts and value resets, inherited marker styles and right-to-left spacing. The old layout code counted previous siblings for every number. The cascade now numbers each group once. Counting currently groups direct siblings. Custom `::marker` content, image markers and vertical writing remain outside this coverage.

Run the deterministic regressions with `BLOOD_RT_SCRUB=1 blood test pkg/css/ pkg/cssom/ pkg/layout/ pkg/engine/`. They include JavaScript edits, hidden items, marker suppression and empty items.

At `7df1a42` a separate local comparison used 26 short documents at widths of 220, 360 and 720 px, all 360 px tall, with 16 px Arial and a 20 px line height by default. A case passes geometry only when every visible list item matches Chromium 161 in x, y, width and height, and every direct text start matches in x, within 0.05 CSS px. Across 222 items and 213 text starts, the result went from 0/78 at `f0bd07f` to 78/78. Marker shape and glyph pixels are measured separately. All 78 screenshots improved at tolerance 8. Differing pixels fell from 257,974 to 133,550, with 0/78 full screenshot matches. Compared with the same prior build, seven of the 66 broader scroll views improved and 59 were unchanged.

| Ordered list items | Prior median | Current median | Median change within pairs | Faster pairs |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 682.5 µs | 689.5 µs | -0.43% | 9/16 |
| 500 | 2,722.0 µs | 1,981.5 µs | -26.60% | 16/16 |
| 1,000 | 8,188.0 µs | 3,942.5 µs | -52.26% | 16/16 |

The warm release CLI loaded local HTML with an ordered list starting at 501, 75 px left padding and repeated `<li>List item</li>` in 14 px Arial with an 18 px line height. Each pair alternated build order against `f0bd07f`. Samples cover parsing through 1× paint, with three iterations per sample for the two smaller lists and one for the largest. Paired percentages use the change within each pair, so their signs may differ from the change between the two medians. Small lists showed no clear speedup.

### Reusing pixels on scroll

The [retained viewport](../ARCHITECTURE.md#retained-viewport) keeps document pixels separate from the overlay scrollbar. A shared box blur uses a rolling sum for four channels and bounded storage for the original samples. The reference test checks each channel against a clamped scalar average on both axes.

In an offscreen release build at `f0bd07f`, both the desktop compositor and `Page.render_incremental` matched all 2,366 full Crimson renders byte for byte. The compositor shifted rows in 1,714 frames. This checks self-consistency on the 25 documents above at 320 and 768 px, 1× RGBA and 2× BGRA, including direction changes. Chromium compatibility is measured separately.

Run the deterministic regressions with `BLOOD_RT_SCRUB=1 blood test pkg/paint/ pkg/gpu/ pkg/engine/`. They cover fixed and sticky content, transformed siblings, overlapping filters, fractional movement, image replacement, scale changes and scroll reversal.

| Offscreen Raycast, 1,220 × 704 at 2× | Median repaint | p95 | Steps over 16.67 ms | Median tiles repainted |
| --- | ---: | ---: | ---: | ---: |
| `868c8de` down | 35.998 ms | 47.159 ms | 60/60 | 60/60 |
| `f0bd07f` down | 18.501 ms | 49.611 ms | 40/60 | 30/60 |
| `f0bd07f` up | 14.926 ms | 23.692 ms | 21/60 | 30/60 |

Each step moved 32 CSS pixels. The two builds loaded the live page separately using same-host GET requests. Both reported ten JavaScript errors. The new run reused rows on 118 of 120 steps and checked each frame against a fresh raster outside the timer. Timings include scrollbars and exclude display list construction, texture upload and presentation. These measurements describe one workload and cannot establish a displayed frame rate.

In a separate control run, the same loaded document and display list fed two reusable buffers. The full and retained paths alternated which painted first. Across 120 scroll steps, full raster took 22.579 ms at the median and retention took 12.998 ms. Retention was faster on 117 steps, exceeded 16.67 ms on 30 and matched all 120 full frames byte for byte. This comparison isolates reuse within the new build. Live loads and concurrent machine activity can vary substantially.

| Local scroll case | Median at `868c8de` | Median at `f0bd07f` |
| --- | ---: | ---: |
| Flow | 166.40 µs | 150.75 µs |
| Pinned | 176.06 µs | 167.48 µs |
| Grid | 153.69 µs | 147.19 µs |
| Translated | 172.62 µs | 145.25 µs |
| Backdrop | 1,954.58 µs | 1,921.54 µs |

The offline comparison used the same focused HTML at 768 × 240 and 2×. Twelve alternating runs per build each included 22 steps down and 22 back up at 24 CSS pixels per step. The backdrop case uses a viewport-sized fixed gradient, which limits pixel reuse.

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

## Desktop navigation and rendering

The [desktop process boundary](../ARCHITECTURE.md#desktop-process-boundary) covers startup URLs, form submissions and subsequent navigation. A background task fetches the top-level response. The window passes its bytes to a new renderer process for parsing, scripting, layout and paint. Child frames and dedicated web workers share that process. The window owns the tabs, navigation state, local pages and presentation. Cancellation discards pending replies. A network request can still run to completion.

On macOS arm64, `./bin/crimson-browser --renderer-check` verified separate process IDs for the broker and two renderers. It checked navigation, resize, text entry, form data, scroll updates, DevTools and recovery after a rejected request. In a separate offscreen test build, terminating a renderer left the window state intact and reloading opened a fresh renderer. All 128 frame reconstructions matched full redraws, including 84 partial updates. These checks do not measure visible frame rate or native input latency.

Before process isolation, an instrumented offscreen release build loaded a public page twice at 1,220 × 704 CSS pixels with same-host GET requests only. The harness waited up to 16 ms for each worker reply and scrolled the existing synthetic page one pixel after each timeout. It recorded 153/153 and 152/152 scroll offsets advancing during loads of 2.731 s and 2.762 s. Each run logged 27 requests and ten JavaScript errors. This checks event processing during loading. No frames were presented, so these measurements cannot establish frame rate or input-to-display latency.

Nested flex columns now position their children after resolving their own width. A two-child example at 320, 900 and 1,220 px with automatic height, fixed height or a minimum width matched all 18 horizontal positions from Chromium. At 900 px, the two left edges moved from 740 and 770 px to 370 and 400 px. The regression cases use only local HTML and CSS.

The animation test at `cc16267` used one animated element and 500 static cards. Across 40 alternating pairs of 60 steps, the opacity change avoided all 60 layout passes. A width animation still needed all 60. The measurements exclude rasterization, presentation and network time.

## Image loading

The CLI and desktop load ordinary images and CSS backgrounds eagerly. For `<img loading="lazy">`, Crimson looks ahead one viewport beyond each edge. The desktop checks again after scrolling, resizing and live layout changes. The 48-attempt limit covers the whole document, including blocked and failed requests. The CLI processes requests synchronously before capturing the initial viewport.

The desktop renderer sends its initial frame before starting image requests. It fetches through a broker and decodes in batches of up to two images per turn. Requests within a turn are sequential. A blocked request can hold up that tab. Switching tabs preserves its process. Closing or reloading drops late results.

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

## Isolated desktop documents

Run `BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 ./bin/crimson-browser --renderer-check` after a release build. The offscreen check checks eight synthetic stylesheets across two groups, including a failed request, a redirect and a nested import, opens two simultaneous document processes, and checks JavaScript, a link click, editing, form submission, viewport resize, Reader mode, scrolling, idle output, a rejected load and recovery. It neither opens a native window nor submits a real form.

Compare two release desktop executables with `python3 tools/oracle/stylesheet_loading.py OLD NEW --sheets 12 --delay-ms 10 --pairs 20 --out timings.json`. The test launches real renderer workers with a simulated broker. It times immediate and delayed replies, verifies request order and the winning background color, and requires identical frames. The test uses no network. Run the broker check above separately to exercise the host transport.

In the macOS check, a 16 px scroll at 480 × 260 sent 30,720 pixel bytes instead of a full 499,200. An idle turn sent zero pixel bytes. A separate comparison at 592 × 344 checked 16 scrolls in each combination of 1× or 2× scale, RGBA or BGRA and ordinary or fixed-header content. All 128 reconstructions matched a full transfer of the same Crimson framebuffer. The test covers transport fidelity. The broader Chromium comparisons below measure page rendering.

A separate local check replayed the 66 broader views through the signed macOS preview’s renderer process at 1×. All 66 frames matched the release CLI exactly before the native window added its scrollbar. None matched Chromium within tolerance 8. A disposable build also simulated a renderer exit. The host showed a local error and loaded a new document on retry.

The inspector check filters Elements to an input, selects it by document-local handle, reads its computed styles and box model, then requests Network and Audit. The four updates transfer zero pixel bytes on the stationary page. Window controls also support Console and History. Extension edits still need a separate document interface. Subresource requests have no profile cookies. See [desktop process ownership](../ARCHITECTURE.md#desktop-process-boundary) and [security limits](../SECURITY.md).

## Local verification

All 1,783 memory-scrubbed tests, 515 built-in checks, 18 CLI smoke checks, 10 host tests and 12 extension tests passed. Type checking, zero-finding lint, both release builds and the sandboxed CLI renderer round trip passed. All 11 broader fixtures at 960 × 600 still differ from Chromium at tolerance 8. Each had fewer differing pixels than at `b085212`. The total fell from 951,720 at `b085212` to 262,134 at `a9ae6fa` and then to 224,446. The latest change reduced form mismatches from 45,412 to 8,622 and flex mismatches from 18,101 to 17,203. The other nine held steady. The reference images in the upstream sample exercise different cases.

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
