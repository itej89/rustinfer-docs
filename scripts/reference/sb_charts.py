"""Deterministic inline SVG charts of the Scoreboard page: thin 2px lines,
markers with a 2px surface ring, hairline grid, muted axis text, a native
<title> tooltip per marker. Colours come from the CSS variables of
theme/style.css (light and dark); no value is coloured by text."""
import html
import math

W, H = 640, 360
ML, MR, MT, MB = 62, 18, 24, 44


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


PW, PH = 760, 440


def pareto(title, series, xtitle, ytitle, vlines=()):
    """Throughput per GPU (y) against interactivity (x): one polyline per series in point order, a marker per point labelled
    with its concurrency; a queued point (above the profile's max batch) has a hollow marker. A series with `dash` is a
    reference (the published incumbent or the computed bound): dashed, small markers, no concurrency label. `vlines`:
    [(x, label)] vertical target lines.
    series: [{name, cls, pts: [(x, y, label, queued, tip)], dash(bool)}]."""
    pts = [p for s in series for p in s["pts"]]
    xmax, xstep = nice_max(max([p[0] for p in pts] + [x for x, _ in vlines] or [1]))
    ymax, ystep = nice_max(max((p[1] for p in pts), default=1))
    px = lambda x: ML + x / xmax * (PW - ML - MR)  # noqa: E731
    py = lambda y: MT + (1 - y / ymax) * (PH - MT - MB)  # noqa: E731
    out = [f'<svg class="sb-svg" viewBox="0 0 {PW} {PH}" width="{PW}" height="{PH}" role="img" aria-label="{html.escape(title)}">'
           f'<title>{html.escape(title)}</title>']
    for i in range(5):
        out.append(f'<line class="sb-grid" x1="{ML}" x2="{PW - MR}" y1="{py(i * ystep):.1f}" y2="{py(i * ystep):.1f}"/>'
                   f'<text class="sb-tick" x="{ML - 6}" y="{py(i * ystep) + 4:.1f}" text-anchor="end">{fmt(i * ystep)}</text>'
                   f'<text class="sb-tick" x="{px(i * xstep):.1f}" y="{PH - MB + 16}" text-anchor="middle">{fmt(i * xstep)}</text>')
    out.append(f'<line class="sb-axis" x1="{ML}" x2="{PW - MR}" y1="{py(0):.1f}" y2="{py(0):.1f}"/>'
               f'<text class="sb-tick" x="{ML}" y="{MT - 2}">{html.escape(ytitle)}</text>'
               f'<text class="sb-tick" x="{PW - MR}" y="{PH - 4}" text-anchor="end">{html.escape(xtitle)}</text>')
    for x, label in vlines:
        out.append(f'<line class="sb-target" x1="{px(x):.1f}" x2="{px(x):.1f}" y1="{MT}" y2="{py(0):.1f}"><title>{html.escape(label)}</title></line>'
                   f'<text class="sb-plabel sb-target-label" x="{px(x) + 4:.1f}" y="{MT + 10}">{html.escape(label)}</text>')
    for s in series:
        dash = s.get("dash", False)
        path = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y, *_ in s["pts"])
        out.append(f'<polyline class="sb-line {s["cls"]}{" sb-dash" if dash else ""}" fill="none" points="{path}"/>')
        for x, y, label, queued, tip in s["pts"]:
            cls = f'sb-dot {s["cls"]}' + (" sb-dot-q" if queued else "") + (" sb-dot-ref" if dash else "")
            r = 3 if dash else 4.5
            out.append(f'<circle class="{cls}" cx="{px(x):.1f}" cy="{py(y):.1f}" r="{r}"><title>{html.escape(tip)}</title></circle>'
                       + ("" if dash or not label else f'<text class="sb-plabel" x="{px(x) + 6:.1f}" y="{py(y) - 7:.1f}">{html.escape(label)}</text>'))
    out.append("</svg>")
    return "".join(out)
