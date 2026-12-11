#!/usr/bin/env python3
"""The Scoreboard: one page (content/scoreboard.md) for every model, a vendor switch and
under it a model switch (CSS-only radio groups, nested), and inside each model three
layers: the hero (four large numbers of the primary workload's latest milestone with
their change), the tracker (one stepped line per metric over the milestones) and the
drill-down views (Details, Kernels, Recipe, and Host when host records exist). Also
writes the redirects of the old per-model pages, kernel-times.html and performance.html.
Reads only recorded measurements (perfdata.py); a field with no record says "not measured
yet". Design: content/perf-board-design.md. No JavaScript is needed to switch."""
import pathlib
import re
import sys

import markdown  # the site's own renderer: view bodies are HTML so the switch markup stays one raw block

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent))

import common  # noqa: E402
import perfdata  # noqa: E402
from gen_kernel_times import kernel_body  # noqa: E402
from gen_recipe import body as recipe_body  # noqa: E402
from gen_scoreboard import (config_table, curves, delta, delta_table, esc, fmt, get, latest_table, md,  # noqa: E402
                            milestone_key, provenance_table, queue_note, workload_label)
from sb_charts import step_line  # noqa: E402

NOT_MEASURED = "not measured yet"
REPO = "https://github.com/itej89/rustinfer"
VIEW_DETAILS, VIEW_KERNELS, VIEW_RECIPE, VIEW_HOST = "details", "kernels", "recipe", "host"
VIEW_TITLES = {VIEW_DETAILS: "Details", VIEW_KERNELS: "Kernels", VIEW_RECIPE: "Recipe", VIEW_HOST: "Host"}
HERO = [  # (point key, caption, unit, higher is better)
    ("tokens_per_s_total", "output tokens per second", "tok/s", True),
    ("ttft_ms.p50", "to the first token, median", "ms", False),
    ("tpot_ms.p50", "per output token, median", "ms", False),
]
TRACK = [  # (point key, chart title, unit)
    ("tokens_per_s_total", "Output tokens/s", " tok/s"),
    ("ttft_ms.p50", "Time to first token p50 (ms)", " ms"),
    ("tpot_ms.p50", "Time per output token p50 (ms)", " ms"),
]
OPERATOR_EMPTY = ("**Operators: not measured yet.** Fed by `op` records: catalog entries re-timed on their own by "
                  "`rustinfer bench ops` and ingested with `xtask perfboard ingest-op` from a `perfboard run`. Once recorded this shows "
                  "each op's median time (microseconds) by shape with TFLOP/s and GB/s, and the change against the previous milestone "
                  "and the baseline.")
INTRO = ("Our own measured performance, one model at a time: the latest milestone of the model's primary workload in four "
         "numbers, how they moved over the milestones, and underneath the curves, the records, the kernels and the exact "
         "recipe that reproduces the run. Every figure is a recorded measurement with its provenance; a field without a "
         "record says *not measured yet*. Only our own runs are compared.")


def render_md(text):
    """A view body as HTML (tables, headings, emphasis; raw blocks such as the SVG charts pass through), no blank lines
    so the whole switch stays one raw HTML block in the page."""
    return re.sub(r"\n\s*\n", "\n", markdown.markdown(text, extensions=["extra"]))


# ------------------------------------------------------------------ the switch

def tabs(uid, items, cls):
    """One CSS-only switch: radios (the first checked), a bar of labels and one panel per item, each panel opening with
    its hash anchor. items: [(key, label, anchor id, body html)]. Nested switches use the same markup."""
    radios = "".join(f'<input type="radio" class="tabs-r" name="{uid}" id="{uid}-{k}"{" checked" if i == 0 else ""}>'
                     for i, (k, *_) in enumerate(items))
    labels = "".join(f'<label for="{uid}-{k}" role="tab" id="tab-{uid}-{k}" aria-controls="panel-{uid}-{k}">{esc(label)}</label>'
                     for k, label, *_ in items)
    panels = "".join(f'<section class="tabs-p" role="tabpanel" id="panel-{uid}-{k}" aria-labelledby="tab-{uid}-{k}">'
                     f'<span class="tabs-a" id="{anchor}"></span>\n{body}\n</section>\n' for k, _, anchor, body in items)
    return f'<div class="tabs {cls}">{radios}<div class="tabs-bar" role="tablist">{labels}</div>\n{panels}</div>'


# ------------------------------------------------------------------ the hero

def hero_value(v, unit):
    """(number, unit) as the hero shows it: seconds above one second, else the metric's unit."""
    if unit == "ms" and v >= 1000:
        return f"{v / 1000:.1f}", "s"
    return fmt(v), unit


def link_prs(text):
    """The milestone summary with its PR and issue numbers linked to the repository."""
    return re.sub(r"#(\d{2,6})\b", lambda m: f'<a href="{REPO}/issues/{m.group(1)}">#{m.group(1)}</a>', esc(text))


def stat(num, unit, caption, change):
    return (f'<div class="sb-stat"><p class="sb-num">{num}<span class="sb-unit">{esc(unit)}</span></p>'
            f'<p class="sb-cap">{esc(caption)}</p><p class="sb-delta">{change}</p></div>')


def accuracy_change(now, prev):
    """The accuracy figure's change: counts when both checks have the same sample count, else a percentage."""
    if not prev:
        return "first milestone"
    if "right" in now and "right" in prev and now["samples"] == prev["samples"]:
        d = now["right"] - prev["right"]
        if d == 0:
            return f"= same as the previous milestone ({esc(prev['text'])})"
        word = "better" if d > 0 else "worse"
        return f'<span class="sb-{word}">{"&#9650;" if d > 0 else "&#9660;"} {d:+d} of {now["samples"]} {word}</span> vs previous milestone'
    return f"{delta(now['value'], prev['value'], True)} vs previous milestone"


def hero(model, records):
    """The executive view: one line naming the primary workload, four large numbers with their change, the date and the
    plain-language change of the milestone; the empty state without a published run."""
    ms = perfdata.milestones(records)
    if not ms:
        return (f'<header class="sb-hero"><p class="sb-kicker">{esc(model["hf_id"])}</p>'
                f'<p class="sb-empty">Throughput, latency and accuracy: {NOT_MEASURED}. The hero fills from the first published serve sweep.</p></header>')
    latest, prev = ms[-1], (ms[-2] if len(ms) > 1 else None)
    c = perfdata.headline_concurrency(latest)
    point = perfdata.point_at(latest, c)
    pp = perfdata.point_at(prev, c) if prev else None
    cfg, q = latest["config"], latest["config"]["quantization"]
    date = max(p["date_utc"] for p in latest["points"])[:10]
    kicker = (f'{esc(model["hf_id"])} &middot; {esc(latest["provenance"]["box_class"])} &middot; ISL/OSL {latest["workload"][0]}/{latest["workload"][1]}'
              f' &middot; {esc(perfdata.deployment_label(cfg))} &middot; weights {esc(q["weights"])}, KV {esc(q["kv_cache"])}')
    stats = []
    requests = f"{c} concurrent request{'s' if c != 1 else ''}"
    for key, caption, unit, higher in HERO:
        v = get(point, key)
        num, u = hero_value(v, unit)
        if pp:
            change = f"{delta(v, get(pp, key), higher)} vs previous milestone"
        else:
            change = "first milestone" if not prev else f"no previous point at concurrency {c}"
        stats.append(stat(num, u, f"{caption}, {requests}", change))
    acc = perfdata.accuracy_of(latest, records)
    pacc = perfdata.accuracy_of(prev, records) if prev else None
    if acc:
        stats.append(stat(esc(acc["text"]), "", f"accuracy check: {acc['source']}", accuracy_change(acc, pacc)))
    else:
        stats.append(stat("&ndash;", "", "accuracy check: not recorded for this run", ""))
    limit = cfg["profile"]["max_batch"]
    queued = (f" Concurrency {c} is above the profile's max batch ({limit} per rank): queue wait is part of its time to first token."
              if c > limit else "")
    what = (f'<p class="sb-what"><span class="sb-when">Measured {date}.</span> This milestone: '
            f'{link_prs(perfdata.summary(latest["milestone"]).rstrip("."))}.{queued}</p>')
    return f'<header class="sb-hero"><p class="sb-kicker">{kicker}</p><div class="sb-stats">{"".join(stats)}</div>{what}</header>'


# ------------------------------------------------------------------ the tracker

def date_labels(run_list):
    """'12-10' per milestone; a repeated day gets its hour so two points of one day stay apart."""
    out, seen = [], set()
    for r in run_list:
        d = r["date_utc"][5:10]
        label = d if d not in seen else f"{d} {r['date_utc'][11:13]}h"
        seen.add(d)
        out.append(label)
    return out


def tracker(records):
    """The story over time: one stepped line per metric at the headline concurrency across the primary milestones."""
    ms = perfdata.milestones(records)
    if not ms:
        return ""
    c = perfdata.headline_concurrency(ms[-1])
    labels = date_labels(ms)
    figs = []
    for key, title, unit in TRACK:
        pts = []
        for i, r in enumerate(ms):
            p = perfdata.point_at(r, c)
            v = get(p, key) if p else None
            tip = (f"M{i + 1} {r['date_utc'][:10]}: " + (f"{fmt(v)}{unit}" if v is not None else f"no point at C={c}")
                   + f"; {perfdata.summary(r['milestone'])}")
            pts.append({"label": labels[i], "value": v, "tip": tip})
        figs.append(f'<figure class="sb-fig sb-track-fig">{step_line(title, unit, pts, key.startswith("tokens"))}</figure>')
    w = ms[-1]["workload"]
    sub = (f"At concurrency {c}, ISL/OSL {w[0]}/{w[1]}: one point per published milestone ({len(ms)} so far), the latest in blue, "
           "dates on the axis; hover a point for its value and milestone.")
    if len(ms) == 1:
        sub += " The line starts with the second milestone."
    return (f'<section class="sb-track"><h3>Over time</h3><p class="sb-sub">{sub}</p>'
            f'<div class="sb-track-grid">{"".join(figs)}</div></section>')


# ------------------------------------------------------------------ the views

def disclosure(summary, inner_md, cls="sb-more"):
    """A collapsed section whose body is pre-rendered, so it stays one raw block."""
    return f'<details class="{cls}"><summary>{summary}</summary>\n{md(inner_md)}\n</details>'


def accuracy_records(model, records, stat_docs):
    recs = sorted((r for r in records if r["kind"] == "accuracy"), key=lambda r: (r["date_utc"], r["metric"]))
    accepted = stat_docs.get(model["key"], {}).get("accepted_by_owner")
    note = (f'Owner acceptance recorded {esc(accepted["date"])} (<a href="{esc(accepted["evidence"])}">evidence</a>): {esc(accepted.get("scope", ""))}'
            if accepted else "")
    if not recs:
        return (note + "\n\n" if note else "") + "No `accuracy` record ingested yet (`xtask perfboard ingest-accuracy`); the hero shows the check the milestone note records."
    rows = ["| Date (UTC) | Task | Metric | Score | Samples | Shots | Tool | Milestone |", "|---|---|---|---:|---:|---:|---|---|"]
    for r in recs:
        score = f"{r['value']:.3f}" + (f" &plusmn; {r['stderr']:.3f}" if "stderr" in r else "")
        rows.append(f"| {r['date_utc'][:10]} | {esc(r['task'])} | {esc(r['metric'])} | {score} | {r['samples']} | {r.get('n_shot', '-')} | "
                    f"{esc(r['tool'])} | {esc(r['milestone'])} |")
    return (note + "\n\n" if note else "") + "\n".join(rows)


def group_label(w, run_list):
    return f"ISL/OSL {workload_label(w)}, {perfdata.deployment_label(run_list[-1]['config'])}"


def other_workloads(records):
    groups = perfdata.other_groups(records)
    if not groups:
        return ""
    parts = []
    for w, _, run_list in groups:
        latest = run_list[-1]
        parts += [f"#### {esc(group_label(w, run_list))}", "", config_table(latest["config"], latest), "",
                  milestone_key(run_list), "", f"Everything below compares milestones at ISL/OSL {w[0]}/{w[1]} only.", "",
                  curves(run_list), "", "The latest run's points:", "", latest_table(latest), "", queue_note(latest), ""]
        if len(run_list) > 1:
            parts += [delta_table(run_list), ""]
    return disclosure(f"Other workloads ({len(groups)})", "\n".join(parts))


def superseded_list(records):
    runs = perfdata.superseded_runs(records)
    if not runs:
        return ""
    parts = ["Measurements a milestone note marks *defective* or *informational* stay in the store and are listed here with their reason; "
             "they are not in the hero, the tracker or the other workloads.", ""]
    for r in runs:
        w = r["workload"]
        parts += [f"#### {r['date_utc'][:10]}, ISL/OSL {w[0]}/{w[1]}, C={', '.join(str(p['concurrency']) for p in r['points'])}", "",
                  f"**Reason ({esc(r['reason'])}):** {esc(r['milestone'])}", "", latest_table(r), ""]
    return disclosure(f"Superseded measurements ({len(runs)})", "\n".join(parts))


def provenance(records, pretuned):
    ms = perfdata.milestones(records)
    parts = ["Primary workload, by milestone (hover a hash for the full value):", "", provenance_table(ms, pretuned), ""]
    for w, _, run_list in perfdata.other_groups(records):
        parts += [f"{esc(group_label(w, run_list))}:", "", provenance_table(run_list, pretuned), ""]
    return disclosure("Provenance", "\n".join(parts))


def details_body(model, records, stat_docs, pretuned):
    """The Details view: curves and points of the latest milestone, the change table, the milestone key, the accuracy
    records, then collapsed the other workloads, the superseded measurements and the provenance."""
    ms = perfdata.milestones(records)
    if not ms:
        out = [f"Throughput, TTFT and TPOT: {NOT_MEASURED}.", ""]
        return "\n".join(out + [superseded_list(records)])
    latest = ms[-1]
    w = latest["workload"]
    out = [f"**Primary workload:** ISL/OSL {workload_label(w)}, {esc(perfdata.deployment_label(latest['config']))}; "
           f"max batch {latest['config']['profile']['max_batch']}; {esc(latest['config']['profile']['bucket_policy'])}.", "",
           "### Concurrency curves", "",
           "Latest milestone in blue, earlier milestones faint grey; the shaded zone is above the profile's max batch. Hover a marker for its value.", "",
           curves(ms), "", "The latest run's points:", "", latest_table(latest), "", queue_note(latest), "",
           "### Change against the previous milestone and the first", "", delta_table(ms), "",
           "### Milestones", "", milestone_key(ms), "",
           "### Accuracy records", "", accuracy_records(model, records, stat_docs), "",
           other_workloads(records), "", superseded_list(records), "", provenance(records, pretuned), ""]
    return "\n".join(out)


def operator_body(records):
    """The operator table with deltas, or the empty state naming what feeds it."""
    ops = perfdata.ops(records)
    if not ops:
        return OPERATOR_EMPTY
    by = {}
    for r in ops:
        by.setdefault(r["op"]["id"], []).append(r)
    rows = ["| Op | Runs | Latest median (us) | vs previous | vs baseline | TFLOP/s | GB/s |", "|---|---:|---:|---|---|---:|---:|"]
    for oid in sorted(by):
        seq = sorted(by[oid], key=lambda r: r["date_utc"])
        last, first = seq[-1]["op"], seq[0]["op"]
        prev = seq[-2]["op"] if len(seq) > 1 else None
        rows.append(f"| `{esc(oid)}` | {len(seq)} | {fmt(last['median_us'])} | "
                    f"{delta(last['median_us'], prev and prev['median_us'], False, within=1.0)} | "
                    f"{delta(last['median_us'], len(seq) > 1 and first['median_us'] or None, False, within=1.0)} | "
                    f"{fmt(last['tflops']) if 'tflops' in last else '-'} | {fmt(last['gbps']) if 'gbps' in last else '-'} |")
    return f"{len(by)} ops, timed by gated HIP graph replay (median of the repeats).\n\n" + "\n".join(rows)


def kernels_body(records, pretuned):
    return "\n\n".join(["### Per-kernel time per decode step", kernel_body(records, pretuned), "### Operators", operator_body(records)])


def recipe_view(model, records):
    ms = perfdata.milestones(records)
    if not ms:
        return f"<p>Recipe: {NOT_MEASURED}. It is generated from the hero run's configuration once a serve sweep is published.</p>"
    acc = perfdata.accuracy_of(ms[-1], records)
    return recipe_body(ms[-1], model["hf_id"], acc["samples"] if acc else None)


def host_body(records):
    kinds = ", ".join(f"`{k}`" for k in perfdata.host_kinds(records))
    return f"Host records recorded: {kinds}."


def views(model, records, stat_docs, pretuned):
    """[(key, title, anchor, html)] of a model's drill-down views; Host only when host records exist (data driven)."""
    a = model["anchor"]
    out = [(VIEW_DETAILS, VIEW_TITLES[VIEW_DETAILS], f"{a}-{VIEW_DETAILS}", render_md(details_body(model, records, stat_docs, pretuned))),
           (VIEW_KERNELS, VIEW_TITLES[VIEW_KERNELS], f"{a}-{VIEW_KERNELS}", render_md(kernels_body(records, pretuned))),
           (VIEW_RECIPE, VIEW_TITLES[VIEW_RECIPE], f"{a}-{VIEW_RECIPE}", re.sub(r"\n\s*\n", "\n", recipe_view(model, records)))]
    if perfdata.host_kinds(records):
        out.append((VIEW_HOST, VIEW_TITLES[VIEW_HOST], f"{a}-{VIEW_HOST}", render_md(host_body(records))))
    return out


# ------------------------------------------------------------------ the page

def model_panel(model, records, stat_docs, pretuned):
    """One model: hero, tracker and the view switch; the model's anchor is placed by the enclosing switch."""
    body = tabs(f"sb-t-{model['anchor']}", views(model, records, stat_docs, pretuned), "tabs-view")
    return f'<article class="sb-model">{hero(model, records)}{tracker(records)}\n{body}</article>'


def page(models, data, stat_docs, pretuned):
    """The vendor switch, each vendor holding its model switch, each model its panel."""
    if not models:
        return "No model has been measured yet."
    vendors = []
    for vendor in sorted({m["vendor"] for m in models}):
        ms = [m for m in models if m["vendor"] == vendor]
        inner = tabs(f"sb-m-{vendor}", [(m["name"], m["name"], m["anchor"], model_panel(m, data.get(m["key"], []), stat_docs, pretuned)) for m in ms],
                     "tabs-model")
        vendors.append((vendor, vendor, vendor, inner))
    return f'<div class="sb">{tabs("sb-v", vendors, "tabs-vendor")}</div>'


def write(relative, text):
    path = common.CONTENT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def redirect(relative, target, why):
    head = common.header("Moved", "Trackers", 99, f"Moved to the {why}.", script="gen_board.py").replace(
        "---\n<!--", f"redirect: {target}\n---\n<!--", 1)
    write(relative, head + f"This page moved to [{why}]({target}).\n")


def redirects(models):
    """The old per-model pages, kernel-times.html and performance.html forward to the one page (published links keep working)."""
    for m in models:
        redirect(m["path"].replace(".html", ".md"), f"../../scoreboard.html#{m['anchor']}", f"Scoreboard, {m['hf_id']}")
    first = f"scoreboard.html#{models[0]['anchor']}-{VIEW_KERNELS}" if models else "scoreboard.html"
    redirect("kernel-times.md", first, "Scoreboard, Kernels view")
    redirect("performance.md", "scoreboard.html", "Scoreboard")


def main():
    data, stat_docs, pretuned = perfdata.load(), perfdata.status(), perfdata.pretuned_index()
    models = perfdata.models_info(data, stat_docs)
    head = common.header("Scoreboard", "Trackers", 2, "Our own measured performance per model: the latest milestone in four numbers, "
                         "the story over time, and the curves, kernels and recipe underneath.", group="Scoreboard", script="gen_board.py")
    body = re.sub(r"\n\s*\n", "\n", page(models, data, stat_docs, pretuned))
    write("scoreboard.md", head + f"# Scoreboard\n\n{INTRO}\n\n{body}\n")
    redirects(models)


if __name__ == "__main__":
    main()
