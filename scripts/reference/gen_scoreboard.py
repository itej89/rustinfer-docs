#!/usr/bin/env python3
"""The Model Scoreboard tab (library of gen_board.py): our own measured performance per model and run
configuration, read from docs/perf/history/<model>.jsonl of the rustinfer
checkout (perfdata.py). Concurrency curves (tokens/s total and per GPU, TTFT
and TPOT p50 and p99), the improvement over time at fixed concurrencies with
the milestone labels, the delta tables against the previous milestone and the
baseline, per-op rows, and the provenance of every run with the pretuned
catalogue iteration it ran on. Own measurements only: no other system is
measured, named or compared."""
import html
import pathlib
import re
import sys

import markdown

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent))

import perfdata  # noqa: E402
from sb_charts import chart, fmt, legend, pareto  # noqa: E402

METRICS = [  # (key in a point, title, unit, higher is better)
    ("tokens_per_s_total", "Output tokens/s, all GPUs", " tok/s", True),
    ("tokens_per_s_per_gpu", "Output tokens/s per GPU", " tok/s", True),
    ("ttft_ms.p50", "Time to first token p50", " ms", False),
    ("tpot_ms.p50", "Time per output token p50", " ms", False),
]


def get(point, key):
    for part in key.split("."):
        point = point[part]
    return point


def esc(x):
    return html.escape(str(x))


def code(sha, n=12):
    return f'<code title="{esc(sha)}">{esc(sha[:n])}</code>'


def delta(new, old, higher, within=0.05):
    """'+12.3% better' / '-4.0% worse' / 'same' with an arrow; text, not colour alone."""
    if old in (None, 0) or new is None:
        return "-"
    pct = (new - old) / old * 100
    if abs(pct) < within:
        return "= same"
    better = (pct > 0) == higher
    arrow = "&#9650;" if pct > 0 else "&#9660;"
    word = "better" if better else "worse"
    return f'<span class="sb-{word}">{arrow} {pct:+.1f}% {word}</span>'


def fixed_concurrencies(run_list):
    measured = sorted({p["concurrency"] for r in run_list for p in r["points"]})
    chosen = [c for c in (1, 8) if c in measured]
    if measured and measured[-1] not in chosen:
        chosen.append(measured[-1])
    return chosen


def run_labels(run_list):
    return {i: f"M{i + 1}" for i in range(len(run_list))}


def zone_of(run):
    """(limit, label) of the shaded zone: concurrency above the profile's max batch includes queue wait in TTFT."""
    limit = run["config"]["profile"]["max_batch"]
    return (limit, f"above max batch {limit}: queue wait in TTFT")


def point_label(point_run):
    """The profile and flags of a run, for a marker's tooltip."""
    c = point_run["config"]
    i, o = point_run["workload"]
    return (f"ISL/OSL {i}/{o}, max batch {c['profile']['max_batch']}, EP{c['parallelism']['ep']}, "
            f"DP attention {'on' if c['parallelism']['dp_attention'] else 'off'}, {c['dispatch']}, {c['launches']}")


def toggle(uid, total, per_gpu, rest=()):
    """A CSS-only switch (no script) above the chart grid: the throughput figure shows all GPUs or per GPU; the
    other figures of the grid sit beside it unchanged, so every chart keeps the same size and alignment."""
    figs = (f'<figure class="sb-fig sb-tog-all">{total}</figure><figure class="sb-fig sb-tog-per">{per_gpu}</figure>'
            + "".join(f'<figure class="sb-fig">{r}</figure>' for r in rest))
    return (f'<div class="sb-tog"><span class="sb-tog-head">Throughput axis</span>'
            f'<input type="radio" class="t-all" name="tg-{uid}" id="tg-{uid}-all" checked>'
            f'<label for="tg-{uid}-all">All GPUs</label><input type="radio" class="t-per" name="tg-{uid}" id="tg-{uid}-per">'
            f'<label for="tg-{uid}-per">Per GPU</label><div class="sb-grid-charts">{figs}</div></div>')


def curves(run_list, variants=()):
    """Concurrency curves of the latest run (log x axis, zone above the max batch), earlier runs faint; `variants` are
    (label, run) pairs of the other speculation variants' latest runs, drawn beside it in their own colours so off, on
    and auto sit on the same chart. Axes are named: y by the metric and its unit, x by the concurrency."""
    latest, earlier = run_list[-1], run_list[:-1]
    xs = sorted({p["concurrency"] for r in run_list + [v for _, v in variants] for p in r["points"]})
    xl = {x: str(x) for x in xs}
    zone = zone_of(latest)
    kw = dict(log=True, zone=zone, xtitle="concurrency (requests in flight)")
    main_name = f"M{len(run_list)} latest" + (f", {perfdata.variant(latest['config'])}" if variants else "")
    extra_legend = [(f"{label} (latest)", f"sb-s{i + 2}", False, False) for i, (label, _) in enumerate(variants)]
    leg = lambda rows: legend(rows + extra_legend + ([("earlier milestones", "sb-prev", False, True)] if earlier else []))  # noqa: E731
    charts = []
    for key, title, unit, _ in METRICS[:2]:
        series = [_curve(r, key, "sb-prev", faint=True, name=f"M{i + 1}") for i, r in enumerate(earlier)]
        series.append(_curve(latest, key, "sb-s1", name=main_name))
        series += [_curve(v, key, f"sb-s{i + 2}", name=label) for i, (label, v) in enumerate(variants)]
        charts.append(chart(title, f"{title} ({unit.strip()})", xs, xl, series, yunit=unit, **kw)
                      + leg([(main_name, "sb-s1", False, False)]))
    rest = []
    for row, title in (("ttft_ms", "Time to first token"), ("tpot_ms", "Time per output token")):
        series = [_curve(r, row + ".p50", "sb-prev", faint=True, name=f"M{i + 1}") for i, r in enumerate(earlier)]
        series.append(_curve(latest, row + ".p99", "sb-s1", dash=True, name="p99"))
        series.append(_curve(latest, row + ".p50", "sb-s1", name="p50"))
        series += [_curve(v, row + ".p50", f"sb-s{i + 2}", name=f"{label} p50") for i, (label, v) in enumerate(variants)]
        rest.append(chart(f"{title} (ms)", f"{title} (ms): p50 solid, p99 dashed", xs, xl, series, yunit=" ms", **kw)
                    + leg([("p50", "sb-s1", False, False), ("p99", "sb-s1", True, False)]))
    return toggle(f'{latest["config_id"]}-{latest["workload"][0]}-{latest["workload"][1]}', charts[0], charts[1], rest)


def _curve(run, key, cls, faint=False, dash=False, name=""):
    pts = [(p["concurrency"], get(p, key)) for p in run["points"]]
    xt = {c: f"C={c}, {point_label(run)}" for c, _ in pts}
    return {"name": name, "pts": pts, "cls": cls, "faint": faint, "dash": dash, "xtext": xt,
            "label": name if faint else None}


def over_time(run_list):
    """The headline metrics at fixed concurrencies as a time series over the milestones."""
    conc = fixed_concurrencies(run_list)
    labels = run_labels(run_list)
    xs = list(range(len(run_list)))
    xt = {i: f"M{i + 1} {run_list[i]['date_utc'][:10]}" for i in xs}
    panels = []
    for key, title, unit, _ in [METRICS[0], METRICS[2], METRICS[3]]:
        series = []
        for slot, c in enumerate(conc):
            pts = [(i, get(p, key)) for i, r in enumerate(run_list) for p in r["points"] if p["concurrency"] == c]
            series.append({"name": f"C={c}", "pts": pts, "cls": f"sb-s{slot + 1}", "xtext": xt, "label": None})
        panels.append(chart(title, f"{title} ({unit.strip()})", xs, labels, series, yunit=unit, xtitle="milestone")
                      + legend([(f"C={c}", f"sb-s{n + 1}", False, False) for n, c in enumerate(conc)]))
    return '<div class="sb-grid-charts">' + "".join(f'<figure class="sb-fig">{p}</figure>' for p in panels) + "</div>"


def delta_table(run_list):
    conc = fixed_concurrencies(run_list)
    rows = ["| Concurrency | Metric | Latest | Previous milestone | vs previous | Baseline (first run) | vs baseline |",
            "|---|---|---:|---:|---|---:|---|"]
    for c in conc:
        for key, title, unit, higher in METRICS:
            vals = [next((get(p, key) for p in r["points"] if p["concurrency"] == c), None) for r in run_list]
            if vals[-1] is None:
                continue
            prev = next((v for v in reversed(vals[:-1]) if v is not None), None)
            base = next((v for v in vals[:-1] if v is not None), None)
            first = len(run_list) == 1
            rows.append(f"| C={c} | {title} | {fmt(vals[-1])}{unit} | {'-' if prev is None else fmt(prev) + unit} | "
                        f"{'first run' if first else delta(vals[-1], prev, higher)} | "
                        f"{'-' if base is None else fmt(base) + unit} | {'first run' if first else delta(vals[-1], base, higher)} |")
    return "\n".join(rows)


def dtype_label(run):
    """The numeric formats the run's config records: weights, and the KV cache."""
    q = run["config"].get("quantization", {})
    return f"weights {q.get('weights', 'unrecorded')}; KV {q.get('kv_cache', 'unrecorded')}"


def latest_table(run):
    rows = ["| ISL/OSL | C | Profile and flags | Dtype | Requests | Output tok/s | tok/s per GPU | TTFT p50 / p90 / p99 (ms) | TPOT p50 / p90 / p99 (ms) | Wall (s) | Failed |",
            "|---|---:|---|---|---:|---:|---:|---|---|---:|---:|"]
    for p in run["points"]:
        t, o = p["ttft_ms"], p["tpot_ms"]
        rows.append(f"| {run['workload'][0]}/{run['workload'][1]} | {p['concurrency']} | {esc(point_label(run))}{' (queued)' if p['concurrency'] > run['config']['profile']['max_batch'] else ''} | {esc(dtype_label(run))} | {p['dataset']['requests']} | {fmt(p['tokens_per_s_total'])} | "
                    f"{fmt(p['tokens_per_s_per_gpu'])} | {fmt(t['p50'])} / {fmt(t['p90'])} / {fmt(t['p99'])} | "
                    f"{fmt(o['p50'])} / {fmt(o['p90'])} / {fmt(o['p99'])} | {fmt(p['wall_s'])} | {p['failed_requests']} |")
    return "\n".join(rows)


def queue_note(run):
    """A sentence when some points run above the profile's max batch: those requests queue, so TTFT includes the wait."""
    limit = run["config"]["profile"]["max_batch"]
    over = [p["concurrency"] for p in run["points"] if p["concurrency"] > limit]
    if not over:
        return ""
    return (f"Concurrency {', '.join(map(str, over))} exceeds the profile's max batch ({limit} per rank, DP attention on {run['config']['gpus']} ranks): "
            "a request that waits in the queue has the wait in its time to first token, which is what these runs measure. "
            "Why throughput and latency take the shape they do above the limit is unexplained until a run isolates it.")


def config_table(cfg, run):
    par, prof, q = cfg["parallelism"], cfg["profile"], cfg["quantization"]
    d = run["points"][0]["dataset"]
    items = [("Target", f"{cfg['target']}, {cfg['gpus']} GPUs"),
             ("Parallelism", f"TP{par['tp']}, EP{par['ep']}, DP attention {'on' if par['dp_attention'] else 'off'}"),
             ("Dispatch", cfg["dispatch"]), ("Launches", cfg["launches"]),
             ("Profile", f"max batch {prof['max_batch']}; {prof['bucket_policy']}"),
             ("Quantization", f"weights {q['weights']}; KV cache {q['kv_cache']}"),
             ("Artifact profile", cfg["artifact_profile"]),
             ("Workload", f"{d['input_tokens']} input / {d['output_tokens']} output tokens per request, 2 x C requests per point, closed loop, streaming")]
    return "| | |\n|---|---|\n" + "\n".join(f"| {k} | {esc(v)} |" for k, v in items)


def milestone_key(run_list, others=()):
    """The milestones of the primary variant (M1..Mn) and, after them, the latest run of every other variant."""
    rows = ["| | Date (UTC) | Variant | Milestone | Concurrencies measured |", "|---|---|---|---|---|"]
    for i, r in enumerate(run_list):
        rows.append(f"| M{i + 1} | {r['date_utc'][:10]} | {esc(perfdata.variant(r['config']))} | {esc(r['milestone'])} | "
                    f"{', '.join(str(p['concurrency']) for p in r['points'])} |")
    for label, r in others:
        rows.append(f"| latest | {r['date_utc'][:10]} | {esc(label)} | {esc(r['milestone'])} | "
                    f"{', '.join(str(p['concurrency']) for p in r['points'])} |")
    return "\n".join(rows)


def provenance_table(run_list, pretuned):
    rows = ["| | Git | Binary | Catalog | Which catalogue | Artifact | LLVM | Box | Driver / ROCm |",
            "|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(run_list):
        p = r["provenance"]
        hit = pretuned.get(p["catalog_sha256"])
        which = (f"`{esc(hit['path'])}`<br>{esc(hit['config'])} / {esc(hit['iteration'])}" if hit
                 else "not in the pretuned store yet")
        rows.append(f"| M{i + 1} | {code(p['git_sha'], 10)} | {code(p['binary_sha256'])} | {code(p['catalog_sha256'])} | "
                    f"{which} | {code(p['artifact_sha256'])} | {esc(p['llvm_identity'])} | {esc(p['box_class'])} | {esc(p['driver_rocm'])} |")
    return "\n".join(rows)


def md(text):
    """Markdown to HTML with no blank lines, so a block of it stays one raw HTML block inside a page."""
    return re.sub(r"\n\s*\n", "\n", markdown.markdown(text, extensions=["extra"]))


def workload_label(w):
    """'8192/1024 (customer workload)' for the customer workload, else 'ISL/OSL'."""
    return f"{w[0]}/{w[1]}" + (" (customer workload)" if w == perfdata.CUSTOMER_WORKLOAD else "")


PARETO_X = "interactivity: tokens/s per user = 1000 / TPOT p50"
PARETO_Y = "output tokens/s per GPU"


def pareto_view(records, w):
    """The Pareto chart of one workload: one curve per configuration (its latest milestone), points labelled by concurrency,
    a hollow marker for a queued point (above the profile's max batch). Our own measurements only."""
    latest = {}
    for r in perfdata.runs(records, only=w):
        latest[r["config_id"]] = r
    series, legends = [], []
    for slot, run in enumerate(latest.values()):
        limit = run["config"]["profile"]["max_batch"]
        c = run["config"]
        name = f"{c['dispatch']}, max batch {limit}, EP{c['parallelism']['ep']}"
        if perfdata.variant(c) != "plain":
            name += f", {perfdata.variant(c)}"
        pts = [(1000.0 / p["tpot_ms"]["p50"], p["tokens_per_s_per_gpu"], str(p["concurrency"]), p["concurrency"] > limit,
                f"C={p['concurrency']}, ISL/OSL {w[0]}/{w[1]}, {name}: {fmt(1000.0 / p['tpot_ms']['p50'])} tok/s per user, "
                f"{fmt(p['tokens_per_s_per_gpu'])} tok/s per GPU" + (", queued (above max batch: wait in TTFT)" if p["concurrency"] > limit else ""))
               for p in run["points"]]
        cls = f"sb-s{slot + 1}" if slot < 3 else "sb-prev"
        series.append({"name": name, "cls": cls, "pts": pts})
        legends.append((name, cls, False, False))
    chart_svg = pareto(f"Throughput per GPU against interactivity, ISL/OSL {w[0]}/{w[1]}", series, PARETO_X, PARETO_Y)
    note = '<div class="sb-legend"><span class="sb-key">Labels are concurrency. A hollow marker is a queued point (above the profile\'s max batch).</span></div>'
    return f'<figure class="sb-fig">{chart_svg}{legend(legends)}{note}</figure>'


def configs_body(records, w, pretuned):
    """The per-configuration sections of one workload; the overlay and deltas compare this workload only."""
    out = ["### Throughput per GPU against interactivity", "", pareto_view(records, w), ""]
    by_config = {}
    for r in perfdata.runs(records, only=w):
        by_config.setdefault(perfdata.base_config_id(r["config"]), []).append(r)
    # The configuration with the newest milestone is the current one and comes first, open; every other
    # configuration was superseded by a configuration change and is kept as history behind a closed fold.
    # Rows that differ only in the speculation block are variants of one configuration (plain / off / on / auto).
    ordered = sorted(by_config.items(), key=lambda kv: kv[1][-1]["date_utc"], reverse=True)
    for n, (cid, all_runs) in enumerate(ordered):
        by_variant = {}
        for r in all_runs:
            by_variant.setdefault(perfdata.variant(r["config"]), []).append(r)
        labels = sorted(by_variant, key=lambda l: (perfdata.variant_rank(l), l))
        primary = labels[0]
        run_list = by_variant[primary]
        latest = run_list[-1]
        others = [(l, by_variant[l][-1]) for l in labels[1:]]
        shown_id = latest["config_id"]
        sec = [f"### Run configuration `{shown_id}` ({'current' if n == 0 else 'superseded'})", "",
               config_table(latest["config"], latest), ""]
        if others:
            sec += ["Speculation variants of this configuration, drawn side by side: "
                    + "; ".join(f"**{esc(primary)}** (`{shown_id}`)" if i == 0 else f"**{esc(l)}** (`{r['config_id']}`)"
                                for i, (l, r) in enumerate([(primary, latest)] + others)) + ".", ""]
        sec += ["#### Milestones", "", milestone_key(run_list, others), "",
                f"Everything below compares milestones at the same workload only: ISL/OSL {w[0]}/{w[1]}.", "",
                "#### Concurrency curves", "",
                "Latest milestone in blue; earlier milestones faint grey; the other speculation variants' latest runs in their own colours. Hover a marker for its value.", "",
                curves(run_list, others), "", "The latest run's points:", "", latest_table(latest), ""]
        for l, r in others:
            sec += [f"The latest run's points, {esc(l)}:", "", latest_table(r), ""]
        sec += [queue_note(latest), "",
                "#### Improvement over time", "", over_time(run_list), "",
                delta_table(run_list), "",
                "#### Provenance", "", provenance_table(run_list + [r for _, r in others], pretuned), ""]
        if n == 0:
            out += sec
        else:
            # Rendered here: a raw <details> block swallows markdown up to its closing tag.
            out += [f'<details class="sb-superseded"><summary>Superseded run configuration <code>{esc(shown_id)}</code>: '
                    f'last milestone {esc(latest["date_utc"][:10])}, replaced by the current configuration above; '
                    f'kept as history</summary>', md("\n".join(sec)), "</details>", ""]
    return "\n".join(out)


def workload_switch(records, pretuned, uid="wl"):
    """A section per workload with a CSS-only selector (default: the customer workload, else the latest); a single workload has none."""
    ws = perfdata.workloads(records)
    default = perfdata.default_workload(records)
    ordered = [default] + [w for w in ws if w != default]
    if len(ordered) == 1:
        return f"**Workload:** ISL/OSL {workload_label(default)}.\n\n" + configs_body(records, default, pretuned)
    radios = "".join(f'<input type="radio" class="wl-radio" name="{uid}"{" checked" if i == 0 else ""} id="{uid}-{i}">' for i in range(len(ordered)))
    labels = "".join(f'<label for="{uid}-{i}">ISL/OSL {esc(workload_label(w))}</label>' for i, w in enumerate(ordered))
    panels = "".join(f'<section class="wl-p">\n{md(configs_body(records, w, pretuned))}\n</section>\n' for w in ordered)
    return f'<div class="wl">{radios}<div class="wl-bar">{labels}</div>\n{panels}</div>'


def model_body(records, pretuned):
    """The Model Scoreboard tab: a workload selector, then per configuration the table, curves, deltas and provenance."""
    if not perfdata.sweeps(records):
        return "Throughput, TTFT and TPOT: not measured yet."
    return workload_switch(records, pretuned)
