#!/usr/bin/env python3
"""The headline cards and the Performance tab (library of gen_board.py): a headline card, a status tile and the
improvement-over-time charts per model, every figure linked to its detail
page. Reads only the recorded measurements (perfdata.py); a field with no
record says "not measured yet", never a number. Design: content/perf-board-design.md."""
import html
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent))

import perfdata  # noqa: E402
from gen_scoreboard import delta, esc, code, get  # noqa: E402
from sb_charts import chart, fmt, legend  # noqa: E402

NOT_MEASURED = "not measured yet"
HEADLINES = [  # (point key, label, unit, higher is better)
    ("tokens_per_s_total", "Output throughput", "tok/s", True),
    ("tokens_per_s_per_gpu", "Per GPU", "tok/s per GPU", True),
    ("ttft_ms.p50", "Time to first token p50", "ms", False),
    ("tpot_ms.p50", "Time per output token p50", "ms", False),
]


def best_runs(records):
    """(latest run of the configuration of the newest sweep, the run before it in that configuration), at the workload the
    headline uses: the customer workload (8K/1K) when it has data, otherwise the latest."""
    runs = perfdata.runs(records, only=perfdata.default_workload(records))
    if not runs:
        return None, None
    latest = runs[-1]
    same = [r for r in runs if r["config_id"] == latest["config_id"]]
    return latest, (same[-2] if len(same) > 1 else None)


def headline_point(run):
    """The point of the run with the highest output throughput."""
    return max(run["points"], key=lambda p: p["tokens_per_s_total"])


def workload(point):
    d = point["dataset"]
    customer = " (the customer workload)" if (d["input_tokens"], d["output_tokens"]) == perfdata.CUSTOMER_WORKLOAD else ""
    return f"ISL/OSL {d['input_tokens']}/{d['output_tokens']} tokens{customer}, {d['requests']} requests, closed loop, streaming"


def queued(run, point):
    limit = run["config"]["profile"]["max_batch"]
    return (f" This point is above the profile's max batch ({limit} per rank): queue wait is part of its time to first token; the shape above the limit is not yet explained."
            if point["concurrency"] > limit else "")


def headline_cells(point, previous, detail):
    cells = []
    for key, label, unit, higher in HEADLINES:
        prev = None
        if previous:
            prev = next((get(p, key) for p in previous["points"] if p["concurrency"] == point["concurrency"]), None)
        change = delta(get(point, key), prev, higher) if prev is not None else "first milestone"
        cells.append(f'<a class="pf-metric" href="{detail}"><span class="pf-label">{esc(label)}</span>'
                     f'<span class="pf-value">{fmt(get(point, key))}</span><span class="pf-unit">{esc(unit)}</span>'
                     f'<span class="pf-change">{change}</span></a>')
    return "".join(cells)


def accuracy_line(model, records, status):
    scores = perfdata.accuracy(records)
    parts = [f"{esc(r['task'])} {esc(r['metric'].split(',')[-1])} {r['value']:.3f}"
             + (f" &plusmn; {r['stderr']:.3f}" if "stderr" in r else "") + f" ({r['samples']} samples)" for r in scores]
    measured = "; ".join(parts) if parts else NOT_MEASURED
    accepted = status.get(model, {}).get("accepted_by_owner")
    note = (f' Owner acceptance recorded {esc(accepted["date"])} (<a href="{esc(accepted["evidence"])}">evidence</a>).'
            if accepted else "")
    return f"{measured}.{note}" if parts or accepted else NOT_MEASURED


def tile(model, records, status, pretuned, latest):
    """Status tile rows: label, state, detail."""
    sha = latest["provenance"]["catalog_sha256"] if latest else None
    rows = [
        ("Serves and measured", "yes" if latest and all(p["failed_requests"] == 0 for p in latest["points"]) else NOT_MEASURED,
         f"last measured {latest['date_utc'][:10]}, git {code(latest['provenance']['git_sha'], 10)}" if latest else ""),
        ("Accuracy", accuracy_line(model, records, status), ""),
        ("Tuned", "yes, a tuned catalog was used" if sha else NOT_MEASURED, code(sha) if sha else ""),
        ("Pretuned catalog stored", "yes" if sha in pretuned else ("no" if sha else NOT_MEASURED),
         f"<code>{esc(pretuned[sha]['config'])} / {esc(pretuned[sha]['iteration'])}</code>" if sha in pretuned else ""),
    ]
    body = "".join(f"<tr><th>{esc(a)}</th><td>{b}</td><td>{c}</td></tr>" for a, b, c in rows)
    return f'<table class="pf-tile"><tbody>{body}</tbody></table>'


def headline_block(records, detail):
    """(html, latest run): the stated-workload line and the headline strip of the best measured point, or the empty state."""
    latest, previous = best_runs(records)
    if not latest:
        return f'<p class="pf-sub">Throughput, TTFT and TPOT: {NOT_MEASURED}.</p>', None
    point = headline_point(latest)
    sub = (f'<p class="pf-sub">Best measured output throughput, at concurrency {point["concurrency"]}. Workload: {esc(workload(point))}. '
           f'Milestone: {esc(latest["milestone"])}.{queued(latest, point)}</p>')
    return sub + f'<div class="pf-strip">{headline_cells(point, previous, detail)}</div>', latest


def card(model, records, status, pretuned, detail):
    """The index card of a model: headline block and status tile, linked to the model page."""
    block, latest = headline_block(records, detail)
    link = f'<p class="pf-sub"><a href="{esc(detail)}">All views of {esc(model)}</a></p>'
    return (f'<section class="pf-card" id="{esc(model)}"><h3>{esc(model)}</h3>{block}'
            f'{tile(model, records, status, pretuned, latest)}{link}</section>')


def trend_charts(data):
    """One chart per headline metric: each model at its headline concurrency over its milestones."""
    series = {key: [] for key, *_ in HEADLINES}
    longest = 0
    for slot, model in enumerate(perfdata.models(data)[:3]):
        latest, _ = best_runs(data[model])
        if not latest:
            continue
        conc = headline_point(latest)["concurrency"]
        runs = [r for r in perfdata.runs(data[model], only=latest["workload"]) if r["config_id"] == latest["config_id"]]
        longest = max(longest, len(runs))
        for key, *_ in HEADLINES:
            pts = [(i, get(p, key)) for i, r in enumerate(runs) for p in r["points"] if p["concurrency"] == conc]
            xt = {i: f"M{i + 1} {r['date_utc'][:10]}" for i, r in enumerate(runs)}
            series[key].append({"name": f"{model}, C={conc}", "pts": pts, "cls": f"sb-s{slot + 1}", "xtext": xt, "label": None})
    if not longest:
        return f"Trends: {NOT_MEASURED}."
    xs = list(range(longest))
    xl = {i: f"M{i + 1}" for i in xs}
    figs = []
    for key, label, unit, _ in HEADLINES:
        names = [(s["name"], s["cls"], False, False) for s in series[key]]
        figs.append(f'<figure class="sb-fig">{chart(f"{label} ({unit}) by milestone", unit, xs, xl, series[key], yunit=" " + unit)}{legend(names)}</figure>')
    return '<div class="sb-grid-charts">' + "".join(figs) + "</div>"
