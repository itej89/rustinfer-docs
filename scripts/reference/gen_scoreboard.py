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


def curves(run_list, variants=(), overlays=()):
    """Concurrency curves of the latest run (log x axis, zone above the max batch), earlier runs faint; `variants` are
    (label, run) pairs of the other speculation variants' latest runs, drawn beside it in their own colours so off, on
    and auto sit on the same chart; `overlays` (from `overlays_for`) are the published incumbent's series and the
    computed bound, dashed, at the measured concurrencies only, on the two throughput charts. Axes are named: y by the
    metric and its unit, x by the concurrency."""
    latest, earlier = run_list[-1], run_list[:-1]
    xs = sorted({p["concurrency"] for r in run_list + [v for _, v in variants] for p in r["points"]})
    xl = {x: str(x) for x in xs}
    zone = zone_of(latest)
    kw = dict(log=True, zone=zone, xtitle="concurrency (requests in flight)")
    main_name = f"M{len(run_list)} latest" + (f", {perfdata.variant(latest['config'])}" if variants else "")
    extra_legend = [(f"{label} (latest)", f"sb-s{i + 2}", False, False) for i, (label, _) in enumerate(variants)]
    overlay_legend = [(o["name"], o["cls"], True, False) for o in overlays if any(c in xs for c in o["per_gpu"])]
    leg = lambda rows: legend(rows + extra_legend + overlay_legend + ([("earlier milestones", "sb-prev", False, True)] if earlier else []))  # noqa: E731
    charts = []
    for key, title, unit, _ in METRICS[:2]:
        series = [_curve(r, key, "sb-prev", faint=True, name=f"M{i + 1}") for i, r in enumerate(earlier)]
        series.append(_curve(latest, key, "sb-s1", name=main_name))
        series += [_curve(v, key, f"sb-s{i + 2}", name=label) for i, (label, v) in enumerate(variants)]
        series += [_overlay_curve(o, xs, key == "tokens_per_s_total") for o in overlays]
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


def _overlay_curve(o, xs, total):
    """An overlay as a dashed series at the measured concurrencies (y per GPU, or times its GPU count for the all-GPU chart)."""
    pts = [(c, o["per_gpu"][c] * (o["gpus"] if total else 1)) for c in xs if c in o["per_gpu"]]
    return {"name": o["name"], "pts": pts, "cls": o["cls"], "faint": False, "dash": True,
            "xtext": {c: f"C={c}, {o['short']}" for c, _ in pts}, "label": None}


REF_CLASSES = ("sb-r1", "sb-r2", "sb-r3", "sb-r4")


def speculation_label(series):
    spec = series["speculation"]
    if spec["method"] == "none":
        return "no MTP"
    return "MTP" + (f" k={spec['k']}" if spec.get("k") else "")


def is_incumbent(series):
    return series["source"]["framework"] == perfdata.INCUMBENT_FRAMEWORK


def reference_name(series):
    """`incumbent InferenceX: atom, MTP k=3, 8xMI355X fp8` for the incumbent (the target line and the "vs ATOM" column
    read it); `published InferenceX: sglang, ... (second published series)` for the others."""
    head = "incumbent" if is_incumbent(series) else "published"
    tail = "" if is_incumbent(series) else " (second published series)"
    return (f"{head} {series['source']['name'].split(' (')[0]}: {series['source']['framework']}, "
            f"{speculation_label(series)}, {series['device']} {series['dtype']}{tail}")


def bound_cut_label(doc):
    return doc.get("cut") or (doc.get("inputs") or {}).get("cut") or perfdata.bound_cut(doc)


def bound_name(doc, other=False):
    """`hardware bound (computed): decode-memory-floor-v2, ep8-dp8, 8xMI350X`; `hardware bound, other cut (tp8): ...`."""
    head = f"hardware bound, other cut ({bound_cut_label(doc)})" if other else f"hardware bound (computed): {doc['formula']}, {bound_cut_label(doc)}"
    return f"{head}, {doc['device']['gpus']}x{doc['device']['name']}"


def paired_references(refs, runs, w):
    """The published series the runs pair with: the series of the workload whose dtype and speculation method match a
    run's (plain and speculation-off rows against the no-MTP series, on and auto against the MTP series), in file order,
    each once."""
    pairs = []
    for run in runs:
        key = (perfdata.weights_dtype(run["config"]), perfdata.speculation_method(run["config"]))
        if key not in pairs:
            pairs.append(key)
    out = []
    for dtype, method in pairs:
        for s in perfdata.reference_series(refs, w, dtype, method):
            if s not in out:
                out.append(s)
    out.sort(key=lambda s: 0 if is_incumbent(s) else 1)  # the incumbent first, in its colour
    return out


def overlays_for(refs, bounds, runs, w):
    """The overlays of the concurrency curves: one per paired published series (output tokens/s per GPU at each published
    concurrency; a series without the output share is not drawn) and one for the bound of the runs' configuration."""
    out = []
    for i, s in enumerate(paired_references(refs, runs, w)):
        per_gpu = {p["concurrency"]: p["output_tokens_per_s_per_gpu"] for p in perfdata.frontier(s)
                   if p.get("concurrency") and p.get("output_tokens_per_s_per_gpu")}
        if per_gpu:
            gpus = next((p["run"]["gpus"] for p in s["points"] if p.get("run", {}).get("gpus")), 8)
            out.append({"name": reference_name(s), "short": f"{s['source']['framework']} {speculation_label(s)} (published)",
                        "cls": REF_CLASSES[i % len(REF_CLASSES)], "per_gpu": per_gpu, "gpus": gpus})
    seen = set()
    for run in runs:
        for doc, other in ((perfdata.bound_for(bounds, run), False), (perfdata.other_cut_bound(bounds, run), True)):
            if doc and doc["config_id"] not in seen:
                seen.add(doc["config_id"])
                out.append({"name": bound_name(doc, other), "short": "hardware bound, other cut (computed)" if other else "hardware bound (computed)",
                            "cls": "sb-bound sb-dotted" if other else "sb-bound",
                            "per_gpu": {p["concurrency"]: p["output_tokens_per_s_per_gpu"] for p in doc["points"]},
                            "gpus": doc["device"]["gpus"]})
    return out


def provenance_note(refs_used, bound_docs):
    """The provenance of the dashed series, under the chart: each published series with its source, retrieval, run date,
    framework version, recipe and the 50 tok/s per user point (the incumbent's is the target line); the bounds (the row's
    cut dashed, the other cut dotted) with formula, device figures and datasheet. Every value is read from the files."""
    items = []
    for s in refs_used:
        src = s["source"]
        line = (f'<strong>{esc(reference_name(s))}</strong>: '
                + ("the incumbent to beat (owner decision 2026-12-11): the target line and the \"vs ATOM\" column read this series; " if is_incumbent(s) else "")
                + f'<a href="{esc(src["url"])}">{esc(src["name"])}</a>, '
                f'retrieved {esc(src["retrieved_utc"][:10])}' + (f', runs {esc(src["run_date"])}' if src.get("run_date") else "")
                + (f', {esc(src["framework_version"])}' if src.get("framework_version") else ""))
        cfg = (s.get("speculation") or {}).get("config")
        if cfg:
            line += (f'; recipe <a href="{esc(cfg["url"])}"><code>{esc(cfg.get("name") or "config")}</code></a>'
                     + (f' at <code>{esc(cfg["commit"][:9])}</code>' if cfg.get("commit") else ""))
        t = s.get("target")
        if t:
            between = t.get("between_concurrencies")
            line += (f'; at {fmt(t["tokens_per_s_per_user"])} tok/s per user: {fmt(t["total_tokens_per_s_per_gpu"])} total tok/s per GPU'
                     + (f' ({fmt(t["output_tokens_per_s_per_gpu"])} output)' if t.get("output_tokens_per_s_per_gpu") else "")
                     + (f', interpolated between C={between[0]} and C={between[1]} of the published points' if between
                        else ", interpolated on the published points"))
        elif s.get("target_note"):
            line += f'; no 50 tok/s per user point: {esc(s["target_note"])}'
        line += ". Published axis: total (input + output) tokens/s per GPU; drawn here as the output share of the same rows."
        items.append(f"<li>{line}</li>")
    for doc, other in bound_docs:
        dev = doc["device"]
        items.append(f'<li><strong>{esc(bound_name(doc, other))}</strong>: {"the other cut, dotted; " if other else ""}computed, not measured, for configuration <code>{esc(doc["config_id"])}</code> '
                     f'(it applies to every configuration with the same GPUs, EP cut and dtypes: the formula reads nothing else); '
                     f'HBM {fmt(dev["hbm_bandwidth_bytes_per_s"] / 1e12)} TB/s, '
                     f'dense FP8 {fmt(dev["fp8_dense_flops"] / 1e15)} PFLOPS per GPU from the '
                     f'<a href="{esc(dev["source"]["url"])}">datasheet</a>; workload {doc["inputs"]["workload"]["input_tokens"]}/'
                     f'{doc["inputs"]["workload"]["output_tokens"]}, EP{doc["inputs"]["ep"]}, {fmt(doc["inputs"]["bytes_per_expert"] / 1e6)} MB per expert, '
                     f'{doc["inputs"]["kv_bytes_per_token_per_layer"]} KV bytes per token per layer; every input is in the file.</li>')
    return f'<ul class="sb-prov">{"".join(items)}</ul>' if items else ""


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


def vs_incumbent(run, point, refs):
    """The row's ratio to the incumbent (ATOM) at the same concurrency: our output tok/s per GPU over the incumbent's
    published output tok/s per GPU of the paired series (dtype and speculation matched); what is missing when there is
    no ratio."""
    series = perfdata.incumbent_series(refs, tuple(run["workload"]), perfdata.weights_dtype(run["config"]),
                                       perfdata.speculation_method(run["config"]))
    if series is None:
        return "no ATOM series"
    theirs = perfdata.incumbent_point(series, point["concurrency"])
    if theirs is None:
        return f"no ATOM point at C={point['concurrency']}"
    return f"{point['tokens_per_s_per_gpu'] / theirs['output_tokens_per_s_per_gpu']:.2f}x (ATOM {fmt(theirs['output_tokens_per_s_per_gpu'])})"


def latest_table(run, refs=()):
    rows = ["| ISL/OSL | C | Profile and flags | Dtype | Requests | Output tok/s | tok/s per GPU | vs ATOM (output tok/s per GPU) | TTFT p50 / p90 / p99 (ms) | TPOT p50 / p90 / p99 (ms) | Wall (s) | Failed |",
            "|---|---:|---|---|---:|---:|---:|---|---|---|---:|---:|"]
    for p in run["points"]:
        t, o = p["ttft_ms"], p["tpot_ms"]
        rows.append(f"| {run['workload'][0]}/{run['workload'][1]} | {p['concurrency']} | {esc(point_label(run))}{' (queued)' if p['concurrency'] > run['config']['profile']['max_batch'] else ''} | {esc(dtype_label(run))} | {p['dataset']['requests']} | {fmt(p['tokens_per_s_total'])} | "
                    f"{fmt(p['tokens_per_s_per_gpu'])} | {esc(vs_incumbent(run, p, refs))} | {fmt(t['p50'])} / {fmt(t['p90'])} / {fmt(t['p99'])} | "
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


def pareto_view(records, w, refs=(), bounds=None):
    """The Pareto chart of one workload: one curve per configuration (its latest milestone), points labelled by concurrency,
    a hollow marker for a queued point (above the profile's max batch); dashed, the published incumbent's series the
    configurations pair with (dtype and speculation matched, never across) and the computed bound of each configuration,
    with the target line at the published series' 50 tok/s per user point (read from the file, interpolated there)."""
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
    refs_used = paired_references(refs, list(latest.values()), w)
    vlines = []
    for i, s in enumerate(refs_used):
        name = reference_name(s)
        cls = REF_CLASSES[i % len(REF_CLASSES)]
        pts = [(p["tokens_per_s_per_user"], p["output_tokens_per_s_per_gpu"], "", False,
                f"{name}" + (f", C={p['concurrency']}" if p.get("concurrency") else "") + f": {fmt(p['tokens_per_s_per_user'])} tok/s per user, "
                f"{fmt(p['output_tokens_per_s_per_gpu'])} output tok/s per GPU ({fmt(p['total_tokens_per_s_per_gpu'])} total)"
                + (f", {p['run']['date']}" if p.get("run", {}).get("date") else ""))
               for p in perfdata.frontier(s) if p.get("output_tokens_per_s_per_gpu")]
        if pts:
            series.append({"name": name, "cls": cls, "pts": pts, "dash": True})
            legends.append((name, cls, True, False))
        t = s.get("target")
        if t and is_incumbent(s) and not any(abs(x - t["tokens_per_s_per_user"]) < 1e-9 for x, _ in vlines):
            vlines.append((t["tokens_per_s_per_user"],
                           f"target: {fmt(t['tokens_per_s_per_user'])} tok/s per user (ATOM {speculation_label(s)}: "
                           f"{fmt(t['total_tokens_per_s_per_gpu'])} total tok/s per GPU, interpolated)"))
    bound_docs = []
    for run in latest.values():
        for doc, other in ((perfdata.bound_for(bounds, run), False), (perfdata.other_cut_bound(bounds, run), True)):
            if doc and (doc, other) not in bound_docs and doc not in [d for d, _ in bound_docs]:
                bound_docs.append((doc, other))
                name = bound_name(doc, other)
                cls = "sb-bound sb-dotted" if other else "sb-bound"
                pts = [(p["tokens_per_s_per_user"], p["output_tokens_per_s_per_gpu"], "", False,
                        f"{name}, C={p['concurrency']}: step floor {fmt(p['step_floor_ms'])} ms, {fmt(p['output_tokens_per_s_per_gpu'])} output tok/s per GPU; computed, not measured")
                       for p in doc["points"]]
                series.append({"name": name, "cls": cls, "pts": pts, "dash": True})
                legends.append((name, cls, True, False))
    chart_svg = pareto(f"Throughput per GPU against interactivity, ISL/OSL {w[0]}/{w[1]}", series, PARETO_X, PARETO_Y, vlines=vlines)
    note = ('<div class="sb-legend"><span class="sb-key">Labels are concurrency. A hollow marker is a queued point (above the profile\'s max batch).'
            + (" Dashed: the published series (the incumbent ATOM first, paired by dtype and speculation) and the computed hardware bound of the row's cut; dotted, the other cut's bound; the target line is ATOM's 50 tok/s per user point." if refs_used or bound_docs else "")
            + "</span></div>")
    return f'<figure class="sb-fig">{chart_svg}{legend(legends)}{note}{provenance_note(refs_used, bound_docs)}</figure>'


def configs_body(records, w, pretuned, refs=(), bounds=None):
    """The per-configuration sections of one workload; the overlay and deltas compare this workload only."""
    out = ["### Throughput per GPU against interactivity", "", pareto_view(records, w, refs, bounds), ""]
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
        overlays = overlays_for(refs, bounds, [latest] + [r for _, r in others], w)
        sec += ["#### Milestones", "", milestone_key(run_list, others), "",
                f"Everything below compares milestones at the same workload only: ISL/OSL {w[0]}/{w[1]}.", "",
                "#### Concurrency curves", "",
                "Latest milestone in blue; earlier milestones faint grey; the other speculation variants' latest runs in their own colours"
                + ("; dashed, the published series the variants pair with (the incumbent ATOM first) and the computed hardware bound of the row's cut, dotted the other cut's, at the measured concurrencies" if overlays else "")
                + ". Hover a marker for its value.", "",
                curves(run_list, others, overlays), "", "The latest run's points:", "", latest_table(latest, refs), ""]
        for l, r in others:
            sec += [f"The latest run's points, {esc(l)}:", "", latest_table(r, refs), ""]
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


def workload_switch(records, pretuned, uid="wl", refs=(), bounds=None):
    """A section per workload with a CSS-only selector (default: the customer workload, else the latest); a single workload has none."""
    ws = perfdata.workloads(records)
    default = perfdata.default_workload(records)
    ordered = [default] + [w for w in ws if w != default]
    if len(ordered) == 1:
        return f"**Workload:** ISL/OSL {workload_label(default)}.\n\n" + configs_body(records, default, pretuned, refs, bounds)
    radios = "".join(f'<input type="radio" class="wl-radio" name="{uid}"{" checked" if i == 0 else ""} id="{uid}-{i}">' for i in range(len(ordered)))
    labels = "".join(f'<label for="{uid}-{i}">ISL/OSL {esc(workload_label(w))}</label>' for i, w in enumerate(ordered))
    panels = "".join(f'<section class="wl-p">\n{md(configs_body(records, w, pretuned, refs, bounds))}\n</section>\n' for w in ordered)
    return f'<div class="wl">{radios}<div class="wl-bar">{labels}</div>\n{panels}</div>'


def model_body(records, pretuned, refs=(), bounds=None):
    """The Model Scoreboard tab: a workload selector, then per configuration the table, curves, deltas and provenance;
    `refs` the model's published reference series and `bounds` its computed bounds (perfdata)."""
    if not perfdata.sweeps(records):
        return "Throughput, TTFT and TPOT: not measured yet."
    return workload_switch(records, pretuned, refs=refs, bounds=bounds)
