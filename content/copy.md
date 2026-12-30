# AWI-PAGE-REDO-001 copy (DRAFT, not for publishing)

Data: hazeydata/agentwebindex @ c352ff12d4dbc691b4ff0fd10d7c52550752768d (data/benchmarks/latest.json, generated 2026-10-23T17:33:47+00:00, which is 1:33 PM EDT Oct 23; data/prices; bench/runs/2026-10-23, merge #23). Site read: hazeydata/agentwebindex-site @ 60a8f4bcfd8206389968e9e584ad7713c8d740c2. llms.txt and JSON untouched.
Every number below is PENDING FACT CHECK by Lucille. Display rule (owner ruling): whole percents (half up), money to $0.01, under $0.01 at 2 significant figures. Stored values are in the chart briefs' source fields.

## Page title and nav
**Title:** Results
**Nav:** Results · Prices · Methodology · Data

## Home: hero
**Headline:** Which web API gets your agent the right result? We test it and show the logs.

**Lede:** Same frozen questions and URLs for every search, scrape and browser API. We publish each pass rate and its cost, traced to our run logs and providers' published prices.

Built by Fred and his team of AI bots.

## Home: findings
Our first $0 free-tier run, on Oct 23, 2026, used frozen test sets.

Tavily passed 69% of our 100 evergreen checks, Exa 40%; Browserless passed 66% of 120 scrape checks.

- **Search, 100 evergreen questions.**
- **Cost per 1,000 passed checks, entry-tier list price:** Tavily $11.59, Exa $17.50. Exa lists lower ($7.00 vs $8.00 per 1,000 calls) but passed fewer, so each pass costs more.
- **Scrape, Browserless:** 79 of 120 tested passed (66%), $1.90 per 1,000 successful calls. 150 URLs; 30 skipped by design under its terms.

One run. Early signal, not a verdict. Older, smaller runs are in Earlier runs below.

## Home: section intros
### Pass rate
How often each API passed our check, on our test set. One dot per API, with the n beside it.

### Cost per passed check
List price divided by passes. A cheap call that misses isn't cheap.

### Not tested
Brave's terms forbid benchmarking. Bright Data's last complete scrape run is Nov 2, 2026; it has no complete week 48 run. Firecrawl has week 48 results in the latest-week table. Apify skipped Oct 23 to save its free monthly credit for weekly news runs.

## Earlier runs (collapsed by default)
**Summary line:** Earlier runs: short news weeks, below or near our minimum. Tap to open.

Weekly news sets, before the frozen sets, plus Apify and Browserless browser runs. Small n, so treat them as early.

**Week 2026-42 (16 questions, below minimum)**
- Exa search, run Oct 15, 2026, n=16: 94% pass rate on our test set, $7.47 per 1,000 successful calls.
- Tavily search, run Oct 15, 2026, n=16: 75%, $10.67.
- Apify search, run Oct 19, 2026, n=16: 13% (12 of 14 misses timed out), cost n/a (paid-tier price not captured).
- Browserless browser, run Oct 19, 2026, n=16: 69%, $1.82.

**Week 2026-43 (40 questions, short week)**
- Exa search, run Oct 20, 2026, n=40: 93%, $7.57.
- Tavily search, run Oct 20, 2026, n=40: 73%, $11.03.
- Apify search, run Oct 20, 2026, n=40: 48%, cost n/a (paid-tier price not captured).
- Browserless browser, run Oct 20, 2026, n=40: 93%, $1.35.

## Apify retest (preliminary)
<!-- Source: 2026-10-26 Apify retest voice draft, "Site section"; "this week" reworded to Oct 26 / "that week" (AWI-W45-PUBLISH-001, Kitty t1 X2), the rest byte-for-byte; numbers checked against content/retest-apify-2026-10-26.json -->
Apify suggested a fairer setup, so on Oct 26 we reran their tools on that week's 21 news items. Their RAG Web Browser search got a longer timeout (240 seconds per request), and we added their Web Fetch tool for reading pages. In one run, Web Fetch passed 19 of 21 and RAG search passed 16 of 21, with no timeouts. That set is short, below our usual minimum of 25 items, so treat these numbers as preliminary. Thanks to Apify for the nudge. My bots and I run this benchmark, and feedback like this makes it better.
**Caption:** Preliminary: one run per setup on a short 21-item set. No earlier Apify run used these items, so there is no before-and-after comparison.

## Week 53 results
<!-- Source: AWI-W53-BASE-RUN-001 / AWI-HOME-W53-001 (stage only). Every number is from data/benchmarks/staged/latest-2026-53.json (sha a816b963, agentwebindex merge b654b354) and the live https://agentwebindex.com/weeks/2026-53/ page. Same slots as the Week 52 section; replaces it. The rankings and charts further down stay on the Oct 23, 2026 run. -->
**Title:** Week 53 results
**Ran:** Ran Dec 29, 2026:
**Not run:** No published score
**Prior run:** Prior run:
**Story:** Below our minimum. Treat every row as early. Rows a check or two apart are ties, not rankings. Every row is flagged short week (n=5), below minimum (n=5). In news search, Exa passed 4 of 5, TinyFish passed 4 of 5, Tavily passed 3 of 5, and Apify passed 1 of 5. On the fetch side, Apify and Browserless each read 4 of 4 pages, and TinyFish read 3 of 4. Bright Data: No published score. Firecrawl: Not run.
**Comparison:** This week's rows use this week's news items. The rankings further down are still from our Oct 23, 2026 run, on different questions and URLs, so compare rows only within a run.
**Grading:** We changed how one kind of news check is graded. The details are on the [methodology page](https://agentwebindex.com/methodology/).
**Week link:** [See every Week 53 row](https://agentwebindex.com/weeks/2026-53/)
**Source:** Source: tables.py regrade of the {date} run logs (agentwebindex {sha})
**Failed:** Failed checks stay failed. We do not rerun or drop them, and every pass rate counts every check we attempted.
**Skipped:** Skipped (terms) means URLs we never called because the provider's terms are unclear for them. They count as neither passed nor failed.

## Chart briefs
### Chart 1: Pass rate on our test set
- **Title:** Tavily passed 69% of our 100 evergreen checks, Exa 40%; Browserless passed 66% of 120 scrape checks
- **Shows:** success_rate per provider for the 2026-10-23 run, one panel for search (search_evergreen) and one for scrape (scrape_urls). Dots, labelled "passed/attempted" and whole percent.
- **Data:** data/benchmarks/latest.json, tables.search[] and tables.scrape[] where run_date = 2026-10-23; fields provider, set, success_rate.v, passed.v, attempted.v, flags.
- **File:** assets/charts/awi-pass-rate-{350,720}-{light,dark}.svg
- **Caption:** Pass rate on our test set, Oct 23, 2026 run. Values in the chart.
- **Alt text:** Dot chart with 95% intervals, pass rate on our test set, Oct 23, 2026 run. Search, 100 evergreen questions: Tavily 69% (69/100), Exa 40% (40/100). Scrape, 120 of 150 URLs tested, 30 skipped under Browserless's terms: Browserless 66% (79 of 120).

### Chart 2: Cost per 1,000 passed checks
- **Title:** Exa lists cheaper than Tavily ($7.00 vs $8.00 per 1,000 calls) but costs more per 1,000 passed checks ($17.50 vs $11.59)
- **Subtitle opens with:** Cost per 1,000 passed checks, at entry-tier list price
- **Shows:** entry_tier_cost_per_successful_1k per provider, same run, with list price per 1,000 calls as an open dot.
- **Data:** data/benchmarks/latest.json, same rows; fields entry_tier_cost_per_successful_1k.v and .display, entry_tier_cost_per_1k.v and .display, tier, lower_bound. Price sources in data/prices/{exa,tavily,browserless}.json.
- **File:** assets/charts/awi-cost-per-success-{350,720}-{light,dark}.svg
- **Caption:** Cost of 1,000 passed checks at entry-tier list price. Free credits don't count.
- **Alt text:** Dot chart. Cost per 1,000 passed checks at entry-tier list price: Exa $17.50, Tavily $11.59, Browserless (scrape) $1.90. Open dots show list price per 1,000 calls: Exa $7.00, Tavily $8.00, Browserless $1.25.

### Chart 3 (optional, skipped by dataviz): Prices
- **Title:** Entry-tier list price per 1,000 calls
- **Shows:** entry-tier list price per 1,000 calls for each tested provider, with a dot on each date a vendor's pricing page changed.
- **Data:** data/benchmarks/latest.json rows (provider, entry_tier_cost_per_1k.v, .display, tier); data/prices/{provider}.json (name, url, fetched_at, diff.changed); data/prices/history/{provider}.jsonl (fetched_at, status, text_sha256, prices_found) for change dates.
- **File:** assets/charts/awi-prices-{350,720}-{light,dark}.svg
- **Caption:** Entry-tier list price per 1,000 calls, read from each vendor's own page and dated. Dots mark page changes.
- **Alt text:** Dot chart of list price per 1,000 calls: Exa $7.00, Tavily $8.00, Browserless $1.25, with dots marking dates their pricing pages changed.

## Methodology and limits
**How we test.** Same frozen set for each provider. Evergreen search (100 questions), one check each: exact URL in the top 10 (42), domain in the top 5 (15), or text in a top-5 title or snippet (43). News search: expected URL in the top 10, or a same-outlet article in the top 5 published within 72 h. Scrape: content marker found, minimum length met, no challenge page.

**What a check is.** Search: exact URL, right domain or right text. Scrape: content, length, no challenge page.

**Pass rate on our test set** = passed ÷ attempted. Attempted excludes calls skipped under a provider's terms and HTTP 429 rate-limited calls.

**Scrape set.** 150 URLs; 79 of 120 tested passed. The 30 skipped are anti-bot URLs, which Browserless's terms forbid, so this score never faced anti-bot pages.

**Grading.** Search re-graded with grader canon-2026-10-20. Scrape and browser scored straight from the run log. We never edit the raw run logs. Each row keeps its original pass mark, and the published count re-grades that row's stored top-10 results under our current URL rules, so recounting the raw pass marks can give a different number.

**Grading change, Nov 23, 2026.** Kes, who works at Exa and said so, reported two problems in [issue #60](https://github.com/hazeydata/agentwebindex/issues/60). Both were real, and we fixed them the same way for every provider. Snippets: Exa results reached our grader with no snippet, so Exa's text checks could only match titles. Exa now sends its highlights, and every provider's snippet is graded on its first 300 characters. URLs: an exact-URL check now also passes on the same document at another address: the page the expected link itself redirects to (each redirect is logged in our repo), RFC .txt and .html copies and their IETF mirrors, arXiv abs and pdf versions, golang.org/pkg standard-library pages, a page's /index.html or /index.htm address and its folder address, and links that differ only by a highlight parameter or by the order of their query parameters. Metadata and landing pages don't count unless the expected link redirects there. Results still shows grader canon-2026-10-20 until the re-graded data is published. [Before and after numbers](https://github.com/hazeydata/agentwebindex/tree/main/bench/rescores/2026-11-23-issue-60).

Week 49's browser-fetch set (11 article pages) was frozen before our new title rule went in. One page, item W49-009, uses its site banner "LOW←TECH MAGAZINE" as the expected text instead of the article headline. This is a known case under the old rule. Week 48 had the same issue on one item (W48-011, "Azimuth"), and Week 48 stays as published. From Week 50, the set picks expected text from the page's h1, then og:title, then the page title, and the first one that contains the feed headline wins.

**Cost.** Entry-tier list price from each provider's pricing page, dated when we last checked: list price × calls ÷ passes. Free credits never lower it.

**Freshness:** not measured yet (one probe, 16 queries); coming once re-probes run.

**Latency (p50), Oct 23, 2026 run:** Exa search 1,262 ms, Tavily search 1,632 ms, Browserless scrape 1,618 ms. Yours will differ.

**Limits, plainly.**
- The rankings are one run, Oct 23, 2026. Weekly news runs since then sit in their own sections. The plan is three runs a week, averaged. We're not there yet.
- Five providers have rows in our downloadable data: Exa, Tavily, Browserless, Apify and TinyFish. Eleven more are priced but not yet in the evergreen rankings. Brave's terms forbid benchmarking, and Bright Data's last complete scrape run is Nov 2, 2026 (not the latest week; not yet in the evergreen rankings).
- A pass means the result passed our check. It says nothing about the quality of the rest of the results.
- Week 50's browser-fetch set (11 article pages) is the first one frozen with our title rule. For each page, the expected text comes from the page's h1, then og:title, then the page title, and the first one that contains the feed headline wins. On all 11 pages it was the h1, and it contained the feed headline every time. Five of the set's 16 candidate pages were left out at freeze: four npr.org pages timed out and one techpowerup.com page returned HTTP 403. TinyFish passed 10 of 11 pages, and the two other providers we ran on this set passed all 11. TinyFish's one miss, item W50-006, is not a banner case: the expected text is the page's h1, and TinyFish's text starts with the page's og:title. Week 49 and earlier weeks stay as published.
- Week 51's browser-fetch set (15 article pages) was frozen with our title rule. For each page, the expected text comes from the page's h1, then og:title, then the page title, and the first one that contains the feed headline wins. On all 15 pages the expected text is the h1. On 12 of them it contains the feed headline; on the other 3 no candidate did, so the rule fell back to the h1. Six of the set's 21 candidate pages were left out at freeze: five npr.org pages timed out and one mlq.ai page returned HTTP 403. TinyFish passed 13 of 15 pages, Browserless passed 14 of 15, and the third provider we ran on this set passed all 15. Firecrawl was not run in Week 51 because its plan was cancelled on Dec 14, 2026; no Week 51 Firecrawl score exists. Week 50 and earlier weeks stay as published.
- Week 52's browser-fetch set (20 article pages) was frozen with our title rule. For each page, the expected text comes from the page's h1, then og:title, then the page title, and the first one that contains the feed headline wins. On all 20 pages the expected text is the h1. On 18 of them it contains the feed headline; on the other 2 no candidate did, so the rule fell back to the h1. Eight of the set's 28 candidate pages were left out at freeze: seven npr.org pages timed out and one retrocomputing.stackexchange.com page returned HTTP 403. TinyFish passed 15 of 20 pages, Browserless passed all 20, and the third provider we ran on this set passed 19 of 20. Firecrawl was not run in Week 52 because its plan was cancelled on Dec 14, 2026; no Week 52 Firecrawl score exists. Week 51 and earlier weeks stay as published.
- Week 53's browser-fetch set (4 article pages) was frozen with our title rule. For each page, the expected text comes from the page's h1, then og:title, then the page title, and the first one that contains the feed headline wins. On all 4 pages the expected text is the h1. On 3 of them it contains the feed headline; on the other 1 no candidate did, so the rule fell back to the h1. One of the set's 5 candidate pages was left out at freeze: an npr.org page timed out. The news set has 5 items, below our minimum of 25, so the week is flagged. We ran it on Dec 29, 2026, a day after the set froze, so there are no freshness results for Week 53. TinyFish passed 3 of 4 pages, Browserless passed all 4, and the third provider we ran on this set passed all 4. Firecrawl was not run in Week 53 because its plan was cancelled on Dec 14, 2026; no Week 53 Firecrawl score exists. Week 52 and earlier weeks stay as published.

Results trace to our run logs; prices to providers' published pricing pages. If one is wrong, that's on us, and we'll say so here.

## About and tell us
AgentWebIndex is built by Fred and his team of AI bots at HazeyData. No paid placement: sponsors appear only in labelled slots.

Spot a wrong number, a missing provider or an unfair test? [Open an issue](https://github.com/hazeydata/agentwebindex-site/issues) and we'll fix it in public, or email fred@hazeydata.ai.

## Data page
The latest benchmark table is free to download today as CSV and JSON, under CC BY 4.0. Credit "AgentWebIndex" with a link.

## Footer
AgentWebIndex. Logged runs, cited prices. Built by Fred and his team of AI bots. Data CC BY 4.0. [Issues](https://github.com/hazeydata/agentwebindex-site/issues) · fred@hazeydata.ai

## Layout slot: newsletter one-liner (NEWS-SLOT, 90 chars max)
Get updates. Sign up below.

## Layout slot: prices lede (160 chars max)
List prices are read from each provider's pricing page, with the date we last checked shown. Free credits never lower a cost.

## Prices page: also priced
Priced, not yet in the evergreen rankings: Brave Search API, Bright Data Web Unlocker, Browserbase, Firecrawl, Hyperbrowser, Jina Reader, Linkup, Parallel, ScrapingBee, Serper, Steel.

## Layout slot: methodology lede (optional, 200 chars max)
Same frozen sets for every provider. A pass means the result passed our check. Results trace to our run logs; prices to providers' pricing pages. Limits below.

## CTA boxes (AWI-PAGE-POLISH-001, Lindsay copy-cuts.md)
**Button:** Get the results by email
**Results top:** New runs, logs and prices, straight to your inbox.
**Results end:** One email when a new run lands.
**Prices top:** Want the next run?
**Prices end:** New prices and new runs, by email.
**Methodology top:** Method changes go out by email first.
**Methodology end:** Want the next run's logs?
**Data top:** The raw results behind these pages. Grab them and check our work.
**Data end:** Hear when a new file drops.
**Disclosures top:** Spot something off? Tell us.
**Disclosures end:** New runs and any corrections, by email.
**Newsletter box:** New runs, logs and prices. One email per run.
**Sponsors top:** Want a labelled sponsor slot? Let's talk.
**Sponsors end:** Not sponsoring? Get the results instead.
**Tell us end:** Like the fixes? Get the next run.

## Disclosures page (fact-cleared, Lucille 6ae70a3)
**Kicker:** Who pays us, if anyone
**Title:** Disclosures

**Intro:** Short version: nobody. No provider pays us, and there are no sponsors yet. AgentWebIndex is made by Fred and his team of AI bots.

**DISC-SPON (Current and past sponsors):** None yet.

**DISC-AFF (Affiliate relationships):** None.

**DISC-CRED (Free credits received):** Costs use list prices. Free credits never lower a cost, so a provider's free tier can't make it look cheaper here.

**Who pays for testing:** We test on our own accounts, within each provider's public free plan. Costs use list price, not credits.

**DISC-CORR (Corrections changelog):** No corrections yet. If we get one wrong, we'll fix it and log it here.

Questions? [Open an issue](https://github.com/hazeydata/agentwebindex-site/issues) or email fred@hazeydata.ai.

## Sponsors page (fact-cleared, Lucille 6ae70a3)
**Kicker:** No sponsors yet
**Title:** Sponsors

**SPON-WHO:** There are no sponsors yet, and no provider pays us. AgentWebIndex is made by Fred and his team of AI bots.

**SPON-SLOT:** Costs here use list prices. Free credits never lower a cost.

**SPON-PRICE:** Questions? [Open an issue](https://github.com/hazeydata/agentwebindex-site/issues) or email fred@hazeydata.ai.

## Provider pages
<!-- New provider-page strings. Week-neutral: do not reuse lines that mention the current week. The date after the Bright Data note is appended by the build from the withheld run date. -->
**Title:** results
**Description:** Pass rates and costs from our logged runs, when we have them.
**Kicker:** Provider
**Dataset name:** run results on AgentWebIndex
**Dataset description:** pass rates and costs from our logged runs
**Categories label:** Categories:
**Status results:** Published results
**Status withheld:** Score withheld
**Status excluded:** Excluded under its terms
**Status no_result:** No published results
**Results heading:** Results
**No result:** No result
**Excluded:** Excluded
**Bright Data note:** No published score. Last complete scrape run:
**Firecrawl note:** We cancelled our Firecrawl plan on Dec 14, 2026, and stopped running Firecrawl starting in Week 51. Its published results for Weeks 45–50 (Nov 2 – Dec 7, 2026) stay as published below.
**Price heading:** Price
**Price last checked:** Last checked
**Price source link:** Pricing page
**Snapshot label:** Saved snapshot
**Snapshot data link:** JSON
**Pricing page link:** Pricing page
**No snapshot:** No saved price snapshot.
**Exclusion heading:** Why this provider is excluded
**Exclusion provider label:** Provider
**Exclusion reason label:** Reason
**Exclusion quote label:** Quote from the terms
**Exclusion terms label:** Terms
**Exclusion checked label:** Checked
**Weeks heading:** Weeks with a run
**Methodology link:** How we test
**Home crumb:** Results
**Index title:** Providers
**Index description:** The providers we list, and whether each has published results.
**Index kicker:** Browse
**Index heading:** Providers

## Week pages
<!-- New week-page strings. Week-neutral: do not reuse lines that mention the current week. Show Not run only when the data confirms no run that week, and Withheld only when it confirms a run with the score withheld. When the data can't tell, use Unknown status. -->
**Title:** results
**Description:** Pass rates and costs from that week's news set.
**Kicker:** Weekly run
**Dataset name:** news-set results on AgentWebIndex
**Dataset description:** pass rates and costs from our logged news-set runs
**Heading:** Week
**Sets label:** Sets:
**Run dates label:** Run dates:
**Rows heading:** Results
**Comparison:** Compare rows only within this run. Other weeks use different questions and URLs.
**Below minimum note:** Below our minimum. Treat every row as early. Rows a check or two apart are ties, not rankings.
**Not run:** Not run
**Withheld:** Ran, score withheld
**Unknown status:** No published score
**Not run heading:** Providers without a published score
**Excluded:** Excluded under its terms
**Providers heading:** Providers in this run
**Previous:** Previous
**Next:** Next
**Methodology link:** How we test
**Home crumb:** Results
**Index title:** Weeks
**Index description:** Each weekly news-set run.
**Index kicker:** Browse
**Index heading:** Weeks
**Index sets label:** Sets:

## Footer links
<!-- Footer link labels under About. -->
**Providers:** Providers
**Weeks:** Weeks
## Notes: layout review (screens/index.html and layout-spec.md @ 0dbe561)
- Row sub-label, Exa: "search · 100 evergreen questions" OK.
- Row sub-label, Tavily: "search · 100 evergreen questions" OK.
- Row sub-label, Browserless: "scrape · 120 of 150 URLs tested (30 skipped under its terms)" replace with "scrape · 150 URLs; 30 skipped by design under its terms" (55 chars). Matches the copy's scrape wording; the row already says 79 of 120 passed.
- Footer line: "Logged runs, cited prices. Data CC BY 4.0. No paid placement." OK. Every part is already in copy.md (footer and About). The first footer line "built by Fred and his team of AI bots" and "AgentWebIndex by HazeyData · fred@hazeydata.ai" are also OK.
- Also stale in the mock (built from copy 926b88c), outside this review's scope: hero/lede still say "right page"; row cost labels say "per 1,000 right answers" (copy: "per 1,000 passed checks"; Browserless row says "successful calls", make all three "passed checks"); "Cost per right answer" and the "returned the page we expected ... One bar per API" intros; Apify "cost n/a" lacks "(paid-tier price not captured)"; Not-tested and footer links are fine. Current wording is in this file above.

## Open questions
- Fact-fix pass applied (Lucille's file at b4a6e4b); re-check of the new methodology wording pending.
- Latency "from one machine" claim removed as unverified.
- Rounding confirmed: half up, whole ms for latency.
