"""The page. One static HTML file, no JavaScript, readable at 390px.

Two blocks, cut by the data and not by taste:

  deadlines   every game with an end date, one true line each: the year, how
              many days are left, and what it costs. Soonest first.
  no end      every game that never expires, as one compact line per service,
              because there is nothing to play before.

No controls. The order of the page is the whole interface.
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
h2 { font-size: 1.12rem; margin: 0; }
p { margin: 0 0 8px; }
a { color: var(--accent); }
.sum { color: var(--muted); font-size: 0.88rem; margin-bottom: 18px; }
.hint { color: var(--muted); font-size: 0.86rem; }
.week {
  background: var(--card);
  border: 1px solid var(--line);
  border-left: 4px solid var(--accent);
  border-radius: 10px;
  padding: 12px 14px;
  margin-bottom: 22px;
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
  margin-bottom: 6px;
}
.row.urgent { border-left: 4px solid var(--warn); }
.row.gone { border-left: 4px solid var(--bad); opacity: 0.8; }
.row.ranked { border-left: 4px solid var(--accent); }
.row.urgent.ranked { border-left: 4px solid var(--warn); }
.line { margin: 0; font-size: 1rem; overflow-wrap: anywhere; }
.line .title { font-weight: 600; }
.line .when { color: var(--ink); }
.line .cost { color: var(--muted); }
.meta {
  display: flex; flex-wrap: wrap; gap: 2px 10px; align-items: baseline;
  margin: 6px 0 0; font-size: 0.86rem;
}
.meta > span { white-space: nowrap; }
.meta .svc { color: var(--muted); font-weight: 600; }
.meta .retain { color: var(--muted); }
.rank {
  display: inline-block; background: #243244; color: var(--accent);
  font-weight: 700; font-size: 0.8rem; min-width: 1.6em; text-align: center;
  border-radius: 6px; padding: 0 5px; margin-right: 4px;
  font-variant-numeric: tabular-nums;
}
.flag { color: var(--warn); font-weight: 700; }
.flag.gone { color: var(--bad); }
.src { color: var(--warn); font-size: 0.76rem; }
.disagree {
  margin-top: 6px; padding: 8px 10px; border-radius: 8px;
  background: var(--warn-bg); border: 1px solid #6b4a1d;
}
.disagree p { margin: 0 0 4px; font-size: 0.86rem; color: var(--ink); }
.disagree ul { margin: 0; padding-left: 18px; font-size: 0.86rem; color: var(--ink); }
.compact { font-size: 0.9rem; color: var(--muted); margin-bottom: 10px; }
.compact b { color: var(--ink); }
.missing { color: var(--muted); font-size: 0.9rem; margin: 0 0 8px; }
.tp { color: var(--warn); }
table { width: 100%; border-collapse: collapse; font-size: 0.86rem;
        table-layout: fixed; }
th, td { text-align: left; padding: 7px 6px; border-bottom: 1px solid var(--line);
         vertical-align: top; overflow-wrap: anywhere; }
th { color: var(--muted); font-weight: 600; }
.stale { color: var(--warn); }
footer { color: var(--muted); font-size: 0.8rem; border-top: 1px solid var(--line);
         padding-top: 10px; }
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


def _long_date(iso):
    """15 Dec 2026. The year is always there, so a date can never be read wrong."""
    try:
        date = P.dt.date.fromisoformat(iso)
    except (ValueError, TypeError):
        return ""
    return f"{date.day} {P.SHORT_MONTHS[date.month]} {date.year}"


def _long_month(month):
    """January 2027."""
    try:
        year, number = month.split("-")
        return f"{P.MONTH_LABELS[int(number)]} {year}"
    except (ValueError, KeyError):
        return ""


def started(row, on_date):
    """False for a game that is not free yet, so it cannot be said to leave."""
    joined = row.get("joined")
    if not joined:
        return True
    try:
        return P.dt.date.fromisoformat(joined) <= on_date
    except (ValueError, TypeError):
        return True


def deadline_text(row, on_date):
    """One true line for a deadline: when, how long, and what it costs."""
    promise = row.get("promise") or {}
    days = P.days_left(promise, on_date)
    bits = []
    # What ends is not always the game. Epic and Plus close the window to
    # claim: a claimed copy stays, so "leaves" would be false there.
    claim = row.get("ends") == "claim"
    if promise.get("kind") == "month":
        bits.append(("claim by " if claim else "leaves ")
                    + _long_month(promise.get("month", "")))
        bits.append("a month promise")
    elif promise.get("kind") == "day":
        date = _long_date(promise.get("until", ""))
        if not started(row, on_date):
            bits.append(f"free from {date}")
            bits.append(f"starts in {days} days" if days != 1 else "starts tomorrow")
        elif days is not None and days < 0:
            bits.append(("claim closed " if claim else "left ") + date)
            bits.append(P.days_phrase(days))
        else:
            bits.append(("claim by " if claim else "leaves ") + date)
            bits.append(P.days_phrase(days))
    else:
        bits.append("no end date")
    cost = row.get("cost") or row.get("tier")
    if cost:
        bits.append(cost)
    return ", ".join(bits)


def _meta_html(row, on_date):
    """The fixed second line: the service first, then the labels.

    No separator follows the service name, and every label is one unbroken
    unit, so nothing splits a name from its dot or a flag between its words.
    """
    promise = row.get("promise") or {}
    days = P.days_left(promise, on_date)
    items = [f'<span class="svc">{_e(row.get("service"))}</span>']
    if P.is_urgent(promise, on_date):
        items.append('<span class="flag">under a week</span>')
    elif days is not None and days < 0:
        items.append('<span class="flag gone">gone</span>')
    if row.get("retain"):
        items.append(f'<span class="retain">{_e(row["retain"])}</span>')
    if P.is_third_party(promise):
        items.append(
            f'<span class="src">third party &middot; '
            f'{_e(P.provenance(promise))}</span>'
        )
    return '<p class="meta">' + " ".join(items) + "</p>"


def row_html(row, on_date, ranked=False, rank=None):
    """One card: a deadline sentence, then one fixed line of labels."""
    promise = row.get("promise") or {}
    days = P.days_left(promise, on_date)
    classes = ["row"]
    if ranked:
        classes.append("ranked")
    if days is not None and days < 0:
        classes.append("gone")
    elif P.is_urgent(promise, on_date):
        classes.append("urgent")
    title = _e(row["title"])
    if row.get("url"):
        title = f'<a class="title" href="{_e(row["url"])}">{title}</a>'
    else:
        title = f'<span class="title">{title}</span>'
    lead = f'<span class="rank">{rank}</span> ' if rank else ""
    parts = [
        f'<li class="{" ".join(classes)}">',
        f'<p class="line">{lead}{title} <span class="when">&middot; '
        f'{_e(deadline_text(row, on_date))}</span></p>',
        _meta_html(row, on_date),
    ]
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


def _deadline_rows(rows, order, on_date):
    """Dated rows, soonest first, with the ones already gone at the end."""
    seen = {(row["service_key"], row["title"]) for row in order}
    rest = [
        row for row in rows
        if row["promise"]["kind"] in ("day", "month")
        and (row["service_key"], row["title"]) not in seen
    ]
    return sorted(rest, key=lambda row: (
        (P.days_left(row["promise"], on_date) or 0) < 0,
        P.order_key(row, on_date),
    ))


def _no_end_block(rows, service_order, on_date):
    """Every game that never expires, one compact line per service."""
    no_end = [row for row in rows
              if row["promise"]["kind"] == "unknown"
              and row.get("service_key") != "luna_tracker"]
    if not no_end:
        return ""
    grouped = {}
    for row in no_end:
        grouped.setdefault(row["service"], []).append(row)
    parts = [
        '<section id="no-end">',
        '<div class="head"><h2>No end date</h2>'
        f'<span class="count">{len(no_end)} games</span></div>',
        '<p class="hint">These never expire, so there is nothing to play '
        "before a deadline. Listed for completeness.</p>",
    ]
    # A service with no meta still gets its line, so no row can be lost.
    order = list(service_order) + [name for name in grouped
                                   if name not in service_order]
    for service in order:
        items = grouped.get(service)
        if not items:
            continue
        items = sorted(items, key=lambda row: row["title"].lower())
        links = []
        for row in items:
            title = _e(row["title"])
            if row.get("url"):
                links.append(f'<a href="{_e(row["url"])}">{title}</a>')
            else:
                links.append(title)
        parts.append(
            f'<p class="compact"><b>{_e(service)}</b> ({len(items)}): '
            + ", ".join(links) + "</p>"
        )
    parts.append("</section>")
    return "".join(parts)


def _sources_table(metas):
    rows = []
    for meta in metas:
        state = "read this run"
        if meta.get("stale"):
            last = meta.get("last_good") or "an earlier run"
            state = f'<span class="stale">stale, last good {_e(last)}</span>'
        elif not meta.get("count") and meta.get("note"):
            # A source with nothing behind it says why, so an empty row is not
            # read as a failed read.
            state = f"0 rows: {_e(meta['note'])}"
        name = _e(meta["name"])
        if meta.get("third_party"):
            name = f'<span class="tp">third party</span><br>{name}'
        rows.append(
            "<tr>"
            f'<td data-label="Service"><a href="{_e(meta.get("url"))}">{name}</a></td>'
            f'<td data-label="Source">{_e(meta.get("source"))}</td>'
            f'<td data-label="How reliable">{_e(meta.get("reliability"))}</td>'
            f"<td data-label=\"This run\">{state}</td>"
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
    dated = [row for row in rows if row["promise"]["kind"] in ("day", "month")]
    no_end = [row for row in rows if row["promise"]["kind"] == "unknown"]
    leaving = _deadline_rows(rows, order, on_date)
    service_order = [meta["name"] for meta in sections]
    date_label = f"{on_date.day} {P.SHORT_MONTHS[on_date.month]} {on_date.year}"

    parts = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta name="color-scheme" content="dark">',
        f"<title>Free game tracker, {_e(date_label)}</title>",
        f"<style>{STYLE}</style>",
        "</head>",
        "<body><main>",
        "<h1>Free game tracker</h1>",
        f'<p class="sum">{len(dated)} with a deadline, {len(no_end)} with no '
        f"end date. Checked {_e(date_label)}.</p>",
    ]
    parts.append('<section class="week">')
    parts.append("<h2>What to play this week</h2>")
    parts.append(f"<p>{_e(week_sentence)}</p>")
    parts.append("</section>")
    parts.append('<section id="play-order">')
    parts.append('<div class="head"><h2>Your play order</h2>'
                 f'<span class="count">{len(order)} of {list_count} '
                 "games on your list</span></div>")
    parts.append('<p class="hint">Top row first: it runs out soonest.</p>')
    if order:
        parts.append('<ul class="rows">')
        for index, row in enumerate(order, 1):
            parts.append(row_html(row, on_date, ranked=True, rank=index))
        parts.append("</ul>")
    else:
        parts.append('<p class="missing">No game on your list is on a tracked '
                     "service this week. Add titles to data/my-list.txt.</p>")
    parts.append("</section>")
    parts.append('<section id="leaving">')
    parts.append('<div class="head"><h2>Also leaving</h2>'
                 f'<span class="count">{len(leaving)} not on your list</span>'
                 "</div>")
    if leaving:
        parts.append('<ul class="rows">')
        parts.extend(row_html(row, on_date) for row in leaving)
        parts.append("</ul>")
    else:
        parts.append('<p class="missing">Nothing else has a deadline this run.'
                     "</p>")
    parts.append("</section>")
    parts.append(_no_end_block(rows, service_order, on_date))
    parts.append("<section><h2>Where these dates come from</h2>"
                 '<p class="hint">One line per source. A date is shown only '
                 "when the source states it.</p>")
    parts.append(_sources_table(metas))
    parts.append("</section>")
    parts.append(
        '<footer><p>Built from public sources, no login and no keys. '
        "A date that is not published is left out, never guessed. "
        "Claiming and playing are your own clicks.</p></footer>"
    )
    parts.append("</main></body></html>")
    return "\n".join(parts)
