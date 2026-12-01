#!/usr/bin/env python3
"""AWI-W49-PUBLISH-001: check every numeric claim in the built #latest-week against the staged Week 49 regrade.

Usage: python3 tools/check_w49_numbers.py [dist-dir]   (default: ./dist)
Exit 0 only if every assertion passes. Prints "matched M / total N".
Hard bans checked over every dist HTML file: no Bright Data 69/120 score, no parked evergreen regrade numbers (Tavily 87, Exa 59).
The numbers are read from content/w45-tables-regrade.json (the byte-identical staged latest-2026-49.json); the expected values
below are only the W49 claims we assert against it.
"""
import hashlib, html, json, re, sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
results = []

# (category, provider) -> (passed, attempted, run date) the W49 page must show
EXPECT = {("search", "exa"): (13, 16, "2026-11-30"), ("search", "tinyfish"): (12, 16, "2026-11-30"),
          ("search", "firecrawl"): (9, 16, "2026-11-30"), ("search", "tavily"): (7, 16, "2026-11-30"),
          ("search", "apify"): (0, 9, "2026-11-30"), ("scrape", "browserless"): (79, 120, "2026-10-23"),
          ("browser", "apify"): (11, 11, "2026-11-30"), ("browser", "browserless"): (11, 11, "2026-11-30"),
          ("browser", "tinyfish"): (10, 11, "2026-11-30")}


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
    raw = (R / "content/w45-tables-regrade.json").read_bytes()
    chk("regrade file sha256 is d0e1cdff60e24ba8a3ddb2944b7153263022681963fcbad21577afd008b8abe4",
        hashlib.sha256(raw).hexdigest() == "d0e1cdff60e24ba8a3ddb2944b7153263022681963fcbad21577afd008b8abe4")
    staged = R / "data/benchmarks/staged/latest-2026-49.json"
    chk("regrade file is byte-identical to staged/latest-2026-49.json", staged.read_bytes() == raw)
    doc = json.loads(raw)
    man = json.loads((R / "content/w45-results.json").read_text())
    chk("manifest week 2026-49, run 2026-11-30, extra_rows only browserless@2026-10-23",
        man["week"] == "2026-49" and man["run_date"] == "2026-11-30" and man["extra_rows"] == {"browserless": "2026-10-23"})
    chk("manifest regrade_sha256 matches the regrade file", man["regrade_sha256"] == hashlib.sha256(raw).hexdigest())
    rows = [(c, r) for c in ("search", "scrape", "browser") for r in doc["tables"].get(c, [])
            if r["run_date"] == man["run_date"] or man["extra_rows"].get(r["provider"]) == r["run_date"]]
    want = [(c, r["provider"], f"{r['passed']['v']} of {r['attempted']['v']}", day(r["run_date"])) for c, r in rows]
    exp_vals = {(c, r["provider"]): (r["passed"]["v"], r["attempted"]["v"], r["run_date"]) for c, r in rows}
    chk("regrade rows (+extra) are exactly the expected nine, with the expected counts and dates", exp_vals == EXPECT and len(rows) == 9, str(want))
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
    chk("no Bright Data table row", 'data-provider="brightdata"' not in sec)

    t = text(sec)
    for claim in ("Ran Nov 30, 2026:", "Week 49 results, Nov 30, 2026 run", "16 items, under the 25 we want", "first 9 of this week's 16 news items",
                  "and passed 0", "Exa passed 13 of 16 news searches and TinyFish passed 12", "Firecrawl passed 9 and Tavily 7",
                  "Apify and Browserless read all 11 pages, and TinyFish read 10",
                  "TinyFish passed 10 of 11 fetch checks", "Apify and Browserless passed all 11 of the same pages",
                  "Browserless's scrape row is from the Oct 23, 2026 run", "Its fetch row above is from the Nov 30, 2026 run",
                  "from its last complete run, Nov 2, 2026", "Source: tables.py regrade of the Nov 30, 2026 run logs (agentwebindex 33e6d93)",
                  'href="https://agentwebindex.com/methodology/"'):
        chk(f"section says: {claim}", claim in (sec if claim.startswith("href") else t))
    ran = re.search(r"Ran Nov 30, 2026: (.*?)\.", t)
    chk("Ran list excludes the Oct 23 scrape row's extras (Browserless listed only via its Nov 30 fetch row; no Bright Data)",
        ran and "Bright Data" not in ran.group(1) and "Brightdata" not in ran.group(1) and
        sorted(ran.group(1).split(", ")) == sorted({"Apify", "Exa", "Firecrawl", "Tavily", "TinyFish", "Browserless"}), ran.group(1) if ran else "")
    note = re.search(r'data-copy="browserless-scrape-note">(.*?)</p>', sec, re.S)
    chk("Browserless scrape note is dated Oct 23 and not labelled Week 49", note and "Oct 23, 2026" in text(note.group(1)) and "Week 49" not in text(note.group(1)))
    bd = re.search(r'data-copy="brightdata-note">(.*?)</p>', sec, re.S)
    chk("Bright Data note is a paragraph (not a row), says Nov 2, 2026 and carries no score",
        bd and 'data-provider="brightdata"' not in sec and "Nov 2, 2026" in text(bd.group(1)) and not re.search(r"\d+\s*(?:/|of)\s*\d+", text(bd.group(1))))
    chk("Nov 30, 2026 count: 8 rows + heading + source date + Ran line + coverage/notes >= 10", len(re.findall(r"Nov 30, 2026", sec)) >= 10)

    # chart
    fig = re.search(r'<figure class="chart" id="chart-week49-pass-rate">(.*?)</figure>', sec, re.S)
    chk("W49 chart figure inside #latest-week", fig)
    labels = set(html.unescape(x) for x in re.findall(r'aria-label="([^"]*)"', fig.group(1))) if fig else set()
    alt = ("Week 49 news search: 4 providers passed 7 to 13 of 16 checks, with overlapping intervals; "
           "TinyFish fetch passed 10 of 11.")
    chk("W49 chart aria-label is the approved alt (one value, all variants)", labels == {alt}, str(labels))
    chk("W49 chart has 4 variants (350/720 x light/dark)", fig and len(re.findall(r'class="ch ch-(?:350|720) ch-(?:light|dark)"', fig.group(1))) == 4)
    search16 = sorted(r["passed"]["v"] for c, r in rows if c == "search" and r["provider"] != "apify")
    chk("alt numbers match regrade: search passed counts 7..13 of 16 for the 4 non-Apify providers",
        search16 == [7, 9, 12, 13] and all(r["attempted"]["v"] == 16 for c, r in rows if c == "search" and r["provider"] != "apify"), str(search16))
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
    chk("those numbers absent from the W49 chart alt and SVG text",
        not re.search(r"\b(87|59)\b", alt) and not (fig and re.search(r"(?i)\btavily\b[^<>]{0,40}%s87%s|\bexa\b[^<>]{0,40}%s59%s" % ((N1, N2) * 2), fig.group(1))))

    ok = sum(1 for r in results if r[0])
    for good, name, detail in results:
        print(("OK   " if good else "FAIL ") + name + ("" if good or not detail else f"  [{detail[:300]}]"))
    print(f"check_w49_numbers: matched {ok} / total {len(results)}")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
