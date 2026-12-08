#!/usr/bin/env python3
"""AWI-HOME-W50-001: check every numeric claim in the built #latest-week against the staged Week 50 regrade.

Usage: python3 tools/check_w50_numbers.py [dist-dir]   (default: ./dist)
Exit 0 only if every assertion passes. Prints "matched M / total N".
Hard bans checked over every dist HTML file: no Bright Data 69/120 score, no parked evergreen regrade numbers (Tavily 87, Exa 59).
The numbers are read from content/w50-tables-regrade.json (the byte-identical staged latest-2026-50.json); the expected values
below are only the W50 claims we assert against it.
"""
import hashlib, html, json, re, sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
results = []

# (category, provider) -> (passed, attempted, run date) the W50 page must show
EXPECT = {("search", "apify"): (2, 9, "2026-12-07"), ("search", "exa"): (14, 16, "2026-12-07"),
          ("search", "firecrawl"): (9, 16, "2026-12-07"), ("search", "tavily"): (8, 16, "2026-12-07"),
          ("search", "tinyfish"): (14, 16, "2026-12-07"),
          ("browser", "apify"): (11, 11, "2026-12-07"), ("browser", "browserless"): (11, 11, "2026-12-07"),
          ("browser", "tinyfish"): (10, 11, "2026-12-07")}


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
    raw = (R / "content/w50-tables-regrade.json").read_bytes()
    chk("regrade file sha256 is 4a69de3372c3b0a4be0e9dedd16ffc3519d1722e3adbd0324aae2bbde379a6d2",
        hashlib.sha256(raw).hexdigest() == "4a69de3372c3b0a4be0e9dedd16ffc3519d1722e3adbd0324aae2bbde379a6d2")
    staged = R / "data/benchmarks/staged/latest-2026-50.json"
    chk("regrade file is byte-identical to staged/latest-2026-50.json", staged.read_bytes() == raw)
    doc = json.loads(raw)
    man = json.loads((R / "content/w45-results.json").read_text())
    chk("manifest week 2026-50, run 2026-12-07, regrade file w50, no extra_rows",
        man["week"] == "2026-50" and man["run_date"] == "2026-12-07" and man["regrade_file"] == "content/w50-tables-regrade.json"
        and "extra_rows" not in man)
    chk("manifest regrade_sha256 matches the regrade file", man["regrade_sha256"] == hashlib.sha256(raw).hexdigest())
    rows = [(c, r) for c in ("search", "scrape", "browser") for r in doc["tables"].get(c, []) if r["run_date"] == man["run_date"]]
    want = [(c, r["provider"], f"{r['passed']['v']} of {r['attempted']['v']}", day(r["run_date"])) for c, r in rows]
    exp_vals = {(c, r["provider"]): (r["passed"]["v"], r["attempted"]["v"], r["run_date"]) for c, r in rows}
    chk("regrade rows are exactly the expected eight, with the expected counts and dates (no scrape row)", exp_vals == EXPECT and len(rows) == 8, str(want))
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
    for claim in ("Ran Dec 7, 2026:", "Week 50 results, Dec 7, 2026 run", "16 items, under the 25 we want",
                  "Exa and TinyFish tied at the top, each passing 14 of 16 news searches",
                  "Apify and Browserless read all 11 pages, and TinyFish read 10",
                  "Below our minimum (n=16): treat every row as early, and rows a check or two apart are ties, not rankings",
                  "Bright Data: No published score.", "Keenable: No published score",
                  "Only the providers in this table have results from the Dec 7 run",
                  "See every Week 50 row", "Source: tables.py regrade of the Dec 7, 2026 run logs (agentwebindex c3af224)",
                  'href="https://agentwebindex.com/weeks/2026-50/"', 'href="https://agentwebindex.com/methodology/"'):
        chk(f"section says: {claim}", claim in (sec if claim.startswith("href") else t))
    for gone in ("not run this week", "Nov 30", "Week 49", "Apify search ran the first", "TinyFish passed 10 of 11 fetch checks",
                 "There's no Week 49 Bright Data result", "Nov 2, 2026", "Browserless's scrape row"):
        chk(f"section does not say: {gone}", gone not in t)
    chk("no Bright Data note paragraph, no row notes", 'data-copy="brightdata-note"' not in sec and 'class="row-note"' not in sec)
    ran = re.search(r"Ran Dec 7, 2026: (.*?)\.", t)
    chk("Ran list is the five providers with rows (no Bright Data)",
        ran and sorted(ran.group(1).split(", ")) == sorted({"Apify", "Exa", "Firecrawl", "Tavily", "TinyFish", "Browserless"}), ran.group(1) if ran else "")
    wl = re.search(r'<p class="lcopy" data-copy="week-link">.*?</p><p class="lcopy" data-copy="source">', sec, re.S)
    chk("week link is the paragraph directly before Source, after the chart", wl and sec.index("</figure>") < sec.index('data-copy="week-link"'))
    chk("Dec 7, 2026 count: 8 rows + heading + source date + Ran line >= 10", len(re.findall(r"Dec 7, 2026", sec)) >= 10)

    # chart
    fig = re.search(r'<figure class="chart" id="chart-week50-pass-rate">(.*?)</figure>', sec, re.S)
    chk("W50 chart figure inside #latest-week", fig)
    labels = set(html.unescape(x) for x in re.findall(r'<div class="ch ch-[^"]*" role="img" aria-label="([^"]*)"', fig.group(1))) if fig else set()
    alt = ("Dot chart with 95% intervals, Week 50 run, Dec 7, 2026. Search, 16 news items: Exa and TinyFish 14 of 16 each, "
           "Firecrawl 9 of 16, Tavily 8 of 16, and Apify 2 of 9 on a 9-item run. Fetch, 11 pages: Apify and Browserless 11 of 11, "
           "TinyFish 10 of 11. Below our minimum (n=16). Bright Data: No published score.")
    chk("W50 chart wrapper aria-label is the approved alt (one value, all variants)", labels == {alt}, str(labels))
    chk("W50 chart has 4 variants (350/720 x light/dark)", fig and len(re.findall(r'class="ch ch-(?:350|720) ch-(?:light|dark)"', fig.group(1))) == 4)
    search16 = sorted(r["passed"]["v"] for c, r in rows if c == "search" and r["provider"] != "apify")
    chk("alt numbers match regrade: search passed counts 8, 9, 14, 14 of 16 for the 4 non-Apify providers",
        search16 == [8, 9, 14, 14] and all(r["attempted"]["v"] == 16 for c, r in rows if c == "search" and r["provider"] != "apify"), str(search16))
    ap = next(r for c, r in rows if c == "search" and r["provider"] == "apify")
    chk("alt Apify search 2 of 9 matches regrade", (ap["passed"]["v"], ap["attempted"]["v"]) == (2, 9))
    tf = next(r for c, r in rows if c == "browser" and r["provider"] == "tinyfish")
    chk("alt TinyFish fetch 10 of 11 matches regrade", (tf["passed"]["v"], tf["attempted"]["v"]) == (10, 11))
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
    chk("those numbers absent from the W50 chart alt and SVG text",
        not re.search(r"\b(87|59)\b", alt) and not (fig and re.search(r"(?i)\btavily\b[^<>]{0,40}%s87%s|\bexa\b[^<>]{0,40}%s59%s" % ((N1, N2) * 2), fig.group(1))))

    ok = sum(1 for r in results if r[0])
    for good, name, detail in results:
        print(("OK   " if good else "FAIL ") + name + ("" if good or not detail else f"  [{detail[:300]}]"))
    print(f"check_w50_numbers: matched {ok} / total {len(results)}")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
