"""Deterministic inline SVG charts of the Scoreboard page: thin 2px lines,
markers with a 2px surface ring, hairline grid, muted axis text, a native
<title> tooltip per marker. Colours come from the CSS variables of
theme/style.css (light and dark); no value is coloured by text."""
import html
import math

W, H = 430, 250
ML, MR, MT, MB = 54, 18, 14, 38


def fmt(v):
    """A value as the page shows it: 3 significant digits, never an exponent."""
    if v == 0:
        return "0"
    digits = max(0, 2 - int(math.floor(math.log10(abs(v)))))
    return f"{v:.{min(digits, 3)}f}"


def nice_max(top):
    """A round axis maximum with four even intervals."""
    if top <= 0:
        return 4.0, 1.0
    mag = 10 ** math.floor(math.log10(top / 4))
    for m in (1, 2, 2.5, 5, 10):
        if m * mag * 4 >= top:
            return m * mag * 4, m * mag
    return top, top / 4


def _x_positions(xs, log, extra=()):
    """x pixel of each value of xs (and of `extra`, mapped on the same scale, clamped to the plot)."""
    lo, hi = min(xs), max(xs)
    span = (math.log2(hi) - math.log2(lo)) if log and hi > lo else (hi - lo)
    out = {}
    for x in list(xs) + list(extra):
        if span == 0:
            frac = 0.5
        else:
            frac = ((math.log2(x) - math.log2(lo)) if log else (x - lo)) / span
        out[x] = ML + min(max(frac, 0.0), 1.0) * (W - ML - MR)
    return out


def chart(title, ylabel, xs, xlabels, series, log=False, yunit="", zone=None, xtitle=""):
    """series: [{name, pts: [(x, y)], cls, dash(bool), faint(bool), label(str|None)}] drawn in order,
    xs: the x values (concurrency or run index), xlabels: {x: text}."""
    ys = [y for s in series for _, y in s["pts"]]
    top, step = nice_max(max(ys) if ys else 1)
    px = _x_positions(xs, log, [zone[0]] if zone else ())
    py = lambda y: MT + (1 - y / top) * (H - MT - MB)  # noqa: E731
    out = [f'<svg class="sb-svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
           f'aria-label="{html.escape(title)}"><title>{html.escape(title)}</title>']
    if zone and zone[0] < max(xs):
        out.append(_zone(px[zone[0]], zone[1]))
    for i in range(5):
        v = i * step
        out.append(f'<line class="sb-grid" x1="{ML}" x2="{W - MR}" y1="{py(v):.1f}" y2="{py(v):.1f}"/>'
                   f'<text class="sb-tick" x="{ML - 6}" y="{py(v) + 4:.1f}" text-anchor="end">{fmt(v)}</text>')
    out.append(f'<line class="sb-axis" x1="{ML}" x2="{W - MR}" y1="{py(0):.1f}" y2="{py(0):.1f}"/>')
    for x in xs:
        out.append(f'<text class="sb-tick" x="{px[x]:.1f}" y="{H - MB + 16}" text-anchor="middle">'
                   f'{html.escape(xlabels[x])}</text>')
    out.append(f'<text class="sb-tick" x="{ML}" y="{MT - 2}" text-anchor="start">{html.escape(ylabel)}</text>')
    if xtitle:
        out.append(f'<text class="sb-tick" x="{W - MR}" y="{H - 4}" text-anchor="end">{html.escape(xtitle)}</text>')
    for s in series:
        out.append(_series(s, px, py, yunit))
    out.append("</svg>")
    return "".join(out)


def _zone(x_from, label):
    """The shaded zone right of x_from (concurrency above the profile's decode rows) with its label."""
    return (f'<rect class="sb-zone" x="{x_from:.1f}" y="{MT}" width="{W - MR - x_from:.1f}" height="{H - MT - MB}"><title>{html.escape(label)}</title></rect>'
            f'<text class="sb-zone-label" x="{W - MR - 4}" y="{MT + 12}" text-anchor="end">{html.escape(label)}</text>')


def _series(s, px, py, yunit):
    pts = [(px[x], py(y), x, y) for x, y in s["pts"]]
    if not pts:
        return ""
    cls = f'sb-line {s["cls"]}' + (" sb-dash" if s.get("dash") else "") + (" sb-faint" if s.get("faint") else "")
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y, _, _ in pts)
    out = [f'<polyline class="{cls}" fill="none" points="{path}"/>']
    if not s.get("faint"):
        for x, y, xv, yv in pts:
            tip = f'{s["name"]}, {s["xtext"][xv]}: {fmt(yv)}{yunit}'
            out.append(f'<circle class="sb-dot {s["cls"]}" cx="{x:.1f}" cy="{y:.1f}" r="4"><title>{html.escape(tip)}</title></circle>')
        if s.get("label"):
            x, y = pts[-1][0], pts[-1][1]
            out.append(f'<text class="sb-label" x="{x - 6:.1f}" y="{y - 9:.1f}" text-anchor="end">{html.escape(s["label"])}</text>')
    elif s.get("label"):
        x, y = pts[-1][0], pts[-1][1]
        out.append(f'<text class="sb-label sb-muted" x="{x - 4:.1f}" y="{y - 6:.1f}" text-anchor="end">{html.escape(s["label"])}</text>')
    return "".join(out)


def legend(entries):
    """entries: [(name, cls, dash, faint)] as an HTML legend row."""
    items = []
    for name, cls, dash, faint in entries:
        style = " sb-dash" if dash else ""
        faint_cls = " sb-faint" if faint else ""
        items.append(f'<span class="sb-key"><svg width="26" height="10" aria-hidden="true">'
                     f'<line class="sb-line {cls}{style}{faint_cls}" x1="1" x2="25" y1="5" y2="5"/></svg> {html.escape(name)}</span>')
    return f'<div class="sb-legend">{"".join(items)}</div>'


TW, TH = 320, 190
TML, TMR, TMT, TMB = 14, 14, 34, 30


def step_line(title, unit, points, higher):
    """The tracker chart: a stepped line of one metric over the milestones, a faint baseline and no other gridline,
    the first and the latest value as direct labels, the latest point in the accent colour and the history in grey.
    points: [{"label": x axis text, "value": y, "tip": tooltip}] oldest first, value None for a gap."""
    vals = [p["value"] for p in points if p["value"] is not None]
    top, _ = nice_max(max(vals) if vals else 1)
    n = len(points)
    px = lambda i: TML + 10 + (i / (n - 1) if n > 1 else 0.5) * (TW - TML - TMR - 20)  # noqa: E731
    py = lambda v: TMT + (1 - v / top) * (TH - TMT - TMB)  # noqa: E731
    out = [f'<svg class="sb-svg sb-step" viewBox="0 0 {TW} {TH}" role="img" aria-label="{html.escape(title)}">'
           f'<title>{html.escape(title)}</title>',
           f'<text class="sb-step-title" x="{TML}" y="16">{html.escape(title)}</text>',
           f'<line class="sb-axis" x1="{TML}" x2="{TW - TMR}" y1="{py(0):.1f}" y2="{py(0):.1f}"/>']
    have = [(i, p) for i, p in enumerate(points) if p["value"] is not None]
    if have:
        path = []
        for k, (i, p) in enumerate(have):
            x, y = px(i), py(p["value"])
            path.append(f"M{x:.1f},{y:.1f}" if k == 0 else f"H{x:.1f}V{y:.1f}")
        out.append(f'<path class="sb-line sb-prev sb-step-path" d="{"".join(path)}"/>')
        last_i = have[-1][0]
        for i, p in have:
            x, y = px(i), py(p["value"])
            last = i == last_i
            cls = "sb-dot sb-s1 sb-last" if last else "sb-dot sb-prev"
            out.append(f'<circle class="{cls}" cx="{x:.1f}" cy="{y:.1f}" r="{5 if last else 3.5}"><title>{html.escape(p["tip"])}</title></circle>')
        first_i, first_p = have[0]
        if len(have) > 1:
            out.append(f'<text class="sb-step-val sb-muted" x="{px(first_i):.1f}" y="{py(first_p["value"]) - 9:.1f}" '
                       f'text-anchor="{"start" if first_i == 0 else "middle"}">{fmt(first_p["value"])}</text>')
        lp = have[-1][1]
        out.append(f'<text class="sb-step-val sb-step-last" x="{px(last_i):.1f}" y="{py(lp["value"]) - 10:.1f}" '
                   f'text-anchor="{"end" if last_i == n - 1 else "middle"}">{fmt(lp["value"])}{html.escape(unit)}</text>')
    shown = set(range(n)) if n <= 6 else {0, n - 1} | set(range(0, n, max(1, round(n / 5))))
    for i, p in enumerate(points):
        if i in shown:
            anchor = "start" if i == 0 and n > 1 else ("end" if i == n - 1 and n > 1 else "middle")
            out.append(f'<text class="sb-tick" x="{px(i):.1f}" y="{TH - 10}" text-anchor="{anchor}">{html.escape(p["label"])}</text>')
    out.append("</svg>")
    return "".join(out)


SW, SH = 120, 28


def sparkline(values):
    """A 120 px sparkline of a series, the last point in the accent colour (for a compact card)."""
    vals = [v for v in values if v is not None]
    if not vals:
        return ""
    lo, hi = min(vals), max(vals)
    n = len(values)
    px = lambda i: 4 + (i / (n - 1) if n > 1 else 0.5) * (SW - 8)  # noqa: E731
    py = lambda v: 4 + (1 - ((v - lo) / (hi - lo) if hi > lo else 0.5)) * (SH - 8)  # noqa: E731
    pts = [(px(i), py(v)) for i, v in enumerate(values) if v is not None]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    x, y = pts[-1]
    return (f'<svg class="sb-spark" viewBox="0 0 {SW} {SH}" width="{SW}" height="{SH}" aria-hidden="true">'
            f'<polyline class="sb-line sb-prev" fill="none" points="{path}"/>'
            f'<circle class="sb-dot sb-s1" cx="{x:.1f}" cy="{y:.1f}" r="3"/></svg>')
