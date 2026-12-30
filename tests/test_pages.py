"""Tests for the provider and week pages (AWI-SITE-PROVIDER-PAGES-001; AC numbers refer to specs/awi-site-provider-pages-001.md).
Expectations are recomputed here from the vendored data, independent of pages.py; the dated GOLDEN fixture pins this cycle's figures (F4, F5).
Run after build.py: python3 -m tests.test_pages. Two-build tests copy the tree into temporary directories; the real data files are never edited."""
import ast, hashlib, html, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile, unittest
from html.parser import HTMLParser
from pathlib import Path

R = Path(__file__).resolve().parent.parent
D = R / "dist"
sys.path.insert(0, str(R))
import copydoc, prices as P, render  # noqa: E402

BASE = "be2f443e"
SITE = "https://agentwebindex.com"
HOLD = {"context" + "dev"}
WITHHELD = {("scrape", "brightdata", "scrape_urls", "2026-11-02"), ("search", "firecrawl", "search_evergreen", "2026-11-02")}
BANNED = {("search", "exa", "search_evergreen", "2026-10-23"), ("search", "tavily", "search_evergreen", "2026-10-23")}
GOLDEN = {"date": "2026-12-07", "data_pin": "b654b354", "shown": 75,
          "providers": {"apify": 18, "tinyfish": 18, "exa": 11, "tavily": 11, "browserless": 11, "firecrawl": 6},
          "weeks": {"2026-42": 4, "2026-43": 4, "2026-45": 3, "2026-46": 6, "2026-47": 8, "2026-48": 8, "2026-49": 8, "2026-50": 8, "2026-51": 7, "2026-52": 7, "2026-53": 7}}
BANNED_WORDS = re.compile(r"(?i)\b(?:rank|ranked|#1|up from|down from|improved|declined|better than|worse than|trend|vs)\b|#1")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

PROVIDERS = json.loads((R / "data/_upstream/providers.json").read_text())["providers"]
NAMES = {p["id"]: p["name"] for p in PROVIDERS}
LATEST = json.loads((R / "data/benchmarks/latest.json").read_text())
MAN = json.loads((R / "content/w45-results.json").read_text())
GRADE = json.loads((R / MAN["pages_regrade_file"]).read_text())   # AWI-W53-BASE-RUN-001: provider pages and week pages read the pinned W53 regrade file; since AWI-HOME-W53-001 the home regrade_file is the same W53 file
PINS = json.loads((R / "pins.json").read_text())
PRICING = P.load_pricing(R / "data/_upstream/pricing.yaml")
DOC = copydoc.load()
v = render.v
PAGE_IDS = [p["id"] for p in PROVIDERS if p["id"] not in HOLD]


def keyed(doc):
    return {(c, r["provider"], r["set"], r["run_date"]): r for c, rs in doc["tables"].items() for r in rs if not r.get("mock") and v(r.get("attempted")) is not None}


def plan():
    pub, grade = keyed(LATEST), keyed(GRADE)
    shown = {k: pub.get(k, r) for k, r in grade.items() if k not in WITHHELD}
    shown |= {k: r for k, r in pub.items() if k not in grade and k not in WITHHELD}
    bad = [k for k in grade if k in pub and k not in BANNED and (v(pub[k]["passed"]), v(pub[k]["attempted"])) != (v(grade[k]["passed"]), v(grade[k]["attempted"]))]
    return shown, bad, pub, grade


def week_plan():
    out = {}
    for k in plan()[0]:
        m = re.fullmatch(r"(?:news|newsfetch)_(\d{4}-\d{2})", k[2])
        if m:
            out.setdefault(m.group(1), []).append(k)
    return {w: ks for w, ks in out.items() if len({k[1] for k in ks}) >= 2}


def status(pid):
    shown, _, pub, grade = plan()
    if pid in {x["provider"] for x in LATEST.get("exclusions") or []}:
        return "excluded"
    if any(k[1] == pid for k in shown):
        return "results"
    return "withheld" if any(k[1] == pid for k in list(pub) + list(grade)) else "no_result"


def page(path):
    return (D / path.strip("/") / "index.html").read_text()


def new_paths():
    return ["/providers/"] + [f"/providers/{i}/" for i in PAGE_IDS] + ["/weeks/"] + [f"/weeks/{w}/" for w in sorted(week_plan())]


def norm(s):
    return " ".join(html.unescape(s).replace("\xa0", " ").split())


def main_of(s):
    return re.search(r'<main id="main">(.*)</main>', s, re.S).group(1)


def text(s):
    return norm(re.sub(r"<[^>]+>", " ", s))


class Rows(HTMLParser):
    """Every <tr> that has data-label cells: {attrs, cells {label: text}, hrefs {label: href}}."""
    def __init__(self, s):
        super().__init__(convert_charrefs=True)
        self.rows, self.cur, self.label, self.buf, self.href = [], None, None, [], None
        self.feed(s)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr":
            self.cur = {"attrs": a, "cells": {}, "hrefs": {}}
        elif tag in ("td", "th") and self.cur is not None and "data-label" in a:
            self.label, self.buf = a["data-label"], []
        elif tag == "a" and self.label:
            self.cur["hrefs"][self.label] = a.get("href")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.label:
            self.cur["cells"][self.label] = norm("".join(self.buf)); self.label = None
        elif tag == "tr" and self.cur is not None:
            if self.cur["cells"]:
                self.rows.append(self.cur)
            self.cur = None

    def handle_data(self, d):
        if self.label:
            self.buf.append(d)


class Untraced(HTMLParser):
    """Visible text outside any data-src element, thead, script, style and title."""
    def __init__(self, s):
        super().__init__(convert_charrefs=True)
        self.stack, self.out = [], []
        self.feed(s)

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append((tag, any(k == "data-src" for k, _ in attrs)))

    def handle_endtag(self, tag):
        for j in range(len(self.stack) - 1, -1, -1):
            if self.stack[j][0] == tag:
                del self.stack[j:]; break

    def handle_data(self, d):
        if not any(t in ("thead", "script", "style", "title") or s for t, s in self.stack):
            self.out.append(d)


def ld_blocks(s):
    return re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)


def sha_tree(root, *subs):
    return {f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for sub in subs for f in sorted((root / sub).rglob("*")) if f.is_file()}


def build_in(root):
    return subprocess.run([sys.executable, "build.py"], cwd=root, capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))


def copy_tree(dst):
    shutil.copytree(R, dst, ignore=shutil.ignore_patterns(".git", "dist", "__pycache__", "node_modules"))


class Allocation(unittest.TestCase):
    def test_ac3_provider_pages_are_providers_minus_hold(self):
        self.assertEqual(len(PAGE_IDS), 17)
        self.assertEqual(sorted(p.name for p in (D / "providers").iterdir() if p.is_dir()), sorted(PAGE_IDS))
        for f in list((D / "providers").rglob("*.html")) + list((D / "weeks").rglob("*.html")) + [D / "sitemap.xml", D / "llms.txt", D / "robots.txt"]:
            self.assertIsNone(re.search(("context" + r"\.?" + "dev"), f.read_text(), re.I), f)

    def test_ac4_week_pages(self):
        want = week_plan()
        self.assertEqual(sorted(p.name for p in (D / "weeks").iterdir() if p.is_dir()), sorted(want))
        self.assertFalse((D / "weeks/2026-44").exists())
        self.assertEqual({w: len(ks) for w, ks in want.items()}, GOLDEN["weeks"])

    def test_ac5_status_and_counts(self):
        shown = plan()[0]
        counts = {}
        for k in shown:
            counts[k[1]] = counts.get(k[1], 0) + 1
        self.assertEqual(len(shown), GOLDEN["shown"])
        self.assertEqual(counts, GOLDEN["providers"])
        for pid in PAGE_IDS:
            s = page(f"/providers/{pid}/")
            self.assertIn(f'data-status="{status(pid)}"', s, pid)
            rows = [r for r in Rows(s).rows if "no-result" not in (r["attrs"].get("class") or "") and "excluded" not in (r["attrs"].get("class") or "")]
            self.assertEqual(len(rows), counts.get(pid, 0), pid)
        self.assertEqual([status(p) for p in ("brave", "brightdata", "keenable", "exa")], ["excluded", "withheld", "no_result", "results"])

    def test_ac7_r3_agrees_at_this_pin(self):
        self.assertEqual(plan()[1], [])

    def test_ac7_r3_mutant_fails_the_build(self):
        _, _, pub, grade = plan()
        key = next(k for k in pub if k in grade and k not in BANNED)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "site"
            copy_tree(root)
            f = root / "data/benchmarks/latest.json"
            doc = json.loads(f.read_text())
            i = next(i for i, r in enumerate(doc["tables"][key[0]]) if (key[1], key[2], key[3]) == (r["provider"], r["set"], r["run_date"]))
            doc["tables"][key[0]][i]["passed"]["v"] += 1
            f.write_text(json.dumps(doc, indent=1))
            r = build_in(root)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("R3", r.stdout + r.stderr)

    def test_ac8_withheld_rows_never_render(self):
        for path in new_paths():
            s = page(path)
            for r in Rows(s).rows:
                cells = r["cells"]
                if r["attrs"].get("class"):
                    continue
                self.assertNotIn((cells["Category"], r["attrs"]["data-provider"], cells["Set"], cells["Run date"]),
                                 {(c, p, st, render.day_label(d)) for c, p, st, d in WITHHELD}, path)
            self.assertIsNone(re.search(r"69\s*(?:/|of)\s*120", text(s)), path)
        self.assertEqual(subprocess.run([sys.executable, "tools/check_w53_numbers.py"], cwd=R, capture_output=True).returncode, 0)

    def test_ac12_week_attribution(self):
        for w in week_plan():
            rows = Rows(page(f"/weeks/{w}/")).rows
            self.assertEqual(len(rows), len(week_plan()[w]))
            for r in rows:
                self.assertRegex(r["cells"]["Set"], rf"^(?:news|newsfetch)_{w}$")
                self.assertTrue(r["cells"]["Run date"])
            self.assertFalse([r for r in rows if r["cells"]["Set"] in ("scrape_urls", "search_evergreen")])
        bl = [r for r in Rows(page("/providers/browserless/")).rows if r["cells"].get("Set") == "scrape_urls"]
        self.assertEqual([r["cells"]["Run date"] for r in bl], ["Oct 23, 2026"])
        self.assertIsNone(re.search(r"2026-4[0-9]", " ".join(r["cells"]["Run date"] for r in bl)))


class PagesRegrade(unittest.TestCase):
    """AWI-W53-BASE-RUN-001: the provider pages and the week pages read the Week 53 regrade file (pages_regrade_file); the home latest-week section reads the same Week 53 file (regrade_file, AWI-HOME-W53-001)."""
    def test_pin_and_superset_of_week_50(self):
        raw = (R / MAN["regrade_file"]).read_bytes()
        self.assertEqual(MAN["regrade_file"], "content/w53-tables-regrade.json")
        self.assertEqual(hashlib.sha256(raw).hexdigest(), MAN["regrade_sha256"])
        self.assertEqual(MAN["regrade_sha256"], "a816b963563641d4ba511a598fa224194d33d6cc63212119951422e922d71abc")
        self.assertEqual(raw, (R / "data/benchmarks/staged/latest-2026-53.json").read_bytes())
        self.assertEqual((MAN["week"], MAN["run_date"], MAN["ticket"]), ("2026-53", "2026-12-29", "AWI-HOME-W53-001"))
        self.assertEqual(MAN["run_logs_commit"], MAN["regrade_commit"])
        self.assertEqual(MAN["run_logs_commit"], "b654b354c3568eabf206cef66b04dcd156f11391")
        self.assertEqual(MAN["run_logs_pr"], "https://github.com/hazeydata/agentwebindex/pull/73")
        w50, w53 = keyed(json.loads((R / "data/benchmarks/staged/latest-2026-50.json").read_text())), keyed(json.loads(raw))
        for k, r in w50.items():
            self.assertIn(k, w53, k)
            self.assertEqual((v(r["passed"]), v(r["attempted"])), (v(w53[k]["passed"]), v(w53[k]["attempted"])), k)

    def test_pages_regrade_is_week_53_and_superset_of_weeks_50_51_and_52(self):
        raw = (R / MAN["pages_regrade_file"]).read_bytes()
        self.assertEqual(MAN["pages_regrade_file"], "content/w53-tables-regrade.json")
        self.assertEqual(hashlib.sha256(raw).hexdigest(), MAN["pages_regrade_sha256"])
        self.assertEqual(raw, (R / "data/benchmarks/staged/latest-2026-53.json").read_bytes())
        self.assertEqual(MAN["regrade_file"], MAN["pages_regrade_file"])   # the home and the pages read the same Week 53 file
        self.assertEqual(MAN["regrade_sha256"], MAN["pages_regrade_sha256"])
        w53 = keyed(json.loads(raw))
        for earlier in ("data/benchmarks/staged/latest-2026-50.json", "data/benchmarks/staged/latest-2026-51.json", "data/benchmarks/staged/latest-2026-52.json"):
            for k, r in keyed(json.loads((R / earlier).read_text())).items():
                self.assertIn(k, w53, k)
                self.assertEqual((v(r["passed"]), v(r["attempted"])), (v(w53[k]["passed"]), v(w53[k]["attempted"])), k)

    def test_week_51_52_and_53_firecrawl_not_run(self):
        self.assertFalse([k for k in keyed(GRADE) if k[1] == "firecrawl" and k[3] in ("2026-12-14", "2026-12-21", "2026-12-29")])
        for w in ("2026-51", "2026-52", "2026-53"):
            wk = (D / f"weeks/{w}/index.html").read_text()
            self.assertRegex(wk, r'<li data-copy="not-run"><a href="/providers/firecrawl/">Firecrawl</a>: Not run</li>')
        run_dates = {"2026-51": ["2026-12-14"], "2026-52": ["2026-12-21"], "2026-53": ["2026-12-29"]}
        for x in json.loads((R / "content/week-status.json").read_text())["week_status"]:
            if x["status"] == "not_run":
                self.assertTrue(any(y.get("provider") == x["provider"] and y.get("run_date") in run_dates[x["week"]] for y in GRADE.get("not_run") or []), x)
        for w in ("2026-51", "2026-52", "2026-53"):
            wk = (D / f"weeks/{w}/index.html").read_text()
            self.assertNotIn('data-provider="firecrawl"', re.search(r'<section id="rows">.*?</section>', wk, re.S).group(0))
        res = re.search(r'<section id="results">.*?</section>', (D / "providers/firecrawl/index.html").read_text(), re.S).group(0)
        for s in ("2026-12-14", "Dec 14", "2026-12-21", "Dec 21", "2026-12-29", "Dec 29"):
            self.assertNotIn(s, res)

    def test_firecrawl_retirement_note_in_hero_only(self):
        # AWI-FIRECRAWL-RETIRE-001: the Option 1 notice sits in section.hero of the Firecrawl page only; /methodology/ is unchanged.
        notice = ("We cancelled our Firecrawl plan on Dec 14, 2026, and stopped running Firecrawl starting in Week 51. "
                  "Its published results for Weeks 45–50 (Nov 2 – Dec 7, 2026) stay as published below.")
        page = (D / "providers/firecrawl/index.html").read_text()
        hero = re.search(r'<section class="hero".*?</section>', page, re.S).group(0)
        found = re.findall(r'<p class="lcopy" data-copy="firecrawl-note" data-src="copy">(.*?)</p>', hero, re.S)
        self.assertEqual([html.unescape(x) for x in found], [notice])
        self.assertEqual(page.count('data-copy="firecrawl-note"'), 1)
        self.assertEqual(page.count(hero), 1)
        res = re.search(r'<section id="results">.*?</section>', page, re.S).group(0)
        self.assertNotIn("firecrawl-note", res)
        self.assertLess(page.index('data-copy="firecrawl-note"'), page.index('<section id="results">'))
        self.assertRegex(page, r'<tr class="no-result" data-provider="firecrawl" data-category="scrape"><th scope="row" data-label="Provider">Firecrawl</th><td data-label="Category">scrape</td><td data-label="Result" colspan="9">'
                         + re.escape(DOC.field("Provider pages", "No result")) + "</td></tr>")
        self.assertIn(f'>{DOC.field("Provider pages", "Price heading")}</h2>', page)
        self.assertRegex(page, r'Saved snapshot <time datetime="2026-12-29" data-src="snapshot">2026-12-29</time> · <a href="/data/prices/firecrawl\.json">JSON</a>')
        meth = (D / "methodology/index.html").read_text()
        self.assertNotIn("firecrawl-note", meth)
        self.assertNotIn(notice, meth)
        self.assertNotIn(html.escape(notice, quote=False), meth)
        for pid in PAGE_IDS:
            if pid != "firecrawl":
                self.assertNotIn("firecrawl-note", (D / f"providers/{pid}/index.html").read_text(), pid)

    def test_week_53_page_flags_and_week_order(self):
        wk = (D / "weeks/2026-53/index.html").read_text()
        self.assertIn("short week (n=5)", wk)
        self.assertIn("below minimum (n=5)", wk)
        self.assertIn('href="/weeks/2026-52/" rel="prev"', wk)
        idx = (D / "weeks/index.html").read_text()
        self.assertLess(idx.index('href="/weeks/2026-53/"'), idx.index('href="/weeks/2026-52/"'))

    def test_weeks_include_2026_50_51_52_and_53(self):
        import pages
        c = type("Ctx", (), {})()
        c.providers, c.content, c.pins, c.latest = PROVIDERS, R / "content", PINS, LATEST
        self.assertIn("2026-50", pages.weeks(c))
        self.assertIn("2026-51", pages.weeks(c))
        self.assertIn("2026-52", pages.weeks(c))
        self.assertIn("2026-53", pages.weeks(c))


class Cells(unittest.TestCase):
    def ctx(self):
        c = type("Ctx", (), {})()
        c.providers, c.content, c.pins = PROVIDERS, R / "content", PINS
        return c

    def test_ac6_cells_equal_source(self):
        shown = plan()[0]
        by = {(k[0], k[1], k[2], render.day_label(k[3])): r for k, r in shown.items()}
        ctx, seen = self.ctx(), {}
        for path in new_paths():
            for r in Rows(page(path)).rows:
                if (r["attrs"].get("class") or "") in ("no-result", "excluded"):
                    continue
                c = r["cells"]
                key = (c["Category"], r["attrs"]["data-provider"], c["Set"], c["Run date"])
                src = by[key]
                seen[(path.startswith("/providers/"), key)] = seen.get((path.startswith("/providers/"), key), 0) + 1
                want = {n: norm(re.sub(r"<[^>]+>", " ", h)) for n, _, h in render.w45_cells(ctx, key[0], 0, src)}
                want["Flags"] = ", ".join(src.get("flags") or []) or "none"
                got = {k: c[k] for k in want}
                self.assertEqual(got, want, (path, key))
                self.assertEqual(r["hrefs"]["Passed / checks"], render.run_log_url(ctx, src), (path, key))
                self.assertIn(f"/blob/{PINS['data']}/bench/", r["hrefs"]["Passed / checks"])
        self.assertEqual({k for (_, k) in seen}, set(by))
        self.assertTrue(all(n == 1 for (prov, _), n in seen.items() if prov))

    def test_ac9_no_result_rows(self):
        total = 0
        for pid in PAGE_IDS:
            have = {k[0] for k in plan()[0] if k[1] == pid}
            want = sorted(c for c in next(p for p in PROVIDERS if p["id"] == pid)["categories"] if c not in have)
            rows = [r for r in Rows(page(f"/providers/{pid}/")).rows if (r["attrs"].get("class") or "") in ("no-result", "excluded")]
            self.assertEqual(sorted(r["cells"]["Category"] for r in rows), want, pid)
            for r in rows:
                self.assertEqual(r["cells"]["Result"], DOC.field("Provider pages", "Excluded" if pid == "brave" else "No result"))
                self.assertIsNone(re.search(r"\d", r["cells"]["Result"]), pid)
                self.assertNotRegex(r["cells"]["Result"], r"0 of|0%|\$0")
            total += len(rows)
        self.assertEqual(total, 17)

    def test_ac10_flags_and_minimum_note(self):
        shown = plan()[0]
        src = sum(1 for r in shown.values() for f in r.get("flags") or [] if f.startswith("below minimum (n="))
        got = sum(r["cells"]["Flags"].count("below minimum (n=") for pid in PAGE_IDS for r in Rows(page(f"/providers/{pid}/")).rows if "Flags" in r["cells"])
        self.assertEqual(got, src)
        for w, ks in week_plan().items():
            n = max(v(shown[k].get("set_rows")) for k in ks if k[2].startswith("news_"))
            self.assertEqual('data-copy="below-minimum"' in page(f"/weeks/{w}/"), n < 25, w)

    def test_ac11_no_comparisons(self):
        for path in new_paths():
            s = page(path)
            m = main_of(s)
            vis = text(m) + " " + " ".join(re.findall(r'\b(?:alt|title|aria-label)="([^"]*)"', s))
            self.assertIsNone(BANNED_WORDS.search(html.unescape(vis)), path)
            left = " ".join(Untraced(m).out)
            self.assertIsNone(re.search(r"\d", left), (path, left[:200]))
        for w in week_plan():
            keys = [(P.CATS.index(r["cells"]["Category"]), r["cells"]["Provider"].lower(), r["cells"]["Set"]) for r in Rows(page(f"/weeks/{w}/")).rows]
            self.assertEqual(keys, sorted(keys), w)

    def test_ac19_price_block(self):
        priced = {r["provider"]: r for r in P.price_rows(PRICING, LATEST, PROVIDERS)}
        self.assertEqual(sorted(priced), ["apify", "browserless", "exa", "tavily", "tinyfish"])
        for pid in PAGE_IDS:
            blk = re.search(r'<section id="price">.*?</section>', page(f"/providers/{pid}/"), re.S).group(0)
            pu = next(p for p in PROVIDERS if p["id"] == pid)["pricing_url"]
            if pid in priced:
                r = priced[pid]
                for want in (html.escape(r["price_display"]), html.escape(r["checked_at"]), f'href="{html.escape(r["source_url"])}"'):
                    self.assertIn(want, blk, pid)
                if r.get("tier_name"):
                    self.assertIn(html.escape(r["tier_name"]), blk)
                self.assertIn(html.escape(r["price_display"]), page("/prices/"))
                continue
            self.assertNotIn("$", html.unescape(blk), pid)
            self.assertIn(f'href="{html.escape(pu)}"', blk)
            snap = R / f"data/prices/{pid}.json"
            if snap.exists():
                self.assertIn(f'datetime="{json.loads(snap.read_text())["fetched_at"][:10]}"', blk)
                self.assertIn(f'href="/data/prices/{pid}.json"', blk)
            else:
                self.assertEqual(pid, "keenable")
                self.assertNotIn("/data/prices/", blk)

    def test_ac20_brave_exclusion(self):
        pub = json.loads((D / "data/benchmarks/latest.json").read_text())["exclusions"][0]
        s = page("/providers/brave/")
        got = dict(re.findall(r'<dd data-field="(\w+)"[^>]*>(.*?)</dd>', s, re.S))
        self.assertEqual(sorted(got), sorted(pub))
        for k, val in pub.items():
            self.assertEqual(html.unescape(re.sub(r"<[^>]+>", "", got[k])), val)
        self.assertNotIn(LATEST["exclusions"][0]["note"], html.unescape(s))
        self.assertEqual([r["attrs"]["class"] for r in Rows(s).rows], ["excluded"])

    def test_ac21_bright_data(self):
        s = page("/providers/brightdata/")
        self.assertRegex(re.search(r'data-copy="brightdata-note">(.*?)</p>', s, re.S).group(1), r"Nov 2, 2026")
        rows = Rows(s).rows
        self.assertEqual([(r["attrs"]["class"], r["cells"]["Category"]) for r in rows], [("no-result", "scrape")])
        self.assertIsNone(re.search(r"\d+\s*(?:/|of)\s*\d+|\d+%|\$", text(main_of(s))))


class Site(unittest.TestCase):
    def test_ac14_sitemap_and_robots(self):
        urls = re.findall(r"<loc>(.*?)</loc>", (D / "sitemap.xml").read_text())
        base = ["/", "/data/", "/disclosures/", "/methodology/", "/newsletter/", "/prices/", "/sponsors/", "/tell-us/"]
        self.assertEqual(sorted(urls), sorted(SITE + p for p in base + new_paths()))
        self.assertEqual(len(urls), 8 + 1 + len(PAGE_IDS) + 1 + len(week_plan()))
        self.assertEqual(len(urls), 38)   # 37 + /weeks/2026-53/ (AWI-W53-BASE-RUN-001)
        allow = re.findall(r"^Allow: (/\S+)$", (D / "robots.txt").read_text(), re.M)
        self.assertEqual(sorted(allow), sorted(p for p in base + new_paths() if p != "/"))
        for bad in ("/results/", "/newsletter/thanks/"):
            self.assertFalse([u for u in urls + allow if bad in u])

    def test_ac15_head(self):
        titles, descs = [], []
        for path in new_paths():
            s = page(path)
            titles.append(re.search(r"<title>(.*?)</title>", s).group(1)); descs.append(re.search(r'<meta name="description" content="(.*?)">', s).group(1))
            self.assertIn(f'<link rel="canonical" href="{SITE}{path}">', s)
            self.assertIn(f'<meta property="og:url" content="{SITE}{path}">', s)
            self.assertEqual(len(re.findall(r"<h1[ >]", s)), 1, path)
        self.assertEqual(len(set(titles)), len(titles))
        self.assertEqual(len(set(descs)), len(descs))

    def test_ac16_jsonld(self):
        shown = plan()[0]
        for path in new_paths():
            s = page(path)
            blocks = ld_blocks(s)
            self.assertEqual(len(blocks), 1, path)
            doc = json.loads(blocks[0])
            self.assertEqual(doc["@context"], "https://schema.org")
            types = {n["@type"] for n in doc["@graph"]}
            dataset = path.startswith("/weeks/2026") or (path.startswith("/providers/") and path != "/providers/" and status(path.split("/")[2]) == "results")
            self.assertEqual(types, {"BreadcrumbList", "Dataset"} if dataset else {"BreadcrumbList", "WebPage"}, path)
            self.assertNotRegex(blocks[0], r"Review|Rating|Product|Offer|\\u0024|\$")
            if dataset:
                ds = next(n for n in doc["@graph"] if n["@type"] == "Dataset")
                keys = [k for k in shown if (k[1] == path.split("/")[2] if path.startswith("/providers/") else k in week_plan()[path.split("/")[2]])]
                dates = sorted(k[3] for k in keys)
                self.assertEqual(ds["url"], SITE + path)
                self.assertEqual(ds["license"], "https://creativecommons.org/licenses/by/4.0/")
                self.assertEqual(ds["creator"], {"@type": "Organization", "name": "AgentWebIndex", "url": SITE + "/"})
                self.assertIs(ds["isAccessibleForFree"], True)
                self.assertEqual(ds["temporalCoverage"], f"{dates[0]}/{dates[-1]}")
                self.assertEqual(ds["measurementTechnique"], SITE + "/methodology/")
                self.assertEqual(ds["isBasedOn"], f"https://github.com/hazeydata/agentwebindex/tree/{PINS['data']}/bench/runs")
            self.assertTrue(set(re.findall(r"\d{4}-\d{2}-\d{2}", blocks[0])) <= {k[3] for k in shown}, path)
            self.assertEqual(doc["@graph"][0]["itemListElement"][0]["item"], SITE + "/")

    def test_ac17_llms(self):
        lines = (D / "llms.txt").read_text().splitlines()
        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[3], "Provider pages: /providers/ and /providers/<id>/ for " + ", ".join(sorted(PAGE_IDS)))
        self.assertEqual(lines[4], "Week pages: /weeks/ and /weeks/<yyyy-ww>/ for " + ", ".join(sorted(week_plan(), reverse=True)))

    def test_ac18_links(self):
        hrefs = {}
        for f in D.rglob("*.html"):
            rel = f.parent.relative_to(D).as_posix()
            path = "/" if rel == "." else f"/{rel}/"
            s = f.read_text()
            hrefs[path] = [h.split("#")[0] for h in re.findall(r'href="(/[^"/][^"]*|/)"', s)]
            self.assertIn('href="/providers/"', s, path); self.assertIn('href="/weeks/"', s, path)
        for path, hs in hrefs.items():
            for h in hs:
                self.assertTrue((D / h.strip("/") / "index.html").exists() or (D / h.strip("/")).is_file(), (path, h))
        prices = page("/prices/")
        for r in P.price_rows(PRICING, LATEST, PROVIDERS):
            self.assertIn(f'<b><a href="/providers/{r["provider"]}/">', prices)
        self.assertEqual({h for h in hrefs["/providers/"] if h.startswith("/providers/") and h != "/providers/"}, {f"/providers/{i}/" for i in PAGE_IDS})
        self.assertEqual({h for h in hrefs["/weeks/"] if h.startswith("/weeks/") and h != "/weeks/"}, {f"/weeks/{w}/" for w in week_plan()})
        for path in new_paths():
            self.assertNotIn("/providers/" + HOLD.copy().pop() + "/", hrefs[path])
            self.assertNotIn("/weeks/2026-44/", hrefs[path])
        for pid in PAGE_IDS:
            hs = hrefs[f"/providers/{pid}/"]
            self.assertIn("/methodology/", hs)
            weeks = {k[2][-7:] for k in plan()[0] if k[1] == pid and re.fullmatch(r"news(?:fetch)?_(\d{4}-\d{2})", k[2]) and k[2][-7:] in week_plan()}
            self.assertEqual({h for h in hs if h.startswith("/weeks/") and h != "/weeks/"}, {f"/weeks/{w}/" for w in weeks}, pid)
        ws = sorted(week_plan())
        for i, w in enumerate(ws):
            hs = hrefs[f"/weeks/{w}/"]
            for pid in {k[1] for k in week_plan()[w]}:
                self.assertIn(f"/providers/{pid}/", hs)
            self.assertEqual("/weeks/" + ws[i - 1] + "/" in hs, i > 0)
            self.assertEqual(i + 1 < len(ws) and "/weeks/" + ws[i + 1] + "/" in hs, i + 1 < len(ws))

    def test_ac22_existing_pages_unchanged(self):
        foot = re.compile(r'<footer class="site-footer">.*?</footer>', re.S)
        wrap = re.compile(r'<a href="/providers/[^"]+/">(.*?)</a>', re.S)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "base"
            root.mkdir()
            arc = subprocess.run(["git", "-C", str(R), "archive", BASE], capture_output=True, check=True).stdout
            tarfile.open(fileobj=io.BytesIO(arc)).extractall(root, filter="data")
            # AWI-W50-BASE-RUN-001: the data pin moved after BASE, so BASE's code and copy are built on this tree's vendored data (same pin);
            # the only other allowed difference is the W50 methodology note, which is one Limits bullet on /methodology/ and is removed from this tree's page below.
            shutil.rmtree(root / "data")
            shutil.copytree(R / "data", root / "data")
            shutil.copy2(R / "tests/data_pin_manifest.json", root / "tests/data_pin_manifest.json")
            old_pin = re.search(r'"data": "([0-9a-f]{40})"', (root / "pins.json").read_text()).group(1)
            (root / "pins.json").write_text((root / "pins.json").read_text().replace(old_pin, PINS["data"], 1))
            r = build_in(root)
            self.assertEqual(r.returncode, 0, r.stderr[-500:])
            for path in ("/", "/methodology/", "/data/", "/disclosures/", "/sponsors/", "/newsletter/", "/tell-us/", "/prices/"):
                f = (root / "dist" / path.strip("/") / "index.html")
                a, b = foot.sub("", f.read_text()), foot.sub("", page(path))
                self.assertNotEqual(foot.search(page(path)).group(0), foot.search(f.read_text()).group(0))
                if path == "/":
                    a, b = (re.sub(r'<section id="latest-week">.*?</section>', "", t, count=1, flags=re.S) for t in (a, b))
                gc = re.compile(r'(?:<script>window\.goatcounter = \{path: function\(p\)\{return \'/awi\' \+ p\}\}</script>)?<script data-goatcounter="https://[a-z]+\.goatcounter\.com/count" async src="https://gc\.zgo\.at/count\.js"></script>')
                self.assertEqual((len(gc.findall(a)), len(gc.findall(b))), (1, 1), path)
                a, b = gc.sub("", a), gc.sub("", b)
                if path == "/prices/":
                    b = wrap.sub(r"\1", b)
                if path == "/methodology/":
                    b, n = re.subn(r"<li>Week 5[0123]'s browser-fetch set[^<]*</li>\n?", "", b)
                    self.assertEqual(n, 4)
                self.assertEqual(a, b, path)
            self.assertEqual({k: x for k, x in sha_tree(root / "dist", "data").items() if k != "data/index.html"}, {k: x for k, x in sha_tree(D, "data").items() if k != "data/index.html"})

    def test_ac2_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            trees = []
            for n in "ab":
                root = Path(d) / n
                copy_tree(root)
                r = build_in(root)
                self.assertEqual(r.returncode, 0, r.stderr[-500:])
                trees.append(sha_tree(root / "dist", "providers", "weeks"))
            self.assertEqual(trees[0], trees[1])
            self.assertEqual(trees[0], sha_tree(D, "providers", "weeks"))
            self.assertEqual(len(trees[0]), 17 + 1 + 11 + 1)


class Guards(unittest.TestCase):
    def test_ac1_imports(self):
        tree = ast.parse((R / "pages.py").read_text())
        mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertEqual(mods, {"html", "json", "re", "prices", "render"})
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        self.assertFalse(names & {"subprocess", "socket", "urllib", "requests", "system", "Popen", "urlopen"})

    def test_ac13_guards_and_allowlist(self):
        for path in new_paths():
            s = page(path)
            self.assertEqual(render.apify_outside_allowlist(s, path) + render.outside_w45_claims(s) + render.duplicate_ids(s), [], path)
        sys.path.insert(0, str(R / "tools"))
        import trace_w45
        self.assertEqual([(r[0], r[1], r[4]) for r in render.APIFY_ALLOW], [(r[0], r[1], r[4]) for r in trace_w45.APIFY_ALLOW])
        old = subprocess.run(["git", "-C", str(R), "show", f"{BASE}:render.py"], capture_output=True, text=True, check=True).stdout
        base = ast.literal_eval(re.search(r"^APIFY_ALLOW = (\(.*?^\))", old, re.S | re.M).group(1))
        now = list(render.APIFY_ALLOW)
        gone = [x for x in base if x not in now]
        latest = ("/", "section", r'<section id="latest-week"[^>]*>', None)
        self.assertEqual(gone, [x for x in base if x[0] == "/prices/" or x[:4] == latest])
        self.assertEqual([x for x in now if x[:4] == latest], [latest + (33,)])
        gone = [x for x in gone if x[:4] != latest]
        self.assertEqual([x[:4] + (x[4] - 1,) for x in now if x[0] == "/prices/"], gone)
        self.assertTrue(all(x[0] in new_paths() or x[0] == "/prices/" for x in now if x not in base and x[:4] != latest))
        self.assertEqual({p for p, *_ in now if p in new_paths()}, {p for p in new_paths() if re.search("(?i)apify", page(p))})

    def test_ac23_week_pages_carry_only_the_template(self):
        sec = {l.split(":**")[1].strip() for l in DOC.lines("Week pages") if l.startswith("**")}
        for w in ("2026-42", "2026-43"):
            m = main_of(page(f"/weeks/{w}/"))
            m = re.sub(r'<div class="tablewrap">.*?</div></div>', " ", m, flags=re.S)
            m = re.sub(r'<span data-src="[^"]*">.*?</span>|<time [^>]*>.*?</time>|<a [^>]*>.*?</a>', " ", m, flags=re.S)
            left = text(m)
            for s in sorted(sec, key=len, reverse=True):
                left = left.replace(s, " ")
            self.assertEqual(re.sub(r"[\s·:,]|n=", "", left), "", (w, left))

    def test_ac24_copy_sections_and_pin(self):
        for sec in ("Provider pages", "Week pages", "Footer links"):
            self.assertTrue(DOC.blocks(sec), sec)
        self.assertEqual(hashlib.sha256((R / "content/copy.md").read_bytes()).hexdigest(), PINS["copy_sha256"])
        self.assertIn("AWI-SITE-PROVIDER-PAGES-001", PINS["copy"])
        for sec in ("Provider pages", "Week pages"):
            self.assertFalse([l for l in DOC.lines(sec) if re.search(r"(?i)this week", l)])


    def test_week_status_unlisted_are_unknown(self):
        listed = {}
        for x in json.loads((R / "content/week-status.json").read_text())["week_status"]:
            listed.setdefault(x["week"], {})[x["provider"]] = x["status"]
        unknown = DOC.field("Week pages", "Unknown status")
        excluded = DOC.field("Week pages", "Excluded")
        heading = DOC.field("Week pages", "Not run heading")
        not_run = DOC.field("Week pages", "Not run")
        withheld = DOC.field("Week pages", "Withheld")
        self.assertEqual(unknown, "No published score")
        self.assertNotRegex(unknown, r"(?i)this week")
        for w in week_plan():
            s = page(f"/weeks/{w}/")
            self.assertIn(f'<h2>{heading}</h2><ul class="not-run">', s)
            items = re.findall(r'<ul class="not-run">(.*?)</ul>', s, re.S)
            self.assertEqual(len(items), 1, w)
            lis = []
            for li in re.findall(r"<li[^>]*>.*?</li>", items[0], re.S):
                pid = re.search(r'href="/providers/([^/"]+)/"', li).group(1)
                st = listed.get(w, {}).get(pid)
                if st:
                    name = text(li).split(":", 1)[0].strip()
                    self.assertEqual(text(li), f"{name} : " + {"not_run": not_run, "withheld": withheld}[st], (w, pid))
                else:
                    lis.append(text(li))
            suffixes = [x.split(":", 1)[1].strip() for x in lis]
            self.assertTrue(suffixes, w)
            self.assertTrue(all(x in (unknown, excluded) for x in suffixes), (w, suffixes))
            self.assertIn(excluded, suffixes)
            self.assertIn(unknown, suffixes)
            self.assertNotIn(not_run, suffixes)
            self.assertNotIn(withheld, suffixes)
            self.assertIn("Bright Data Web Unlocker : " + unknown, lis)
            self.assertNotIn(not_run, " ".join(lis))
            self.assertNotIn(withheld, " ".join(lis))

    def test_week_status_entries_select_labels(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "site"
            copy_tree(root)
            (root / "content/week-status.json").write_text(json.dumps({
                "_doc": "test",
                "week_status": [
                    {"provider": "keenable", "week": "2026-49", "status": "not_run"},
                    {"provider": "brightdata", "week": "2026-49", "status": "withheld"},
                ],
            }))
            r = build_in(root)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            s = (root / "dist/weeks/2026-49/index.html").read_text()
            items = re.search(r'<ul class="not-run">(.*?)</ul>', s, re.S).group(1)
            got = {text(li).split(":", 1)[0].strip(): text(li).split(":", 1)[1].strip() for li in re.findall(r"<li[^>]*>.*?</li>", items, re.S)}
            self.assertEqual(got["Keenable"], DOC.field("Week pages", "Not run"))
            self.assertEqual(got["Bright Data Web Unlocker"], DOC.field("Week pages", "Withheld"))
            self.assertEqual(got["Brave Search API"], DOC.field("Week pages", "Excluded"))
            self.assertEqual(got["Hyperbrowser"], DOC.field("Week pages", "Unknown status"))

    def test_week_status_bad_entry_fails_the_build(self):
        good = {"provider": "keenable", "week": "2026-49", "status": "not_run"}
        cases = [
            {"provider": "no-such", "week": "2026-49", "status": "not_run"},
            {"provider": "keenable", "week": "2026-49", "status": "maybe"},
            {"provider": "keenable", "week": "2026-44", "status": "not_run"},
            {"provider": "exa", "week": "2026-49", "status": "withheld"},
        ]
        for bad in cases:
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as d:
                root = Path(d) / "site"
                copy_tree(root)
                (root / "content/week-status.json").write_text(json.dumps({"_doc": "test", "week_status": [bad]}))
                r = build_in(root)
                self.assertNotEqual(r.returncode, 0, bad)
                self.assertIn("week-status.json", r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "site"
            copy_tree(root)
            (root / "content/week-status.json").write_text(json.dumps({"_doc": "test", "week_status": [good, good]}))
            r = build_in(root)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("week-status.json", r.stdout + r.stderr)

    def test_ac28_readme(self):
        s = (R / "README.md").read_text()
        for want in ("Provider and week pages", "pages.py", "R1", "R2", "R3", "/providers/", "/weeks/", "APIFY_ALLOW", "Provider pages", "Week pages", "Footer links", "tests/test_pages.py", "week-status.json", "Unknown status"):
            self.assertIn(want, s, want)


if __name__ == "__main__":
    unittest.main()
