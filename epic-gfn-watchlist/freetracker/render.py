"""The page. One static HTML file, no JavaScript, readable at 390px.

Layout is one column all the way down, so a 390px phone gets the same order as
a desktop and nothing scrolls sideways. Each game is one row: name, service,
when it leaves, how many days that is, and a flag when it is under a week.
"""

import html

from freetracker import promises as P

STYLE = """
:root {
  color-scheme: dark;
  --bg: #12151a;
  --card: #1b2027;
  --ink: #eef2f7;
  --muted: #a7b0bd;
  --line: #2b323c;
  --accent: #7cc4ff;
  --warn: #ffb454;
  --warn-bg: #3a2a16;
  --bad: #ff8b8b;
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font: 17px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
        "Helvetica Neue", Arial, sans-serif;
}
main { max-width: 46rem; margin: 0 auto; padding: 16px 14px 48px; }
h1 { font-size: 1.55rem; line-height: 1.2; margin: 0 0 4px; }
h2 { font-size: 1.15rem; margin: 0 0 2px; }
h3 { font-size: 1rem; margin: 0 0 2px; }
p { margin: 0 0 8px; }
a { color: var(--accent); }
.built, .hint, .note, .why { color: var(--muted); font-size: 0.86rem; }
.built { margin-bottom: 18px; }
.week {
  background: var(--card);
  border: 1px solid var(--line);
  border-left: 4px solid var(--accent);
  border-radius: 10px;
  padding: 12px 14px;
  margin-bottom: 20px;
}
.week p { margin: 4px 0 0; font-size: 1.02rem; }
section { margin-bottom: 26px; }
.head { display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline;
        border-bottom: 1px solid var(--line); padding-bottom: 6px; margin-bottom: 10px; }
.head .count { color: var(--muted); font-size: 0.82rem; }
.rows { list-style: none; margin: 0; padding: 0; }
.row {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 10px 12px;
  margin-bottom: 8px;
}
.row.urgent { border-left: 4px solid var(--warn); }
.row.gone { border-left: 4px solid var(--bad); opacity: 0.75; }
.row.ranked { border-left: 4px solid var(--accent); }
.row.urgent.ranked { border-left: 4px solid var(--warn); }
.row.ranked .row-top .badge:first-child {
  background: #243244; color: var(--accent); font-weight: 700;
  font-size: 0.85rem; min-width: 1.9em; text-align: center;
  font-variant-numeric: tabular-nums;
}
.row-top { display: flex; flex-wrap: wrap; gap: 4px 8px; align-items: baseline; }
.row .title { font-weight: 600; overflow-wrap: anywhere; }
.badge {
  font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.04em;
  background: #222934; color: var(--muted); border-radius: 999px;
  padding: 2px 8px; white-space: nowrap;
}
.row-bottom { display: flex; flex-wrap: wrap; gap: 4px 12px; margin-top: 4px;
              font-size: 0.9rem; color: var(--muted); }
.row-bottom .days { color: var(--ink); font-weight: 600; }
.flag { color: var(--warn); font-weight: 700; }
.flag.gone { color: var(--bad); }
.src {
  font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.04em;
  border: 1px solid var(--warn); color: var(--warn); border-radius: 999px;
  padding: 1px 8px; white-space: nowrap;
}
.disagree {
  margin-top: 6px; padding: 8px 10px; border-radius: 8px;
  background: var(--warn-bg); border: 1px solid #6b4a1d;
}
.disagree p { margin: 0 0 4px; font-size: 0.86rem; color: var(--ink); }
.disagree ul { margin: 0; padding-left: 18px; font-size: 0.86rem; color: var(--ink); }
.disagree li { margin-bottom: 2px; }
.tp { color: var(--warn); }
.row .note, .row .why { margin-top: 4px; }
.counts {
  display: flex; flex-wrap: wrap; gap: 6px 8px; margin: 0 0 18px; padding: 0;
  list-style: none;
}
.counts li {
  background: var(--card); border: 1px solid var(--line); border-radius: 8px;
  padding: 6px 10px; font-size: 0.84rem;
}
.counts b { display: block; font-size: 1.05rem; }
.missing { color: var(--muted); font-size: 0.9rem; margin: 0 0 8px; }
table { width: 100%; border-collapse: collapse; font-size: 0.86rem;
        table-layout: fixed; }
th, td { text-align: left; padding: 7px 6px; border-bottom: 1px solid var(--line);
         vertical-align: top; overflow-wrap: anywhere; }
th { color: var(--muted); font-weight: 600; }
.stale { color: var(--warn); }
footer { color: var(--muted); font-size: 0.8rem; border-top: 1px solid var(--line);
         padding-top: 10px; }
@media (min-width: 34rem) {
  .row-bottom .days { margin-left: auto; }
}
@media (max-width: 34rem) {
  /* The sources table stacks on a phone: one block per source, labels kept
     inline, so nothing has to scroll sideways to be read. */
  table, thead, tbody, tr, th, td { display: block; width: 100%; }
  thead { display: none; }
  tr { border-bottom: 1px solid var(--line); padding: 10px 0; }
  td { border: 0; padding: 2px 0; }
  td::before { content: attr(data-label) ": "; color: var(--muted); }
}
"""


def _e(value):
    return html.escape(str(value if value is not None else ""), quote=True)


def _flag(promise, on_date):
    days = P.days_left(promise, on_date)
    if days is None:
        return ""
    if days < 0:
        return '<span class="flag gone">gone</span>'
    if days <= P.WEEK_DAYS:
        label = "under a week" if days > 0 else "last day"
        return f'<span class="flag">{label}</span>'
    return ""


def row_html(row, on_date, ranked=False, rank=None):
    promise = row.get("promise") or {}
    days = P.days_left(promise, on_date)
    classes = ["row"]
    if ranked:
        classes.append("ranked")
    if days is not None and days < 0:
        classes.append("gone")
    elif P.is_urgent(promise, on_date):
        classes.append("urgent")
    origin = promise.get("origin")
    title = _e(row["title"])
    if row.get("url"):
        title = f'<a href="{_e(row["url"])}">{title}</a>'
    rank_html = f'<span class="badge">{rank}</span>' if rank else ""
    note = row.get("note") or ""
    why = ""
    if promise.get("kind") == "unknown":
        why = promise.get("note") or ""
    elif origin == "third-party":
        why = promise.get("note") or "Third-party leaving date, not the service."
    elif promise.get("note"):
        why = promise.get("note")
    tag = ""
    if P.is_third_party(promise):
        tag = (f'<span class="src">third party &middot; '
               f'{_e(P.source_name(promise))}</span>')
    parts = [
        f'<li class="{" ".join(classes)}">',
        '<div class="row-top">', rank_html,
        f'<span class="title">{title}</span>',
        f'<span class="badge">{_e(row.get("service"))}</span>',
        "</div>",
        '<div class="row-bottom">',
        f'<span class="leaves">leaves {_e(P.leaves_label(promise))}</span>',
        f'<span class="days">{_e(P.days_label(promise, on_date))}</span>',
        tag,
        _flag(promise, on_date),
        "</div>",
    ]
    if note:
        parts.append(f'<p class="note">{_e(note)}</p>')
    if why:
        parts.append(f'<p class="why">{_e(why)}</p>')
    if promise.get("agreeing"):
        names = ", ".join(promise["agreeing"])
        parts.append(
            f'<p class="why">Also confirmed by {_e(names)}, which gives the same date.</p>'
        )
    parts.append(_disagreement_html(promise))
    parts.append("</li>")
    return "".join(parts)


def _disagreement_html(promise):
    """Both dates, side by side, when two third parties do not agree.

    Nothing is hidden and nothing is picked quietly: each line names its own
    source, and the page says which date the order uses and why.
    """
    others = promise.get("others") or []
    if not others:
        return ""
    lines = [f"{_e(P.source_name(promise))} says "
             f"{_e(P.leaves_label(promise))}"]
    for other in others:
        lines.append(f"{_e(P.source_name(other))} says "
                     f"{_e(P.leaves_label(other))}")
    items = "".join(f"<li>{line}</li>" for line in lines)
    return (
        '<div class="disagree">'
        "<p>Two third-party dates disagree. Both are shown. "
        "The earlier date is used for the order, so the game is not missed.</p>"
        f"<ul>{items}</ul>"
        "</div>"
    )


def _counts_html(rows, metas, on_date):
    items = []
    for meta in metas:
        if not meta.get("section", True):
            continue
        items.append(
            f'<li><b>{meta["count"]}</b>{_e(meta["name"])}</li>'
        )
    dated = sum(1 for row in rows if row["promise"]["kind"] == "day")
    unknown = sum(1 for row in rows if row["promise"]["kind"] == "unknown")
    month = sum(1 for row in rows if row["promise"]["kind"] == "month")
    items.append(f'<li><b>{len(rows)}</b>all rows</li>')
    items.append(f'<li><b>{dated}</b>with a date</li>')
    if month:
        items.append(f'<li><b>{month}</b>month only</li>')
    items.append(f'<li><b>{unknown}</b>unknown end</li>')
    items.append(
        f'<li><b>{sum(1 for row in rows if P.is_urgent(row["promise"], on_date))}'
        "</b>under a week</li>"
    )
    return '<ul class="counts">' + "".join(items) + "</ul>"


def _unknown_reasons(rows):
    """Group the unknown rows by why they are unknown."""
    reasons = {}
    for row in rows:
        if row["promise"]["kind"] != "unknown":
            continue
        reason = row["promise"].get("note") or "No end date published."
        reasons.setdefault(reason, []).append(row["title"])
    return reasons


def _service_section(meta, rows, on_date):
    parts = [
        "<section>",
        '<div class="head">',
        f'<h2>{_e(meta["name"])}</h2>',
        f'<span class="count">{meta["count"]} rows, {_e(meta["tier"]) if meta.get("tier") else ""}</span>',
        "</div>",
    ]
    if not rows:
        reason = meta.get("error") or "the source returned no rows"
        parts.append(f'<p class="missing">Nothing could be read this run: {_e(reason)}</p>')
        parts.append("</section>")
        return "".join(parts)
    # A service list reads soonest-first like the play order, but a title that
    # already left goes to the end: still visible, never in the way.
    ordered = sorted(rows, key=lambda row: (
        (P.days_left(row["promise"], on_date) or 0) < 0,
        P.order_key(row, on_date),
    ))
    parts.append('<ul class="rows">')
    parts.extend(row_html(row, on_date) for row in ordered)
    parts.append("</ul>")
    reasons = _unknown_reasons(rows)
    if reasons:
        bits = []
        for reason, titles in reasons.items():
            bits.append(f'{len(titles)} unknown: {_e(reason)}')
        parts.append(f'<p class="missing">{" ".join(bits)}</p>')
    if meta.get("note"):
        parts.append(f'<p class="missing">{_e(meta["note"])}</p>')
    parts.append("</section>")
    return "".join(parts)


def _sources_table(metas):
    rows = []
    for meta in metas:
        state = "read this run"
        if meta.get("stale"):
            last = meta.get("last_good") or "an earlier run"
            state = f'<span class="stale">stale, last good {_e(last)}</span>'
        name = _e(meta["name"])
        if meta.get("third_party"):
            name = f'<span class="tp">third party</span><br>{name}'
        rows.append(
            "<tr>"
            f'<td data-label="Service"><a href="{_e(meta.get("url"))}">{name}</a></td>'
            f'<td data-label="Source">{_e(meta.get("source"))}</td>'
            f'<td data-label="How reliable">{_e(meta.get("reliability"))}</td>'
            f'<td data-label="This run">{state}</td>'
            "</tr>"
        )
    return (
        "<table><thead><tr><th>Service</th><th>Source</th>"
        "<th>How reliable its dates are</th><th>This run</th></tr></thead>"
        "<tbody>" + "".join(rows) + "</tbody></table>"
    )


def render_page(data, order, on_date, week_sentence, list_count=0):
    metas = data["sources"]
    sections = [meta for meta in metas if meta.get("section", True)]
    rows = data["rows"]
    parts = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta name="color-scheme" content="dark">',
        f"<title>Free game tracker, {on_date.isoformat()}</title>",
        f"<style>{STYLE}</style>",
        "</head>",
        "<body><main>",
        "<h1>Free game tracker</h1>",
        f'<p class="built">Built {_e(data.get("built"))} for {_e(on_date.isoformat())}. '
        f"{len(rows)} games across {len(sections)} services.</p>",
    ]
    parts.append('<section class="week">')
    parts.append("<h2>What to play this week</h2>")
    parts.append(f"<p>{_e(week_sentence)}</p>")
    parts.append("</section>")
    parts.append('<section id="play-order">')
    parts.append('<div class="head"><h2>Your play order</h2>'
                 f'<span class="count">{len(order)} of {list_count} '
                 "games on your list</span></div>")
    parts.append('<p class="hint">Top row first: it runs out soonest. '
                 "Under a week is flagged.</p>")
    if order:
        parts.append('<ul class="rows">')
        for index, row in enumerate(order, 1):
            parts.append(row_html(row, on_date, ranked=True, rank=index))
        parts.append("</ul>")
    else:
        parts.append('<p class="missing">No game on your list is on a tracked '
                     "service this week. Add titles to data/my-list.txt.</p>")
    parts.append("</section>")
    parts.append(_counts_html(rows, metas, on_date))
    for meta in sections:
        service_rows = [row for row in rows if row["service_key"] == meta["key"]]
        parts.append(_service_section(meta, service_rows, on_date))
    parts.append("<section><h2>Where these dates come from</h2>"
                 '<p class="hint">One line per source. A date is only shown '
                 "when the source states it.</p>")
    parts.append(_sources_table(metas))
    parts.append("</section>")
    parts.append(
        '<footer><p>Built from public sources, no login and no keys. '
        "A date that is not published is shown as unknown, never guessed. "
        "Claiming and playing are your own clicks.</p></footer>"
    )
    parts.append("</main></body></html>")
    return "\n".join(parts)
