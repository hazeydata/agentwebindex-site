# agentwebindex-site
Static site for AgentWebIndex (plain HTML/CSS/JS plus a small stdlib-Python generator; no dependencies).

## Pages and nav
Built by `build.py` into `dist/`: Results `/`, Prices `/prices/`, Methodology `/methodology/`, Data `/data/`, plus Disclosures,
Sponsors, Newsletter and Tell us (`/tell-us/`). `nav.top` holds exactly four links (Results, Prices, Methodology, Data); Disclosures,
Sponsors, Newsletter, Tell us, Providers, Weeks and the "For agents" links (latest.json, prices, llms.txt) are in the footer on every page.
- `src/*.html` are slot templates; `render.py` fills them. All static text comes verbatim from `content/copy.md` (via `copydoc.py`);
  numbers (pass rates, costs, latency, price dates) are computed from `data/benchmarks/latest.json` and `data/_upstream/pricing.yaml`
  through `prices.py` (`priced_*`, `price_rows`, `untested_providers`, `fmt_pct/usd/ms`, half-up rounding). Never from `data/prices/<pid>.json` `fetched_at`.
- Charts: the pinned SVGs in `src/charts/` are copied byte-identical to `dist/assets/charts/` and (R9, option c) inlined into `/` as four `<svg>` per chart, each in a `role="img"` wrapper whose `aria-label` is the QUERIES.md alt text, so the page's Inter/Space Grotesk woff2 fonts draw the chart `<text>`. Inlined markup = file minus the XML prolog/doctype, with ids, `href="#…"` and `url(#…)` prefixed per variant (`<name>-<width>-<scheme>--`; matplotlib's repeated unreferenced `wilson-ci` gid gets `--dupN`). The build fails on any duplicate id on a page. Each file's `<style>` (`*{stroke-linejoin: round; stroke-linecap: butt}`) is kept verbatim and so applies page-wide; it only affects SVG strokes. Four variants per chart
  (720/350 wide x light/dark); CSS shows one (>=768px the 720 file, below it the 350 file; dark default, light under
  `prefers-color-scheme: light` or the theme toggle). Never edit these files.
- Brand tokens (cyan `#5FC4D6`, olive `#616512`/`#8B901A`, Space Grotesk / Inter / IBM Plex Mono) are CSS variables at the top of `src/style.css`.
- `/results/` is the home page under its own URL (the Pages SPA fallback served `/results` as `/`, so shared links showed `og:url` `/`). `og:url` is `/results/`, canonical stays `/` (it duplicates home); it is not in the nav, `sitemap.xml` or `robots.txt`.
- Link preview card: every page (also the newsletter thanks pages) carries `og:image`, `og:image:width/height` (1200x630), `og:image:alt`, `twitter:card` `summary_large_image` and `twitter:image`, all pointing at `SITE_URL/og-card.png`. `build.py` copies the committed `src/og-card.png`; the build and tests do not need Chrome.
  Card text is the site name plus the tagline "Same frozen questions and URLs for every search, scrape and browser API." (a verbatim fragment of the Home: hero lede in `content/copy.md`); `OG_ALT` in `build.py` repeats it. To re-render: `python3 tools/render_og_card.py` (needs google-chrome; Pillow optional, shrinks the PNG); commit `src/og-card.png`.
- Agent surfaces (`llms.txt`, `/data/*`, CSV) are unchanged; `llms.txt` additionally lists `/tell-us/` and, on two further lines, the provider and week pages.
- Run-log links point to `hazeydata/agentwebindex` at the pinned data sha.

## Pins (`pins.json`)
One file records every pinned input: `data` (agentwebindex sha, ONE line), `copy` + `copy_sha256` (content/copy.md), `charts` +
`charts_sha256` (the 8 chart SVGs in src/charts; fonts are not byte-pinned), `queries` / `queries_sha256` / `chart_alt_sha256` (chart alt text, below), `layout` (visual-desk layout
spec, agentwebindex-meta 76b8b23), and `phase0_date` (2026-10-24).
`build.py` runs `pins.check()` first and exits non-zero if: the vendored `data/_upstream/SOURCE` sha differs from `data`; copy, chart-alt or chart
SVG bytes differ from their sha256; (R8) `data` is the pre-Phase-0 sha `6b8bd87d778b3fe0fe049f9274796ab498928cc5` (`pins.STALE_DATA_SHA`); or any Tavily input date
(every `checked_at` / `verified_date` at any depth under `providers.tavily`) in the vendored `bench/pricing.yaml` (the pricing file at the pinned data sha) is before `phase0_date`. When `AWI_DATA_REPO` points at a local agentwebindex clone, the build also checks that the vendored `pricing.yaml` is byte-identical to `bench/pricing.yaml` at the pin (`git show`); without it that cross-check is skipped.
Re-pin data: `./sync_data.sh <full 40-hex agentwebindex sha> [repo-url-or-path] [recorded-url]` (re-vendors `data/`, writes `data/_upstream/SOURCE`, and regenerates
`tests/data_pin_manifest.json` through `tools/data_manifest.py`), then edit `pins.json` `data` to the same sha. After the vendor copy, `sync_data.sh` strips only `diff.text_diff` from each `data/prices/*.json` (not history files). Every other field, including the rest of `diff`, stays, and every `data/prices/*.json` file and its `/data/prices/<provider>.json` route stays. The site therefore no longer vendors prices diff text; that field stays in the agentwebindex data repo, and those site files no longer match the pin sha for that one path. `tests/data_pin_manifest.json` still hashes only `data/benchmarks/latest.json` and `data/_upstream/*`, which remain byte-identical to the pin. `data/_upstream/SOURCE` always records a URL, never a local path: with a local clone as the second
argument it records the third argument, else `$AWI_RECORD_URL`, else `https://github.com/hazeydata/agentwebindex.git`. A sha that is on no branch
(a PR head) is fetched by sha. Current pin: data `fa93e8d6` (agentwebindex#69 merge; `latest.json` unchanged, sha256 `b88e52aa…`; the ranking charts still read it at `7fdefab`). Charts: AWI-W47-PUBLISH-001 dataviz (Oct 23 ranking marks at pin `7fdefab`; Lucille 2 accepted DEFAULTS.md: Bright Data Nov 2 'Not tested' label, cost-chart bottom margin; AC-10); titles removed; root `role=img` + `aria-label`; footnote fonts >=8.75px (>=12px at 390). Copy pin: W46 section + Limits eleven also-priced (Lucille 2).
Re-pin copy/charts: replace `content/copy.md`, `content/chart-alt.md` or `src/charts/*` and update the sha256 values in `pins.json`.
Never hand-edit `data/`.
- `content/chart-alt.md` holds only the `## Alt text` section of Her?'s `QUERIES.md` (agentwebindex-meta 2c28c0a, `cycles/2026-10-24-page-redo/her/QUERIES.md`),
  copied byte-for-byte under one header comment line naming the source. The full original is not vendored (it names a local checkout path); `queries_sha256`
  is the sha256 of that full file, `chart_alt_sha256` of `chart-alt.md`.
- Layout pin 76b8b23 (agentwebindex-meta#8): its only change that touches the build is that each Prices row's date is the oldest input `cost.py` uses
  for that provider, which `prices.py` already does (`priced_tier_checked_at`).
- Only each provider's entry tier is priced. Tavily's Project/Bootstrap/Startup/Growth tiers are not shown (backlog for a later pricing cycle), and no page
  makes a 'cheapest tier covering 100k/month' claim (both are tested over `dist/`).

### AC19 (`ms</`)
AC19 requires `dist/index.html` to contain no literal `ms</`, and the verbatim Browserless sub-label ends in "terms". Any closing tag right after it would
form `ms</`, and the copy cannot change. `render.py` `results_row` therefore puts a trailing newline inside the sub-label `<span>`: invisible whitespace, no extra
element, and the copy test (which collapses whitespace) still matches. A `<wbr>` or empty element would also work but adds markup for no reader benefit, so the
newline stays; if AC19 is ever reworded to ignore whitespace-separated closings, delete it.

## Provider and week pages (AWI-SITE-PROVIDER-PAGES-001, staged; not deployed)
`pages.py` (stdlib plus `prices.py` and `render.py`; no network, no subprocess) is called by `build.py` after the page loop and before the guard loop, `llms.txt`, `robots.txt` and `sitemap.xml`, so every new route is in them.
- Routes: `/providers/` (A-Z, status label, no numbers), `/providers/<id>/` for every id in `providers.json` except the `publish_hold` one (17), `/weeks/` (newest first: set names, n, run dates) and `/weeks/<yyyy-ww>/` for each news week with rows from two or more providers (7 at data pin fa93e8d6; Week 44 has one provider and gets none). Everything is recomputed from the vendored data. Sitemap: 34 URLs; `llms.txt` gains two lines (`Provider pages`, `Week pages`).
- R1: rows come from the regrade pinned in `content/w45-results.json`; a key (category, provider, set, run_date) also in `data/benchmarks/latest.json` is rendered from the latest.json row, and a latest.json-only row is also shown. Cells come from `render.w45_cells` (same columns as `#latest-week`), except Flags, which print the raw strings (as Every row does), and the Passed link, which uses `render.run_log_url` at the pinned data sha.
- R2: Bright Data `scrape_urls` 2026-11-02 and Firecrawl `search_evergreen` 2026-11-02 never render (the `tools/check_w53_numbers.py` bans stay as they are).
- R3: for every key in both files, passed and attempted must be equal (the Exa and Tavily `search_evergreen` 2026-10-23 keys excepted; latest.json wins); otherwise `build.py` exits non-zero.
- Provider pages: status (`results`, `withheld`, `excluded`, `no_result`), results table, one no-result row per category without a shown row (an "excluded" row for Brave, with the `EXCLUSION_PUBLIC` fields), price block (the `/prices/` row for priced providers, otherwise pricing link plus snapshot date and link, no amounts), links to `/methodology/` and the week pages. Week pages: rows ordered by category then display name, own run date per row, below-minimum note when n < 25, a list of providers with no visible row (`ul.not-run`, headed `Not run heading`) labelled Not run, Withheld, Unknown status or Excluded, previous/next links (`.week-nav a` uses `gap: 0.25em` so the label and the week stay spaced under `inline-flex`). JSON-LD (one block per page): `BreadcrumbList` plus `Dataset` (pages with rows) or `WebPage`.
- Footer links "Providers" and "Weeks" (every page) and `/prices/` provider-name links are the only changes to existing pages (`tests/test_pages.py` diffs a build of the base commit).
- Guards touched: `render.APIFY_ALLOW` gains one whole-page (`html`) entry with a pinned count for each new page that names Apify, and the `/prices/` Apify price-row count is 5 (the new name link); `tools/trace_w45.py` keeps an identical copy. Counts were re-checked after Lindsay's copy landed (sha256 `8f9e3571…`); the build still passes at those pins.
- Copy: `content/copy.md` sections "Provider pages", "Week pages" and "Footer links" hold every new string (Lindsay, sha256 `8f9e3571…`). Existing lines that say "this week" are not reused (`render.outside_w45_claims` is unchanged). `copydoc.Doc.lines` now prefers an exact section title, so "Footer" and "Footer links" can coexist.
- Firecrawl note (AWI-FIRECRAWL-RETIRE-001, staged; not deployed): the `/providers/firecrawl/` hero carries the Firecrawl note from `content/copy.md` "Provider pages" (`p.lcopy[data-copy=firecrawl-note]`, passed as `notes` to `render.hero` in `pages.py` `provider_body()`, above Results; the paragraph carries `data-src="copy"` because `test_ac11_no_comparisons` allows digits on provider pages only inside `data-src` elements). No other provider page has it, and `/methodology/` is unchanged. `content/copy.md` is pinned, so `pins.json` `copy_sha256` was re-pinned with it.
- Week status: `content/week-status.json` is a site-owned list of `{provider, week, status: "not_run"|"withheld"}` confirmed by run records. An absent entry is unknown. The list ships empty, so every non-excluded provider with no visible row (including Bright Data on every week page) shows the "Unknown status" copy ("No published score"). Confirmed no run uses "Not run"; a confirmed withheld or unfinished run uses "Withheld" ("Ran, score withheld"). A bad entry fails the build. The list is headed "Providers without a published score" (`Not run heading`), which is true for all three states and for Excluded.
- Tests: `tests/test_pages.py` (in `run_tests.sh`; AST import allowlist, two-build determinism, R3 mutant on a temporary copy, counts recomputed from data plus a dated golden fixture, cells equal to source, no-result rows without digits, link crawl, JSON-LD, base-commit diff). `tests/test_dist.py` and `tests/browser_check.py` `PAGES` include sample new routes.

## Week 53 results (AWI-HOME-W53-001, staged; not deployed)
- History: the home `section#latest-week` moved from Week 50 to Week 52 in AWI-HOME-W52-001 and from Week 52 to Week 53 in AWI-HOME-W53-001. `content/w52-tables-regrade.json` stays vendored, but the manifest no longer points at it.
- `section#latest-week` on `/` sits right after the hero. It is built only from `content/w53-tables-regrade.json`, the Week 53 regrade file (`regrade_file`); the provider pages and week pages read the same file (`pages_regrade_file`; see "Week 53 staging"). That file is a byte-identical copy of `data/benchmarks/staged/latest-2026-53.json` (sha256 `a816b963…`), the unfiltered `python -m awibench.tables` output at agentwebindex `b654b354c3568eabf206cef66b04dcd156f11391` (agentwebindex#73 merge; run ticket AWI-W53-BASE-RUN-001). `content/w45-results.json` (the manifest; the filename is historical) records that sha256, the week (2026-53), the run date (2026-12-29), the regrade and run-log commit (`b654b354…`) and the run-log PR. `pins.check()` fails the build if the regrade file's bytes differ from the sha256. Never hand-edit either file. The staged `latest-2026-*.json` files are vendored in `data/benchmarks/staged/` but not published (`build.py` skips that directory). `data/benchmarks/latest.json` is unchanged (sha256 `b88e52aa…`), so the Oct 23 ranking sections, the Every row table and their baselines stay as they were. After the sync, the held provider's price file, its history file and its `index.json` entry were removed (AC-4); do not add them back.
- Rows: every regrade row with `run_date` 2026-12-29, in regrade order: search Apify (news_2026-53, 1 of 5), Exa (4 of 5), Tavily (3 of 5), TinyFish (4 of 5); browser Apify (4 of 4), Browserless (4 of 4), TinyFish (3 of 4). Seven rows, all flagged `short week (n=5), below minimum (n=5)`; there is no Firecrawl row (not run in W53), no scrape row, no manifest `extra_rows` entry and no row note after any row.
- Bright Data has no row, no note and no score on the page: its 69 of 120 never appears. The Story says "Bright Data: No published score. Firecrawl: Not run." `tools/check_w53_numbers.py` fails if 69/120 appears in any built HTML.
- The parked canon-2026-11-23 evergreen regrade numbers (Tavily 87, Exa 59) are not shown anywhere. The regrade JSON holds those evergreen rows; the page does not display them. `check_w53_numbers.py` fails if they appear in any built page or the W53 chart alt.
- Columns: Provider, Category, Set, Run date, Passed / checks (`passed.v of attempted.v`, linked to the run log at the manifest `run_logs_commit`, `b654b35`), Failed / checks, Pass rate (`fmt_pct`), Per 1,000 passed checks and List price per 1,000 calls (the regrade's own `display` strings), Skipped (terms) and Flags. Week 53 rows show the raw data flags (`short week (n=5), below minimum (n=5)` on every row). On Week 50 rows only (set ends `2026-50`, none in this table now), `render.display_flags` shows the data flag `short week (n=N)` as `short news set (n=N)` (`render.display_flags`; data files, the CSV download, and the Every row table keep the raw string). There is no latency column, because AC19 keeps latency off Results. Each cell's `data-src` names the regrade fields it comes from.
- Copy comes from the `## Week 53 results` section of `content/copy.md` (renamed from "Week 52 results"; `render.py`, `tools/trace_w45.py` and the tests look it up by that name): Title, Ran, Not run ("No published score", so the generated line reads "Keenable: No published score"), Prior run, Story (lead paragraph after the Ran line), Grading (links the methodology page), Comparison, Week link, Source, Failed, Skipped. The Apify, TinyFish fetch note, Bright Data note and Browserless scrape note fields of Week 49 were dropped from the home, and there is no separate Coverage line: the Story opens with the full caution ("Below our minimum. Treat every row as early. Rows a check or two apart are ties, not rankings.") and names the row flags ("short week (n=5), below minimum (n=5)"), and `render.section_w45` renders no Coverage paragraph. Title, Ran, Story and Week link are the AWI-HOME-W53-001 writing packet word for word. Week link ("See every Week 53 row", an absolute `https://agentwebindex.com/weeks/2026-53/` URL because `copydoc.inline` only links https URLs) renders as `p.lcopy[data-copy=week-link]` directly before the Source paragraph, after the chart. Source is a template (`{date}`, `{sha}`) filled from data. The Limits bullet on /methodology/ says "not the latest week" (not "not this week") because "this week" is banned outside `#latest-week`; `pins.json` `copy_sha256` covers that edit.
- Chart slot: `figure.chart#chart-week53-checks` sits inside `section#latest-week`, after the table, before the week link and the source line. It reuses `render.chart_svgs(ctx, "week53-checks")` (350/720 x light/dark, same `.ch-*` CSS). The alt text is `content/chart-alt.md` `her-week53-checks-*`; each wrapper `div.ch` aria-label carries it (it includes the full caution). The chart is a count chart: one circle per check, filled for passed, hollow otherwise, Search and Fetch panels, with Bright Data and Firecrawl as text notes only (no plotted score). The four SVGs `src/charts/awi-week53-checks-*` (AWI-HOME-W53-001 dataviz, copied byte for byte) replace the four Week 52 SVGs, which are deleted; they are pinned in `pins.json` `charts_sha256`. Their source line is "Source: agentwebindex.com/weeks/2026-53/" (no sha). The original 8 ranking SVGs, their copy briefs and markup are unchanged. Both W53 SVGs have a smallest font of 9 user units (12.5px at the nominal 350 and 720px widths), so 12px needs the 350 variant at least 336px wide and the 720 variant at least 692px wide. From 390px to 767.98px, `#chart-week53-checks .ch-350` uses the viewport minus 8px inset (374px at 390: 13.36px). At 768 the 720 variant's container is 673px with a 15px scrollbar, which is too small, so for this figure only the 350 variant stays at full container width until 848px, then the 720 variant fills the container (753px with a 15px scrollbar: 13.07px). Other figures still switch at 768. Pinned SVG bytes are unchanged. `browser_check` asserts this figure at 768 and at 847/848/849 in light and dark. `Polish.test_results_rows_match_pinned_data_unranked` still cuts that figure and the Story paragraph out of its ranking-word check, because both carry the negation "ties, not rankings". `CopyAndGreps.test_no_pack_sample_values` strips the exact chart ids `provider-fetch-<n>` before searching, because the design-pack sample value `provider-f` is a prefix of them.
- Number check: `python3 tools/check_w53_numbers.py [dist]` (also in `run_tests.sh`) reads the numbers from `content/w53-tables-regrade.json` and asserts the built section against them (rows: search Apify 1/5, Exa 4/5, Tavily 3/5, TinyFish 4/5; browser Apify 4/4, Browserless 4/4, TinyFish 3/4; no scrape row; no Bright Data or Firecrawl row; Dec 29, 2026; the Story word for word, the caution once outside the chart, "short week (n=5), below minimum (n=5)", "Bright Data: No published score.", "Firecrawl: Not run.", source commit `b654b35`, the chart figure with its alt text and 4 variants; Week 52 leftovers (25 of 28, of 20, Dec 21, 2026, c9a6fff, chart-week52-pass-rate) absent) and prints "matched M / total N"; it exits 1 on any miss.
- Table breakpoint: `.dt` tables (including `#w45-table`) stay stacked cards through 927.98px and are a multi-column table from 928px, where cells use `overflow-wrap`/`word-break: normal` (no mid-word wrap) and `.tablewrap` has no sideways scroll. The 831px min-content table needs 926px to fit once `--pad` is 40px and a 15px classic scrollbar is present (831+95); 928px leaves a 2px margin. The W53 and ranking chart breakpoints (768/848) are unchanged.
- Docs match code: this section was rewritten from the W49 code (`render.section_w45`, `tools/trace_w45.py`, `tests/test_dist.py`), not carried over from Week 48.
- Review edits (Lindsay voice, Ann dataviz): numeric columns (`render.W45_NUM`) are right-aligned with tabular-nums (`#w45-table .num`), and go back to left in the stacked mobile layout. Skipped (terms) shows `n/a` when the regrade has no skipped_tos (`render.w45_skipped`). After the table, a source line names the manifest `run_logs_commit` (now `b654b354`, agentwebindex#73). tables.py at that commit reproduces the regrade exactly, apart from `generated_at`.
- Not-run lines: `content/w45-results.json` `live_not_held` lists live providers to account for (today `keenable`). Each one with no Week 53 regrade row gets a "<Name>: No published score" line. The page derives it from the regrade rows, and `trace_w45.py` (the name is historical) recomputes it independently.
- Apify retest (`#apify-retest`, Oct 26 copy) opens with "Prior run: Oct 26, 2026" (the date comes from `render.RETEST`), and its copy says "on Oct 26 … that week's" rather than "this week", so it does not read as Week 46 Apify data (`ApifyRetest.test_dated_as_prior_run`).
- Apify ran in Week 53 (search 1 of 5, fetch 4 of 4), so the old "Apify did not run this week" guards are retired (`render.w45_apify_mentions` and its `build.py` exit are gone). The allowlisted container for `/` is the whole `section#latest-week` (33 mentions, measured from the built page: 5 in the visible text (Ran line, 2 in the Story, 2 table cells), 4 in the row markup (2 `data-provider` attributes and 2 run-log links), 8 in the four wrapper `aria-label`s (2 each) and 16 in the four inlined W53 chart SVGs (4 each: 2 row labels and 2 in the SVG's own aria-label); was 30 for Week 52 and 36 for Week 50; the trace keeps its own copy). A false "Apify did not run this week" claim fails `trace_w45.py` when Apify has a manifest-date row (`W45Results.test_w53_apify_rows_and_false_claims`, `test_build_fails_when_repinned_copy_claims_apify_did_not_run`).
- On every built page (`dist/**/*.html`, including the newsletter thanks pages), "this week" may not appear outside `section#latest-week`, and "Apify" (case-insensitive, after entity, nbsp, soft-hyphen and zero-width normalisation) may appear only in an allowlisted container. Text, attributes, `<meta>` content, comments, `<noscript>` and scripts are all scanned. Each container must appear exactly once, sit where listed, and hold exactly its pinned number of mentions (Kitty t4). The build enforces this with `render.APIFY_ALLOW` and `apify_outside_allowlist`, and `trace_w45.py` checks it independently with its own HTMLParser and its own copy of the list:
  - `/`: `section#latest-week` (33, the whole section: copy, ran list, Apify rows, data-provider attributes, run-log links, the chart wrapper aria-labels and the W53 chart SVG text)
  - `/`: `section#apify-retest` (9, the Oct 26 prior run)
  - `/`: `figure#chart-pass-rate` (12) and `figure#chart-cost` (8); 8 SVG variants from AWI-W47-PUBLISH-001 dataviz (Lucille 2 accepted DEFAULTS.md: Bright Data Nov 2 'Not tested' label, cost-chart bottom margin); source line `7fdefab`; Oct 23 ranking marks
  - `/`: `details#notes` (1), `details#earlier-runs` (3), `details#every-row` (4)
  - `/methodology/`: `div#limits` (1)
  - `/prices/`: `div#price-rows div.price-row[data-provider="apify"]` (5)
- `live_not_held` is pinned to exactly `{"keenable": "Keenable"}` (the Keenable-only ruling). Both `pins.check` (the build fails) and `trace_w45.py` reject any other value (`W45Results.test_live_not_held_pinned_to_keenable_only`).
- Prior-run label: `#run` and `#details` (the older weekly tables from the `data` pin) open with "Prior run: <latest.json run_date>", currently "Prior run: Oct 23, 2026" (`W45Results.test_prior_run_label_on_old_tables`).
- `tools/trace_w45.py [dist/index.html] [--evidence tables-regrade.json] [--json OUT]` uses its own column map and its own formatters. It checks every cell against the regrade file, plus the row set, the run-log links, that there is no scrape row, extra_rows entry, Bright Data row or note, the Story's "Bright Data: No published score.", that the Story carries the full "Below our minimum" caution exactly once, that every row is flagged `short week (n=5), below minimum (n=5)` and that no separate Coverage line is present, that the removed Apify, TinyFish fetch and Bright Data notes and "not run this week" are absent, and that no "Apify did not run this week" line appears when Apify has a row. It also fails on any number in the section that is not in a traced cell, the copy or a column header. `run_tests.sh` runs it, and `tests.test_dist.W45Results` adds mutants (a changed number, a hidden fail, a dropped row, a wrong field, a stray number, a wrong log link, an Apify row) plus the build failing on an edited regrade file. `Polish.test_no_number_added_or_changed` skips this section, because the trace covers it.
- `#latest-week` is Week 53 (Dec 29 regrade, no scrape row, Bright Data only as "No published score" and Firecrawl as "Not run" in the Story); ranking charts remain Oct 23 marks at pin `7fdefab` (the 8 ranking SVGs are unchanged). Lucille 2: 5 priced / 11 also-priced / 16 total (held provider excluded from also-priced and from downloadable `data/prices*`).

## Week 50 staging (AWI-W50-BASE-RUN-001, staged; not deployed)
- Data pin: agentwebindex#70 merge `c3af224e` (staged `latest-2026-50.json`; vendored `data/spend/2026-12-quota.json`).
- The home `section#latest-week`, the provider pages and the week pages all read the W50 regrade file `content/w50-tables-regrade.json` (manifest `regrade_file`, sha256 checked by `pins.check()`); `/weeks/2026-50/` is new. (Superseded: the provider and week pages moved to later weeks in the staging sections below, and the home moved to Week 52 in AWI-HOME-W52-001 and to Week 53 in AWI-HOME-W53-001.)
- The home `section#latest-week` moved to Week 50 in AWI-HOME-W50-001 to Week 52 in AWI-HOME-W52-001 and to Week 53 in AWI-HOME-W53-001 (see "Week 53 results" above). `content/w50-tables-regrade.json` is kept vendored but the manifest no longer points at it.
- The W50 methodology note is the last bullet under "Limits, plainly." on `/methodology/`, word for word from agentwebindex-meta `cycles/2026-12-07-awi-w50-run/summary.md` (a bullet, not a step, so the W49 note's unlabeled step keeps its markup; it doesn't name the Apify provider, which the allowlist guard would pin).
- Apify allowlist counts (render.APIFY_ALLOW and its copy in tools/trace_w45.py): `/providers/apify/` 46 → 52 (two new W50 rows, three mentions each) and `/weeks/2026-50/` 8. Tests: sitemap 35 URLs; `test_ac22_existing_pages_unchanged` builds BASE's code and copy on this tree's vendored data (same pin) and allows only the W50 limits bullet as a difference; `tests/numbers_baseline.json` gains `006,` and `403` on /methodology/.
- `sync_data.sh` also drops the held provider's price files and its `index.json` entry via `tools/strip_held.py` (exact id, not a pattern or glob; prints on every run, including when nothing was dropped; `tests/test_sync_data.py`). Lucille 2, Dec 7, 2026, 11:52 AM ET, kept the strip on those three conditions. To lift the hold later, delete the one `python3 tools/strip_held.py` line in `sync_data.sh`.

## Week 51 staging (AWI-W51-BASE-RUN-001, staged; not deployed)
- Data pin: agentwebindex#71 merge `f436d74b` (staged `latest-2026-51.json`).
- The provider pages and week pages read `content/w51-tables-regrade.json` (manifest keys `pages_regrade_file`, `pages_regrade_sha256`, `pages_regrade_source`, re-added; `pages_doc()` in `pages.py`; sha256 checked by `pins.check()`). `/weeks/2026-51/` is new.
- The home `section#latest-week` stayed on Week 50 at that point (moved to Week 52 in AWI-HOME-W52-001 and to Week 53 in AWI-HOME-W53-001).
- Firecrawl was not run in W51 (plan cancelled Dec 14). It appears on `/weeks/2026-51/` as "Not run" via `content/week-status.json`, and `tests/test_pages.py` (`test_week_51_firecrawl_not_run`) checks that entry against the regrade's `not_run` list. There are no W51 Firecrawl cells.
- The W51 methodology note is the Limits bullet after W50's on `/methodology/`, word for word from agentwebindex-meta `cycles/2026-12-14-awi-w51-run/summary.md`.
- Apify allowlist counts (render.APIFY_ALLOW and its copy in tools/trace_w45.py): `/providers/apify/` 52 → 58 and `/weeks/2026-51/` 8. Tests: sitemap 36 URLs; `GOLDEN` gains 2026-51 (7 rows); `tests/numbers_baseline.json` gains `1`, `12`, `13`, `14`, `14,`, `15,`, `21`, `3` and `51` on /methodology/.

## Week 52 staging (AWI-W52-BASE-RUN-001, staged; not deployed)
- Data pin: agentwebindex#72 merge `c9a6fff3` (merged to agentwebindex main). Staged `latest-2026-52.json`.
- The provider pages and week pages read `content/w52-tables-regrade.json` (manifest keys `pages_regrade_file`, `pages_regrade_sha256`, `pages_regrade_source`; byte-identical to `data/benchmarks/staged/latest-2026-52.json`, sha256 `174dce83…`, checked by `pins.check()`). `/weeks/2026-52/` is new.
- The home `section#latest-week` moved from Week 50 to Week 52 in AWI-HOME-W52-001 (`regrade_file` is now `content/w52-tables-regrade.json`; at W52 staging it was also `pages_regrade_file`, which moved to Week 53 in AWI-W53-BASE-RUN-001; the home moved to Week 53 in AWI-HOME-W53-001, see "Week 53 results").
- Firecrawl was not run in W52 (plan cancelled Dec 14). It appears on `/weeks/2026-52/` as "Not run" via `content/week-status.json`, and `tests/test_pages.py` (`test_week_51_52_and_53_firecrawl_not_run`) checks that entry against the regrade's `not_run` list (W51 check kept). There are no W52 Firecrawl cells.
- The W52 methodology note is the Limits bullet after W51's on `/methodology/`, word for word from agentwebindex-meta `cycles/2026-12-21-awi-w52-run/summary.md`.
- Apify allowlist counts (render.APIFY_ALLOW and its copy in tools/trace_w45.py): `/providers/apify/` 58 → 64 and `/weeks/2026-52/` 8. Tests: sitemap 37 URLs; `GOLDEN` gains 2026-52 (7 rows; 68 shown); `tests/numbers_baseline.json` gains `18`, `19`, `2`, `20,`, `28` and `52` on /methodology/.

## Week 53 staging (AWI-W53-BASE-RUN-001, staged; not deployed)
- Data pin: agentwebindex#73 merge `b654b354` (merged to agentwebindex main). Staged `latest-2026-53.json`.
- The provider pages and week pages read `content/w53-tables-regrade.json` (manifest keys `pages_regrade_file`, `pages_regrade_sha256`, `pages_regrade_source`; byte-identical to `data/benchmarks/staged/latest-2026-53.json`, sha256 `a816b963…`, checked by `pins.check()`). `/weeks/2026-53/` is new (run date 2026-12-29) and carries both flags, `short week (n=5)` and `below minimum (n=5)`.
- The home `section#latest-week` stayed on Week 52 at that point; it moved to Week 53 in AWI-HOME-W53-001 (`regrade_file` is now `content/w53-tables-regrade.json`, the same file; see "Week 53 results").
- Firecrawl was not run in W53 (plan cancelled Dec 14). The Firecrawl note in the `/providers/firecrawl/` hero was reworded in AWI-HOME-W53-001 to "We cancelled our Firecrawl plan on Dec 14, 2026, and stopped running Firecrawl starting in Week 51. Its published results for Weeks 45–50 (Nov 2 – Dec 7, 2026) stay as published below." (it no longer names Week 52). It appears on `/weeks/2026-53/` as "Not run" via `content/week-status.json`, and `test_week_51_52_and_53_firecrawl_not_run` checks it against the regrade's `not_run` list. There are no W53 Firecrawl cells.
- The W53 methodology note is the Limits bullet after W52's on `/methodology/`, word for word from agentwebindex-meta `cycles/2026-12-28-awi-w53-run/summary.md`.
- Apify allowlist counts (render.APIFY_ALLOW and its copy in tools/trace_w45.py): `/providers/apify/` 64 → 70 and `/weeks/2026-53/` 8. Tests: sitemap 38 URLs; `GOLDEN` gains 2026-53 (7 rows; 75 shown); `tests/numbers_baseline.json` gains `2026,`, `25,`, `29,`, `4`, `4,` and `53` on /methodology/.

## Run locally
```
python3 build.py
python3 -m http.server 8765 -d dist
bash run_tests.sh
python3 -m tests.test_ship
```
- `run_tests.sh`: build, JS smoke test (`tests/app_smoke.js`, theme toggle), `tests/run_dist.py` (requires exactly `EXPECTED` tests in
  `tests/test_dist.py` and exactly `EXPECTED_CANARIES` canaries that inject real defects and must be caught; bump the counts by hand when
  tests change), `tests/test_dist.py` (set `AWI_DATA_REPO` to a local agentwebindex clone and the pre-Phase-0 pin test re-vendors a real 6b8bd87 tree with `sync_data.sh` in a temp copy; without it the case is built by editing the temp copy's SOURCE and pins.json), then `tests/browser_check.py` (headless Chrome over the DevTools protocol: one visible chart variant
  per chart at 390/720/1440 in both colour schemes, hidden variants display:none, role=img + alt-text name, served chart SVG bytes vs pinned sha256, C2 stacked under C1; per chart, ONE non-title Inter `<text>` element is checked: computed font-family Inter via document.fonts and rendered in Inter with no fallback font (CDP CSS.getPlatformFontsForNode); chart titles are not in the SVGs (since e18a54a they are the `<h3>` only); id rename leaves every element's text and box unchanged vs the original file markup; no sideways scroll, body >=16px and
  tap targets >=44px at 390px; then `check_layout` (above); screenshots go to a temp /tmp/awi-shots.* dir that is deleted on exit and included in the leftover check (M7) unless AWI_KEEP_SHOTS=1, which keeps it and prints the path; prints SKIP without Chrome).
- `tests/test_ship.py`: SHIP gates, run separately, all must pass: `test_no_placeholders` (no `[[LINDSAY-PLACEHOLDER]]` in dist), Tavily price equals
  pricing.yaml, `test_tavily_date_is_phase0` (R3: rendered Tavily date == 2026-10-24) and `test_data_pin_moved` (R4/R8: pin is not 6b8bd87, no Tavily input before `phase0_date`).
- `tests/agent_surface_baseline.json`: hashes of the agent surfaces main's code (60a8f4b) builds from the pinned data (regenerated historically at 8ab7ccc/303efdf4; current data pin is fa93e8d6 (latest.json byte-identical to the 7fdefab3 one), by building
  main's code on the new data). Against the 6b8bd87 baseline the only change is `data/benchmarks/latest.json` (three Tavily `cost_units_note` check dates,
  2026-10-19 to 2026-10-24); the site's `llms.txt` differs from main's only by the added `/tell-us/` entry.

Fonts: all self-hosted as woff2 under `/assets/fonts/` (`src/fonts/`), licensed SIL OFL 1.1, one notice per family: `src/fonts/OFL-Inter.txt`, `OFL-SpaceGrotesk.txt`, `OFL-IBMPlexMono.txt` (copyright lines taken from each font's name table). IBM Plex Mono 400/500/600 are the upstream Latin files.
Inter 400/600/700 and Space Grotesk 600 (`inter-{400,600,700}-latin.woff2`, `space-grotesk-600-latin.woff2`, 17.3, 17.9, 17.9 and 10.9 KB) were subset from the TrueType fonts
of the 2c28c0a charts with fontTools, Latin range. Those TrueType files are not in the repo or in `dist/`. Weights kept are the ones the CSS uses (Inter 700 is the default `<b>` weight).
Charts (R9 supersedes the R8 font bullet; AC14): `dist/assets/charts` holds exactly the 8 pinned SVGs, byte-identical, and the same markup is inlined on `/`; fonts are not byte-checked. A test fails if any font file in the repo
(`git ls-files`) or in `dist/` is over 100 KB (102,400 bytes) or is a TrueType/OpenType file.
Newsletter: a first-party signup form (AWI-SIGNUP-FORM-001, see "Signup" below) in the Results hero card (`aside#signup-top`, first screenful),
in the Results end box (`#signup-end`) and on `/newsletter/` (`#signup`). No Beehiiv iframe, loader or other third-party script (the earlier
`beehiiv_embed_url` iframe is gone; the site's only external script is the pre-existing GoatCounter analytics).

Page polish (AWI-PAGE-POLISH-001):
- CTA boxes: every page except Newsletter has a hero card (`aside.cta.cta-hero`, 2-column hero at >=768px, compact row at 390) and/or an
  end box (`.cta.cta-end`). On Results the hero card holds the signup form itself; every other hero signup button links to
  `/newsletter/` (`test_hero_button_target`). Data and Disclosures hero cards are not signups (`.cta-info`): Data holds the latest.json/latest.csv
  buttons, Disclosures the Open an issue / Email links, each under one lead-in from copy-cuts "Hero card lead-ins" (`test_hero_lead_ins_from_copy_cuts`). Lead-ins and the button label come from the `## CTA boxes` section of `content/copy.md`; the button text is
  exactly "Get the results by email" on every page (`test_cta_label_same_on_every_page`). Buttons use `--acc` with `--on-acc` text, links `--link`; brand, nav current and the h1 underline use `--acc-tint`;
  the skip link uses `--acc`/`--on-acc`. `--cyan` is only for charts and focus outlines (`test_cyan_only_charts_and_focus`).
- Methodology: each step is `<li id="m-…"><h2>label</h2><p>text</p></li>` in a `56px minmax(0, 68ch)` grid with every child in column 2. The old
  `<b>label</b> text` markup put the bare text node into the 48px number column as an anonymous grid item (~55px wide paragraphs).
- Layout: 64px section padding (48px under 768px), 80px only on major Results/Methodology sections; mobile header: 8px vertical padding, 44px
  brand row, nav row with -8px block margins so links keep a 44px hit area and the header is 88px. Results run rows at 390 are stacked
  label:value lines (provider, then values in IBM Plex Mono 13px); charts have no scroll wrapper.
- Results chart footnotes (`p.footnote`, no `<figcaption>`) and "Not tested" sit in one `section#not-tested` > `details#notes` ("Notes").
- Lindsay's final copy-cuts.md is recorded by `pins.json` `copy_cuts_sha256` (not vendored: it quotes the retired Prices label);
  `content/copy.md` carries the strings. Methodology limits: the Firecrawl sentence is Lindsay's AC-10 ruling (it differs from copy-cuts item 9).
- Guards in `test_dist.Polish`: numbers on each page are a subset of `tests/numbers_baseline.json` (built from main 385a6e3, chart SVGs
  excluded), unranked Results rows equal to what the data pin produces, in main's order (`tests/results_rows_baseline.json`; at c352ff12, unchanged at 7fdefab3 because latest.json is unchanged: run summary 3 rows (Exa, Tavily, Browserless) and the full Every row table 18 rows / 5 providers, Apify 2 rows), no raw hex in button rules (`--on-acc` token), the held provider's name (AC-4; the test assembles its pattern so the repo itself stays clean) in no tracked file outside pin-vendored `data/_upstream/` and in no `dist/` file (downloadable prices omit the held provider). AC-4 is lifted for Keenable only, by Lucille 2's Nov 2 2026 ruling: "AC-4 predates Fred's Oct 26 publish approval for Keenable." (`test_ac4_lifted_for_keenable_only`), the Tavily claim once
  (in `#run`) and "No provider pays us" once (Disclosures), chart `<h3>` == every SVG root `aria-label`, no trailing period.
  `browser_check.check_layout`: header <=88px with 8px padding at 390, run-row values Plex Mono 13px <=2 lines, Methodology paragraphs >=480px (1440) / >=300px (390), hero CTA top <=420px (1440) / <=560px (390).
  Every visible `main p` except `.headline` is capped at 68ch of its own font (AC-20; also `test_prose_max_width_68ch`), and every rendered
  chart `<text>` is >=12px at 390 (font-size x screen CTM scale; 390 runs with overlay scrollbars as on phones).

PR proof map: `python3 tools/proof_map.py` prints the "Proof by AC" section with line numbers read from the test names.

## Signup (AWI-SIGNUP-FORM-001)
Store-first, same-origin signup. Copied and adapted from hazeydata/hazeydata.ai `functions/api/subscribe.js` and
`assets/signup/signup-config.js` at **d8ef4bbfa53dd819a5e5a11e1a8eba45707082a5** (HD-SIGNUP-001, PRs #30/#32); the endpoint is not shared (spec R1).
- `signup/config.js`: limits, statuses, visitor copy, `DOUBLE_OPT_IN` (true: every Beehiiv call sends `double_opt_override: "on"`, so the confirmation
  email and the "Check your inbox to confirm your subscription." copy follow one flag), `SEND_WELCOME_EMAIL=false` (R2: the welcome automation is
  switched on only by chief after Fred approves its copy), ASCII-only emails (OQ-5 default). `site.config.json` `signup` carries the same copy and
  double opt-in flag for the build; `tests/signup/config.test.mjs` fails on any drift.
- `signup/core.js`: `handleSubscribe` and `retryPending`. Order: POST only (else 405); `Origin` must equal the request's own origin (else 403, no CORS);
  `IP_SALT` required (else `error`); rate limit (5 per `ip_hash` per 10 min, 50 site-wide per minute; KV binding `SIGNUP_RL`, per-isolate memory without
  it; KV errors fail open); bot check (pluggable `BOT_CHECKS`, only `honeypot` = field `website`; R2: no Turnstile) with a fake success; email
  validation (trim, lowercase the domain; <=254 chars, one `@`, dotted domain) -> `invalid`; INSERT into D1 `SIGNUPS` (unique `email_norm, source`; a
  missing binding or failed write -> `error`, and Beehiiv is never called); then Beehiiv `POST /v2/publications/{BEEHIIV_PUB_ID}/subscriptions` (5 s timeout)
  with `utm_source=agentwebindex`, `custom_fields [{source: AWI}]`, `reactivate_existing:false`.
  2xx -> `sent` + sub id, status `pending_confirmation`. Timeout, network, 5xx, 429, other 4xx -> `failed`, status `queued`.
  No key, 401 or 403 -> `queued` row (CSV main path, AC 8a), status `queued`. A repeat writes nothing and calls nothing, and answers what a first
  signup in that row's state would get (if Beehiiv accepted the email but the D1 status update fails, the answer is a 500 `error`),
  so the response never reveals membership (`already_subscribed` is never sent). Logs hold fixed enums only.
- Statuses and copy: `pending_confirmation` "Check your inbox to confirm your subscription.", `queued` "Thanks, you're on the list. We'll send a confirmation
  email soon.", `invalid`, `rate_limited` "Too many tries, please wait a few minutes.", `error` (`subscribed` only if `DOUBLE_OPT_IN` is false).
  JSON when the request is JSON or `Accept: application/json` (`/signup.js`); otherwise a 303 to the static `/newsletter/thanks/<status>/` page
  (built by `build.py`, noindex, not in the sitemap), so the form works with JS off. (Spec data shape said `?s=<status>`; a per-status page needs no JS.)
- `functions/api/subscribe.js`: the Pages Function. `functions/api/signups/export.csv.js`: `GET` with header `X-Export-Token: <EXPORT_TOKEN>` -> CSV
  `email,source,created_at` of every row not `sent` and not deleted (`deleted_at` set) (formula-guarded); missing or wrong token -> 401. Exporting deletes nothing.
- `workers/signup-retry.js`: scheduled Worker (`*/15 * * * *`, config `workers/wrangler.signup-retry.toml`) running `retryPending`:
  `failed`/`pending` rows with attempts < 5, at most `RETRY_BATCH` (20) per run, oldest id first (a successful row is two Beehiiv calls, create + tag, so at most 40 of the
  50 external subrequests Workers Free allows per invocation; the rest wait for the next run); `sent` rows are never touched (every UPDATE is guarded by `beehiiv_status != 'sent'`); no key -> skips Beehiiv;
  a 401/403 marks the row `queued` and stops the run. The same run then calls `purgeSent` (AC 18, R2): it deletes rows whose
  `beehiiv_status` is `sent` and whose `sent_at` is 30 days (`RETENTION_DAYS`) or more ago. `queued`, `pending` and `failed` rows are never deleted,
  however old; a second run deletes nothing more (idempotent). Purge runs even when retry is skipped for lack of a key.
- `migrations/0001_signups.sql`: D1 table `signups` (idempotent). `ip_hash` = SHA-256 of `IP_SALT` + IP; the raw IP is never stored.
- Bindings and secrets (names only; chief creates them at deploy): D1 `SIGNUPS`, optional KV `SIGNUP_RL`, secrets `BEEHIIV_API_KEY`, `BEEHIIV_PUB_ID`,
  `IP_SALT`, `EXPORT_TOKEN`. The Beehiiv `source` custom field (string) was created on the publication on 2026-10-26 (asserted by implement; not independently verified by Test), so the AWI tag should be stored.
- Tests (in `run_tests.sh`): `node --test 'tests/signup/*.test.mjs'` (mocked D1/KV/fetch/clock; no network), `tests/signup/sql_check.py` (every statement against
  the migration in real SQLite), `tests/signup/secret_scan.sh`, `tests/signup/mutants.py` (defects injected into the save order and fallback logic must
  all be caught), plus `test_dist` (`test_signup_*`) and `browser_check.check_signup` (first screenful at 1280x800 and 390x844, label, "Subscribe",
  honeypot off-screen, contrast >= 4.5:1, keyboard order, aria-live error) and `browser_check.check_signup_goatcounter` (R3, AC 13: against
  `tests/signup/dev_server.mjs`, which serves `dist/` and the real handler on mocks, the form submits with JS on and off while gc.zgo.at is
  blocked, and with GoatCounter allowed (a stub `count.js` that beacons path, query, hash, referrer and title) no third-party request carries the email
  in its URL, Referer or body). AC 13 covers the form and `/api/subscribe` only; the site-wide GoatCounter script is left as it was.

## Deploy (Cloudflare Pages)
Build command `python3 build.py`, output directory `dist`, env `PYTHON_VERSION=3.12`.

Deploy script: `scripts/deploy/refresh_dist.sh` (rev8; moved here from the box deploy dir per chief's ruling, Nov 2 2026). Chief runs it on the box after Fred approves.
Both roots come from the environment and are required: `AWI_DEPLOY_ROOT` (the dir that holds `wr/`, where `wrangler pages deploy dist` runs) and `AWI_TMP_ROOT` (sandboxes).
These are checked first, before `set -u`: if either is missing or empty the script exits 2 with `refresh_dist: STOP: set <VAR> ...`.
`refresh_dist.sh <site sha>` clones this repo at that sha, runs `build.py` and `run_tests.sh`, then, if `functions/` exists, runs
`wrangler pages functions build functions --outdir dist/_worker.js --output-routes-path dist/_routes.json --compatibility-date 2026-10-01`.
It checks that `dist/_worker.js/index.js` exists and that `dist/_routes.json` includes exactly `/api/subscribe` and `/api/signups/export.csv`
(everything else stays static), then swaps the new `dist/` in atomically. `--rollback` restores the newest valid backup of `dist/` and its BUILD_SHA; `--recover` only finishes or undoes an interrupted run.
Sandbox tests (no network, no account): `AWI_DEPLOY_ROOT=... AWI_TMP_ROOT=... scripts/deploy/test_refresh_dist_functions.sh <site worktree>`.
Pages runs `dist/_worker.js/` as the advanced-mode worker and does not publish it as static files (checked on production, Nov 2 2026).

Post-deploy smoke: `python3 scripts/deploy/smoke.py https://agentwebindex.com https://<deployment>.agentwebindex.pages.dev`.
Pages answers every unknown path with 200 plus index.html, so a bare 200 proves nothing. A check passes only on the right status, content type and body:
- `/` returns 200 HTML containing `AgentWebIndex`.
- `GET /api/subscribe` returns 405 and is not HTML.
- `GET /api/signups/export.csv` without a token returns 401 `Unauthorized` and is not HTML.
- `/_worker.js*` and `/_routes.json` must be the SPA fallback or 404. They fail on any JavaScript or JSON content type at any status (404 included), on `text/plain` with 200, and on any body that contains worker code.
Unit tests, both run by `run_tests.sh`: `tests/test_deploy_smoke.py` (smoke rules, including the SPA-fallback false positive and JS/JSON at any status) and `tests/test_refresh_dist_guards.py` (refresh_dist.sh exits non-zero with its guard message when `AWI_DEPLOY_ROOT` or `AWI_TMP_ROOT` is unset or empty).

Backend setup (names only; every step is gated on Fred's approval via chief, and none of it is done by this repo's code):
1. D1 database `awi-signups`; apply `migrations/0001_signups.sql` (`wrangler d1 migrations apply awi-signups --remote`).
2. Optional KV namespace `awi-signup-rl` (without it the rate limit falls back to per-isolate memory).
3. Pages project `agentwebindex`: copy `wrangler.pages.toml` as `wrangler.toml` into the deploy directory and replace the two
   `<PLACEHOLDER ...>` ids (D1 `SIGNUPS`, KV `SIGNUP_RL`). Secrets: `IP_SALT`, `EXPORT_TOKEN`, `BEEHIIV_PUB_ID`, `BEEHIIV_API_KEY`
   (`wrangler pages secret put NAME --project-name agentwebindex`).
4. Retry Worker `awi-signup-retry`: `workers/wrangler.signup-retry.toml` (cron `*/15 * * * *`, `workers_dev = false`, no route, D1 `SIGNUPS`);
   replace the placeholder id, set secrets `BEEHIIV_PUB_ID`, `BEEHIIV_API_KEY` (`wrangler secret put NAME -c wrangler.signup-retry.toml`), then
   `wrangler deploy -c wrangler.signup-retry.toml` from `workers/`.
5. Test plan: on a preview deploy first, then production, submit `hazeydata@mail.grokbot.com` (the agreed test address); expect
   `/newsletter/thanks/pending_confirmation/` (double opt-in), one D1 row with `beehiiv_status` `sent`, and a Beehiiv subscriber with
   `source` = `AWI`. A second submit of the same address gets the same answer and adds no row (AC 3).

`tests/signup/deploy_config.test.mjs` checks both config files: the env names the code reads equal the declared bindings plus the named secrets,
ids are placeholders, and neither file holds a secret value or publication id. Local `wrangler pages dev` (wrangler 4.86) supports compatibility
dates only up to 2026-05-03, so a local smoke run needs an earlier `--compatibility-date`; deployed Cloudflare uses 2026-10-01.

License: MIT (code); data under data/ is CC BY 4.0 (data/LICENSE).
