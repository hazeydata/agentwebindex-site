"""Provider and week pages (AWI-SITE-PROVIDER-PAGES-001; stdlib plus the site's own modules, no network, no subprocess).

Rows come from the regrade file pinned in content/w45-results.json (pages_regrade_file when present, else regrade_file; the home latest-week section stays on regrade_file) (R1: a key also in data/benchmarks/latest.json is rendered from the
latest.json row; a row only in latest.json is also shown). R2: withheld keys never render. R3: passed and attempted must agree for every key
in both files (except the banned evergreen keys, where latest.json wins), or the build fails. Every human-facing string comes from copy.md
sections "Provider pages", "Week pages" and "Footer links". build.py supplies ctx.exclusion_public and ctx.site_url.
"""
import html, json, re

import prices as P
import render

e = html.escape
HOLD = {"context" + "dev"}
WITHHELD = {("scrape", "brightdata", "scrape_urls", "2026-11-02"), ("search", "firecrawl", "search_evergreen", "2026-11-02")}
BANNED = {("search", "exa", "search_evergreen", "2026-10-23"), ("search", "tavily", "search_evergreen", "2026-10-23")}
WEEK_SET = re.compile(r"(?:news|newsfetch)_(\d{4}-\d{2})")
MIN_N = 25
PP, WP, FL = "Provider pages", "Week pages", "Footer links"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"


def _rows(doc):
    return {(c, r["provider"], r["set"], r["run_date"]): (c, i, r) for c, rs in (doc.get("tables") or {}).items()
            for i, r in enumerate(rs) if not r.get("mock") and render.v(r.get("attempted")) is not None}


def pages_doc(ctx):
    meta, doc = render.w45_doc(ctx)
    f = meta.get("pages_regrade_file")
    return json.loads((ctx.content.parent / f).read_text()) if f else doc


def allocate(ctx):
    """[{key, cat, i, row, src}] for every shown row, in regrade order then latest-only rows. Fails the build on an R3 mismatch."""
    if hasattr(ctx, "_alloc"):
        return ctx._alloc
    pub, grade = _rows(ctx.latest), _rows(pages_doc(ctx))
    out, bad = [], []
    for k, (c, i, r) in grade.items():
        if k in WITHHELD:
            continue
        if k in pub:
            a, b = pub[k][2], r
            if k not in BANNED and (render.v(a["passed"]), render.v(a["attempted"])) != (render.v(b["passed"]), render.v(b["attempted"])):
                bad.append(k)
            out.append({"key": k, "cat": c, "i": pub[k][1], "row": a, "src": "latest"})
        else:
            out.append({"key": k, "cat": c, "i": i, "row": r, "src": "regrade"})
    out += [{"key": k, "cat": c, "i": i, "row": r, "src": "latest"} for k, (c, i, r) in pub.items() if k not in grade and k not in WITHHELD]
    if bad:
        raise SystemExit(f"build failed: R3 passed/attempted mismatch between latest.json and the regrade: {bad}")
    ctx._alloc = out
    return out


def page_providers(ctx):
    return [p for p in ctx.providers if p["id"] not in HOLD]


def _name(ctx, pid):
    return render.names(ctx)[pid]


def _order(ctx, x):
    return (P.CATS.index(x["cat"]), -int(x["key"][3].replace("-", "")), x["key"][2])


def provider_rows(ctx, pid):
    return sorted((x for x in allocate(ctx) if x["key"][1] == pid), key=lambda x: _order(ctx, x))


def weeks(ctx):
    """{week label: [entries]} for weeks with rows from two or more providers."""
    out = {}
    for x in allocate(ctx):
        m = WEEK_SET.fullmatch(x["key"][2])
        if m:
            out.setdefault(m.group(1), []).append(x)
    return {w: xs for w, xs in out.items() if len({x["key"][1] for x in xs}) >= 2}


def week_rows(ctx, week):
    nm = render.names(ctx) | (render.w45_doc(ctx)[0].get("extra_names") or {})
    return sorted(weeks(ctx)[week], key=lambda x: (P.CATS.index(x["cat"]), nm.get(x["key"][1], x["key"][1]).lower(), x["key"][1], x["key"][2]))


def week_status(ctx):
    """{(provider, week): status} from content/week-status.json. Fails the build on an unknown provider or week, a bad or repeated entry, or a provider with a visible row that week."""
    if hasattr(ctx, "_week_status"):
        return ctx._week_status
    ids = {p["id"] for p in page_providers(ctx)}
    ws = weeks(ctx)
    out = {}
    for x in json.loads((ctx.content / "week-status.json").read_text())["week_status"]:
        k = (x.get("provider"), x.get("week"))
        have = {y["key"][1] for y in ws.get(k[1], [])}
        if k[0] not in ids or k[1] not in ws or x.get("status") not in ("not_run", "withheld") or k in out or k[0] in have:
            raise SystemExit(f"build failed: bad entry in content/week-status.json: {x}")
        out[k] = x["status"]
    ctx._week_status = out
    return out


def provider_status(ctx, pid):
    if pid in {x["provider"] for x in ctx.latest.get("exclusions") or []}:
        return "excluded"
    if provider_rows(ctx, pid):
        return "results"
    seen = _rows(ctx.latest) | _rows(pages_doc(ctx))
    return "withheld" if any(k[1] == pid for k in seen) else "no_result"


def no_result_categories(ctx, pid):
    have = {x["cat"] for x in provider_rows(ctx, pid)}
    return [c for c in next(p for p in ctx.providers if p["id"] == pid).get("categories") or [] if c not in have]


def week_n(ctx, week):
    return max(render.v(x["row"].get("set_rows")) or 0 for x in weeks(ctx)[week] if x["key"][2].startswith("news_"))


def week_dates(ctx, week):
    return sorted({x["key"][3] for x in weeks(ctx)[week]})


def week_sets(ctx, week):
    return sorted({x["key"][2] for x in weeks(ctx)[week]})


def c(ctx, sec, label):
    return ctx.doc.field(sec, label)


def cells(ctx, x):
    r = x["row"]
    flags = ", ".join(r.get("flags") or []) or "none"
    passed = render.link(render.run_log_url(ctx, r), f"{render.v(r['passed'])} of {render.v(r['attempted'])}")
    out = [(n, s, e(flags) if n == "Flags" else passed if n == "Passed / checks" else h) for n, s, h in render.w45_cells(ctx, x["cat"], x["i"], r)]
    return [(n, ("latest." + s if x["src"] == "latest" else s), h) for n, s, h in out]


def result_rows(ctx, pid):
    st, sec = provider_status(ctx, pid), PP
    rows = [render.w45_tr(x["key"][1], cells(ctx, x)) for x in provider_rows(ctx, pid)]
    label, cls = (c(ctx, sec, "Excluded"), "excluded") if st == "excluded" else (c(ctx, sec, "No result"), "no-result")
    span = len(render.W45_COLS) - 2
    rows += [f'<tr class="{cls}" data-provider="{e(pid)}" data-category="{e(cat)}"><th scope="row" data-label="Provider">{e(_name(ctx, pid))}</th>'
             f'<td data-label="Category">{e(cat)}</td><td data-label="Result" colspan="{span}">{e(label)}</td></tr>' for cat in no_result_categories(ctx, pid)]
    return rows


def table(rows):
    return f'<div class="tablewrap"><table class="dt"><thead><tr>{render.w45_head()}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def price_block(ctx, pid):
    p = next(p for p in ctx.providers if p["id"] == pid)
    h = f'<h2>{e(c(ctx, PP, "Price heading"))}</h2>'
    pr = next((r for r in P.price_rows(ctx.pricing, ctx.latest, ctx.providers) if r["provider"] == pid), None)
    if pr:
        sub = f'<span class="sub">{e(pr["tier_name"])}</span>' if pr.get("tier_name") else ""
        body = (f'<div class="mono price" data-src="price">{e(pr["price_display"])}{sub}</div>'
                f'<div class="mono checked">{e(c(ctx, PP, "Price last checked"))} <time datetime="{e(pr["checked_at"])}" data-src="checked_at">{e(pr["checked_at"])}</time> · '
                f'<a href="{e(pr["source_url"])}">{e(c(ctx, PP, "Price source link"))}</a></div>')
        return f'<section id="price"><div class="wrap"><div class="col">{h}{body}</div></div></section>'
    body = f'<p><a href="{e(p["pricing_url"])}">{e(c(ctx, PP, "Pricing page link"))}</a></p>'
    snap = ctx.content.parent / "data" / "prices" / f"{pid}.json"
    if snap.exists():
        day = json.loads(snap.read_text())["fetched_at"][:10]
        body += (f'<p>{e(c(ctx, PP, "Snapshot label"))} <time datetime="{day}" data-src="snapshot">{day}</time> · '
                 f'<a href="/data/prices/{e(pid)}.json">{e(c(ctx, PP, "Snapshot data link"))}</a></p>')
    else:
        body += f'<p>{e(c(ctx, PP, "No snapshot"))}</p>'
    return f'<section id="price"><div class="wrap"><div class="col">{h}{body}</div></div></section>'


def exclusion_block(ctx, pid):
    ex = next(x for x in ctx.latest["exclusions"] if x["provider"] == pid)
    ex = {k: ex[k] for k in ctx.exclusion_public if k in ex}
    lab = {"provider": "Exclusion provider label", "reason": "Exclusion reason label", "quote": "Exclusion quote label",
           "terms_url": "Exclusion terms label", "checked_at": "Exclusion checked label"}
    val = lambda k: f'<a href="{e(ex[k])}">{e(ex[k])}</a>' if k == "terms_url" else e(ex[k])
    dl = "".join(f'<dt>{e(c(ctx, PP, lab[k]))}</dt><dd data-field="{k}" data-src="exclusion.{k}">{val(k)}</dd>' for k in lab if k in ex)
    return f'<section id="exclusion"><div class="wrap"><div class="col"><h2>{e(c(ctx, PP, "Exclusion heading"))}</h2><dl>{dl}</dl></div></div></section>'


def provider_body(ctx, pid):
    p = next(p for p in ctx.providers if p["id"] == pid)
    st = provider_status(ctx, pid)
    top = (f'<p class="kicker">{e(c(ctx, PP, "Kicker"))}</p><h1>{e(p["name"])}</h1>'
           f'<p class="lede" data-status="{st}">{e(c(ctx, PP, "Status " + st))}</p>'
           f'<p>{e(c(ctx, PP, "Categories label"))} {e(", ".join(p.get("categories") or []))}</p>')
    notes = ""
    if pid == "brightdata":
        d = next(k[3] for k in WITHHELD if k[1] == pid)
        notes = f'<p class="lcopy" data-copy="brightdata-note">{e(c(ctx, PP, "Bright Data note"))} <time datetime="{d}" data-src="withheld_date">{e(render.day_label(d))}</time></p>'
    if pid == "firecrawl":
        notes = f'<p class="lcopy" data-copy="firecrawl-note" data-src="copy">{e(c(ctx, PP, "Firecrawl note"))}</p>'
    wk = sorted({m.group(1) for x in provider_rows(ctx, pid) if (m := WEEK_SET.fullmatch(x["key"][2])) and m.group(1) in weeks(ctx)}, reverse=True)
    links = "".join(f'<li><a href="/weeks/{w}/"><span data-src="week">{w}</span></a></li>' for w in wk)
    out = (render.hero(top, notes)
           + f'<section id="results"><div class="wrap"><div class="col"><h2>{e(c(ctx, PP, "Results heading"))}</h2></div>{table(result_rows(ctx, pid))}</div></section>')
    if st == "excluded":
        out += exclusion_block(ctx, pid)
    out += price_block(ctx, pid)
    out += (f'<section id="more"><div class="wrap"><div class="col"><p><a href="/methodology/">{e(c(ctx, PP, "Methodology link"))}</a></p>'
            + (f'<h2>{e(c(ctx, PP, "Weeks heading"))}</h2><ul>{links}</ul>' if links else "") + '</div></div></section>')
    return out


def providers_index_body(ctx):
    items = "".join(f'<li><a href="/providers/{e(p["id"])}/">{e(p["name"])}</a> <span data-status="{provider_status(ctx, p["id"])}">'
                    f'{e(c(ctx, PP, "Status " + provider_status(ctx, p["id"])))}</span></li>'
                    for p in sorted(page_providers(ctx), key=lambda p: p["name"].lower()))
    top = f'<p class="kicker">{e(c(ctx, PP, "Index kicker"))}</p><h1>{e(c(ctx, PP, "Index heading"))}</h1>'
    return render.hero(top) + f'<section><div class="wrap"><div class="col"><ul id="listing">{items}</ul></div></div></section>'


def week_body(ctx, week):
    xs = week_rows(ctx, week)
    have = {x["key"][1] for x in xs}
    ex = {x["provider"] for x in ctx.latest.get("exclusions") or []}
    n = week_n(ctx, week)
    dates = "".join(f'<li><time datetime="{d}" data-src="run_date">{e(render.day_label(d))}</time></li>' for d in week_dates(ctx, week))
    sets = ", ".join(f'<span data-src="set">{e(s)}</span>' for s in week_sets(ctx, week))
    top = (f'<p class="kicker">{e(c(ctx, WP, "Kicker"))}</p><h1>{e(c(ctx, WP, "Heading"))} <span data-src="week">{week}</span></h1>'
           f'<p>{e(c(ctx, WP, "Sets label"))} {sets} · n=<span data-src="set_rows">{n}</span></p>'
           f'<p>{e(c(ctx, WP, "Run dates label"))}</p><ul>{dates}</ul>')
    note = f'<p class="lcopy" data-copy="below-minimum">{e(c(ctx, WP, "Below minimum note"))}</p>' if n < MIN_N else ""
    label = {"not_run": "Not run", "withheld": "Withheld"}
    notrun_items = "".join(f'<li data-copy="not-run"><a href="/providers/{e(p["id"])}/">{e(p["name"])}</a>: {e(c(ctx, WP, "Excluded" if p["id"] in ex else label.get(week_status(ctx).get((p["id"], week)), "Unknown status")))}</li>'
                     for p in sorted(page_providers(ctx), key=lambda p: p["name"].lower()) if p["id"] not in have)
    notrun = f'<h2>{e(c(ctx, WP, "Not run heading"))}</h2><ul class="not-run">{notrun_items}</ul>' if notrun_items else ""
    named = "".join(f'<li><a href="/providers/{e(pid)}/">{e(_name(ctx, pid))}</a></li>' for pid in sorted(have, key=lambda i: _name(ctx, i).lower()))
    ws = sorted(weeks(ctx))
    i = ws.index(week)
    nav = ((f'<a href="/weeks/{ws[i - 1]}/" rel="prev">{e(c(ctx, WP, "Previous"))} <span data-src="week">{ws[i - 1]}</span></a>' if i else "")
           + (f' <a href="/weeks/{ws[i + 1]}/" rel="next">{e(c(ctx, WP, "Next"))} <span data-src="week">{ws[i + 1]}</span></a>' if i + 1 < len(ws) else ""))
    rows = [render.w45_tr(x["key"][1], cells(ctx, x)) for x in xs]
    return (render.hero(top, note)
            + f'<section id="rows"><div class="wrap"><div class="col"><h2>{e(c(ctx, WP, "Rows heading"))}</h2><p class="lcopy" data-copy="comparison">{e(c(ctx, WP, "Comparison"))}</p></div>{table(rows)}</div></section>'
            + f'<section id="not-run"><div class="wrap"><div class="col">{notrun}<h2>{e(c(ctx, WP, "Providers heading"))}</h2><ul>{named}</ul>'
              f'<p><a href="/methodology/">{e(c(ctx, WP, "Methodology link"))}</a></p><p class="week-nav">{nav}</p></div></div></section>')


def weeks_index_body(ctx):
    items = "".join(f'<li><a href="/weeks/{w}/"><span data-src="week">{w}</span></a> {e(c(ctx, WP, "Index sets label"))} {", ".join(f'<span data-src="set">{e(s)}</span>' for s in week_sets(ctx, w))} · '
                    f'n=<span data-src="set_rows">{week_n(ctx, w)}</span> · '
                    + ", ".join(f'<time datetime="{d}" data-src="run_date">{e(render.day_label(d))}</time>' for d in week_dates(ctx, w)) + "</li>"
                    for w in sorted(weeks(ctx), reverse=True))
    top = f'<p class="kicker">{e(c(ctx, WP, "Index kicker"))}</p><h1>{e(c(ctx, WP, "Index heading"))}</h1>'
    return render.hero(top) + f'<section><div class="wrap"><div class="col"><ul id="listing">{items}</ul></div></div></section>'


def jsonld(ctx, kind, key):
    """JSON-LD document (dict) for kind 'providers' | 'weeks' (index pages, key None), 'provider' (key id) or 'week' (key label)."""
    u = ctx.site_url
    sec = WP if kind in ("week", "weeks") else PP
    index = ("/weeks/" if sec == WP else "/providers/")
    crumbs = [(c(ctx, sec, "Home crumb"), u + "/"), (c(ctx, FL, "Weeks" if sec == WP else "Providers"), u + index)]
    if kind == "provider":
        crumbs.append((_name(ctx, key), f"{u}/providers/{key}/"))
        xs, path, ident = provider_rows(ctx, key), f"/providers/{key}/", _name(ctx, key)
    elif kind == "week":
        crumbs.append((key, f"{u}/weeks/{key}/"))
        xs, path, ident = weeks(ctx)[key], f"/weeks/{key}/", key
    else:
        xs, path, ident = [], index, None
    bc = {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": url} for i, (n, url) in enumerate(crumbs)]}
    if xs:
        dates = sorted(x["key"][3] for x in xs)
        main = {"@type": "Dataset", "name": f'{ident} {c(ctx, sec, "Dataset name")}', "description": f'{ident} {c(ctx, sec, "Dataset description")}', "url": u + path,
                "license": LICENSE, "creator": {"@type": "Organization", "name": "AgentWebIndex", "url": u + "/"}, "isAccessibleForFree": True,
                "temporalCoverage": f"{dates[0]}/{dates[-1]}", "measurementTechnique": u + "/methodology/",
                "isBasedOn": f"{render.DATA_REPO}/tree/{ctx.pins['data']}/bench/runs"}
    else:
        main = {"@type": "WebPage", "name": meta(ctx, kind, key)[0], "url": u + path, "description": meta(ctx, kind, key)[1]}
    return {"@context": "https://schema.org", "@graph": [bc, main]}


def meta(ctx, kind, key):
    """(title, description) for one page: the data identifier plus the copy string, so titles and descriptions are unique."""
    if kind == "provider":
        return f'{_name(ctx, key)} {c(ctx, PP, "Title")}', f'{_name(ctx, key)}: {c(ctx, PP, "Description")}'
    if kind == "week":
        return f'{key} {c(ctx, WP, "Title")}', f'{key}: {c(ctx, WP, "Description")}'
    sec, path = (WP, "/weeks/") if kind == "weeks" else (PP, "/providers/")
    return f'{c(ctx, sec, "Index title")} {path}', f'{path}: {c(ctx, sec, "Index description")}'


def pages(ctx):
    """[(path, title, description, body, json-ld dict)] for every new route."""
    out = [("/providers/", *meta(ctx, "providers", None), providers_index_body(ctx), jsonld(ctx, "providers", None))]
    out += [(f"/providers/{p['id']}/", *meta(ctx, "provider", p["id"]), provider_body(ctx, p["id"]), jsonld(ctx, "provider", p["id"])) for p in page_providers(ctx)]
    out.append(("/weeks/", *meta(ctx, "weeks", None), weeks_index_body(ctx), jsonld(ctx, "weeks", None)))
    out += [(f"/weeks/{w}/", *meta(ctx, "week", w), week_body(ctx, w), jsonld(ctx, "week", w)) for w in sorted(weeks(ctx), reverse=True)]
    return out


def ld_script(doc):
    return '<script type="application/ld+json">' + json.dumps(doc, ensure_ascii=True, sort_keys=True).replace("<", "\\u003c") + "</script>"
