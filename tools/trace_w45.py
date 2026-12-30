#!/usr/bin/env python3
"""Trace every published week-45 cell on / back to content/w53-tables-regrade.json (AWI-W45-PUBLISH-001).

Usage: python3 tools/trace_w45.py [dist/index.html] [--evidence PATH/tables-regrade.json] [--json OUT]
Checks (exit 1 on any failure):
  1. the regrade file's sha256 equals content/w45-results.json regrade_sha256 (and, with --evidence, its bytes equal that file);
  2. section#latest-week has exactly one table row per week-45 regrade row (run_date == manifest run_date), none extra, none missing;
  3. every cell carries data-src naming the regrade fields of ITS column (fixed map below, not read from render.py),
     and its text equals that field formatted here (own half-up formatters, independent of prices.py);
  4. the Passed link points to the row's own run log at the manifest run_logs_commit;
  5. no number appears in the section outside a traced cell unless it is in the copy.md "Week 53 results" text;
  6. Apify ran in week 53, so it may have rows; if it has a manifest-date row the "Apify did not run this week." line must NOT appear;
     there is no extra_rows entry, no scrape row and no Bright Data row, no Bright Data note paragraph, and the Story says "Bright Data: No published score.";
     the Coverage copy states the news-set size, and the Apify, TinyFish fetch and Bright Data note paragraphs are absent;
  7. each live provider in the manifest's live_not_held with no week-53 regrade row has exactly one '<Name>: No published score' line, and no other ("not run this week" never appears).
"""
import hashlib, html, json, re, sys
from decimal import Decimal, ROUND_HALF_UP
from html.parser import HTMLParser
from pathlib import Path

R = Path(__file__).resolve().parent.parent
NUM = re.compile(r"\$?\d[\d,]*(?:\.\d+)?%?")
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def pct(x):
    return f"{int((Decimal(repr(x)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))}%"


def day(iso):
    y, m, d = (int(t) for t in iso.split("-"))
    return f"{MONTHS[m - 1]} {d}, {y}"


# column -> (data-src suffixes, expected text from the regrade row)
COLUMNS = {
    "Provider": (["provider"], None),   # display name from data/_upstream/providers.json
    "Category": ([""], None),           # the regrade table key
    "Set": (["set"], lambda r: r["set"]),
    "Run date": (["run_date"], lambda r: day(r["run_date"])),
    "Passed / checks": (["passed.v", "attempted.v"], lambda r: f'{r["passed"]["v"]} of {r["attempted"]["v"]}'),
    "Failed / checks": (["failed.v"], lambda r: str(r["failed"]["v"])),
    "Pass rate": (["success_rate.v"], lambda r: pct(r["success_rate"]["v"])),
    "Per 1,000 passed checks": (["entry_tier_cost_per_successful_1k.display"], lambda r: r["entry_tier_cost_per_successful_1k"]["display"] or "n/a"),
    "List price per 1,000 calls": (["entry_tier_cost_per_1k.display"], lambda r: r["entry_tier_cost_per_1k"]["display"] or "n/a"),
    "Skipped (terms)": (["skipped_tos.count"], lambda r: "n/a" if (r.get("skipped_tos") or {}).get("count") is None else str(r["skipped_tos"]["count"])),
    "Flags": (["flags"], lambda r: display_flags(r)),
}

SHORT_WEEK_FLAG = re.compile(r"^short week \(n=(\d+)\)$")


def display_flags(r):
    """Own copy of render.display_flags: Week 50 #latest-week maps 'short week (n=N)' to 'short news set (n=N)'."""
    week50 = isinstance(r.get("set"), str) and r["set"].endswith("2026-50")
    out = []
    for f in r.get("flags") or []:
        m = SHORT_WEEK_FLAG.fullmatch(f) if week50 else None
        out.append(f"short news set (n={m.group(1)})" if m else f)
    return ", ".join(out) or "none"



class Section(HTMLParser):
    """Collects section#latest-week: every data-src element's (src, label, text, hrefs), the row providers, and the full text."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0; self.on = False; self.stack = []; self.cells = []; self.text = []; self.untraced = []; self.rows = []; self.fig = 0   # fig: depth inside figure.chart (SVG text is checked by tools/check_w53_numbers.py)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "section" and a.get("id") == "latest-week":
            self.on = True; self.depth = 0
        if not self.on:
            return
        if tag == "section":
            self.depth += 1
        if tag == "figure":
            self.fig = 1
        if tag == "tr" and "data-provider" in a:
            self.rows.append(a["data-provider"])
        if "data-src" in a:
            self.stack.append({"src": a["data-src"], "label": a.get("data-label"), "text": "", "hrefs": [], "tag": tag})
        if tag == "a" and self.stack:
            self.stack[-1]["hrefs"].append(a.get("href"))

    def handle_endtag(self, tag):
        if not self.on:
            return
        if self.fig:
            if tag == "figure":
                self.fig = 0
            return
        if self.stack and tag == self.stack[-1]["tag"]:
            self.cells.append(self.stack.pop())
        if tag == "section":
            self.depth -= 1
            if self.depth == 0:
                self.on = False

    def handle_data(self, data):
        if not self.on or self.fig:
            return
        self.text.append(data)
        if self.stack:
            self.stack[-1]["text"] += data
        else:
            self.untraced.append(data)


class Outside(HTMLParser):
    """Text of a page outside section#latest-week (scripts/styles skipped), plus alt/title/aria-label values."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0; self.w45 = 0; self.out = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.w45:
            self.w45 += tag == "section"
            return
        if tag == "section" and a.get("id") == "latest-week":
            self.w45 = 1; return
        if tag in ("script", "style"):
            self.skip += 1
        for k in ("alt", "title", "aria-label"):
            if a.get(k):
                self.out.append(" . " + a[k] + " . ")

    def handle_endtag(self, tag):
        if self.w45:
            self.w45 -= tag == "section"
            return
        if tag in ("script", "style") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.w45 and not self.skip:
            self.out.append(data)


# Kitty t4: the trace's own copy of the Apify allowlist (render.APIFY_ALLOW is the build's). Each entry is
# (page, tag, required attributes, inside (tag, id) or None, pinned "apify" count inside the container).
APIFY_ALLOW = (
    ("/", "section", {"id": "latest-week"}, None, 33),   # Apify ran in W53: whole section: 33 = 5 in visible text (Ran, 2 in Story, 2 table cells) + 4 in row markup (2 data-provider, 2 run-log URLs) + 8 in the 4 wrapper aria-labels (2 each) + 16 in the 4 inlined W53 chart SVGs (4 each: 2 row labels, 2 in the SVG aria-label)
    ("/", "section", {"id": "apify-retest"}, None, 9),
    ("/", "figure", {"id": "chart-pass-rate"}, None, 12),
    ("/", "figure", {"id": "chart-cost"}, None, 8),
    ("/", "details", {"id": "notes"}, None, 1),
    ("/", "details", {"id": "earlier-runs"}, None, 3),
    ("/", "details", {"id": "every-row"}, None, 4),
    ("/methodology/", "div", {"id": "limits"}, None, 1),
    ("/prices/", "div", {"class": "price-row", "data-provider": "apify"}, ("div", "price-rows"), 5),
    ("/providers/apify/", "html", {}, None, 70),
    ("/providers/", "html", {}, None, 2),
    ("/weeks/2026-42/", "html", {}, None, 5),
    ("/weeks/2026-43/", "html", {}, None, 5),
    ("/weeks/2026-45/", "html", {}, None, 2),
    ("/weeks/2026-46/", "html", {}, None, 2),
    ("/weeks/2026-47/", "html", {}, None, 8),
    ("/weeks/2026-48/", "html", {}, None, 8),
    ("/weeks/2026-49/", "html", {}, None, 8),
    ("/weeks/2026-50/", "html", {}, None, 8),
    ("/weeks/2026-51/", "html", {}, None, 8),
    ("/weeks/2026-52/", "html", {}, None, 8),
    ("/weeks/2026-53/", "html", {}, None, 8),
)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def _clean(s):
    s = html.unescape(s).replace("\xa0", " ")
    return re.sub("[\u00ad\u200b-\u200d\u2060\ufeff]", "", s)


class ApifyScan(HTMLParser):
    """Counts "apify" in text, attribute values, comments, <noscript>, <meta> and scripts, per allowed container."""
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.rules = [r for r in APIFY_ALLOW if r[0] == path]
        self.stack = []                       # (tag, id, index of allow rule or None)
        self.seen = [0] * len(self.rules); self.count = [0] * len(self.rules); self.misplaced = []; self.stray = []

    def _rule(self, tag, a):
        for i, (_, t, need, inside, _) in enumerate(self.rules):
            if t == tag and all((v in (a.get(k) or "").split()) if k == "class" else a.get(k) == v for k, v in need.items()):
                if inside and not any(x[0] == inside[0] and x[1] == inside[1] for x in self.stack):
                    self.misplaced.append(i)
                return i
        return None

    def _hit(self, text):
        n = len(re.findall("(?i)apify", _clean(text)))
        if not n:
            return
        owner = next((x[2] for x in reversed(self.stack) if x[2] is not None), None)
        if owner is None:
            self.stray.append(" ".join(_clean(text).split())[:100])
        else:
            self.count[owner] += n

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        i = self._rule(tag, a)
        if i is not None:
            self.seen[i] += 1
        if tag not in VOID:
            self.stack.append((tag, a.get("id"), i))
        for _, v in attrs:
            self._hit(v or "")

    def handle_startendtag(self, tag, attrs):
        for _, v in attrs:
            self._hit(v or "")

    def handle_endtag(self, tag):
        for j in range(len(self.stack) - 1, -1, -1):
            if self.stack[j][0] == tag:
                del self.stack[j:]; break

    def handle_data(self, data):
        self._hit(data)

    def handle_comment(self, data):
        self._hit(data)

    def handle_decl(self, data):
        self._hit(data)

    def handle_pi(self, data):
        self._hit(data)


def apify_errors(page, path):
    p = ApifyScan(path); p.feed(page); p.close()
    errs = [f"Apify outside the allowlist: {x!r}" for x in p.stray]
    for i, r in enumerate(p.rules):
        if p.seen[i] != 1:
            errs.append(f"allowed container {r[1]}{r[2]} seen {p.seen[i]} times, expected 1")
        if i in p.misplaced:
            errs.append(f"allowed container {r[1]}{r[2]} not inside {r[3][0]}#{r[3][1]}")
        if p.count[i] != r[4]:
            errs.append(f"allowed container {r[1]}{r[2]} has {p.count[i]} Apify mentions, pinned {r[4]}")
    return errs


def _outside_text(page):
    p = Outside(); p.feed(page)
    return " ".join(" ".join(p.out).split())


def norm(s):
    return " ".join(s.split())


def trace(index_html, evidence=None):
    errs, ok = [], []
    man = json.loads((R / "content/w45-results.json").read_text())
    rpath = R / man["regrade_file"]
    raw = rpath.read_bytes()
    if hashlib.sha256(raw).hexdigest() != man["regrade_sha256"]:
        errs.append(f"{man['regrade_file']}: sha256 differs from manifest regrade_sha256")
    if evidence is not None:
        if Path(evidence).read_bytes() != raw:
            errs.append(f"{man['regrade_file']}: bytes differ from evidence {evidence}")
        else:
            ok.append(f"regrade file byte-identical to {evidence}")
    doc = json.loads(raw)
    names = {p["id"]: p["name"] for p in json.loads((R / "data/_upstream/providers.json").read_text())["providers"]} | (man.get("extra_names") or {})
    extra = man.get("extra_rows") or {}   # {provider: run_date}: rows shown with their own Run date (AWI-TINYFISH-001)
    want = {f"tables.{c}.{i}": (c, r) for c, rows in doc["tables"].items() for i, r in enumerate(rows)
            if r.get("run_date") == man["run_date"] or extra.get(r.get("provider")) == r.get("run_date")}
    sec = Section(); sec.feed(Path(index_html).read_text())
    if not sec.text:
        return ["section#latest-week not found"], ok, 0
    by_row = {}
    for c in sec.cells:
        if c["label"] is None:
            continue
        key = ".".join(c["src"].split(",")[0].split(".")[:3])
        by_row.setdefault(key, {}).setdefault(c["label"], []).append(c)
    if sorted(by_row) != sorted(want):
        errs.append(f"rows on page {sorted(by_row)} != week-45 regrade rows {sorted(want)}")
    n = 0
    for key, (cat, r) in want.items():
        cells = by_row.get(key, {})
        if sorted(cells) != sorted(COLUMNS):
            errs.append(f"{key}: columns {sorted(cells)} != {sorted(COLUMNS)}")
        for col, (fields, fmt) in COLUMNS.items():
            for c in cells.get(col, []):
                n += 1
                exp_src = ",".join(f"{key}.{f}" if f else key for f in fields)
                exp = names.get(r["provider"], r["provider"]) if col == "Provider" else cat if col == "Category" else fmt(r)
                got = norm(c["text"])
                if c["src"] != exp_src:
                    errs.append(f"{key} {col}: data-src {c['src']!r} != {exp_src!r}")
                elif got != norm(exp):
                    errs.append(f"{key} {col}: page {got!r} != regrade {exp!r}")
                else:
                    ok.append(f"{exp_src} = {got}")
                if col == "Passed / checks":
                    files = [s.get("file") for s in r["passed"].get("src", [])]
                    url = f"https://github.com/hazeydata/agentwebindex/blob/{man['run_logs_commit']}/bench/{files[0]}" if files else None
                    if c["hrefs"] != [url]:
                        errs.append(f"{key} Passed link {c['hrefs']} != {url}")
    # header cells: run date and the ran-this-week list are derived from the same rows
    heads = {c["src"]: norm(c["text"]) for c in sec.cells if c["label"] is None and c["src"] != "not_run"}
    href = {c["src"]: c["hrefs"] for c in sec.cells if c["label"] is None}
    dates = sorted({r["run_date"] for _, r in want.values() if extra.get(r["provider"]) != r["run_date"]})   # heading/source date: manifest-date rows
    if heads.get("run_date") != (day(dates[0]) if len(dates) == 1 else None):
        errs.append(f"heading run date {heads.get('run_date')!r} != {dates}")
    else:
        ok.append(f"run_date = {heads['run_date']}")
    ran = []
    for _, r in want.values():
        if extra.get(r["provider"]) == r["run_date"] and r["run_date"] != man["run_date"]:
            continue   # extra_rows (Browserless scrape, Oct 23) are not "Ran <manifest date>"
        nm = names.get(r["provider"], r["provider"])
        ran += [nm] if nm not in ran else []
    if heads.get("provider") != ", ".join(ran):
        errs.append(f"ran-this-week {heads.get('provider')!r} != {ran}")
    else:
        ok.append(f"provider (ran this week) = {heads['provider']}")
    # 'X: No published score' lines: one per live provider (manifest live_not_held) with no week-53 regrade row, derived from the rows
    ran_ids = {r["provider"] for _, r in want.values()}
    if man.get("live_not_held") != {"keenable": "Keenable"}:   # Keenable-only ruling (Lucille 2, Nov 2 2026); independent of pins.py
        errs.append(f"manifest live_not_held {man.get('live_not_held')} is not exactly Keenable (Keenable-only ruling)")
    exp_nr = [nm for pid, nm in (man.get("live_not_held") or {}).items() if pid not in ran_ids]
    got_nr = [norm(c["text"]) for c in sec.cells if c["label"] is None and c["src"] == "not_run"]
    full = full_text = norm("".join(sec.text))
    if got_nr != exp_nr:
        errs.append(f"not-run lines {got_nr} != live providers with no week-53 row {exp_nr}")
    else:
        for nm in exp_nr:
            if f"{nm}: No published score" not in full:
                errs.append(f"not-run line for {nm} is not '{nm}: No published score'")
            else:
                ok.append(f"not_run = {nm} (no week-53 regrade row)")
    # sample clause: a week-45 search_evergreen row whose set_rows is below the full set's size. The total is the set_rows of a
    # regrade row (any week) on the same set_sha with no sample_note, i.e. a full-set run; the row's own sample_note must agree.
    exp_s = []
    for key, (c, r) in want.items():
        if r.get("set") != "search_evergreen":
            continue
        full = {x.get("set_rows") for rows in doc["tables"].values() for x in rows if x.get("set_sha") == r.get("set_sha") and not x.get("sample_note")}
        if len(full) == 1 and r.get("set_rows") < next(iter(full)):
            tot = next(iter(full))
            if f"first {r['set_rows']} of {tot} items" not in (r.get("sample_note") or ""):
                errs.append(f"{key}: sample_note {r.get('sample_note')!r} disagrees with full-set size {tot}")
            exp_s.append((key, names.get(r["provider"], r["provider"]), str(r["set_rows"]), str(tot)))
    got_s = [(k.split(":", 1)[1], heads.get(f"sample_provider:{k.split(':', 1)[1]}"), heads.get(f"sample_n:{k.split(':', 1)[1]}"), heads.get(k))
             for k in heads if k.startswith("sample_total:")]
    if sorted(got_s) != sorted(exp_s) or any(k.startswith(("sample_n:", "sample_provider:")) and k.split(":", 1)[1] not in [g[0] for g in got_s] for k in heads):
        errs.append(f"sample clause {got_s} != regrade-derived {exp_s}")
    else:
        for key, nm, a, t in exp_s:
            if f"{nm}'s evergreen run used {a} of the {t} evergreen questions." not in full_text:
                errs.append(f"sample clause for {key} not worded as copy")
            else:
                ok.append(f"sample = {nm} {a} of {t} ({key} set_rows; full-set size from same set_sha)")
    if "compare rows only within a run." not in full_text:
        errs.append("comparison line missing")
    # source line: the run-logs commit from the manifest, and the run date from the rows
    sha = man["run_logs_commit"]
    if heads.get("run_logs_commit") != sha[:7] or href.get("run_logs_commit") != [f"https://github.com/hazeydata/agentwebindex/commit/{sha}"]:
        errs.append(f"source sha {heads.get('run_logs_commit')!r} {href.get('run_logs_commit')} != manifest run_logs_commit {sha}")
    elif heads.get("source_date") != (day(dates[0]) if len(dates) == 1 else None):
        errs.append(f"source date {heads.get('source_date')!r} != {dates}")
    elif f"Source: tables.py regrade of the {heads['source_date']} run logs (agentwebindex {sha[:7]})" not in full_text:
        errs.append("source line not worded as copy")
    else:
        ok.append(f"source = agentwebindex {sha[:7]}, {heads['source_date']}")
    # Apify ran in week 53: no "did not run" line is allowed when it has a manifest-date row (and a false claim fails)
    apify_ran = any(r["provider"] == "apify" and r["run_date"] == man["run_date"] for _, r in want.values())
    if apify_ran and re.search(r"Apify did not run this week", full_text):
        errs.append("section says 'Apify did not run this week.' but Apify has a week-53 row")
    elif apify_ran:
        ok.append("Apify has week-53 rows and no 'did not run' line")
    if extra or any(c == "scrape" for c, _ in want.values()) or "scrape row" in full_text:
        errs.append("week 53 has no extra_rows entry and no scrape row")
    else:
        ok.append("no extra_rows entry and no scrape row")
    # Bright Data: never a table row and no note paragraph; the Story says it has no published score
    if "brightdata" in sec.rows:
        errs.append("Bright Data table row present")
    if "Bright Data: No published score." not in full_text:
        errs.append("Story does not say 'Bright Data: No published score.'")
    elif "Nov 2, 2026" in full_text or "last complete run" in full_text:
        errs.append("Bright Data note paragraph present")
    else:
        ok.append("Bright Data is no row and no note; the Story says No published score")
    # coverage facts, derived from the regrade rows; the removed W49-W50 notes are gone
    for gone in ("Apify search ran the first", "TinyFish passed 10 of 11 fetch checks", "There's no Week 49 Bright Data result", "not run this week"):
        if gone in full_text:
            errs.append(f"removed text still on the page: {gone!r}")
    # Week 53: all seven rows are below the 25-item minimum (n=5), so the Story must carry the full caution once, and every row must
    # carry the short-week and below-minimum flags the Story names. The flags are read from the regrade rows, not typed.
    caution = "Below our minimum. Treat every row as early. Rows a check or two apart are ties, not rankings."
    flag_sets = {tuple(r.get("flags") or []) for _, r in want.values()}
    if flag_sets != {("short week (n=5)", "below minimum (n=5)")}:
        errs.append(f"expected every Week 53 row flagged short week (n=5), below minimum (n=5); got {sorted(flag_sets)}")
    elif full_text.count(caution) != 1:
        errs.append(f"the below-minimum caution must appear exactly once in the section text, found {full_text.count(caution)}")
    elif len(re.findall(r"(?i)below our minimum", full_text)) != 1:
        errs.append("a separate week-level Coverage line is in the section: the Story carries the only 'Below our minimum' caution")
    elif "short week (n=5), below minimum (n=5)" not in full_text:
        errs.append("'short week (n=5), below minimum (n=5)' is not in the section")
    else:
        ok.append("the full below-minimum caution is in the Story once, and every row is flagged short week (n=5), below minimum (n=5)")
    # Kitty t3 G6: every built page, outside section#latest-week, must not say "this week" or tie Apify to the current run.
    # Independent of render: an HTMLParser over every built page. "this week" may not appear outside section#latest-week
    # (text, alt/title/aria-label), and "Apify" may appear only in the allowlisted containers above (Kitty t3 G6, t4).
    root = Path(index_html).parent
    nbad = 0
    for f in sorted(root.rglob("*.html")):
        rel = f.parent.relative_to(root).as_posix(); path = "/" if rel in (".", "results") else f"/{rel}/"   # /results/ is home content
        page = f.read_text()
        bad = [f"'this week' outside section#latest-week: {m.group(0)!r}" for m in re.finditer(r"(?i).{0,30}this week.{0,30}", _clean(_outside_text(page)))]
        bad += apify_errors(page, path)
        if bad:
            nbad += 1
            errs.append(f"{path}: {bad[:3]}")
    if not nbad:
        ok.append("no 'this week' outside section#latest-week, and Apify only in its allowlisted containers, on every page")
    copy = "\n".join(_copy_section())
    allowed = set(NUM.findall(copy + " " + " ".join(COLUMNS)))   # copy text and the fixed column headers
    stray = sorted({t for t in NUM.findall(" ".join(sec.untraced)) if t not in allowed})
    if stray:
        errs.append(f"untraced numbers in section#latest-week: {stray}")
    return errs, ok, n


def _copy_section():
    out, on = [], False
    for line in (R / "content/copy.md").read_text().splitlines():
        if line.startswith("## "):
            on = line[3:].strip() == "Week 53 results"
        elif on and not line.startswith("<!--"):
            out.append(line)
    return out


def main(argv):
    args = list(argv); ev = js = None
    if "--evidence" in args:
        i = args.index("--evidence"); ev = args[i + 1]; del args[i:i + 2]
    if "--json" in args:
        i = args.index("--json"); js = args[i + 1]; del args[i:i + 2]
    idx = args[0] if args else str(R / "dist/index.html")
    errs, ok, n = trace(idx, ev)
    for line in ok:
        print("OK  ", line)
    for line in errs:
        print("FAIL", line)
    print(f"trace_w45: {n} table cells checked, {len(ok)} OK, {len(errs)} failures")
    if js:
        Path(js).write_text(json.dumps({"cells": n, "ok": ok, "failures": errs}, indent=1) + "\n")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
