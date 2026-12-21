#!/usr/bin/env python3
"""AWI-HOME-W52-001: check every numeric claim in the built #latest-week against the staged Week 52 regrade.

Usage: python3 tools/check_w52_numbers.py [dist-dir]   (default: ./dist)
Exit 0 only if every assertion passes. Prints "matched M / total N".
Hard bans checked over every dist HTML file: no Bright Data 69/120 score, no parked evergreen regrade numbers (Tavily 87, Exa 59).
The numbers are read from content/w52-tables-regrade.json (the byte-identical staged latest-2026-52.json); the expected values
below are only the W52 claims we assert against it.
"""
import hashlib, html, json, re, sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
results = []

# (category, provider) -> (passed, attempted, run date) the W52 page must show
EXPECT = {("search", "apify"): (2, 9, "2026-12-21"), ("search", "exa"): (25, 28, "2026-12-21"),
          ("search", "tavily"): (17, 28, "2026-12-21"), ("search", "tinyfish"): (23, 28, "2026-12-21"),
          ("browser", "apify"): (19, 20, "2026-12-21"), ("browser", "browserless"): (20, 20, "2026-12-21"),
          ("browser", "tinyfish"): (15, 20, "2026-12-21")}


def chk(name, ok, detail=""):
    results.append((bool(ok), name, detail))


def day(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{MONTHS[m - 1]} {d}, {y}"


def text(s):
    t = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ").split())
    return re.sub(r"\s+([.,;:)])", r"\1", t).replace("( ", "(")


N1, N2 = r"(?<![\d$.,])", r"(?!\d|,\d|\.\d)"   # standalone number: not part of $11.59, 1,087 or 87.5


def main(argv):
    dist = Path(argv[0]) if argv else R / "dist"
    raw = (R / "content/w52-tables-regrade.json").read_bytes()
    chk("regrade file sha256 is 174dce83cd44ea5f42017e5f8aefbde7a64814138e270a1299d0afa7a11def39",
        hashlib.sha256(raw).hexdigest() == "174dce83cd44ea5f42017e5f8aefbde7a64814138e270a1299d0afa7a11def39")
    staged = R / "data/benchmarks/staged/latest-2026-52.json"
    chk("regrade file is byte-identical to staged/latest-2026-52.json", staged.read_bytes() == raw)
    doc = json.loads(raw)
    man = json.loads((R / "content/w45-results.json").read_text())
    chk("manifest week 2026-52, run 2026-12-21, regrade file w52, no extra_rows",
        man["week"] == "2026-52" and man["run_date"] == "2026-12-21" and man["regrade_file"] == "content/w52-tables-regrade.json"
        and "extra_rows" not in man)
    chk("manifest regrade_sha256 matches the regrade file", man["regrade_sha256"] == hashlib.sha256(raw).hexdigest())
    rows = [(c, r) for c in ("search", "scrape", "browser") for r in doc["tables"].get(c, []) if r["run_date"] == man["run_date"]]
    want = [(c, r["provider"], f"{r['passed']['v']} of {r['attempted']['v']}", day(r["run_date"])) for c, r in rows]
    exp_vals = {(c, r["provider"]): (r["passed"]["v"], r["attempted"]["v"], r["run_date"]) for c, r in rows}
    chk("regrade rows are exactly the expected seven, with the expected counts and dates (no scrape row, no Firecrawl row)", exp_vals == EXPECT and len(rows) == 7, str(want))
    exp = want   # page order must equal regrade order

    page = (dist / "index.html").read_text()
    m = re.search(r'<section id="latest-week">.*?</section>', page, re.S)
    chk("#latest-week present", m)
    sec = m.group(0) if m else ""
    trs = re.findall(r'<tr data-provider="([^"]+)">(.*?)</tr>', sec, re.S)
    got = []
    for prov, body in trs:
        cells = dict(re.findall(r'data-label="([^"]+)"[^>]*>(.*?)</t[dh]>', body, re.S))
        got.append((text(cells.get("Category", "")), prov, text(cells.get("Passed / checks", "")), text(cells.get("Run date", "")), cells))
    chk("page table rows match the regrade rows (category, provider, passed of checked, run date), in order",
        [g[:4] for g in got] == exp, str([g[:4] for g in got]))
    for (c, r), g in zip(rows, got):
        cells = g[4]
        chk(f"{c}/{r['provider']}: failed, set, skipped cells", text(cells.get("Failed / checks", "")) == str(r["failed"]["v"])
            and text(cells.get("Set", "")) == r["set"] and text(cells.get("Skipped (terms)", "")) == str((r.get("skipped_tos") or {}).get("count", "n/a")))
    chk("no Bright Data table row, no scrape row", 'data-provider="brightdata"' not in sec and not any(p == "scrape" for p, *_ in want))

    t = text(sec)
    for claim in ("Ran Dec 21, 2026:", "Week 52 results, Dec 21, 2026 run",
                  "Exa passed 25 of 28 news searches, and TinyFish passed 23 of 28. On the fetch side, Browserless read all 20 pages and Apify read 19 of 20. "
                  "Every row except Apify search is flagged short week (n=28). Apify search ran only 9 of the 28 news rows and passed 2 of 9, "
                  "flagged short week (n=9), below minimum (n=9). Bright Data: No published score. Firecrawl: Not run.",
                  "Bright Data: No published score.", "Firecrawl: Not run.", "Keenable: No published score",
                  "See every Week 52 row", "Source: tables.py regrade of the Dec 21, 2026 run logs (agentwebindex c9a6fff)",
                  'href="https://agentwebindex.com/weeks/2026-52/"', 'href="https://agentwebindex.com/methodology/"',
                  'href="https://github.com/hazeydata/agentwebindex/commit/c9a6fff35ecfc98eafd28c79d91580631d6b7abd"'):
        chk(f"section says: {claim}", claim in (sec if claim.startswith("href") else t))
    for gone in ("Below our minimum", "16 items", "14 of 16", "Dec 7, 2026", "Dec 7", "c3af224", "Week 50", "Week 49", "not run this week", "Nov 30",
                 "Apify search ran the first", "TinyFish passed 10 of 11 fetch checks", "There's no Week 49 Bright Data result", "Nov 2, 2026",
                 "Browserless's scrape row", "under the 25 we want"):
        chk(f"section does not say: {gone}", gone not in t)
    chk("no Bright Data note paragraph, no row notes", 'data-copy="brightdata-note"' not in sec and 'class="row-note"' not in sec)
    ran = re.search(r"Ran Dec 21, 2026: (.*?)\.", t)
    chk("Ran list is the providers with rows (no Bright Data, no Firecrawl)",
        ran and sorted(ran.group(1).split(", ")) == sorted({"Apify", "Exa", "Tavily", "TinyFish", "Browserless"}), ran.group(1) if ran else "")
    wl = re.search(r'<p class="lcopy" data-copy="week-link">.*?</p><p class="lcopy" data-copy="source">', sec, re.S)
    chk("week link is the paragraph directly before Source, after the chart", wl and sec.index("</figure>") < sec.index('data-copy="week-link"'))
    chk("Dec 21, 2026 count: 7 rows + heading + source date + Ran line >= 10", len(re.findall(r"Dec 21, 2026", sec)) >= 10)

    # chart
    fig = re.search(r'<figure class="chart" id="chart-week52-pass-rate">(.*?)</figure>', sec, re.S)
    chk("W52 chart figure inside #latest-week", fig)
    chk("no Week 50 chart figure", "chart-week50-pass-rate" not in page and "awi-week50" not in page)
    labels = set(html.unescape(x) for x in re.findall(r'<div class="ch ch-[^"]*" role="img" aria-label="([^"]*)"', fig.group(1))) if fig else set()
    alt = ("Dot chart with 95% intervals, Week 52 run, Dec 21, 2026. Search, 28 news items: Exa 25 of 28, TinyFish 23 of 28, "
           "Tavily 17 of 28, and Apify 2 of 9 on a 9-item run, short week (n=9) and below minimum (n=9). Fetch, 20 pages: "
           "Browserless 20 of 20, Apify 19 of 20, TinyFish 15 of 20. Bright Data: No published score. Firecrawl: Not run.")
    chk("W52 chart wrapper aria-label is the approved alt (one value, all variants)", labels == {alt}, str(labels))
    chk("W52 chart has 4 variants (350/720 x light/dark)", fig and len(re.findall(r'class="ch ch-(?:350|720) ch-(?:light|dark)"', fig.group(1))) == 4)
    chk("W52 chart variants are the 4 vendored files", fig and sorted(re.findall(r'data-file="([^"]+)"', fig.group(1))) ==
        [f"awi-week52-pass-rate-{w}-{c}.svg" for w in (350, 720) for c in ("dark", "light")])
    search28 = {r["provider"]: r["passed"]["v"] for c, r in rows if c == "search" and r["provider"] != "apify"}
    chk("alt numbers match regrade: search passed Exa 25, TinyFish 23, Tavily 17 of 28",
        search28 == {"exa": 25, "tinyfish": 23, "tavily": 17} and all(r["attempted"]["v"] == 28 for c, r in rows if c == "search" and r["provider"] != "apify"), str(search28))
    ap = next(r for c, r in rows if c == "search" and r["provider"] == "apify")
    chk("alt Apify search 2 of 9 matches regrade", (ap["passed"]["v"], ap["attempted"]["v"]) == (2, 9))
    fetch20 = {r["provider"]: r["passed"]["v"] for c, r in rows if c == "browser"}
    chk("alt fetch matches regrade: Browserless 20, Apify 19, TinyFish 15 of 20",
        fetch20 == {"browserless": 20, "apify": 19, "tinyfish": 15} and all(r["attempted"]["v"] == 20 for c, r in rows if c == "browser"), str(fetch20))
    chk("Bright Data and Firecrawl are notes only: no table row, no plotted mark", 'data-provider="firecrawl"' not in sec and 'data-provider="brightdata"' not in sec)
    chk("copy alt equals chart-alt.md", f'"{alt}"' in (R / "content/chart-alt.md").read_text())

    # bans over every built html
    files = sorted(dist.rglob("*.html"))
    bad69 = [str(f.relative_to(dist)) for f in files if re.search(r"69\s*(?:/|of|\s)\s*120", text(f.read_text()))
             or re.search(r"69/120|69 of 120", f.read_text())]
    chk(f"69/120 (Bright Data score) absent from all {len(files)} dist HTML files", not bad69, str(bad69))
    ban = []
    for f in files:
        s = html.unescape(f.read_text())
        if re.search(r"(?i)\btavily\b[^<>]{0,40}%s87%s|%s87%s[^<>]{0,40}\btavily\b|\bexa\b[^<>]{0,40}%s59%s|%s59%s[^<>]{0,40}\bexa\b" % ((N1, N2) * 4), s):
            ban.append(str(f.relative_to(dist)))
    chk("Tavily 87 / Exa 59 (parked evergreen regrade) absent from all dist HTML", not ban, str(ban))
    chk("those numbers absent from the W52 chart alt and SVG text",
        not re.search(r"\b(87|59)\b", alt) and not (fig and re.search(r"(?i)\btavily\b[^<>]{0,40}%s87%s|\bexa\b[^<>]{0,40}%s59%s" % ((N1, N2) * 2), fig.group(1))))

    ok = sum(1 for r in results if r[0])
    for good, name, detail in results:
        print(("OK   " if good else "FAIL ") + name + ("" if good or not detail else f"  [{detail[:300]}]"))
    print(f"check_w52_numbers: matched {ok} / total {len(results)}")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
