"""Tests for the built site (dist/) and the helpers. Run by tests/run_dist.py (exact test count enforced there).

AC numbers refer to specs/awi-page-redo-001.md (rev 2 + R3-R6). SHIP gates live in tests/test_ship.py;
the headless-Chrome checks (AC16/AC17/AC14 served bytes, readability) live in tests/browser_check.py.
"""
import csv, hashlib, html, json, os, re, shutil, subprocess, sys, tempfile, unittest
import unittest.mock
from html.parser import HTMLParser
from pathlib import Path

R = Path(__file__).resolve().parent.parent
D = R / "dist"
sys.path.insert(0, str(R))
import copydoc, pins as pinmod, prices as P, render  # noqa: E402

PINS = pinmod.load(R)
LATEST = json.loads((R / "data/benchmarks/latest.json").read_text())
PRICING = P.load_pricing(R / "data/_upstream/pricing.yaml")
PROVIDERS = json.loads((R / "data/_upstream/providers.json").read_text())["providers"]
NAMES = {p["id"]: p["name"] for p in PROVIDERS}
CFG = json.loads((R / "site.config.json").read_text())
EXCL_PUBLIC = ("provider", "reason", "quote", "terms_url", "checked_at")
BASE_PAGES = {"/": "index.html", "/prices/": "prices", "/methodology/": "methodology", "/data/": "data", "/disclosures/": "disclosures",
              "/sponsors/": "sponsors", "/newsletter/": "newsletter", "/tell-us/": "tell-us"}
PAGES = BASE_PAGES | {"/providers/": "providers", "/providers/apify/": "providers/apify", "/providers/brave/": "providers/brave", "/providers/keenable/": "providers/keenable",
                      "/weeks/": "weeks", "/weeks/2026-45/": "weeks/2026-45", "/weeks/2026-49/": "weeks/2026-49"}
TEXT_SUFFIXES = (".html", ".css", ".js", ".json", ".csv", ".txt", ".xml", ".svg", ".jsonl", "")


def page(path):
    return (D / path.strip("/") / "index.html" if path != "/" else D / "index.html").read_text()


def dist_text_files(skip_data=False):
    out = [p for p in D.rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIXES]
    return [p for p in out if not (skip_data and p.relative_to(D).parts[0] == "data")]


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


class TextOf(HTMLParser):
    """Visible text of an HTML fragment: inline tags join without spaces, block tags separate; script/style/noscript skipped."""
    INLINE = {"a", "b", "strong", "em", "i", "span", "code", "time", "small", "mark", "abbr"}
    SKIP = {"script", "style", "noscript", "title"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag not in self.INLINE:
            self.out.append(" ")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip -= 1
        elif tag not in self.INLINE:
            self.out.append(" ")

    def handle_data(self, d):
        if not self.skip:
            self.out.append(d)


def text_of(s):
    t = TextOf()
    t.feed(s)
    return norm("".join(t.out))


class Dom(HTMLParser):
    """Collects the elements the tests care about: nav.top links, footer links, imgs, h1, details, sections."""

    def __init__(self, s):
        super().__init__(convert_charrefs=True)
        self.stack, self.nav_links, self.footer_links, self.header_links, self.imgs, self.h1, self.details = [], [], [], [], [], [], []
        self.cur_h1 = None
        self.all_links = []
        self.in_nav_other = []
        self.feed(s)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.stack.append((tag, a))
        names = [t for t, _ in self.stack]
        if tag == "a" and a.get("href") is not None:
            self.all_links.append((a["href"], names[:]))
            if any(t == "nav" and "top" in (x.get("class") or "").split() for t, x in self.stack):
                self.nav_links.append(a["href"])
            if "footer" in names:
                self.footer_links.append(a["href"])
            if "nav" in names:
                self.in_nav_other.append(a["href"])
        if tag == "img":
            self.imgs.append(a)
        if tag == "h1":
            self.cur_h1 = []
        if tag == "details":
            self.details.append({"open": "open" in a, "summary": "", "id": a.get("id")})

    def handle_endtag(self, tag):
        if tag == "h1" and self.cur_h1 is not None:
            self.h1.append(norm("".join(self.cur_h1)))
            self.cur_h1 = None
        while self.stack:
            t, _ = self.stack.pop()
            if t == tag:
                break

    def handle_data(self, d):
        if self.cur_h1 is not None:
            self.cur_h1.append(d)
        if self.stack and self.stack[-1][0] == "summary" and self.details:
            self.details[-1]["summary"] += d


def copy_repo(dst):
    shutil.copytree(R, dst, ignore=shutil.ignore_patterns(".git", "dist", "__pycache__", "node_modules"))


def build_in(w):
    return subprocess.run([sys.executable, "build.py"], cwd=w, capture_output=True, text=True)


# ------------------------------------------------------------------ copy.md extraction (independent of copydoc.py)

def strip_md(s):
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    return norm(s.replace("**", ""))


def copy_strings():
    """{page: [verbatim strings]} from content/copy.md, excluding the file header, chart Shows/Data/File lines (and Chart 3,
    Subtitle), Notes, Open questions, field IDs and labels, and heading suffixes."""
    secs, cur = [], None
    for line in (R / "content/copy.md").read_text().splitlines():
        if line.startswith("## "):
            cur = [re.sub(r"\s*\((?:fact-cleared|collapsed)[^)]*\)", "", line[3:]).strip(), []]
            secs.append(cur)
        elif cur is not None and line.strip():
            cur[1].append(line.strip())
    out = {}

    def add(pg, s):
        out.setdefault(pg, []).append(strip_md(s))

    def body(line):   # drop a leading "**Label:**" / "**ID (Human label):**" field label
        return re.sub(r"^\*\*[A-Za-z0-9][^*]*?:\*\*\s*", "", line)

    for title, lines in secs:
        if title in ("Page title and nav", "Notes: layout review (screens/index.html and layout-spec.md @ 0dbe561)", "Open questions"):
            continue
        if title == "Home: hero":
            for l in lines:
                add("/", body(l))
        elif title in ("Home: findings",):
            for l in lines:
                add("/", l[2:] if l.startswith("- ") else l)
        elif title == "Home: section intros":
            for l in lines:
                add("/", l[4:] if l.startswith("### ") else l)
        elif title.startswith("Earlier runs"):
            for l in lines:
                add("/", body(l) if l.startswith("**Summary line") else (l[2:] if l.startswith("- ") else l))
        elif title == "Chart briefs":
            chart = None
            for l in lines:
                if l.startswith("### "):
                    chart = l[4:]
                elif chart and chart.startswith(("Chart 1", "Chart 2")) and re.match(r"\*\*(Title|Caption):\*\*", l):
                    add("/", body(l))
        elif title == "Week 49 results":
            for l in lines:
                if not l.startswith("<!--") and "{" not in body(l):   # templated fields (Sample, Source) are checked filled-in by W45Results
                    add("/", body(l))
        elif title == "Methodology and limits":
            for l in lines:
                add("/methodology/", l[2:] if l.startswith("- ") else l)
        elif title == "About and tell us":
            for l in lines:
                add("/tell-us/", l)
        elif title == "Data page":
            for l in lines:
                add("/data/", l)
        elif title == "Footer":
            for l in lines:
                for pg in PAGES:
                    add(pg, l)
        elif title.startswith("Layout slot: newsletter"):
            for l in lines:
                add("/", l); add("/newsletter/", l)
        elif title.startswith("Layout slot: prices lede") or title == "Prices page: also priced":
            for l in lines:
                add("/prices/", l)
        elif title.startswith("Layout slot: methodology lede"):
            for l in lines:
                add("/methodology/", l)
        elif title in ("Disclosures page", "Sponsors page"):
            pg = "/disclosures/" if title.startswith("Disclosures") else "/sponsors/"
            for l in lines:
                add(pg, body(l))
    return out


def expected_numbers():
    """The nine headline values, derived here from latest.json through the helpers (no copy.md involved)."""
    t = {r["provider"]: r for r in LATEST["tables"]["search"] if r["run_date"] == LATEST["run_date"]}
    b = [r for r in LATEST["tables"]["scrape"] if r["run_date"] == LATEST["run_date"]][0]
    f = lambda r: P.fmt_pct(r["success_rate"]["v"])
    u = lambda x: P.fmt_usd(x["v"])
    return {"tavily pass": f(t["tavily"]), "exa pass": f(t["exa"]), "browserless pass": f(b),
            "tavily cost": u(t["tavily"]["entry_tier_cost_per_successful_1k"]), "exa cost": u(t["exa"]["entry_tier_cost_per_successful_1k"]),
            "browserless cost": u(b["entry_tier_cost_per_successful_1k"]),
            "exa list": u(t["exa"]["entry_tier_cost_per_1k"]), "tavily list": u(t["tavily"]["entry_tier_cost_per_1k"]),
            "browserless list": u(b["entry_tier_cost_per_1k"])}


class Helpers(unittest.TestCase):
    def test_price_rows_exactly_five_priced_providers(self):  # AC4
        rows = P.price_rows(PRICING, LATEST, PROVIDERS)
        self.assertEqual(sorted(r["provider"] for r in rows), ["apify", "browserless", "exa", "tavily", "tinyfish"])
        self.assertEqual(len(rows), 5)
        # browserless is "browser" because its newest row is newsfetch_2026-46
        self.assertEqual({r["provider"]: r["category"] for r in rows},
                         {"exa": "search", "tavily": "search", "apify": "search", "browserless": "browser", "tinyfish": "search"})

    def test_checked_at_is_min_of_inputs_and_inputs_are_only_used_fields(self):  # AC4
        mixed = {"providers": {"tavily": {"search": {"checked_at": "2026-10-24", "credits_per_call_verified": {"search": 1, "checked_at": "2026-10-15"},
                                                        "tiers": {"entry": {"usd_per_credit": 0.008, "checked_at": "2026-10-19"}}}}}}   # data may agree on one date; the rule must not depend on it
        self.assertEqual(P.priced_tier_checked_at(mixed, "tavily", "search"), "2026-10-15")
        for r in P.price_rows(PRICING, LATEST, PROVIDERS):
            self.assertEqual(r["checked_at"], min(r["inputs"].values()), r["provider"])
            c = PRICING["providers"][r["provider"]][r["category"]]
            want = {f"{r['category']}.checked_at"}
            if isinstance((c.get("credits_per_call_verified") or {}).get(r["category"]), (int, float)):
                want.add("credits_per_call_verified.checked_at")
            if (c.get("tiers") or {}).get("entry", {}).get("checked_at"):
                want.add(f"{r['category']}.tiers.entry.checked_at")
            self.assertEqual(set(r["inputs"]), want, r["provider"])
            self.assertEqual(r["tier_key"], "entry")

    def test_tavily_named_case_dates(self):  # AC4
        mixed = {"providers": {"tavily": {"search": {"checked_at": "2026-10-24", "credits_per_call_verified": {"search": 1, "checked_at": "2026-10-15"},
                                                        "tiers": {"entry": {"usd_per_credit": 0.008, "checked_at": "2026-10-19"}}}}}}   # data may agree on one date; the rule must not depend on it
        self.assertEqual(P.priced_tier_checked_at(mixed, "tavily", "search"), "2026-10-15")
        r = {x["provider"]: x for x in P.price_rows(PRICING, LATEST, PROVIDERS)}["tavily"]
        self.assertIn("credits_per_call_verified.checked_at", r["inputs"])
        self.assertIn("search.checked_at", r["inputs"])
        c = PRICING["providers"]["tavily"]["search"]
        self.assertEqual(r["inputs"]["credits_per_call_verified.checked_at"], c["credits_per_call_verified"]["checked_at"])
        self.assertEqual(r["inputs"]["search.checked_at"], c["checked_at"])
        self.assertEqual(P.priced_tier_checked_at(PRICING, "tavily", "search"), min(c["checked_at"], c["credits_per_call_verified"]["checked_at"]))
        # at the Phase 0 pin every Tavily input is dated 2026-10-24 (pricing.yaml), so the min of the inputs is that date
        self.assertEqual(set(r["inputs"].values()), {PINS["phase0_date"]})
        self.assertEqual(r["checked_at"], min(r["inputs"].values()))
        self.assertEqual(r["checked_at"], "2026-10-24")

    def test_priced_inputs_ignore_unrelated_fields_and_raise_when_empty(self):  # AC4
        pr = {"providers": {"x": {"search": {"checked_at": "2026-01-02", "verified_date": "2020-01-01",
                                              "credits_per_call_verified": {"search": "NOT CAPTURED", "checked_at": "2019-01-01"},
                                              "tiers": {"entry": {"checked_at": "2026-01-01"}, "volume": {"checked_at": "2000-01-01"}}}}}}
        self.assertEqual(P.priced_inputs(pr, "x", "search"), {"search.tiers.entry.checked_at": "2026-01-01", "search.checked_at": "2026-01-02"})
        self.assertEqual(P.priced_tier_checked_at(pr, "x", "search"), "2026-01-01")
        with self.assertRaises(ValueError):
            P.priced_tier_checked_at({"providers": {}}, "x", "search")

    def test_rounding_cases_half_up(self):  # AC6
        cases = [(P.fmt_pct(0.665), "67%"), (P.fmt_pct(0.685), "69%"), (P.fmt_pct(0.69), "69%"), (P.fmt_pct(0.6583333333333333), "66%"),
                 (P.fmt_usd(11.595), "$11.60"), (P.fmt_usd(11.5942), "$11.59"), (P.fmt_usd(0.00125), "$0.0013"), (P.fmt_usd(0.0075), "$0.0075"),
                 (P.fmt_usd(7.000000000000001), "$7.00"), (P.fmt_usd(float("inf")), "∞"), (P.fmt_usd(None), "n/a"),
                 (P.fmt_ms(1261.5), "1,262 ms"), (P.fmt_ms(1262.4), "1,262 ms"), (P.fmt_ms(999.5), "1,000 ms")]
        for got, want in cases:
            self.assertEqual(got, want)

    def test_untested_providers_are_the_other_eleven(self):  # AC21; Lucille 2 ruling: 5/11/16, held provider excluded
        u = P.untested_providers(PRICING, LATEST, PROVIDERS)
        self.assertEqual(len(u), 11)
        self.assertEqual(u, sorted(u))
        self.assertEqual(u, ["Brave Search API", "Bright Data Web Unlocker", "Browserbase", "Firecrawl",
                             "Hyperbrowser", "Jina Reader", "Linkup", "Parallel", "ScrapingBee", "Serper", "Steel"])
        self.assertIsNone(re.compile(("context" + r"\.?" + "dev"), re.I).search(" ".join(u)))
        priced_rows = P.price_rows(PRICING, LATEST, PROVIDERS)
        self.assertEqual(len(priced_rows), 5)
        priced = {r["name"] for r in priced_rows}
        self.assertFalse(priced & set(u))
        self.assertEqual(len(priced | set(u)), 16)

    def test_placeholder_constant(self):  # AC27 (constant kept)
        self.assertEqual(P.PLACEHOLDER, "[[LINDSAY-PLACEHOLDER]]")

    def test_sentinel_fetched_at_never_reaches_prices_page(self):  # AC5
        sentinel = "1999-01-01"
        with tempfile.TemporaryDirectory(prefix="awi-sentinel.") as t:
            w = Path(t) / "w"
            copy_repo(w)
            for f in ("data/prices/tavily.json",):
                p = w / f
                d = json.loads(p.read_text())
                self.assertIn("fetched_at", d)
                d["fetched_at"] = sentinel
                p.write_text(json.dumps(d))
            h = w / "data/prices/history/tavily.jsonl"
            lines = [json.loads(l) for l in h.read_text().splitlines() if l.strip()]
            lines[-1]["fetched_at"] = sentinel
            h.write_text("\n".join(json.dumps(l) for l in lines) + "\n")
            b = build_in(w)
            self.assertEqual(b.returncode, 0, b.stderr[-400:])
            self.assertNotIn(sentinel, (w / "dist/prices/index.html").read_text())
            self.assertNotIn(sentinel, (w / "dist/index.html").read_text())
            self.assertIn(sentinel, (w / "dist/data/prices/tavily.json").read_text())   # the agent export still carries it


class Pins(unittest.TestCase):
    def test_data_pin_matches_upstream_bytes(self):  # AC7
        man = json.loads((R / "tests/data_pin_manifest.json").read_text())
        self.assertEqual(man["sha"], PINS["data"])
        self.assertEqual(man["repo"], "https://github.com/hazeydata/agentwebindex.git")
        self.assertEqual(pinmod.source_sha(R), PINS["data"])
        upstream = {p.relative_to(R).as_posix() for p in (R / "data/_upstream").iterdir() if p.name != "SOURCE"} | {"data/benchmarks/latest.json"}
        self.assertEqual(set(man["files"]), upstream, "every file under data/_upstream/ (except SOURCE) and latest.json must be in the manifest")
        for rel, sha in man["files"].items():
            self.assertEqual(hashlib.sha256((R / rel).read_bytes()).hexdigest(), sha, f"{rel} differs from the pinned upstream bytes")
        self.assertNotRegex(json.dumps(man), "/work" + "space|/home/")

    def test_pin_check_function_cases(self):  # R8
        saved = os.environ.pop("AWI_DATA_REPO", None)   # the data-repo cross-check has its own test; these cases use fake shas
        self.addCleanup(lambda: saved is not None and os.environ.__setitem__("AWI_DATA_REPO", saved))
        base = dict(PINS)
        self.assertEqual(pinmod.check(R, pins=base), [])
        self.assertEqual(pinmod.STALE_DATA_SHA, "6b8bd87d778b3fe0fe049f9274796ab498928cc5")
        stale = dict(base, data=pinmod.STALE_DATA_SHA)
        errs = pinmod.check(R, pins=stale, vendored_sha=pinmod.STALE_DATA_SHA)
        self.assertTrue(any("pre-Phase-0" in e for e in errs), errs)
        moved = dict(base, data="a" * 40)   # re-pinned: the vendored SOURCE no longer matches the pin
        errs = pinmod.check(R, pins=moved)
        self.assertFalse(any("pre-Phase-0" in e for e in errs))
        self.assertTrue(any("SOURCE" in e for e in errs))
        self.assertEqual(pinmod.check(R, pins=moved, vendored_sha="a" * 40), [])
        self.assertTrue(any("before the Phase 0 date" in e for e in pinmod.check(R, pins=dict(base, phase0_date="2026-10-25"))))

    def test_tavily_dates_walk_every_depth_and_only_tavily(self):  # R8
        dates = dict(pinmod.tavily_dates(R / "data/_upstream/pricing.yaml"))
        self.assertIn("providers.tavily.search.checked_at", dates)
        self.assertIn("providers.tavily.search.credits_per_call_verified.checked_at", dates)
        self.assertGreaterEqual(len(dates), 3)
        self.assertTrue(all(k.startswith("providers.tavily.") for k in dates))
        self.assertTrue(all(v >= PINS["phase0_date"] for v in dates.values()), dates)

    def test_build_fails_if_pin_is_pre_phase0_sha(self):  # R8 (a)
        stale = pinmod.STALE_DATA_SHA
        with tempfile.TemporaryDirectory(prefix="awi-pin.") as t:
            w = Path(t) / "w"
            copy_repo(w)
            p = json.loads((w / "pins.json").read_text())
            p["data"] = stale
            (w / "pins.json").write_text(json.dumps(p))
            data_repo = os.environ.get("AWI_DATA_REPO")
            if data_repo:   # real 6b8bd87 tree, re-vendored in the temp copy only
                s = subprocess.run(["bash", "sync_data.sh", stale, data_repo], cwd=w, capture_output=True, text=True)
                self.assertEqual(s.returncode, 0, s.stderr[-400:])
            else:   # no local clone: keep SOURCE consistent with the pin so only the stale-sha rule can fire
                (w / "data/_upstream/SOURCE").write_text(f"repo https://github.com/hazeydata/agentwebindex.git\nsha {stale}\n")
            self.assertEqual(pinmod.source_sha(w), stale)
            b = build_in(w)
            self.assertNotEqual(b.returncode, 0)
            self.assertIn("pre-Phase-0", b.stderr)
            self.assertNotIn("SOURCE", b.stderr)
            self.assertFalse((w / "dist/index.html").exists())

    def test_build_fails_if_tavily_input_dated_before_phase0(self):  # R8 (b)
        with tempfile.TemporaryDirectory(prefix="awi-pin.") as t:
            w = Path(t) / "w"
            copy_repo(w)
            y = w / "data/_upstream/pricing.yaml"
            old = '"verified_date": "2026-10-24"'
            raw = y.read_text()
            self.assertIn(old, raw)
            i = raw.index(old)   # first 2026-10-24 verified_date: confirm it sits under tavily before editing
            y.write_text(raw[:i] + '"verified_date": "2026-10-23"' + raw[i + len(old):])
            self.assertEqual([k for k, v in pinmod.tavily_dates(y) if v == "2026-10-23"], [k for k, v in pinmod.tavily_dates(y) if v == "2026-10-23" and k.startswith("providers.tavily.")])
            self.assertTrue(any(v == "2026-10-23" for _, v in pinmod.tavily_dates(y)))   # the edited field is under providers.tavily
            self.assertNotEqual(PINS["data"], pinmod.STALE_DATA_SHA)
            self.assertEqual(pinmod.source_sha(w), PINS["data"])
            b = build_in(w)
            self.assertNotEqual(b.returncode, 0)
            self.assertIn("2026-10-23", b.stderr)
            self.assertIn("before the Phase 0 date 2026-10-24", b.stderr)
            self.assertNotIn("pre-Phase-0", b.stderr)
            self.assertFalse((w / "dist/index.html").exists())

    def test_vendored_pricing_cross_checked_against_data_repo(self):  # R8 optional: needs AWI_DATA_REPO
        repo = os.environ.get("AWI_DATA_REPO")
        self.assertEqual(pinmod.check(R), [])
        with tempfile.TemporaryDirectory(prefix="awi-pin.") as t:
            w = Path(t) / "w"
            copy_repo(w)
            p = w / "data/_upstream/pricing.yaml"
            p.write_text(p.read_text() + "# drift\n")
            errs = pinmod.check(w)
            if not repo:   # without the data repo the cross-check is off (documented in the README)
                self.assertFalse(any("differs from bench/pricing.yaml" in e for e in errs), errs)
                return
            self.assertTrue(any("differs from bench/pricing.yaml" in e for e in errs), errs)
            self.assertNotEqual(build_in(w).returncode, 0)

    def test_proof_map_names_only_existing_tests(self):  # S15: PR body map is generated from test names
        sys.path.insert(0, str(R / "tools"))
        import proof_map
        text, missing = proof_map.render()
        self.assertEqual(missing, [])
        self.assertIn(f"tests/test_dist.py:{proof_map.defs('tests/test_dist.py')['test_nav_top_exactly_four_links']}", text)

    def test_real_repo_at_5801ea57_builds_and_check_is_ok(self):  # R8 pass case
        self.assertEqual(PINS["data"], "5801ea57bab9446c91d960b6710ad21798456435")
        self.assertEqual(pinmod.source_sha(R), PINS["data"])
        self.assertEqual(pinmod.check(R), [])
        with tempfile.TemporaryDirectory(prefix="awi-pin.") as t:
            w = Path(t) / "w"
            copy_repo(w)
            b = build_in(w)
            self.assertEqual(b.returncode, 0, b.stderr[-400:])
            self.assertTrue((w / "dist/index.html").exists())

    def test_build_fails_if_vendored_data_sha_differs_from_pin(self):  # R4
        with tempfile.TemporaryDirectory(prefix="awi-pin.") as t:
            w = Path(t) / "w"
            copy_repo(w)
            p = json.loads((w / "pins.json").read_text())
            p["data"] = "b" * 40
            (w / "pins.json").write_text(json.dumps(p))
            b = build_in(w)
            self.assertNotEqual(b.returncode, 0)
            self.assertIn("SOURCE", b.stderr)

    def test_chart_alt_vendored_section_only(self):  # content/chart-alt.md is the pinned "## Alt text" section of QUERIES.md, not the whole file
        raw = (R / "content/chart-alt.md").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PINS["chart_alt_sha256"])
        head, _, rest = raw.decode().partition("\n")
        self.assertTrue(head.startswith("<!--") and head.endswith("-->") and "agentwebindex-meta 2c28c0a cycles/2026-10-24-page-redo/her/QUERIES.md" in head)
        self.assertTrue(rest.startswith("## Alt text"))
        self.assertEqual([l for l in rest.splitlines() if l.startswith("#")], [rest.splitlines()[0]])   # a single section
        self.assertRegex(PINS["queries_sha256"], r"^[0-9a-f]{64}$")   # sha256 of the full original QUERIES.md at 2c28c0a
        self.assertEqual(set(copydoc.alt_texts()), {"pass-rate", "cost-per-success", "week49-pass-rate"})
        self.assertFalse((R / "content/QUERIES.md").exists())

    def test_charts_byte_identical_to_pin(self):  # AC14 (R8): the 8 Oct 23 ranking SVGs plus the 4 W49 pass-rate SVGs; fonts are not byte-checked
        want = PINS["charts_sha256"]
        self.assertEqual(len(want), 12)
        self.assertTrue(all(n.endswith(".svg") and "/" not in n for n in want), sorted(want))
        for name, meta in want.items():
            for base in (R / "src/charts", D / "assets/charts"):
                self.assertEqual(hashlib.sha256((base / name).read_bytes()).hexdigest(), meta["sha256"], f"{base.name}/{name}")
        self.assertEqual(hashlib.sha256((R / "content/copy.md").read_bytes()).hexdigest(), PINS["copy_sha256"])

    def test_no_font_over_100kb_and_charts_dir_is_exactly_the_12_svgs(self):  # R8
        names = set(PINS["charts_sha256"])
        for base in (R / "src/charts", D / "assets/charts"):
            self.assertEqual({p.name for p in base.iterdir()}, names, base)
            self.assertTrue(all(p.is_file() for p in base.iterdir()), base)
        g = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=R, capture_output=True, text=True)
        if g.returncode == 0:
            files = [R / f for f in g.stdout.splitlines() if (R / f).is_file()]
        else:   # copy of the repo without .git (canary / temp copies)
            files = [p for p in R.rglob("*") if p.is_file() and not {".git", "dist", "node_modules", "__pycache__"} & set(p.relative_to(R).parts)]
        files += [p for p in D.rglob("*") if p.is_file()]
        magic = (b"wOFF", b"wOF2", b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf")
        font_ext = (".ttf", ".otf", ".woff", ".woff2", ".eot", ".ttc")
        fonts = [p for p in files if p.suffix.lower() in font_ext or p.read_bytes()[:4] in magic]
        self.assertGreaterEqual(len(fonts), 7)   # 3 IBM Plex Mono + 4 Inter / Space Grotesk, in the repo and in dist
        for p in fonts:
            self.assertLessEqual(p.stat().st_size, 100 * 1024, f"font over 100 KB: {p}")
            self.assertFalse(p.suffix.lower() in (".ttf", ".otf", ".eot", ".ttc"), f"unsubsetted font format: {p}")

class Shell(unittest.TestCase):
    def test_nav_top_exactly_four_links(self):  # AC8
        for p in PAGES:
            dom = Dom(page(p))
            self.assertEqual(dom.nav_links, ["/", "/prices/", "/methodology/", "/data/"], p)

    def test_secondary_links_in_footer_never_nav(self):  # AC9
        for p in PAGES:
            dom = Dom(page(p))
            for u in ("/disclosures/", "/sponsors/", "/newsletter/", "/tell-us/"):
                self.assertIn(u, dom.footer_links, (p, u))
                self.assertNotIn(u, dom.in_nav_other, (p, u))
            for u in ("/data/benchmarks/latest.json", "/data/prices/index.json", "/llms.txt"):
                self.assertIn(u, dom.footer_links, (p, u))

    def test_results_title_h1_and_no_leaderboard_anywhere(self):  # AC10
        s = page("/")
        self.assertEqual(Dom(s).h1, ["Results"])
        self.assertEqual(re.search(r"<title>(.*?)</title>", s).group(1), "Results · AgentWebIndex")
        hits = [str(p.relative_to(D)) for p in D.rglob("*") if "leaderboard" in p.name.lower()]
        for p in D.rglob("*"):
            if p.is_file():
                hits += [str(p.relative_to(D))] if re.search(rb"(?i)leaderboard", p.read_bytes()) else []
        self.assertEqual(hits, [])
        for f in ("render.py", "build.py", "prices.py", "copydoc.py", "pins.py", "src/style.css", "src/app.js"):
            self.assertNotRegex((R / f).read_text(), r"(?i)leaderboard", f)   # no function, class or id of that name either

    def test_every_contact_address_is_fred(self):  # AC11
        found = set()
        for p in dist_text_files():
            found |= set(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", p.read_text(errors="ignore")))
        found -= {"fred@hazeydata.ai"}
        self.assertEqual(found, set())
        self.assertNotIn("sponsors@agentwebindex.com", "".join(p.read_text(errors="ignore") for p in dist_text_files()))
        self.assertIn("mailto:fred@hazeydata.ai", page("/tell-us/"))

    def test_one_h1_skip_link_main_and_img_alts(self):
        for p in PAGES:
            s = page(p)
            self.assertEqual(s.count("<h1"), 1, p)
            self.assertIn(f'<a href="{p}" aria-current="page">', s) if p in ("/", "/prices/", "/methodology/", "/data/") else None
            self.assertIn('<a class="skip-link" href="#main">', s)
            self.assertIn('<main id="main">', s)
            for img in Dom(s).imgs:
                self.assertTrue(img.get("alt"), p)
            for lab in re.findall(r'role="img"([^>]*)>', s):   # inlined charts (R9.4): role=img needs a non-empty name
                self.assertRegex(lab, r'aria-label="[^"]+"', p)

    def test_canonical_robots_sitemap_goatcounter(self):  # AC24, AC26
        base = json.loads((R / "tests/agent_surface_baseline.json").read_text())
        site = CFG["site_url"].rstrip("/")
        robots, sitemap = (D / "robots.txt").read_text(), (D / "sitemap.xml").read_text()
        for p in PAGES:
            s = page(p)
            self.assertEqual(s.count(f'<link rel="canonical" href="{site}{p}">'), 1, p)
            self.assertEqual(s.count(base["goatcounter_snippet"]), 1, p)
            self.assertLess(s.index(base["goatcounter_snippet"]), s.index("</head>"), p)
            self.assertIn(f"<loc>{site}{p}</loc>", sitemap, p)
            if p != "/":
                self.assertIn(f"Allow: {p}\n", robots, p)
        self.assertTrue(robots.startswith("User-agent: *\nAllow: /\n"))
        self.assertTrue(robots.endswith(f"Sitemap: {site}/sitemap.xml\n"))

    def test_link_preview_card_tags_on_every_page(self):   # og:image / twitter:card on every built page; og:url = own URL; /results/ = home under its own URL
        site = CFG["site_url"].rstrip("/")
        htmls = sorted(D.rglob("index.html"))
        self.assertIn(D / "results/index.html", htmls)
        self.assertGreaterEqual(len(htmls), 15)
        one = lambda s, a, v, rel: self.assertEqual(len(re.findall(r'<meta %s="%s" content="([^"]*)">' % (a, re.escape(v)), s)), 1, f"{rel}: {v}")
        get = lambda s, a, v: re.search(r'<meta %s="%s" content="([^"]*)">' % (a, re.escape(v)), s).group(1)
        for f in htmls:
            rel = f.relative_to(D).as_posix(); s = f.read_text()
            path = "/" if rel == "index.html" else "/" + rel[:-len("index.html")]
            for a, v in (("property", "og:image"), ("property", "og:image:width"), ("property", "og:image:height"), ("property", "og:image:alt"),
                         ("name", "twitter:card"), ("name", "twitter:image"), ("property", "og:url")):
                one(s, a, v, rel)
            self.assertEqual(get(s, "property", "og:image:width"), "1200", rel)
            self.assertEqual(get(s, "property", "og:image:height"), "630", rel)
            self.assertTrue(get(s, "property", "og:image:alt").strip(), rel)
            self.assertEqual(get(s, "name", "twitter:card"), "summary_large_image", rel)
            img = get(s, "property", "og:image")
            self.assertEqual(img, get(s, "name", "twitter:image"), rel)
            self.assertTrue(img.startswith(site + "/") and img.startswith("https://"), rel)
            self.assertEqual(get(s, "property", "og:url"), site + path, rel)
        png = (D / "og-card.png").read_bytes()   # the referenced image is served and is a 1200x630 PNG (IHDR)
        self.assertEqual(img, site + "/og-card.png")
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n"); self.assertEqual(png[12:16], b"IHDR")
        self.assertEqual((int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")), (1200, 630))
        self.assertLess(len(png), 300 * 1024)
        res = (D / "results/index.html").read_text()   # /results/: home content, canonical stays /, not listed for crawlers
        self.assertIn(f'<link rel="canonical" href="{site}/">', res)
        self.assertNotIn("/results/", (D / "sitemap.xml").read_text() + (D / "robots.txt").read_text())

    def test_signup_form_markup(self):  # AWI-SIGNUP-FORM-001 AC 4, 14, 16 (static part): first-party form on / (hero + end) and /newsletter/
        for p, n in (("/", 2), ("/newsletter/", 1)):
            s = page(p)
            forms = re.findall(r'<form class="awi-signup"[^>]*>.*?</form>', s, re.S)
            self.assertEqual(len(forms), n, p)
            for f in forms:
                self.assertIn('method="post" action="/api/subscribe"', f)
                pid = re.search(r'<input id="([a-z]+)-email" name="email" type="email"', f).group(1)
                self.assertIn(f'<label class="signup-label" for="{pid}-email">Email address</label>', f)   # visible label
                self.assertIn('<button class="btn" type="submit">Subscribe</button>', f)
                self.assertIn(f'<p id="{pid}-status" class="signup-status" role="status" aria-live="polite">', f)
                self.assertIn(f'aria-describedby="{pid}-status"', f)
                hp = re.search(r'<div class="signup-hp" aria-hidden="true">(.*?)</div>', f).group(1)
                self.assertIn('name="website" type="text" tabindex="-1" autocomplete="off"', hp)
                self.assertRegex(f, r'<input type="hidden" name="page" value="/(newsletter/)?">')
        top = page("/")
        self.assertLess(top.index('class="awi-signup"'), top.index('id="run"'))   # hero form precedes the results (AC 14; geometry in browser_check)
        css = (D / "style.css").read_text()
        self.assertRegex(css, r"\.signup-hp \{ position: absolute; left: -10000px;")
        self.assertIn('<script src="/signup.js" defer></script>', top)

    def test_signup_no_beehiiv_iframe_or_third_party_script(self):  # AC 13 (R3: form and /api/subscribe only; GoatCounter left as is)
        for p in ("/", "/newsletter/"):
            s = page(p)
            # the email only ever travels in a same-origin POST body, never in a URL that analytics could see (R3)
            for f in re.findall(r'<form\b[^>]*class="awi-signup"[^>]*>', s):
                self.assertIn('method="post"', f, p); self.assertIn('action="/api/subscribe"', f, p)
            self.assertNotIn("beehiiv.com", s, p)
            self.assertNotRegex(s, r"(?i)<iframe", p)
            ext = re.findall(r'<script\b[^>]*\bsrc="((?:https?:)?//[^"]+)"', s)
            # goatcounter is the site's pre-existing analytics (out of scope for this spec); nothing else, and no Turnstile (R2)
            self.assertEqual(ext, ["https://gc.zgo.at/count.js"], p)
        for f in D.rglob("*"):
            if f.suffix in (".html", ".js", ".css"):
                # AC 19: Lindsay's privacy line names Beehiiv in plain text; it is the only allowed mention
                body = re.sub(r'<p class="signup-privacy">[^<]*</p>', " ", f.read_text())
                self.assertNotIn("beehiiv", body.lower(), f)
                self.assertNotIn("challenges.cloudflare.com", f.read_text(), f)
        js = (D / "signup.js").read_text()
        self.assertNotRegex(js, r"https?://")   # same-origin fetch only

    def test_signup_thanks_pages_match_config(self):  # AC 7 / AC 8 / AC 15 no-JS landing pages; copy == site.config.json == signup/config.js (node test)
        sc = CFG["signup"]
        self.assertTrue(sc["double_opt_in"])
        for st, msg in sc["messages"].items():
            s = (D / "newsletter/thanks" / st / "index.html").read_text()
            self.assertIn(f'data-status="{st}">{html.escape(msg)}</p>', s)
            self.assertIn('<meta name="robots" content="noindex">', s)
        self.assertEqual(sc["messages"]["pending_confirmation"], "Check your inbox to confirm your subscription.")
        self.assertEqual(sc["messages"]["queued"], "Thanks, you're on the list. We'll send a confirmation email soon.")
        self.assertEqual(sc["messages"]["rate_limited"], "Too many tries, please wait a few minutes.")
        self.assertNotIn("/newsletter/thanks/", (D / "sitemap.xml").read_text())
        js = (D / "signup.js").read_text()
        self.assertIn(json.dumps(sc["messages"], ensure_ascii=False), js)

    def test_signup_no_secret_names_or_values_in_dist(self):  # AC 12 (repo-wide value scan is tests/signup/secret_scan.sh)
        for f in dist_text_files():
            t = f.read_text(errors="ignore")
            for name in ("BEEHIIV_API_KEY", "IP_SALT", "EXPORT_TOKEN", "Authorization", "api.beehiiv.com"):
                self.assertNotIn(name, t, f)

    def test_no_external_fonts_or_cdn(self):
        allowed = {"https://gc.zgo.at/count.js"}
        for p in D.rglob("*"):
            if p.suffix not in (".html", ".css", ".js"):
                continue
            s = p.read_text()
            self.assertNotRegex(s, r"@import", p)
            self.assertNotRegex(s, r"url\(\s*['\"]?(https?:)?//", p)
            self.assertNotRegex(s, r"(?i)fonts\.(googleapis|gstatic)|cdnjs|jsdelivr|unpkg|typekit|fontawesome", p)
            for tag, attrs in re.findall(r"<(link|script|img|source)\b([^>]*)>", s):
                if tag == "link" and 'rel="canonical"' in attrs:
                    continue
                for url in re.findall(r"(?<![\w-])(?:href|src)=\"([^\"]*)\"", attrs):
                    if url.startswith(("http:", "https:", "//")):
                        self.assertIn(url, allowed, (p, tag, url))

    def test_fonts_self_hosted(self):
        css = (D / "style.css").read_text()
        urls = re.findall(r"url\(\"(/assets/[^\"]+)\"\)", css)
        self.assertGreaterEqual(len(urls), 6)
        for u in urls:
            self.assertTrue((D / u.lstrip("/")).exists(), u)
        for n, who in (("Inter", "Inter Project Authors"), ("SpaceGrotesk", "Space Grotesk Project Authors"), ("IBMPlexMono", "2017 IBM Corp")):
            txt = (D / f"assets/fonts/OFL-{n}.txt").read_text()
            self.assertIn("SIL Open Font License, Version 1.1", txt)
            self.assertIn(who, txt.splitlines()[0])
        self.assertFalse((D / "assets/fonts/OFL.txt").exists())
        self.assertNotIn("IBMPlexSans", "".join(p.read_text() for p in (D / "assets/fonts").glob("*.txt")))
        self.assertNotIn("truetype", css)
        self.assertEqual(sorted(re.findall(r"/assets/fonts/([\w.-]+)\"", css)), sorted(p.name for p in (D / "assets/fonts").glob("*.woff2")))   # no unused font files

    def test_theme_tokens_and_toggle(self):  # brand: two-variable swap; dark default, light by media query and data-theme
        css = (D / "style.css").read_text()
        for tok in ("--cyan: #5FC4D6", "--acc: #616512", "--acc-tint: #8B901A", "--font-head:", "--font-body:", "--font-mono:"):
            self.assertIn(tok, css)
        self.assertIn("Space Grotesk", css)
        self.assertIn("prefers-color-scheme: light", css)
        self.assertIn(":root[data-theme=light]", css)
        self.assertLess(css.index("color-scheme: dark"), css.index("prefers-color-scheme: light"))   # dark is the default
        self.assertIn("data-theme-toggle", page("/"))
        self.assertIn("setAttribute('data-theme'", (D / "app.js").read_text())

    def test_internal_links_resolve(self):
        seen, missing = 0, []
        for p in D.rglob("*"):
            if p.suffix not in (".html", ".css", ".js", ".txt", ".xml"):
                continue
            s = p.read_text()
            refs = re.findall(r'(?:href|src)="(/[^"]*)"', s) + re.findall(r'url\("(/[^"]+)"\)', s)
            refs += [u or "/" for u in re.findall(r"https://agentwebindex\.com(/[^\s<\"]*)", s)]
            for u in refs:
                if u.startswith("//"):
                    continue
                path = u.split("#", 1)[0].split("?", 1)[0]
                f = D / path.lstrip("/")
                if path.endswith("/"):
                    f = f / "index.html"
                seen += 1
                if not f.is_file():
                    missing.append((str(p.relative_to(D)), u))
        self.assertGreater(seen, 50)
        self.assertEqual(missing, [])


class Results(unittest.TestCase):
    def setUp(self):
        self.s = page("/")

    def test_section_order(self):  # AC12
        ids = re.findall(r'<(?:section|footer)\b[^>]*?(?:id="([a-z-]+)"|class="(site-footer)")', self.s)
        order = [a or b for a, b in ids]
        self.assertEqual([x for x in order if x != ""], ["latest-week", "run", "pass-rate", "cost", "apify-retest", "not-tested", "details", "sponsor-newsletter", "site-footer"])
        self.assertTrue(self.s.index('class="hero"') < self.s.index('id="run"'))
        self.assertIn('<aside id="sponsor-banner" class="sponsor"><b>Sponsored</b>', self.s)
        run = self.s[self.s.index('id="run"'):self.s.index('id="pass-rate"')]
        rows = re.findall(r'<div class="row"[^>]*data-provider="([a-z]+)"', run)
        self.assertEqual(rows, ["exa", "tavily", "browserless"])
        subs = re.findall(r'<div class="who"><b>([^<]+)</b>\s*<span>([^<]*)</span>', run)
        self.assertEqual([(a, norm(b)) for a, b in subs], [("Exa", "search · 100 evergreen questions"), ("Tavily", "search · 100 evergreen questions"),
                         ("Browserless", "scrape · 150 URLs; 30 skipped by design under its terms")])

    def test_values_computed_from_latest_json_and_linked(self):  # AC13
        ex, text = expected_numbers(), text_of(self.s)
        for k, val in ex.items():
            self.assertIn(val, text, k)
        run = self.s[self.s.index('id="run"'):self.s.index('id="pass-rate"')]
        pin = PINS["data"]
        for pid in ("exa", "tavily", "browserless"):
            row = re.search(rf'<div class="row"[^>]*data-provider="{pid}">.*?</div></div>', run, re.S).group(0)
            logs = re.findall(r'href="(https://github\.com/hazeydata/agentwebindex/blob/[^"]+)"', row)
            self.assertEqual(len(logs), 1, pid)
            self.assertTrue(logs[0].startswith(f"https://github.com/hazeydata/agentwebindex/blob/{pin}/bench/runs/{LATEST['run_date']}/{pid}/"), logs[0])
            src = PRICING["providers"][pid]["scrape" if pid == "browserless" else "search"]["source_url"]
            self.assertIn(f'href="{src}"', row)

    def test_no_hardcoded_values_in_code_or_templates(self):  # AC13
        literals = ["69%", "40%", "66%", "$11.59", "$17.50", "$1.90", "$7.00", "$8.00", "$1.25"] + list(expected_numbers().values())
        files = [R / "render.py", R / "build.py", R / "prices.py", R / "copydoc.py"] + sorted((R / "src").glob("*.html"))
        for f in files:
            src = f.read_text()
            for lit in literals:
                self.assertFalse(lit in src, f"{lit} hard-coded in {f.name}")

    def test_charts_alt_title_caption(self):  # AC15
        alts, doc = copydoc.alt_texts(), copydoc.load()
        queries = (R / "content/chart-alt.md").read_text()
        for name, sub, sid in (("pass-rate", "Chart 1", "pass-rate"), ("cost-per-success", "Chart 2", "cost")):
            alt = alts[name]
            self.assertIn(f'"{alt}"', queries)
            sec = self.s[self.s.index(f'id="{sid}"'):]
            sec = sec[:sec.index("</section>")]
            labels = re.findall(r'<div class="ch [^"]*" role="img" aria-label="([^"]*)"', sec)   # R9.4
            self.assertEqual(len(labels), 4)
            for lab in labels:
                self.assertEqual(html.unescape(lab), alt)
            fig = sec[sec.index("<figure"):]
            self.assertEqual(text_of(re.search(r"<h3>(.*?)</h3>", fig).group(1)), doc.field("Chart briefs", "Title", sub=sub))
            self.assertNotIn("<figcaption", fig)   # footnotes moved into Notes (addendum 9, CEO R-5)
            notes = self.s[self.s.index('<details id="notes">'):]
            notes = notes[:notes.index("</details>")]
            foot = re.search(rf'<p class="footnote" data-chart="{sid}">(.*?)</p>', notes).group(1)
            if sub == "Chart 2":
                self.assertEqual(text_of(foot), doc.field("Chart briefs", "Caption", sub=sub))
            self.assertIn(f'<h3>', fig)

    def test_chart_variants_and_css(self):  # AC16 / R9.5 (static half; real rendering in browser_check.py)
        for name in ("pass-rate", "cost-per-success"):
            wraps = re.findall(r'<div class="(ch ch-(\d+) ch-(\w+))" role="img"[^>]*data-file="([^"]+)"', self.s)
            mine = [w for w in wraps if w[3].startswith(f"awi-{name}-")]
            self.assertEqual(sorted(w[3] for w in mine), sorted(f"awi-{name}-{w}-{c}.svg" for w in (720, 350) for c in ("light", "dark")))
            for cls, width, scheme, f in mine:
                self.assertEqual(f, f"awi-{name}-{width}-{scheme}.svg")
        self.assertNotIn("<img", self.s[self.s.index('id="chart-pass-rate"'):self.s.index('id="chart-cost"') + 20000].split("</section>")[0])
        css = (D / "style.css").read_text()
        self.assertIn(".ch { display: none;", css)
        self.assertIn("@media (min-width: 768px) { .ch-720.ch-dark { display: block; } }", css)
        self.assertIn("@media (max-width: 767.98px) { .ch-350.ch-dark { display: block; } }", css)
        self.assertIn("@media (prefers-color-scheme: light)", css)
        self.assertIn("max-width: 100%", css[css.index(".ch {"):css.index(".ch {") + 80])

    def test_inlined_svg_is_file_minus_prolog_with_only_ids_renamed(self):  # R9.1
        n = 0
        for f, meta in PINS["charts_sha256"].items():
            raw = (R / "src/charts" / f).read_text()
            self.assertEqual(hashlib.sha256((R / "src/charts" / f).read_bytes()).hexdigest(), meta["sha256"])
            name, width, scheme = f[4:-4].rsplit("-", 2)
            pre = render.id_prefix(name, int(width), scheme)
            m = re.search(r'<div class="ch ch-%s ch-%s" role="img" aria-label="[^"]*" data-file="%s" data-prefix="%s">(<svg.*?</svg>\s*)</div>' % (width, scheme, re.escape(f), re.escape(pre)), self.s, re.S)
            self.assertIsNotNone(m, f)
            body = raw[raw.index("<svg"):]
            self.assertTrue(raw[:raw.index("<svg")].startswith("<?xml"))
            self.assertNotIn("<svg", raw[:raw.index("<svg")])
            self.assertEqual(render.unprefix_ids(m.group(1), pre), body, f)   # only ids/refs differ ...
            self.assertEqual(re.sub(r'(\bid="|href="#|url\(#)[^"\)]*', "", m.group(1)), re.sub(r'(\bid="|href="#|url\(#)[^"\)]*', "", body))   # ... nothing else
            n += 1
        self.assertEqual(n, 12)   # 8 ranking SVGs + 4 W49 pass-rate SVGs

    def test_no_duplicate_ids_on_any_page_and_build_fails_on_one(self):  # R9.3
        for p in PAGES:
            ids = re.findall(r'\bid="([^"]*)"', page(p))
            self.assertEqual(len(ids), len(set(ids)), (p, sorted({i for i in ids if ids.count(i) > 1})))
        self.assertGreaterEqual(page("/").count("<svg"), 8)
        with tempfile.TemporaryDirectory(prefix="awi-dup.") as t:
            w = Path(t) / "w"
            copy_repo(w)
            r = w / "render.py"
            r.write_text(r.read_text().replace('return f"{name}-{width}-{scheme}--"', 'return f"{name}--"'))   # rename that collides
            b = build_in(w)
            self.assertNotEqual(b.returncode, 0)
            self.assertIn("duplicate id attributes", b.stderr)

    def test_fonts_cover_chart_text_and_page(self):  # R9.2 (static half; browser_check proves the rendered font)
        css = (D / "style.css").read_text()
        faces = set(re.findall(r'@font-face \{ font-family: "([^"]+)"; font-style: normal; font-weight: (\d+);[^}]*url\("/assets/fonts/[^"]+\.woff2"\)', css))
        svgs = "".join((R / "src/charts" / f).read_text() for f in PINS["charts_sha256"])
        for fam in set(re.findall(r"font-family: '([^']+)'", svgs)):
            self.assertTrue(any(f == fam for f, _ in faces), fam)
        self.assertIn(("Inter", "400"), faces)
        self.assertFalse(list((D / "assets").rglob("*.ttf")))

    def test_charts_stacked_in_one_column_markup(self):  # AC17 (static half)
        self.assertLess(self.s.index('id="chart-pass-rate"'), self.s.index('id="chart-cost"'))
        css = (D / "style.css").read_text()
        self.assertNotRegex(css[css.index(".chart {"):css.index("/* details */")], r"float|grid-template-columns|display: flex")

    def test_earlier_runs_details(self):  # AC18
        dom = Dom(self.s)
        er = [d for d in dom.details if d["id"] == "earlier-runs"][0]
        self.assertFalse(er["open"])
        self.assertTrue(all(not d["open"] for d in dom.details))
        doc = copydoc.load()
        self.assertEqual(norm(er["summary"]), doc.field("Earlier runs", "Summary line"))
        body = self.s[self.s.index('id="earlier-runs"'):]
        body = text_of(body[:body.index("</details>")])
        for kind, t in doc.blocks("Earlier runs"):
            if kind in ("li", "h3") or t.startswith("**Week"):
                self.assertIn(strip_md(t), body, t)
        self.assertEqual(len(re.findall(r"<li>", self.s[self.s.index('id="earlier-runs"'):self.s.index('id="every-row"')])), 8)

    def test_index_forbidden_words(self):  # AC19
        for w in ("p50", "latency", "ms</", "freshness"):
            self.assertNotIn(w, self.s.lower(), w)

    def test_every_row_table_has_all_rows_without_latency(self):
        t = self.s[self.s.index('id="every-row"'):]
        t = t[:t.index("</details>")]
        want = sum(len([r for r in rows if not r.get("mock")]) for rows in LATEST["tables"].values())
        self.assertEqual(t.count('<th scope="row"'), want)
        self.assertNotRegex(t, r"(?i)p50|latency")


class OtherPages(unittest.TestCase):
    def test_prices_rows_dates_and_links(self):  # AC20
        s = page("/prices/")
        rows = re.findall(r'<div class="row price-row".*?</div></div>', s, re.S)
        want = P.price_rows(PRICING, LATEST, PROVIDERS)
        self.assertEqual(len(rows), len(want))
        for r, w in zip(rows, want):
            t = text_of(r)
            self.assertIn(f"{w['name']} {w['category']}", t)
            self.assertIn(w["price_display"], t)
            self.assertIn(f"Last checked {w['checked_at']} · pricing page", t)
            self.assertIn(f'<a href="{html.escape(w["source_url"])}">pricing page</a>', r)
            self.assertEqual(w["checked_at"], P.priced_tier_checked_at(PRICING, w["provider"], w["category"]))
        self.assertEqual(len(re.findall(r"\bimg\b|<svg|<canvas", s[s.index("<main"):s.index("<footer")])), 0)   # no chart

    def test_no_cheapest_tier_100k_claim_anywhere(self):  # R7: nothing in dist/ (any file type) makes the 'cheapest tier covering 100k/month' claim
        pat = re.compile(r"cheapest\s+tier|100\s*k\s*(?:/|per|a)\s*mo(?:nth)?|100,?000\s*(?:/|per|a)\s*mo(?:nth)?|100\s*k\s*(?:requests|calls|credits)?\s*(?:/|per|a)\s*mo(?:nth)?", re.I)
        files = [p for p in D.rglob("*") if p.is_file()]
        self.assertGreater(len(files), 50)
        hits = [(str(p.relative_to(D)), m.group(0)) for p in files for m in pat.finditer(p.read_bytes().decode("utf-8", "ignore"))]
        self.assertEqual(hits, [])
        for ok in ("Cheapest tier covering 100K/month", "cheapest  tier", "100,000/month", "100k per month", "100000 / month"):
            self.assertTrue(pat.search(ok), ok)   # the pattern itself catches the variants

    def test_prices_shows_only_tavily_entry_tier(self):  # R6/R7: Bootstrap/Startup/Growth and the volume (Project) tier are not on the page
        tiers = PRICING["providers"]["tavily"]["search"]["tiers"]
        row = text_of(re.search(r'<div class="row price-row"[^>]*data-provider="tavily">.*?</div></div>', page("/prices/"), re.S).group(0))
        self.assertIn(tiers["entry"]["name"], row)
        self.assertIn(f"${tiers['entry']['usd_per_credit']} per credit", row)
        for word in ("Bootstrap", "Startup", "Growth", "Project", "volume", "slider", str(tiers["volume"]["usd_per_credit"]), "$30"):
            self.assertNotIn(word, row, word)
            self.assertNotIn(word, text_of(page("/prices/")), word)

    def test_no_daily_anywhere(self):  # AC20
        self.assertEqual([str(p.relative_to(D)) for p in dist_text_files() if re.search(r"(?i)daily", p.read_text(errors="ignore"))], [])
        for f in ("render.py", "build.py", "src/style.css", "src/app.js"):
            self.assertNotRegex((R / f).read_text(), r"(?i)daily")

    def test_also_priced_line_names_all_eleven_none_has_a_row(self):  # AC21; Lucille 2: 5 priced / 11 also-priced / 16 total; held provider excluded (AC-4)
        s = page("/prices/")
        line = text_of(re.search(r'<p class="lcopy" id="also-priced">(.*?)</p>', s, re.S).group(1))
        self.assertEqual(s.count('id="also-priced"'), 1)
        want = ("Priced, not yet in the evergreen rankings: Brave Search API, Bright Data Web Unlocker, Browserbase, "
                "Firecrawl, Hyperbrowser, Jina Reader, Linkup, Parallel, ScrapingBee, Serper, Steel.")
        self.assertEqual(line, want)   # exact 11-name rendered line; held name absent
        self.assertIsNone(re.compile(("context" + r"\.?" + "dev"), re.I).search(line))
        un = P.untested_providers(PRICING, LATEST, PROVIDERS)
        self.assertEqual(un, ["Brave Search API", "Bright Data Web Unlocker", "Browserbase", "Firecrawl",
                              "Hyperbrowser", "Jina Reader", "Linkup", "Parallel", "ScrapingBee", "Serper", "Steel"])
        self.assertEqual(len(un), 11)
        priced = P.price_rows(PRICING, LATEST, PROVIDERS)
        self.assertEqual(len(priced), 5)
        self.assertEqual(len(priced) + len(un), 16)
        listed = {n.strip() for n in line.split(": ", 1)[1].rstrip(".").split(", ")}
        self.assertEqual(listed, set(un))
        rows = text_of("".join(re.findall(r'<div class="row price-row".*?</div></div>', s, re.S)))
        for n in un:
            self.assertNotIn(n, rows)

    def test_methodology_latency_uses_fmt_ms(self):  # AC22
        s = text_of(page("/methodology/"))
        rows = {(r["provider"], c): r for c, rr in LATEST["tables"].items() for r in rr if r["run_date"] == LATEST["run_date"]}
        for (pid, cat) in (("exa", "search"), ("tavily", "search"), ("browserless", "scrape")):
            self.assertRegex(s, re.escape(f"{NAMES[pid]} {cat} {P.fmt_ms(rows[(pid, cat)]['p50_latency_ms']['v'])}") + r"[,.]")
        self.assertIn("Freshness: not measured yet", s)   # the single copy line; no chart, table or id
        self.assertIn("Latency (p50)", s)

    def test_pro_waitlist_and_freshness_blocks_gone(self):  # AC23
        for p in dist_text_files(skip_data=True):
            new_page = p.relative_to(D).parts[0] in ("providers", "weeks")
            self.assertNotRegex(p.read_text(errors="ignore"), r"(?i)AWI Pro|\$29(?!\.\d)|29/mo|29/month|waitlist" if new_page else r"(?i)AWI Pro|\$29|29/mo|29/month|waitlist", p)
        for p in PAGES:
            self.assertNotIn('id="freshness"', page(p))
        self.assertNotRegex((R / "render.py").read_text(), r"(?i)def freshness|id=\"freshness\"")

    def test_tell_us_page(self):  # AC24
        s = page("/tell-us/")
        self.assertIn('href="https://github.com/hazeydata/agentwebindex-site/issues"', s)
        self.assertIn('href="mailto:fred@hazeydata.ai"', s)
        self.assertIn("<loc>https://agentwebindex.com/tell-us/</loc>", (D / "sitemap.xml").read_text())
        self.assertIn("Allow: /tell-us/", (D / "robots.txt").read_text())
        self.assertEqual(Dom(s).h1, ["Tell us"])

    def test_disclosures_and_sponsors_structure(self):  # AC25
        for p in PAGES:
            s = page(p)
            self.assertNotRegex(s, r"\b(?:DISC|SPON)-[A-Z]+\b")
            self.assertNotIn("**", s)
            self.assertNotRegex(text_of(s), r"\b(?:Kicker|Title|Intro):")
        d = text_of(page("/disclosures/"))
        for h in ("Current and past sponsors", "Affiliate relationships", "Free credits received", "Who pays for testing", "Corrections changelog"):
            self.assertIn(h, page("/disclosures/"))
        self.assertIn("No corrections yet. If we get one wrong, we'll fix it and log it here.", d)
        self.assertEqual(Dom(page("/sponsors/")).h1, ["Sponsors"])
        self.assertEqual(Dom(page("/disclosures/")).h1, ["Disclosures"])

    def test_data_page_file_list(self):
        s = page("/data/")
        for u in ("/data/benchmarks/latest.json", "/data/benchmarks/latest.csv", "/data/prices.json", "/data/prices.csv", "/data/prices/index.json", "/data/LICENSE"):
            self.assertIn(f'href="{u}"', s)
        self.assertIn("prices/&lt;provider&gt;.json", s)


class CopyAndGreps(unittest.TestCase):
    def test_copy_diff_verbatim(self):  # AC28
        strings = copy_strings()
        self.assertGreater(sum(len(v) for v in strings.values()), 60)
        self.assertEqual(set(strings), set(PAGES))
        for pg, items in strings.items():
            text = text_of(page(pg))
            for s in items:
                self.assertIn(norm(s), text, f"{pg}: {s[:70]}")
        # copy.md has not been edited: the verbatim target is the pinned file
        self.assertEqual(hashlib.sha256((R / "content/copy.md").read_bytes()).hexdigest(), PINS["copy_sha256"])
        alts = copydoc.alt_texts()
        for key in ("pass-rate", "cost-per-success"):
            self.assertIn(f"Alt text:** {alts[key]}", (R / "content/copy.md").read_text())   # chart-alt.md alt == copy.md alt

    def test_no_fact_cleared_text(self):  # AC29
        self.assertEqual([p.name for p in dist_text_files() if "(fact-cleared" in p.read_text(errors="ignore")], [])

    def test_no_draft_or_pending_case_sensitive(self):  # AC30
        hits = [(p.name, w) for p in dist_text_files() for w in ("DRAFT", "PENDING") if w in p.read_text(errors="ignore")]
        self.assertEqual(hits, [])

    def test_no_absolute_local_paths_in_repo_files(self):
        bad = []
        for f in R.rglob("*"):
            if f.is_file() and ".git" not in f.parts and "dist" not in f.parts and "__pycache__" not in f.parts and f.suffix in (".py", ".md", ".sh", ".js", ".json", ".html", ".css", ".txt", ".yaml") and f.parts[len(R.parts)] != "data":
                s = f.read_text(errors="ignore")
                if f.name == "SOURCE":
                    continue
                if re.search("/work" + "space|/home/" + "box", s):
                    bad.append(str(f.relative_to(R)))
        self.assertEqual(bad, [], "local absolute paths in committed files")

    def test_no_pack_sample_values(self):
        vals = json.loads((R / "tests/pack_sample_values.json").read_text())["values"]
        self.assertGreater(len(vals), 100)
        hits = [(v, str(p.relative_to(D))) for p in dist_text_files() for v in vals if v in p.read_text(errors="ignore")]
        self.assertEqual(hits, [])


class AgentSurfaces(unittest.TestCase):
    def test_agent_surfaces_unchanged(self):  # AC26
        base = json.loads((R / "tests/agent_surface_baseline.json").read_text())
        # invariants that hold for any data pin: the vendored data is served as-is
        skip = {"cache", "_upstream"}
        for p in (R / "data").rglob("*"):
            rel = p.relative_to(R / "data")
            if p.is_file() and not (set(rel.parts) & skip) and rel.as_posix() != "benchmarks/latest.json" and rel.parts[:2] != ("benchmarks", "staged"):
                self.assertEqual((D / "data" / rel).read_bytes(), p.read_bytes(), rel.as_posix())
        # data/benchmarks/staged/ (W47 latest-2026-47.json) carries internal exclusion notes and is not published (build.py skips it)
        self.assertFalse((D / "data/benchmarks/staged").exists())
        pub = json.loads((D / "data/benchmarks/latest.json").read_text())
        self.assertEqual({k: v for k, v in pub.items() if k != "exclusions"}, {k: v for k, v in LATEST.items() if k != "exclusions"})
        self.assertEqual(pub["exclusions"], [{k: x[k] for k in EXCL_PUBLIC if k in x} for x in LATEST["exclusions"]])
        llms = (D / "llms.txt").read_text()
        self.assertIn("Machine-readable data: /data/benchmarks/latest.json, /data/benchmarks/latest.csv (CC BY 4.0), /data/prices.json, /data/prices.csv, /data/prices/<provider>.json\n", llms)
        self.assertTrue(llms.splitlines()[2].endswith("/newsletter/, /tell-us/"))   # only addition: the new page (AWI-SITE-PROVIDER-PAGES-001 appends two lines after these three)
        rows = list(csv.reader((D / "data/benchmarks/latest.csv").read_text().splitlines()))
        self.assertEqual(len(rows) - 1, sum(len(v) for v in LATEST["tables"].values()))
        for p in (D / "data").rglob("*.json"):
            json.loads(p.read_text())
        # byte comparison with what main (60a8f4b) built from the same data, while the data pin is the one it was built from
        if base["data_sha"] == PINS["data"]:
            for rel, sha in base["files"].items():
                if rel == "data/index.html":   # the Data page itself (redesigned), not an agent surface
                    continue
                self.assertEqual(hashlib.sha256((D / rel).read_bytes()).hexdigest(), sha, rel)
            self.assertEqual(hashlib.sha256(llms.replace(", /tell-us/\n", "\n").encode()).hexdigest(), base["llms_txt_sha256"])

    def test_urls_preserved(self):
        old = (R / "tests/urls_baseline.txt").read_text().split()
        self.assertEqual([u for u in old if not (D / u.lstrip("/")).is_file()], [])

    def test_no_internal_exclusion_fields(self):
        """Only allowlisted exclusion fields reach any built output; internal notes (ToS "note") never do."""
        public = set(EXCL_PUBLIC)
        internal = [x[k] for x in LATEST["exclusions"] for k in x if k not in public and isinstance(x[k], str)]
        self.assertTrue(internal, "fixture lost its internal note; this test would be hollow")
        needles = ["needs legal review", "treated as forbidden"] + internal + [html.escape(t) for t in internal]
        files = [f for f in D.rglob("*") if f.is_file() and f.suffix in (".html", ".txt", ".json", ".csv", ".xml")]
        self.assertTrue(any(f.name == "llms.txt" for f in files))
        for f in files:
            t = f.read_text()
            for n in needles:
                self.assertNotIn(n, t, f"{n!r} leaked into {f.relative_to(D)}")

    def test_unknown_exclusion_key_never_published(self):
        """Allowlist, not denylist: an unknown internal key added to a tmp copy of the data never reaches dist."""
        marker = "AWI-INTERNAL-MARKER-q7zk"
        with tempfile.TemporaryDirectory(prefix="awi-excl.") as t:
            w = Path(t) / "w"
            copy_repo(w)
            p = w / "data/benchmarks/latest.json"
            d = json.loads(p.read_text())
            d["exclusions"][0]["internal_x"] = marker
            p.write_text(json.dumps(d, indent=1))
            b = build_in(w)
            self.assertEqual(b.returncode, 0, b.stderr[-300:])
            for f in (w / "dist").rglob("*"):
                if f.is_file() and f.suffix in (".html", ".txt", ".json", ".csv", ".xml"):
                    t2 = f.read_text()
                    self.assertNotIn(marker, t2, f"marker leaked into {f.name}")
                    self.assertNotIn("internal_x", t2, f"key leaked into {f.name}")



def repo_files():
    """Tracked files (git ls-files); in a canary's temp copy without .git, every file outside .git/ and dist/."""
    r = subprocess.run(["git", "ls-files", "-z"], cwd=R, capture_output=True)
    if r.returncode == 0 and r.stdout:
        out = [R / t for t in r.stdout.decode().split("\0") if t]
    else:
        out = [f for f in R.rglob("*") if f.is_file() and not {".git", "dist", "__pycache__"} & set(f.relative_to(R).parts)]
    assert len(out) > 20, len(out)
    return [f for f in out if f.is_file()]


class Polish(unittest.TestCase):
    """AWI-PAGE-POLISH-001 guards: numbers, ranking, row count, banned names, repeated claims, CTA label, chart titles, Methodology grid."""
    NUM = re.compile(r"\$?\d[\d,]*(?:\.\d+)?%?")
    CLAIM_TAVILY = "Tavily passed 69% of our 100 evergreen checks, Exa 40%; Browserless passed 66% of 120 scrape checks"

    def test_no_number_added_or_changed(self):
        base = json.loads((R / "tests/numbers_baseline.json").read_text())["pages"]
        for p in BASE_PAGES:
            body = re.sub(r'<section id="latest-week">.*?</section>', " ", page(p), flags=re.S)   # week-45 numbers: traced cell by cell by tools/trace_w45.py (W45Results)
            now = set(self.NUM.findall(text_of(re.sub(r"<svg\b.*?</svg>", " ", body, flags=re.S))))   # chart SVGs: pinned by sha256
            self.assertEqual(sorted(now - set(base[p])), [], p)
        home = text_of(page("/"))
        for k, val in expected_numbers().items():
            self.assertIn(val, home, k)

    def test_results_rows_match_pinned_data_unranked(self):  # AC-2 (spec R-9) / AC-3
        """Rows = every non-mock, attempted row of latest.json's run_date at the data pin, grouped by table (search, scrape, browser) and by
        provider name inside a table; that list and its order must equal main's build at the same pin. No ranking words, badges or sorting by score."""
        base = json.loads((R / "tests/results_rows_baseline.json").read_text())
        self.assertEqual(base["data"], "c352ff12d4dbc691b4ff0fd10d7c52550752768d")   # baseline generated at c352ff12; latest.json is byte-identical at the 7fdefab3 pin (sha pinned in W43GradingNote)
        L = json.loads((D / "data/benchmarks/latest.json").read_text())
        names = {p["id"]: p.get("name", p["id"]) for p in json.loads((R / "data/_upstream/providers.json").read_text()).get("providers", [])} \
            if (R / "data/_upstream/providers.json").exists() else {}
        want = []
        for cat in ("search", "scrape", "browser"):
            rows = [r for r in L.get("tables", {}).get(cat, []) if r.get("run_date") == L["run_date"] and not r.get("mock")
                    and (r.get("attempted") or {}).get("v") is not None]
            want += [r["provider"] for r in sorted(rows, key=lambda r: names.get(r["provider"], r["provider"]))]
        s = page("/")
        run = s[s.index('id="run"'):]
        run = run[:run.index("</section>")]
        got = re.findall(r'<div class="row" role="listitem" data-provider="([^"]+)"', run)
        self.assertEqual(got, want)
        self.assertEqual(got, base["rows"])
        self.assertEqual(len(got), 3)   # what 7fdefab3 produces; update with the baseline if the pin moves
        # Full "Every row" table: every non-mock attempted row in latest.json (all run dates), in latest.json order per table.
        want_t = []
        for cat in ("search", "scrape", "browser"):
            for r in L.get("tables", {}).get(cat, []):
                if not r.get("mock") and (r.get("attempted") or {}).get("v") is not None:
                    want_t.append([names.get(r["provider"], r["provider"]), cat, r["set"], r.get("run_date") or ""])
        t = s[s.index('id="every-row"'):]
        t = t[:t.index("</table>")]
        got_t = [[text_of(x) for x in tr] for tr in re.findall(
            r'<tr><th scope="row"[^>]*>(.*?)</th><td[^>]*>(.*?)</td><td[^>]*>(.*?)</td><td[^>]*>(.*?)</td>', t)]
        self.assertEqual(got_t, want_t)
        self.assertEqual(got_t, base["table"])
        self.assertEqual((len(got_t), len({r[0] for r in got_t}), sum(r[0] == "Apify" for r in got_t)), (18, 5, 2))   # R-9 at 7fdefab3
        for p in PAGES:
            # the W49 chart's own text may say "not a ranking: no winner this week" (a negation, pinned by sha256), so it is cut out of this check
            # likewise the W49 Story ("no winner", "a tie, not a ranking"): a negation, final copy, checked word for word against copy.md in test_coverage_failed_rows_and_holds
            self.assertNotRegex(text_of(re.sub(r'<p class="lcopy" data-copy="story">.*?</p>', " ", re.sub(r'<figure class="chart" id="chart-week49-pass-rate">.*?</figure>', " ", page(p), flags=re.S), flags=re.S)), r"(?i)\b(rank(ed|ing)?|winner|best|top pick|#1|1st place|leader)\b", p)
        self.assertNotRegex(run, r'(?i)class="[^"]*\b(badge|rank|winner|highlight)\b')
        self.assertNotRegex((R / "render.py").read_text().split("def run_rows")[1].split("\ndef ")[0], r"success_rate|cost")

    def test_cyan_only_charts_and_focus(self):  # AC-15: --cyan appears only in focus styles (charts carry their own colours)
        css = re.sub(r"/\*.*?\*/", "", (D / "style.css").read_text(), flags=re.S)
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if "var(--cyan)" in body:
                self.assertRegex(sel.strip(), r"^[^,]*:focus(-visible)?(\s*,\s*[^,]*:focus(-visible)?)*$", sel)

    def test_prose_max_width_68ch(self):  # AC-20: no body-text rule below or above 68ch (the 40ch headline and 45ch chart h3 are headings)
        css = re.sub(r"/\*.*?\*/", "", (D / "style.css").read_text(), flags=re.S)
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            for m in re.findall(r"max-width:\s*(\d+)ch", body):
                if m != "68":
                    self.assertRegex(sel.strip(), r"^\.(headline|chart h3)$", (sel, m))

    def test_no_raw_hex_in_button_rules(self):  # AC-15 (Tobias): buttons take colours from tokens only
        css = (D / "style.css").read_text()
        rules = re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S))
        btn = [(sel.strip(), body) for sel, body in rules if re.search(r"\.btn\b|\bbutton\b|cta-btn", sel)]
        self.assertTrue(btn)
        for sel, body in btn:
            self.assertNotRegex(body, r"#[0-9a-fA-F]{3,8}\b", sel)
            self.assertNotRegex(body, r"\b(rgb|hsl)a?\(", sel)
        self.assertRegex(re.search(r"\.btn \{([^}]*)\}", css).group(1), r"color: var\(--on-acc\)")
        roots = [body for sel, body in rules if "--on-cyan:" in body]
        self.assertGreaterEqual(len(roots), 2)   # dark :root plus the light blocks
        for body in roots:
            self.assertIn("--on-acc: #FFFFFF;", body)

    # Pattern is assembled from parts so this file itself never contains the name: AC-4 requires
    # the repo-wide case-insensitive grep for the held provider name (dotted or not) to return nothing, guard included.
    # Keenable is no longer banned (Lucille 2 ruling, Nov 2 2026): "AC-4 predates Fred's Oct 26 publish approval for Keenable."
    BANNED = re.compile(("context" + r"\.?" + "dev").encode(), re.I)
    AC4_KEENABLE_REASON = "AC-4 predates Fred's Oct 26 publish approval for Keenable."

    def banned_hits(self, files, root=R):
        return sorted({str(f.relative_to(root)) for f in files if f.is_file() and self.BANNED.search(f.read_bytes())})

    def test_banned_names_absent(self):  # AC-4 (held provider only): every tracked file AND every dist/ file must be clean
        files = repo_files() + [f for f in D.rglob("*") if f.is_file()]
        # data/_upstream is pin-vendored product bytes (build does NOT publish it). All other tracked paths and ALL of dist/ must have zero hits.
        hits = [h for h in self.banned_hits(files) if not h.startswith("data/_upstream/")]
        self.assertEqual(hits, [])

    def test_ac4_lifted_for_keenable_only(self):  # Lucille 2 ruling, Nov 2 2026: AC-4 predates Fred's Oct 26 publish approval for Keenable.
        self.assertIn("Fred's Oct 26 publish approval for Keenable", self.AC4_KEENABLE_REASON)
        self.assertFalse(self.BANNED.search(b"Keenable: not run this week"))
        with tempfile.TemporaryDirectory() as d:
            for i, txt in enumerate(("context" + "dev", "Context" + ".dev results", "CONTEXT" + "DEV")):   # mutant: the held name mentioned
                f = Path(d) / f"m{i}.html"; f.write_text(f"<p>{txt}</p>")
                self.assertEqual(self.banned_hits([f], Path(d)), [f.name], txt)

    def test_each_claim_once(self):
        site = " ".join(text_of(page(p)) for p in PAGES)
        self.assertEqual(site.count(self.CLAIM_TAVILY + "."), 1)          # the #run line; the chart h3 carries it as a title (no period)
        self.assertEqual(text_of(page("/")).count(self.CLAIM_TAVILY), 2)   # sentence + chart h3, nothing else
        self.assertEqual(text_of(page("/disclosures/")).count("No provider pays us"), 1)
        for p in PAGES:
            if p != "/disclosures/":
                self.assertNotIn("No provider pays us", text_of(page(p)), p)

    def test_cta_label_same_on_every_page(self):
        want = copydoc.load().field("CTA boxes", "Button")
        self.assertEqual(want, "Get the results by email")
        for p in BASE_PAGES:
            s = page(p)
            labels = [text_of(x) for x in re.findall(r'<a class="btn cta-btn"[^>]*>(.*?)</a>', s)]
            self.assertTrue(set(labels) <= {want}, (p, labels))
            if p not in ("/newsletter/", "/"):   # Newsletter and Results carry the signup form itself (AWI-SIGNUP-FORM-001)
                self.assertGreaterEqual(len(labels), 1, p)
        retired = "Get price " + "updates by email"   # AC-29: retired label; assembled so the repo-wide grep stays clean
        self.assertEqual([str(f.relative_to(R)) for f in repo_files() if retired.lower().encode() in f.read_bytes().lower()], [])
        for f in D.rglob("*.html"):
            self.assertNotIn(retired.lower(), f.read_text().lower(), f)

    def test_chart_h3_equals_svg_aria_label(self):
        s = page("/")
        for sid in ("pass-rate", "cost"):
            fig = s[s.index(f'id="chart-{sid}"'):]
            fig = fig[:fig.index("</figure>")]
            h3 = text_of(re.search(r"<h3>(.*?)</h3>", fig).group(1))
            labels = [html.unescape(x) for x in re.findall(r'<svg role="img" aria-label="([^"]*)"', fig)]
            self.assertEqual(len(labels), 4, sid)
            for lab in labels:
                self.assertEqual(lab, h3, sid)
                self.assertFalse(lab.endswith("."), sid)

    def test_methodology_steps_grid(self):  # P0: a bare text node in .steps li became its own grid item in the 48px number column
        s = page("/methodology/")
        steps = re.findall(r'<li id="m-[^"]+">(.*?)</li>', s[s.index('<ol class="steps">'):s.index("</ol>")], re.S)
        self.assertEqual(len(steps), 9)  # 8 + AWI-ISSUE-60 'Grading change' note
        for li in steps:
            self.assertRegex(li, r"^<h2>.*?</h2>\s*<p>.*</p>$")   # only element children: h2 then p
        css = (D / "style.css").read_text()
        self.assertIn("grid-template-columns: 56px minmax(0, 68ch)", css)
        self.assertIn(".steps li > * { grid-column: 2; }", css)

    def test_hero_button_target(self):  # AC-8, updated by AWI-SIGNUP-FORM-001: Results' hero holds the form itself; other hero buttons go to /newsletter/
        for p in PAGES:
            heroes = re.findall(r'<aside class="cta cta-hero"[^>]*>(.*?)</aside>', page(p), re.S)
            for h in heroes:
                for href in re.findall(r'<a class="btn cta-btn" href="([^"]+)"', h):
                    self.assertEqual(href, "/newsletter/", p)
        s = page("/")
        self.assertIn('<aside class="cta cta-hero cta-form" id="signup-top" aria-label="Newsletter">', s)
        self.assertIn('id="signup-end"', s)

    def test_hero_lead_ins_from_copy_cuts(self):  # AC-29 / AC-40 / AC-28
        self.assertRegex(PINS["copy_cuts_sha256"], r"^[0-9a-f]{64}$")   # copy-cuts.md is recorded, not vendored (see pins.json copy_cuts)
        want = {"/data/": "The raw results behind these pages. Grab them and check our work.",
                "/disclosures/": "Spot something off? Tell us.", "/prices/": "Want the next run?"}
        for p, lead in want.items():
            card = re.findall(r'<aside class="cta cta-hero[^"]*"[^>]*>(.*?)</aside>', page(p), re.S)
            self.assertEqual(len(card), 1, p)
            leads = re.findall(r'<p class="cta-lead">(.*?)</p>', card[0])
            self.assertEqual([text_of(x) for x in leads], [lead], p)
        self.assertIn("Download latest.json", page("/data/").split('class="cta cta-hero')[1].split("</aside>")[0])
        self.assertIn("Open an issue", page("/disclosures/").split('class="cta cta-hero')[1].split("</aside>")[0])
        doc = copydoc.load()
        for k in ("Results top", "Results end", "Prices top", "Prices end", "Methodology top", "Methodology end", "Data top", "Data end",
                  "Disclosures top", "Disclosures end", "Newsletter box", "Sponsors top", "Sponsors end", "Tell us end", "Button"):
            self.assertTrue(doc.field("CTA boxes", k), k)

    def test_chart_source_line_names_data_pin(self):  # AC-10: Her?'s source line must name the pinned data sha, not a stale one
        RANKING_PIN = "7fdefab3c4ef141bf38e7b150a0d854c9aa479cb"   # the 8 Oct 23 ranking SVGs read latest.json, byte-identical since 7fdefab3 (sha pinned in W43GradingNote)
        for f in sorted((R / "src/charts").glob("*.svg")):
            s = re.sub(r"\s+", " ", re.sub(r"</?(?:tspan|text)[^>]*>", "", f.read_text()))   # the 350px source line wraps across tspans
            w49 = "week49" in f.name   # W49 SVGs cite the staged file by the sha256 of the byte-identical regrade file (= staged/latest-2026-49.json)
            if w49:
                found = re.findall(r"staged/latest-2026-49\.json \(sha256 ([0-9a-f]{8})…\)", s)
                self.assertEqual(len(found), 1, f.name)
                self.assertTrue(hashlib.sha256((R / "content/w45-tables-regrade.json").read_bytes()).hexdigest().startswith(found[0]), f.name)
                self.assertTrue(hashlib.sha256((R / "data/benchmarks/staged/latest-2026-49.json").read_bytes()).hexdigest().startswith(found[0]), f.name)
                self.assertEqual(re.findall(r"@ ([0-9a-f]{7,40})\b", s), [], f.name)
                continue
            shas = re.findall(r"latest\.json @ ([0-9a-f]{7,40})", s)
            self.assertEqual(len(shas), 1, f.name)
            want = RANKING_PIN
            self.assertTrue(want.startswith(shas[0]), (f.name, shas[0]))
            for other in re.findall(r"@ ([0-9a-f]{7,40})\b", s):
                self.assertTrue(want.startswith(other), (f.name, other))

    def test_notes_hold_footnotes(self):  # AC-22: footnotes + Not tested in one Notes <details>, none outside
        s = page("/")
        notes = s[s.index('<details id="notes">'):]
        notes = notes[:notes.index("</details>")]
        self.assertIn("<summary>Notes</summary>", notes)
        self.assertEqual(len(re.findall(r'class="footnote"', notes)), 2)
        self.assertIn("<h3>Not tested</h3>", notes)
        self.assertEqual(s.count('class="footnote"'), 2)
        self.assertNotIn("<figcaption", s)
        outside = text_of(s.replace(notes, ""))   # AC-22: zero caption paragraphs outside Notes
        for foot in re.findall(r'<p class="footnote"[^>]*>(.*?)</p>', notes):
            self.assertNotIn(text_of(foot), outside)

class W43GradingNote(unittest.TestCase):
    """AWI-W43-REVIEW-NOTE: the grading note renders, and no number moved versus main 4d56dfd."""
    NOTE = "We never edit the raw run logs. Each row keeps its original pass mark, and the published count re-grades that row's stored top-10 results under our current URL rules, so recounting the raw pass marks can give a different number."
    MAIN_LATEST_SHA256 = "b88e52aaf6a80e6736e1c7e57c073bc0936e18a1d66d37e37b44505635b3b4e4"  # data/benchmarks/latest.json at 7fdefab3 (unchanged since c352ff12)
    MAIN_ROWS_SHA256 = "6ed90c6efa3bf719791f3d2c0107d34be8e23c9ea12e99f6d8f5acea1c03e87f"  # tests/results_rows_baseline.json after regen at 7fdefab3 (unchanged since c352ff12)

    def test_grading_note_renders_on_methodology(self):
        txt = norm(html.unescape(page("/methodology/")))
        self.assertIn(self.NOTE, txt)
        self.assertIn("**Grading.** Search re-graded with grader canon-2026-10-20. Scrape and browser scored straight from the run log. " + self.NOTE,
                      (R / "content/copy.md").read_text())

    def test_table_data_unchanged_vs_main(self):
        self.assertEqual(hashlib.sha256((R / "data/benchmarks/latest.json").read_bytes()).hexdigest(), self.MAIN_LATEST_SHA256)
        self.assertEqual(hashlib.sha256((R / "tests/results_rows_baseline.json").read_bytes()).hexdigest(), self.MAIN_ROWS_SHA256)
        pub = json.loads((D / "data/benchmarks/latest.json").read_text())
        self.assertEqual(pub["tables"], LATEST["tables"])

class ApifyRetest(unittest.TestCase):
    """AWI Apify retest (preliminary): section placement, copy numbers vs the pinned retest JSON, chart bytes and alt text, fairness wording."""
    META = json.loads((R / "content/retest-apify-2026-10-26.json").read_text())
    PARA = "Apify suggested a fairer setup, so on Oct 26 we reran their tools on that week's 21 news items. Their RAG Web Browser search got a longer timeout (240 seconds per request), and we added their Web Fetch tool for reading pages. In one run, Web Fetch passed 19 of 21 and RAG search passed 16 of 21, with no timeouts. That set is short, below our usual minimum of 25 items, so treat these numbers as preliminary. Thanks to Apify for the nudge. My bots and I run this benchmark, and feedback like this makes it better."
    CAPTION = "Preliminary: one run per setup on a short 21-item set. No earlier Apify run used these items, so there is no before-and-after comparison."
    ALT = "Bar chart, preliminary: on 21 AgentWebIndex news items, apify/web-fetch passed 19 and apify/rag-web-browser, with a 240-second timeout, passed 16, with 0 timeouts. One run per setup on a short set."

    def setUp(self):
        self.s = page("/")
        self.sec = self.s[self.s.index('id="apify-retest"'):]
        self.sec = self.sec[:self.sec.index("</section>")]

    def test_section_after_weekly_results_before_notes_and_details(self):
        self.assertLess(self.s.index('id="cost"'), self.s.index('id="apify-retest"'))
        self.assertLess(self.s.index('id="apify-retest"'), self.s.index('id="not-tested"'))
        self.assertLess(self.s.index('id="apify-retest"'), self.s.index('id="details"'))
        self.assertEqual(norm(text_of(re.search(r"<h3>(.*?)</h3>", self.sec).group(1))), "Apify retest (preliminary) Preliminary")
        self.assertIn('<span class="pill">Preliminary</span>', self.sec)

    def test_copy_verbatim_and_numbers_match_run_data(self):
        paras = re.findall(r"<p>(.*?)</p>", self.sec, re.S)   # the prior-run label is a <p class=...>, tested in test_dated_as_prior_run
        self.assertEqual([norm(html.unescape(text_of(x))) for x in paras], [self.PARA])   # word-for-word approved paragraph, nothing added before or after
        self.assertEqual(norm(html.unescape(text_of(self.sec[self.sec.index(">") + 1:]))), "Prior run: Oct 26, 2026 Apify retest (preliminary) Preliminary " + self.PARA + " " + self.CAPTION)   # and no other text anywhere in the section
        m, runs = self.META, {r["tool"]: r for r in self.META["runs"]}
        wf, rag = runs["apify/web-fetch"], runs["apify/rag-web-browser"]
        n = m["n"]
        self.assertEqual((wf["rows"], rag["rows"], n), (21, 21, 21))
        self.assertEqual((wf["pass_raw"], wf["pass_regraded"], rag["pass_raw"], rag["pass_regraded"]), (19, 19, 16, 16))
        self.assertEqual((wf["timeouts"], rag["timeouts"]), (0, 0))
        self.assertIn(f"Web Fetch passed {wf['pass_regraded']} of {n} and RAG search passed {rag['pass_regraded']} of {n}, with no timeouts", self.PARA)
        self.assertIn(f"({rag['timeout_s']} seconds per request)", self.PARA)
        self.assertIn(f"on Oct 26 we reran their tools on that week's {n} news items", self.PARA)
        self.assertIn(f"usual minimum of {m['minimum']} items", self.PARA)
        self.assertEqual(rag["grader"], "canon-2026-10-20")

    def test_dated_as_prior_run(self):  # Kitty t1 X2: the Oct 26 retest must not read as week 47 Apify data
        self.assertIn('<section id="apify-retest" class="retest"><div class="wrap"><div class="col"><p class="prior-run pill" data-prior-run>Prior run: Oct 26, 2026</p><h3>', self.s)
        self.assertTrue(self.sec.startswith('id="apify-retest" class="retest"><div class="wrap"><div class="col"><p class="prior-run pill" data-prior-run>Prior run: Oct 26, 2026</p><h3>'))
        self.assertTrue(render.RETEST.endswith("2026-10-26"))
        t = norm(html.unescape(text_of(self.sec)))
        self.assertNotRegex(t, r"(?i)this week")
        for mutant in (self.PARA.replace("on Oct 26 we reran their tools on that week's", "we reran their tools on this week's"),
                       self.PARA.replace("That set is short", "This week's set is short")):
            self.assertRegex(mutant, r"(?i)this week")   # mutants: the old wording would be caught
        stripped = self.sec.replace('<p class="prior-run pill" data-prior-run>Prior run: Oct 26, 2026</p>', "", 1)   # mutant: label missing
        self.assertFalse(stripped.startswith(self.sec[:self.sec.index("<h3>")]))

    def test_chart_bytes_alt_and_caption(self):
        f = R / self.META["chart"]
        self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(), self.META["chart_sha256"])
        self.assertEqual((D / "assets/retest" / f.name).read_bytes(), f.read_bytes())
        self.assertEqual(self.META["alt"], self.ALT)
        imgs = re.findall(r'<img src="([^"]+)" alt="([^"]+)"', self.sec)
        self.assertEqual(imgs, [("/assets/retest/" + f.name, html.escape(self.ALT, quote=True))])
        self.assertIn('<p class="retest-caption">', self.sec)
        caps = re.findall(r'<p class="retest-caption">(.*?)</p>', self.sec)
        self.assertEqual([norm(html.unescape(c)) for c in caps], [self.CAPTION])   # word-for-word approved caption, nothing added
        self.assertIn("no before-and-after comparison", text_of(self.sec))
        self.assertEqual(sorted(p.name for p in (D / "assets/charts").iterdir() if p.suffix == ".svg"), sorted(PINS["charts_sha256"]))

    def test_chart_350_variant_same_numbers(self):  # readability: a 350px <source> below 960px, so chart text stays >= 13px at 390 and 768-959
        big, small = R / self.META["chart"], R / self.META["chart_350"]
        self.assertEqual(hashlib.sha256(small.read_bytes()).hexdigest(), self.META["chart_350_sha256"])
        self.assertEqual((D / "assets/retest" / small.name).read_bytes(), small.read_bytes())
        self.assertIn(f'<picture><source media="(max-width: 959.98px)" srcset="/assets/retest/{small.name}"><img src="/assets/retest/{big.name}"', self.sec)
        self.assertIn('viewBox="0 0 252 ', small.read_text())
        words = lambda f: " ".join(re.findall(r"<text[^>]*>([^<]*)</text>", f.read_text()))
        nums = lambda f: sorted(re.findall(r"\d+(?:\.\d+)?", words(f)))
        self.assertEqual(nums(small), nums(big))
        self.assertEqual(sorted(norm(words(small)).split()), sorted(norm(words(big)).split()))   # exactly the same words, only re-wrapped
        sizes = [float(x) for x in re.findall(r"font-size: ([\d.]+)px", small.read_text())]
        self.assertGreaterEqual(min(sizes) * 280 / 252, 13)   # >= 13px down to a 320px viewport (img about 280px wide)

    # Fred rule: no strong claims about other products. The retest is one run on new items, so no time comparison
    # (previous run, last week, improvement, jump) and no ranking (beats, outperforms, top choice, ahead of) anywhere
    # in the section: paragraph, caption, chart alt text, and the words inside both chart SVGs.
    BANNED = (r"\bcompar(?:ed|es|ing|ison)\w*", r"\bversus\b", r"\bvs\.?(?=\s)", r"\bthan\b",
              r"\bimprov\w*", r"\bjump\w*", r"\bprevious\w*", r"\bearlier run\b", r"\blast (?:week|run|time)\b", r"\bup from\b",
              r"\bdown from\b", r"\bwas \d", r"\bnow\b", r"\bincrease\w*", r"\bdecrease\w*", r"\bgain\w*", r"\bdrop\w*",
              r"\boutperform\w*", r"\bunderperform\w*", r"\btop (?:choice|pick|tool|performer)\b", r"\bahead\b", r"\bbehind\b",
              r"\bbetter\b", r"\bworse\b", r"\bbest\b", r"\bworst\b", r"\bbeat\w*", r"\blead(?:s|ing|er)?\b", r"\bwin\w*",
              r"\blos(?:e|es|er|ing)\b", r"\bfails?\b", r"\bleaderboard\b", r"\bfaster\b", r"\bslower\b", r"\bclearly\b",
              r"\bdominat\w*", r"\bsuperior\b", r"\bnumber one\b", r"\b#1\b", r"\brank\w*")
    # Exempted verbatim and nowhere else: the approved sentence where "better" is about our benchmark, not a product; the caption's
    # own "no before-and-after comparison"; and the chart's settings note "(was 120s)", which is about a timeout, not a result.
    ALLOWED = ("feedback like this makes it better.", "no before-and-after comparison", "timeout raised to 240s (was 120s)")

    def retest_text(self):
        svgs = " ".join(" ".join(re.findall(r"<text[^>]*>([^<]*)</text>", (R / self.META[k]).read_text())) for k in ("chart", "chart_350"))
        alts = " ".join(html.unescape(a) for a in re.findall(r'alt="([^"]*)"', self.sec))
        return norm(html.unescape(text_of(self.sec)) + " " + alts + " " + svgs)

    def guard_hits(self, txt):
        low = txt.lower()
        for a in self.ALLOWED:
            low = low.replace(a, " ")
        return [b for b in self.BANNED if re.search(b, low)]

    def test_fair_wording(self):
        txt = self.retest_text()
        self.assertIn(self.ALT, txt)   # alt text is in the scanned text
        self.assertIn("so there is no before-and-after comparison", txt)   # caption is in the scanned text
        self.assertIn("Settings this run", txt)   # SVG words are in the scanned text
        low = txt.lower()
        self.assertIn("preliminary", low)
        self.assertIn("thanks to apify", low)
        self.assertEqual(self.guard_hits(txt), [])

    CAPTION_MUTANTS = ("Web Fetch is up from 4 of 40.", "Compared with the Oct 20 run, both setups did much better.",
                       "A big improvement over last week.", "Previously RAG search passed 4 of 40.", "That is a big jump from the previous run.",
                       "Web Fetch beats RAG search.", "Web Fetch clearly outperforms the rest.", "Apify is now the top choice for reading pages.",
                       "That puts Web Fetch ahead of Tavily.", "Results improved.")
    TERMS = ("compared", "compares", "comparing", "versus", "vs ", "than", "improvement", "improved", "jump", "previous run", "previously",
             "earlier run", "last week", "last run", "up from", "down from", "was 4", "now", "increase", "decreased", "gains", "dropped",
             "outperform", "outperforms", "underperforms", "top choice", "top pick", "ahead of", "behind", "better", "worse", "best",
             "worst", "beats", "beat", "leads", "leader", "wins", "winner", "loses", "fails", "leaderboard", "faster", "slower",
             "clearly", "dominates", "superior", "number one", "ranked")

    def test_guard_catches_each_caption_mutant_in_paragraph_caption_and_alt(self):
        base = self.retest_text()
        for m in self.CAPTION_MUTANTS:
            for where in ("Thanks to Apify for the nudge.", "so there is no before-and-after comparison.", "One run per setup on a short set."):
                with self.subTest(mutant=m, where=where):
                    self.assertIn(where, base)
                    self.assertNotEqual(self.guard_hits(base.replace(where, where + " " + m, 1)), [], m)

    def test_guard_catches_each_banned_term(self):
        base = self.retest_text()
        for w in self.TERMS:
            with self.subTest(term=w):
                self.assertNotEqual(self.guard_hits(base + " Web Fetch " + w + " 7 RAG search."), [], w)

    def test_guard_exemptions_are_exact(self):
        self.assertNotEqual(self.guard_hits("Web Fetch did better."), [])
        self.assertNotEqual(self.guard_hits("Compared with the Oct 20 run."), [])
        self.assertEqual(self.guard_hits("Feedback like this makes it better. There is no before-and-after comparison."), [])

    def test_counts_consistent_and_raw_pass_count_when_data_repo_set(self):  # always: count invariants; with AWI_DATA_REPO also sha256 + raw pass count of each log (no regrade rerun), like the pricing cross-check
        for r in self.META["runs"]:
            self.assertEqual(r["rows"], self.META["n"])
            self.assertLessEqual(r["pass_raw"], r["rows"])
            self.assertLessEqual(r["pass_regraded"], r["rows"])
            if r["grader"] is None:
                self.assertEqual(r["pass_raw"], r["pass_regraded"])
        if not os.environ.get("AWI_DATA_REPO"):
            return
        for r in self.META["runs"]:
            raw = subprocess.run(["git", "-C", os.environ["AWI_DATA_REPO"], "show", f'{self.META["data_commit"]}:{r["file"]}'], capture_output=True, check=True).stdout
            self.assertEqual(hashlib.sha256(raw).hexdigest(), r["sha256"])
            rows = [json.loads(l) for l in raw.decode().splitlines() if l.strip()]
            self.assertEqual(len(rows), r["rows"])
            self.assertEqual(sum(1 for x in rows if x.get("pass")), r["pass_raw"])

    def test_weekly_table_data_unchanged_vs_main(self):
        self.assertEqual(hashlib.sha256((R / "data/benchmarks/latest.json").read_bytes()).hexdigest(), W43GradingNote.MAIN_LATEST_SHA256)
        self.assertEqual(hashlib.sha256((R / "tests/results_rows_baseline.json").read_bytes()).hexdigest(), W43GradingNote.MAIN_ROWS_SHA256)


class W45Results(unittest.TestCase):
    """AWI-W45-PUBLISH-001: week-45 section built only from content/w45-tables-regrade.json; every cell traced back to it."""
    MAN = json.loads((R / "content/w45-results.json").read_text())
    APIFY_NOTE = ("Apify search ran the first 9 of this week's 16 news items, to stay inside its cap, and passed 0. On all 9, the site we check for wasn't in its top five results. "
                  "That's below our minimum and not directly comparable with the full-set rows, so treat it as early.")

    def setUp(self):
        import importlib
        self.tr = importlib.import_module("tools.trace_w45")
        self.s = page("/")

    def _trace(self, html_text):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "index.html"; f.write_text(html_text)
            return self.tr.trace(f)

    def test_every_cell_traces_to_regrade(self):
        errs, ok, n = self.tr.trace(D / "index.html")
        self.assertEqual(errs, [])
        doc = json.loads((R / self.MAN["regrade_file"]).read_text())
        extra = self.MAN.get("extra_rows") or {}
        rows = [r for t in doc["tables"].values() for r in t if r["run_date"] == self.MAN["run_date"] or extra.get(r["provider"]) == r["run_date"]]
        self.assertEqual(n, len(rows) * len(self.tr.COLUMNS))
        self.assertEqual(hashlib.sha256((R / self.MAN["regrade_file"]).read_bytes()).hexdigest(), self.MAN["regrade_sha256"])

    def test_trace_catches_each_defect(self):
        sec = self.s[self.s.index('<section id="latest-week">'):]
        sec = sec[:sec.index("</section>") + 10]
        mutants = {
            "number changed": sec.replace(">13 of 16<", ">14 of 16<", 1),
            "failed hidden": sec.replace('data-src="tables.search.5.failed.v" class="mono num">9<', 'data-src="tables.search.5.failed.v" class="mono num">0<', 1),
            "row dropped": re.sub(r'<tr data-provider="tavily">.*?</tr>', "", sec, count=1, flags=re.S),
            "apify row dropped": re.sub(r'<tr data-provider="apify">.*?</tr>', "", sec, count=1, flags=re.S),
            "wrong field": sec.replace('data-src="tables.search.11.entry_tier_cost_per_successful_1k.display"', 'data-src="tables.search.11.volume_tier_cost_per_successful_1k.display"', 1),
            "stray number": sec.replace("Below our minimum:", "Below our minimum, 99%:", 1),
            "wrong run log": sec.replace("/blob/" + self.MAN["run_logs_commit"], "/blob/main", 1),
            "false apify did-not-run claim": sec.replace(self.APIFY_NOTE, "Apify did not run this week.", 1),
            "browserless scrape dated as W49": sec.replace(">Oct 23, 2026<", ">Nov 30, 2026<", 1),
            "browserless Oct 23 missing": sec.replace(">Oct 23, 2026<", ">n/a<", 1),
            "browserless scrape note dropped": re.sub(r'<tr class="row-note"><td[^>]*><p class="lcopy" data-copy="browserless-scrape-note">.*?</tr>', "", sec, count=1, flags=re.S),
            "bright data table row added": sec.replace("</tbody>", '<tr data-provider="brightdata"><th scope="row">Bright Data</th></tr></tbody>', 1),
            "bright data score on the page": sec.replace('data-copy="brightdata-note">', 'data-copy="brightdata-note">69 of 120. ', 1),
            "bright data note dropped": re.sub(r'<p class="lcopy" data-copy="brightdata-note">.*?</p>', "", sec, count=1),
            "bright data in ran list": sec.replace('data-src="provider">Apify,', 'data-src="provider">Bright Data, Apify,', 1),
            "coverage drops n=16": sec.replace("this week's news set has 16 items, under the 25 we want", "this week's news set is short", 1),
            "coverage drops apify n=9": sec.replace(self.APIFY_NOTE, "", 1),
            "tinyfish 10/11 note dropped": re.sub(r'<tr class="row-note"><td[^>]*><p class="lcopy" data-copy="tinyfish-fetch-note">.*?</tr>', "", sec, count=1, flags=re.S),
            "tinyfish note wrong count": sec.replace("TinyFish passed 10 of 11", "TinyFish passed 9 of 11", 1),
        }
        for name, m in mutants.items():
            self.assertNotEqual(m, sec, name)
            errs, _, _ = self._trace(self.s.replace(sec, m))
            self.assertTrue(errs, name)

    def test_coverage_failed_rows_and_holds(self):
        sec = self.s[self.s.index('<section id="latest-week">'):]
        sec = sec[:sec.index("</section>")]
        d = copydoc.load()
        for k in ("Story", "Coverage", "Apify", "Comparison", "Failed", "Skipped", "Bright Data note", "Browserless scrape note"):
            self.assertIn(norm(d.field("Week 49 results", k)), norm(html.unescape(text_of(sec))), k)
        self.assertEqual(re.findall(r'<tr data-provider="([a-z]+)"', sec),
                         ["apify", "exa", "firecrawl", "tavily", "tinyfish", "browserless", "apify", "browserless", "tinyfish"])
        self.assertIn('<p class="lcopy" data-copy="grading">We changed how one kind of news check is graded. The details are on the <a href="https://agentwebindex.com/methodology/">methodology page</a>.</p>', sec)
        fails = re.findall(r'data-src="tables\.[a-z]+\.\d+\.failed\.v" class="mono num">(\d+)<', sec)
        self.assertEqual(fails, ["9", "3", "7", "9", "4", "41", "0", "0", "1"])   # failed rows stay failed (values traced in test_every_cell_traces_to_regrade)

    def test_tinyfish_rows_and_fetch_note(self):   # AWI-TINYFISH-001 publish: hold lifted, both TinyFish rows shown, misses note right after the fetch row
        sec = self.s[self.s.index('<section id="latest-week">'):]
        sec = sec[:sec.index("</section>")]
        rows = re.findall(r'<tr data-provider="tinyfish">.*?</tr>', sec, flags=re.S)
        self.assertEqual(len(rows), 2)
        self.assertIn(">12 of 16<", rows[0]); self.assertIn(">10 of 11<", rows[1]); self.assertIn(">Nov 30, 2026<", rows[1])
        after = sec[sec.index(rows[1]) + len(rows[1]):]
        self.assertTrue(after.startswith('<tr class="row-note">'), after[:80])
        self.assertIn(copydoc.inline(copydoc.load().field("Week 49 results", "TinyFish fetch note")), after[:900])   # the note carries a methodology link, so it is rendered with inline()
        self.assertEqual(copydoc.load().field("Week 49 results", "TinyFish fetch note"), "TinyFish passed 10 of 11 fetch checks. Apify and Browserless passed all 11 of the same pages. TinyFish's one miss is item W49-009, where the expected text is the site's banner, \"LOW←TECH MAGAZINE\", instead of the article headline. That's a known case, explained on the [methodology page](https://agentwebindex.com/methodology/). Last week's fetch set was a different size, so we aren't comparing the two weeks.")
        self.assertIn("Ran Nov 30, 2026: Apify, Exa, Firecrawl, Tavily, TinyFish, Browserless.", norm(html.unescape(text_of(sec))))
        self._check_bright_data()

    def _check_bright_data(self):   # AWI-W49-PUBLISH-001: the Browserless scrape row is dated Oct 23 on its own row; Bright Data is a note, never a scored row
        sec = self._sec()
        self.assertEqual(self.MAN["extra_rows"], {"browserless": "2026-10-23"})
        row = re.search(r'<tr data-provider="browserless">(?:(?!</tr>).)*?>Oct 23, 2026<.*?</tr>', sec, flags=re.S).group(0)
        self.assertIn('data-label="Run date" data-src="tables.scrape.1.run_date" class="mono">Oct 23, 2026<', row)
        self.assertIn(">79 of 120<", row); self.assertIn(">41<", row); self.assertIn(">30<", row)
        self.assertNotIn("Week 49", row)
        after = sec[sec.index(row) + len(row):]
        self.assertTrue(after.startswith('<tr class="row-note">'), after[:80])
        self.assertIn(html.escape(copydoc.load().field("Week 49 results", "Browserless scrape note")), after[:500])
        self.assertNotIn("Week 49", after[:after.index("</tr>")])   # the Oct 23 scrape note is never labelled Week 49
        t = norm(html.unescape(text_of(sec)))
        self.assertIn("Ran Nov 30, 2026: Apify, Exa, Firecrawl, Tavily, TinyFish, Browserless.", t)
        self.assertRegex(sec, r'data-src="run_date">Nov 30, 2026</span> run')   # heading stays the manifest date
        self.assertEqual(len(re.findall(r">Nov 30, 2026<", sec)), 10)   # 8 W49 rows + heading + source date; the Browserless scrape cell is Oct 23
        # Bright Data: a dated paragraph after the table, no table row, no score (the note says "no Week 49 Bright Data result", so only the score is banned)
        self.assertNotIn('data-provider="brightdata"', sec)
        self.assertNotRegex(sec, r"69\s*(of|/)\s*120")
        note = re.search(r'<p class="lcopy" data-copy="brightdata-note">(.*?)</p>', sec).group(1)
        self.assertEqual(note, html.escape(copydoc.load().field("Week 49 results", "Bright Data note")))
        self.assertGreater(sec.index('data-copy="brightdata-note"'), sec.index("</table>"))
        self.assertNotRegex(note, r"\d+\s*(of|/)\s*\d+")
        self.assertIn("Nov 2, 2026", note)

    def test_keenable_not_run_line_derived_from_regrade(self):
        sec = self.s[self.s.index('<section id="latest-week">'):]
        sec = sec[:sec.index("</section>") + 10]
        self.assertIn("Keenable: not run this week", norm(html.unescape(text_of(sec))))
        line = re.search(r'<p class="lcopy" data-copy="not-run">.*?</p>', sec).group(0)
        for name, m in {"keenable line missing": sec.replace(line, "", 1),
                        "keenable name changed": sec.replace('data-src="not_run">Keenable<', 'data-src="not_run">Keen<', 1),
                        "extra not-run line": sec.replace(line, line + line.replace("Keenable", "Exa"), 1)}.items():
            errs, _, _ = self._trace(self.s.replace(sec, m))
            self.assertTrue(errs, name)
        # if the regrade had a keenable week-45 row, the line must go: the trace derives it from the rows, not from the page
        man = dict(self.MAN, live_not_held={"firecrawl": "Firecrawl"})
        with unittest.mock.patch.object(self.tr, "json", wraps=json) as j:
            real = json.loads
            j.loads.side_effect = lambda t, *a, **k: man if t == (R / "content/w45-results.json").read_text() else real(t, *a, **k)
            errs, _, _ = self.tr.trace(D / "index.html")
        self.assertTrue(any("not-run lines" in x for x in errs), errs)

    def _sec(self):
        sec = self.s[self.s.index('<section id="latest-week">'):]
        return sec[:sec.index("</section>") + 10]

    def test_review_copy_and_headers(self):  # Lindsay (voice) and Ann (dataviz) review edits
        t = norm(html.unescape(text_of(self._sec())))
        for want in ("Below our minimum: this week's news set has 16 items, under the 25 we want, so treat every row here as early. With so few items, rows a check or two apart are ties, not rankings. Only the providers in this table have results from the Nov 30 run. For everyone else, the latest results are the older runs further down the page.",
                     self.APIFY_NOTE,
                     "There's no Week 49 Bright Data result. Its run this week didn't finish, and we don't publish an unfinished run. The Bright Data scrape row on this page is from its last complete run, Nov 2, 2026, not this week.",
                     "Browserless's scrape row is from the Oct 23, 2026 run, not this week. Its fetch row above is from the Nov 30, 2026 run.",
                     "Small week, no winner.",
                     "We changed how one kind of news check is graded. The details are on the methodology page.",
                     "This week's rows use this week's news items. The rankings further down are still from our Oct 23, 2026 run, on different questions and URLs, so compare rows only within a run.",
                     "Source: tables.py regrade of the Nov 30, 2026 run logs (agentwebindex 33e6d93)"):
            self.assertIn(want, t)
        self.assertNotIn("short week", t)
        self.assertIn("short news set (n=16)", t)
        self.assertIn("short news set (n=9)", t)
        self.assertEqual(t.count(self.APIFY_NOTE), 1)
        self.assertNotRegex(t, r"69\s*(of|/)\s*120")
        w49 = {"set": "news_2026-49", "flags": ["short week (n=16)", "below minimum (n=16)"]}
        w48 = {"set": "news_2026-48", "flags": ["short week (n=16)", "below minimum (n=16)"]}   # W48 rows are no longer remapped
        w47 = {"set": "news_2026-47", "flags": ["short week (n=20)", "below minimum (n=20)"]}   # W47 rows are no longer remapped
        w43 = {"set": "news_2026-43", "flags": ["short week (n=40)"]}
        self.assertEqual(render.display_flags(w49), self.tr.display_flags(w49))
        self.assertEqual(render.display_flags(w49), "short news set (n=16), below minimum (n=16)")
        self.assertEqual(render.display_flags(w48), "short week (n=16), below minimum (n=16)")
        self.assertEqual(self.tr.display_flags(w48), "short week (n=16), below minimum (n=16)")
        self.assertEqual(render.display_flags(w47), "short week (n=20), below minimum (n=20)")
        self.assertEqual(self.tr.display_flags(w47), "short week (n=20), below minimum (n=20)")
        self.assertEqual(render.display_flags(w43), "short week (n=40)")
        self.assertEqual(self.tr.display_flags(w43), "short week (n=40)")
        heads = re.findall(r'<th scope="col"[^>]*>([^<]*)</th>', self._sec())
        self.assertEqual(heads[4:6], ["Passed / checks", "Failed / checks"])
        self.assertEqual(list(render.W45_COLS), list(self.tr.COLUMNS))
        self.assertIn('<th scope="col" class="num">Pass rate</th>', self._sec())
        sec = self._sec()
        self.assertLess(sec.index("</table>"), sec.index('data-copy="brightdata-note"'))
        self.assertLess(sec.index('data-copy="brightdata-note"'), sec.index('id="chart-week49-pass-rate"'))
        self.assertLess(sec.index('id="chart-week49-pass-rate"'), sec.index('data-copy="source"'))   # chart, then the source line, after the table


    def test_w49_chart_switches_at_12px_breakpoint(self):
        """#chart-week49-pass-rate only: keep the 350 variant until 848px so the 720 SVG's 8.5/518.4 text is >=12px."""
        css = (R / "src/style.css").read_text()
        self.assertIn("@media (min-width: 768px) { .ch-720.ch-dark { display: block; } }", css)  # other figures unchanged
        self.assertIn("@media (min-width: 768px) and (max-width: 847.98px)", css)
        self.assertIn("@media (min-width: 848px)", css)
        self.assertIn("#chart-week49-pass-rate .ch-350", css)
        self.assertIn("#chart-week49-pass-rate .ch-720 { max-width: 100%; }", css)
        # math in the comment: 12*518.4/8.5=731.86, 15px scrollbar + 80px pad, 848 -> 753px -> 12.35px
        self.assertIn("12*518.4/8.5=731.86px", css)
        self.assertIn("8.5*753/518.4=12.35px", css)

    def test_numeric_columns_right_aligned(self):
        css = (R / "src/style.css").read_text()
        rule = "#w45-table td.num, #w45-table th.num { text-align: right; font-variant-numeric: tabular-nums; }"
        self.assertIn(rule, css)
        m = re.search(r"@media \(max-width: 927\.98px\) \{\n  \.dt thead \{ display: none; \}.*?\n\}", css, re.S)
        self.assertIn("#w45-table td.num, #w45-table th.num { text-align: left; }", m.group(0))
        self.assertLess(css.index(rule), m.start())
        cells = re.findall(r'<td data-label="([^"]+)" data-src="[^"]+"( class="[^"]*")?>', self._sec())
        self.assertEqual({l for l, c in cells if "num" in c}, set(render.W45_NUM))

    def test_skipped_missing_renders_na(self):
        self.assertEqual(render.w45_skipped({"skipped_tos": {"count": 30}}), "30")
        self.assertEqual(render.w45_skipped({"skipped_tos": {"count": 0}}), "0")
        for r in ({}, {"skipped_tos": None}, {"skipped_tos": {"count": None}}):
            self.assertEqual(render.w45_skipped(r), "n/a", r)
            self.assertEqual(self.tr.COLUMNS["Skipped (terms)"][1](r), "n/a", r)

    def test_review_mutants_caught(self):
        sec = self._sec()
        sha = self.MAN["run_logs_commit"]
        mutants = {
            "passed count changed": sec.replace(">13 of 16<", ">12 of 16<", 1),
            "browser passed changed": sec.replace(">11 of 11<", ">10 of 11<", 1),
            "comparison dropped": re.sub(r'<p class="lcopy" data-copy="comparison">.*?</p>', "", sec, count=1),
            "source sha wrong": sec.replace(f'>{sha[:7]}</a>', ">7fdefaa</a>", 1),
            "source link wrong": sec.replace(f"/commit/{sha}", "/commit/main", 1),
            "source dropped": re.sub(r'<p class="lcopy" data-copy="source">.*?</p>', "", sec, count=1),
            "old header": sec.replace('data-label="Passed / checks"', 'data-label="Passed"'),
            "skipped 0 for n/a": sec.replace('data-src="tables.search.11.skipped_tos.count" class="mono num">0<', 'data-src="tables.search.11.skipped_tos.count" class="mono num">n/a<', 1),
        }
        for name, m in mutants.items():
            self.assertNotEqual(m, sec, name)
            errs, _, _ = self._trace(self.s.replace(sec, m))
            self.assertTrue(errs, name)

    def test_prior_run_label_on_old_tables(self):
        want = "Prior run: " + render.day_label(LATEST["run_date"])
        self.assertEqual(want, "Prior run: Oct 23, 2026")
        for sid in ("run", "details"):
            sec = self.s[self.s.index(f'<section id="{sid}">'):]
            sec = sec[:sec.index("</section>")]
            self.assertRegex(sec, r'^<section id="' + sid + r'"><div class="wrap"><div class="col"><p class="prior-run pill" data-prior-run>' + re.escape(want) + "</p>")
        self.assertNotIn("Prior run", self.s[self.s.index('<section id="latest-week">'):self.s.index('<section id="run">')])
        stripped = re.sub(r'<p class="prior-run pill" data-prior-run>.*?</p>', "", self.s, count=1)   # mutant: label missing
        self.assertEqual(stripped.count("data-prior-run"), self.s.count("data-prior-run") - 1)
        self.assertFalse(all(f'<section id="{sid}"><div class="wrap"><div class="col"><p class="prior-run' in stripped for sid in ("run", "details")))

    def test_live_not_held_pinned_to_keenable_only(self):  # kills Kitty's T11: an extra provider in live_not_held
        self.assertEqual(self.MAN["live_not_held"], {"keenable": "Keenable"})
        self.assertEqual(pinmod.W45_LIVE_NOT_HELD, {"keenable": "Keenable"})
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "site"
            shutil.copytree(R, root, ignore=shutil.ignore_patterns("dist", ".git", "node_modules"))
            f = root / "content/w45-results.json"
            for bad in ({"keenable": "Keenable", "exa": "Exa"}, {}, {"keenable": "Keen"}, {"exa": "Exa"}):
                m = json.loads(f.read_text()); m["live_not_held"] = bad; f.write_text(json.dumps(m))
                self.assertTrue(any("live_not_held" in x for x in pinmod.check(root)), bad)   # build fails
        man = dict(self.MAN, live_not_held={"keenable": "Keenable", "exa": "Exa"})
        real = json.loads
        with unittest.mock.patch.object(self.tr, "json", wraps=json) as j:
            j.loads.side_effect = lambda t, *a, **k: man if t == (R / "content/w45-results.json").read_text() else real(t, *a, **k)
            errs, _, _ = self.tr.trace(D / "index.html")
        self.assertTrue(any("Keenable-only" in x for x in errs), errs)   # trace fails too, independently

    def test_w49_apify_rows_and_false_claims(self):  # Apify ran in W49: rows allowed, the whole #latest-week section is its allowlisted container
        sec = self._sec()
        self.assertFalse(hasattr(render, "w45_apify_mentions"))   # the "no Apify in #latest-week" guard is retired
        self.assertEqual(self._guard(self.s, "/"), [])
        self.assertEqual(len(re.findall(r"(?i)apify", sec)), 23)   # pinned count, same rule as the allowlist
        self.assertEqual(render.APIFY_ALLOW[0][1:], ("section", r'<section id="latest-week"[^>]*>', None, 23))
        self.assertEqual(self.tr.APIFY_ALLOW[0][1:], ("section", {"id": "latest-week"}, None, 23))
        self.assertNotIn("Apify did not run this week", sec)
        self.assertEqual(re.findall(r'<tr data-provider="apify">', sec).__len__(), 2)
        mutants = {
            "apify did not run claim": sec.replace("Apify search ran the first 9", "Apify did not run this week. Apify search ran the first 9", 1),
            "apify mention over the pin": sec.replace('<p class="lcopy" data-copy="failed">', '<p class="lcopy" data-copy="failed">Apify ', 1),
            "apify attribute over the pin": sec.replace('<tr data-provider="exa">', '<tr data-provider="exa" data-note="apify">', 1),
        }
        for name, m in mutants.items():
            self.assertNotEqual(m, sec, name)
            page = self.s.replace(sec, m)
            errs, _, _ = self._trace(page)
            self.assertTrue(errs, name)   # trace, independently
            if "over the pin" in name:
                self.assertTrue(self._guard(page, "/"), name)   # build guard (count pin)
        errs, _, _ = self._trace(self.s.replace(sec, mutants["apify did not run claim"]))
        self.assertTrue(any("did not run" in x for x in errs), errs)

    def test_build_fails_when_repinned_copy_claims_apify_did_not_run(self):   # copy edited and its checksum re-pinned: the pin is satisfied, the built page still fails the trace and the count pin
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "site"
            shutil.copytree(R, root, ignore=shutil.ignore_patterns("dist", ".git", "node_modules"))
            c = root / "content/copy.md"
            c.write_text(c.read_text().replace("**Apify:** Apify search ran", "**Apify:** Apify did not run this week. Apify search ran", 1))
            pj = root / "pins.json"; pins = json.loads(pj.read_text())
            pins["copy_sha256"] = hashlib.sha256(c.read_bytes()).hexdigest(); pj.write_text(json.dumps(pins, indent=1) + "\n")
            self.assertEqual(pinmod.check(root), [])
            r = subprocess.run([sys.executable, "build.py"], cwd=root, capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            self.assertNotEqual(r.returncode, 0)   # one more "Apify" than the pinned 11
            self.assertIn("Apify allowlist on /", r.stdout + r.stderr)

    def _trace_dist(self, edits):   # trace a copy of dist/ with {relpath: (old, new)} applied
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d) / "dist"; shutil.copytree(D, dd)
            for rel, (a, b) in edits.items():
                f = dd / rel; t = f.read_text(); self.assertIn(a, t, rel); f.write_text(t.replace(a, b, 1))
            return self.tr.trace(dd / "index.html")[0]

    @staticmethod
    def _guard(page, path):   # what build.py runs on every built page
        return render.apify_outside_allowlist(page, path) + render.outside_w45_claims(page)

    def test_every_page_passes_allowlist_and_this_week_check(self):   # Kitty t3 G6, t4
        pages = sorted(D.rglob("*.html"))
        self.assertGreaterEqual(len(pages), 14)   # includes newsletter/thanks/*
        for f in pages:
            rel = f.parent.relative_to(D).as_posix()
            self.assertEqual(self._guard(f.read_text(), "/" if rel in (".", "results") else f"/{rel}/"), [], f)
        self.assertEqual(self._trace_dist({}), [])
        # the two allowlists (build and trace) name the same containers and counts
        self.assertEqual([(r[0], r[1], r[4]) for r in render.APIFY_ALLOW], [(r[0], r[1], r[4]) for r in self.tr.APIFY_ALLOW])
        self.assertFalse(hasattr(render, "CURRENT_RUN"))   # the date/sentence matcher is gone

    def test_apify_outside_allowlist_fails_build_guard_and_trace(self):   # Kitty t4 L05*, t3 G6
        end = '</div></div></section>'
        w45_end = self.s.index(end, self.s.index('<section id="latest-week">')) + len(end)
        before_retest = lambda t: ("index.html", self.s.replace('<section id="apify-retest"', t + '<section id="apify-retest"', 1))
        meth = (D / "methodology/index.html").read_text()
        thanks = (D / "newsletter/thanks/subscribed/index.html").read_text()
        cases = {
            "G6 just after #latest-week": ("index.html", self.s[:w45_end] + '<p class="lcopy">Apify also ran this week.</p>' + self.s[w45_end:]),
            "L05a Nov. 2.": before_retest("<p>Apify results, Nov. 2.</p>"),
            "L05b 2 Nov 2026": before_retest("<p>Apify results, 2 Nov 2026.</p>"),
            "L05d Nov 2nd": before_retest("<p>Apify ran on Nov 2nd.</p>"),
            "no date at all": before_retest("<p>Apify is in the current results.</p>"),
            "entity-encoded": before_retest("<p>&#65;pify&nbsp;ran.</p>"),
            "soft hyphen": before_retest("<p>A&shy;pify ran.</p>"),
            "HTML comment": before_retest("<!-- Apify W45 results -->"),
            "noscript": before_retest("<noscript>Apify ran.</noscript>"),
            "attribute": before_retest('<span title="Apify ran"></span>'),
            "meta content": ("index.html", self.s.replace("</head>", '<meta name="twitter:description" content="Apify W45 results"></head>', 1)),
            "inside allowed container, over its pin": ("index.html", self.s.replace("<p>Apify suggested", "<p>Apify ran Nov 2nd. Apify suggested", 1)),
            "apify line moved out of #latest-week": ("index.html", re.sub(r'<p class="lcopy" data-copy="apify">[^<]*</p>', "", self.s, count=1).replace('<section id="apify-retest"', '<p class="lcopy" data-copy="apify">Apify search ran 9 of this week\'s 20 news items.</p><section id="apify-retest"', 1)),
            "apify over the pin inside #latest-week": ("index.html", self.s.replace('<p class="lcopy" data-copy="failed">', '<p class="lcopy" data-copy="failed">Apify ', 1)),
            "another page": ("methodology/index.html", meth.replace("</main>", "<p>Apify results, Nov. 2.</p></main>", 1)),
            "page built outside the loop": ("newsletter/thanks/subscribed/index.html", thanks.replace("</body>", "<p>Apify W45.</p></body>", 1)),
            "this week in alt, no Apify": ("prices/index.html", (D / "prices/index.html").read_text().replace("</main>", '<img src="/x.svg" alt="New this week"></main>', 1)),
            "this week in aria-label, another page": ("methodology/index.html", meth.replace("</main>", '<span aria-label="Updated this week"></span></main>', 1)),
            "this week, no Apify": ("prices/index.html", (D / "prices/index.html").read_text().replace("</main>", "<p>New prices this week.</p></main>", 1)),
        }
        for name, (rel, page) in cases.items():
            full = (D / rel).read_text()
            self.assertNotEqual(page, full, name)
            d = Path(rel).parent.as_posix()
            self.assertTrue(self._guard(page, "/" if d == "." else f"/{d}/"), name)   # build guard
            errs = self._trace_dist({rel: (full, page)})
            self.assertTrue(errs, name)   # trace, independently
            self.assertTrue(all(("allowlist" in x or "allowed container" in x or "this week" in x) for x in errs if x.startswith("/")), (name, errs))

    def test_prior_run_retest_wording_allowed(self):
        sec = self.s[self.s.index('<section id="apify-retest"'):]
        sec = sec[:sec.index("</section>")]
        self.assertIn("that week's 21 news items", sec)
        self.assertIn("Prior run: Oct 26, 2026", sec)
        self.assertEqual(self._guard(self.s, "/"), [])

    def test_build_fails_on_claim_in_another_page_source(self):   # end to end: build.py exits non-zero
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "site"
            shutil.copytree(R, root, ignore=shutil.ignore_patterns("dist", ".git", "node_modules"))
            f = root / "src/methodology.html"; t = f.read_text()
            f.write_text(t + "\n<p>Apify results, 2 Nov 2026.</p>\n")
            r = subprocess.run([sys.executable, "build.py"], cwd=root, capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("Apify allowlist on /methodology/", r.stdout + r.stderr)

    def test_build_fails_if_regrade_file_edited(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "site"
            shutil.copytree(R, root, ignore=shutil.ignore_patterns("dist", ".git", "node_modules"))
            self.assertEqual(pinmod.check(root), [])
            f = root / self.MAN["regrade_file"]
            f.write_text(f.read_text().replace('"v": 22,', '"v": 23,', 1))
            self.assertTrue(any("regrade_sha256" in x for x in pinmod.check(root)))


class BrowserCheckHygiene(unittest.TestCase):
    def test_hygiene_ok_only_when_every_cleanup_check_passes(self):  # OK line never printed alongside BROWSER FAIL
        import contextlib, io, signal
        from tests import browser_check as bc
        def run(errs):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = bc.report(errs)
            return rc, out.getvalue(), err.getvalue()
        before = bc.chrome_tmp_paths()
        # a live process group stands in for a Chrome that survived cleanup
        live = subprocess.Popen(["sleep", "60"], start_new_session=True)
        try:
            errs = bc.cleanup_errors(before, live.pid, ())
            self.assertTrue(any("still alive" in e for e in errs), errs)
            rc, out, err = run(errs)
            self.assertEqual(rc, 1)
            self.assertIn("BROWSER FAIL", err)
            self.assertNotIn("temp hygiene OK", out + err)
        finally:
            os.killpg(live.pid, signal.SIGKILL)
            live.wait()
        own = tempfile.mkdtemp(prefix="awi-hyg.")
        try:   # own dir left behind is also a failure, with no OK line
            rc, out, err = run(bc.cleanup_errors(before, None, (own,)))
            self.assertEqual(rc, 1)
            self.assertNotIn("temp hygiene OK", out + err)
        finally:
            os.rmdir(own)
        rc, out, err = run(bc.cleanup_errors(before, live.pid, (own,)))   # group reaped, dir gone: clean
        self.assertEqual((rc, err), (0, ""))
        self.assertIn("temp hygiene OK", out)
        rc, out, err = run(["some chart check failed"])   # a non-cleanup failure also suppresses OK
        self.assertEqual(rc, 1)
        self.assertNotIn("temp hygiene OK", out)

    def test_screenshots_dir_removed_and_checked_unless_keep_shots(self):  # M7: the leftover check covers the screenshots dir
        from tests import browser_check as bc
        import inspect
        src = inspect.getsource(bc.main)   # main removes and then checks exactly these dirs
        self.assertIn("        remove_own_dirs(prof, ctmp, shots)\n", src)
        self.assertIn("cleanup_errors(before, chrome.pid if chrome else None, own_dirs(prof, ctmp, shots))", src)
        self.assertNotIn("rmtree", src)
        before = bc.chrome_tmp_paths()
        for keep in (None, "1"):
            dirs = [tempfile.mkdtemp(prefix=f"awi-m7-{n}.") for n in ("prof", "ctmp", "shots")]
            prof, ctmp, shots = dirs
            env = {k: v for k, v in os.environ.items() if k != "AWI_KEEP_SHOTS"}
            if keep:
                env["AWI_KEEP_SHOTS"] = keep
            try:
                with unittest.mock.patch.dict(os.environ, env, clear=True):
                    own = bc.own_dirs(prof, ctmp, shots)
                    self.assertEqual(shots in own, not keep)
                    if not keep:   # a screenshots dir left behind is reported, so the hygiene OK line cannot print
                        self.assertIn(f"run left its own temp dir behind: {shots}", bc.cleanup_errors(before, None, own))
                    bc.remove_own_dirs(prof, ctmp, shots)
                    self.assertEqual(bc.cleanup_errors(before, None, own), [])
                self.assertFalse(os.path.exists(prof) or os.path.exists(ctmp))
                self.assertEqual(os.path.exists(shots), bool(keep))   # removed unless AWI_KEEP_SHOTS=1
            finally:
                for d in dirs:
                    if os.path.isdir(d):
                        os.rmdir(d)


if __name__ == "__main__":
    unittest.main()
