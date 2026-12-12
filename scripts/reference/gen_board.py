#!/usr/bin/env python3
"""The performance board pages: the Scoreboard index (an executive headline card per
model) and one page per model at scoreboard/<vendor>/<model>.html with a tab switch
(Model Scoreboard, Operator Scoreboard, Kernel Scoreboard, Performance, Fusion Map when a
fusion map is recorded, and Host when host records exist), a model selector, and the redirects of the old pages. Reads only
recorded measurements (perfdata.py); a field with no record says "not measured yet".
Design: content/perf-board-design.md. No JavaScript is needed to switch tabs."""
import os
import pathlib
import re
import sys

import markdown  # the site's own renderer: panel bodies are HTML so the tab markup stays one raw block

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent))

import common  # noqa: E402
import perfdata  # noqa: E402
from gen_fusion_map import fusion_body  # noqa: E402
from gen_kernel_times import kernel_body  # noqa: E402
from gen_performance import NOT_MEASURED, card, headline_block, tile  # noqa: E402
from gen_recipe import recipe_body  # noqa: E402
from gen_scoreboard import delta, esc, fmt, model_body, pareto_view  # noqa: E402

TAB_RECIPE = "recipe"
TAB_MODEL, TAB_OPERATOR, TAB_KERNEL, TAB_PERFORMANCE, TAB_FUSION, TAB_HOST = ("model", "operator", "kernel", "performance",
                                                                           "fusion", "host")
TAB_TITLES = {TAB_MODEL: "Model Scoreboard", TAB_OPERATOR: "Operator Scoreboard", TAB_KERNEL: "Kernel Scoreboard",
              TAB_PERFORMANCE: "Performance", TAB_FUSION: "Fusion Map", TAB_HOST: "Host", TAB_RECIPE: "Recipe"}
OPERATOR_EMPTY = ("**Operator Scoreboard: not measured yet.** It is fed by `op` records: catalog entries re-timed on their own by "
                  "`rustinfer bench ops` and ingested with `xtask perfboard ingest-op` from a `perfboard run`. Once recorded it shows "
                  "each op's median time (microseconds) by shape with TFLOP/s and GB/s, and the change against the previous milestone "
                  "and the baseline.")
# The tabs are CSS radios, but a deep link (`...#model`, as the index links) keeps that anchor as the `:target`, whose
# rule outranks the radio; so a click on a tab label also moves the hash to that tab's anchor (keeping the scroll
# position), and the model selector carries the hash to the next model.
SELECTOR_SCRIPT = ("<script>(function(){document.querySelectorAll('.mt-select a[href]').forEach(function(a){a.addEventListener('click',"
                   "function(){if(location.hash)a.hash=location.hash})});"
                   "document.querySelectorAll('.mt-tabs label[for]').forEach(function(l){l.addEventListener('click',function(){"
                   "var k=l.getAttribute('for').replace(/^mt-/,'');if(location.hash&&location.hash!=='#'+k){var y=window.scrollY;"
                   "location.hash='#'+k;window.scrollTo(0,y);}})})})()</script>")
INDEX_INTRO = """Our own measured performance, one card per model: the best measured output throughput at a stated
concurrency and workload, the latency of the first and of each later token, the throughput per GPU, how each moved since
the previous milestone, and what is known about accuracy and tuning. Every figure is a recorded measurement with its
provenance on the model's page; a field without a record says *not measured yet*. Only our own runs are compared."""


def render_md(text):
    """A panel body as HTML (tables, headings, emphasis; raw blocks such as the SVG charts pass through), no blank lines
    so the whole tab switch stays one raw HTML block in the page."""
    html_text = markdown.markdown(text, extensions=["extra"])
    return re.sub(r"\n\s*\n", "\n", html_text)


def tabs_for(records, maps=(), runs_txt=None):
    """The tab keys of a model page, in order; Fusion Map only when a fusion map is recorded for the model and Host only
    when host records exist (data driven)."""
    tabs = [TAB_MODEL, TAB_OPERATOR, TAB_KERNEL]
    if maps:
        tabs.append(TAB_FUSION)
    if runs_txt:
        tabs.append(TAB_RECIPE)
    return tabs + [TAB_HOST] if perfdata.host_kinds(records) else tabs


def fusion_tab(records, maps):
    """The Fusion Map tab: the maps of the model, the latest published row's open (joined by git sha), each labelled
    with its row's milestone."""
    latest = perfdata.latest_sweeps(records)
    newest = max(latest.values(), key=lambda r: r["date_utc"], default=None)
    latest_sha = (newest or {}).get("provenance", {}).get("git_sha", "")
    milestones = {}
    for run in perfdata.runs(records):
        sha = run["provenance"].get("git_sha", "")
        milestones[sha] = run["milestone"]
        milestones[sha[:9]] = run["milestone"]
    return fusion_body(maps, latest_sha, milestones)


def operator_body(records):
    """The Operator Scoreboard tab: the per-op table with deltas, or the empty state naming what feeds it."""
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


def host_body(records):
    kinds = ", ".join(f"`{k}`" for k in perfdata.host_kinds(records))
    return f"Host records recorded: {kinds}."


def model_tab(model, records, stat, pretuned, detail, refs=(), bounds=None):
    """The Model Scoreboard tab: the headline strip and status of the best measured point, then per configuration the
    Pareto view, the concurrency curves, the deltas and the provenance (the former Performance tab folded in)."""
    block, latest = headline_block(records, detail)
    return "\n\n".join([block, model_body(records, pretuned, refs, bounds), "### Status", tile(model["key"], records, stat, pretuned, latest)])


def bodies(model, records, stat, pretuned, maps=(), runs_txt=None, refs=(), bounds=None):
    """{tab key: Markdown body} of a model page; `refs` and `bounds` the model's published reference series and
    computed bounds."""
    own = f"#{TAB_MODEL}"
    out = {TAB_MODEL: model_tab(model, records, stat, pretuned, own, refs, bounds), TAB_OPERATOR: operator_body(records),
           TAB_KERNEL: kernel_body(records, pretuned)}
    if maps:
        out[TAB_FUSION] = fusion_tab(records, maps)
    if runs_txt:
        out[TAB_RECIPE] = recipe_body(model["key"], records, pretuned, runs_txt, refs, bounds)
    if perfdata.host_kinds(records):
        out[TAB_HOST] = host_body(records)
    return out


def selector(models, current):
    """The model selector: a details menu of links, vendor then model, the current one marked; relative to `current`'s page."""
    here = pathlib.PurePosixPath(current["path"]).parent
    groups = {}
    for m in models:
        groups.setdefault(m["vendor"], []).append(m)
    items = []
    for vendor, ms in groups.items():
        links = "".join(
            (f'<li><a href="{os.path.relpath(m["path"], here)}"' + (' aria-current="page"><strong>' if m is current else ">")
             + f'{esc(m["name"])}' + ("</strong> (current)" if m is current else "") + "</a></li>") for m in ms)
        items.append(f'<li class="mt-vendor">{esc(vendor)}<ul>{links}</ul></li>')
    return (f'<details class="mt-select"><summary>Model: {esc(current["name"])}</summary>'
            f'<ul>{"".join(items)}</ul></details>')


def tab_switch(model, models, tab_keys, panels):
    """The tab markup: radios (siblings of the bar and panels), a tablist of labels, the tabpanels, hash anchors, the selector."""
    radios = "".join(f'<input type="radio" class="mt-radio" name="mt" id="mt-{k}"{" checked" if i == 0 else ""}>' for i, k in enumerate(tab_keys))
    anchors = "".join(f'<span class="mt-anchor" id="{k}"></span>' for k in tab_keys)
    labels = "".join(f'<label for="mt-{k}" role="tab" id="tab-{k}" aria-controls="panel-{k}">{TAB_TITLES[k]}</label>' for k in tab_keys)
    now = "".join(f'<span class="mt-now mt-now-{k}">{TAB_TITLES[k]}</span>' for k in tab_keys)
    crumb = (f'<p class="mt-head"><a href="{os.path.relpath("scoreboard.html", pathlib.PurePosixPath(model["path"]).parent)}">Scoreboard</a> / {esc(model["vendor"])} / {esc(model["name"])}'
             f' &mdash; {now}</p>')
    bar = (f'<div class="mt-bar">{selector(models, model)}<div class="mt-tabs" role="tablist" aria-label="Views of {esc(model["name"])}">'
           f'{labels}</div></div>')
    body = "".join(f'<section class="mt-panel mt-p-{k}" role="tabpanel" id="panel-{k}" aria-labelledby="tab-{k}">\n'
                   f'<h2 class="mt-title">{TAB_TITLES[k]}</h2>\n{render_md(panels[k])}\n</section>\n' for k in tab_keys)
    return re.sub(r"\n\s*\n", "\n", f'<div class="mt">{anchors}{radios}{crumb}{bar}\n{body}</div>') + f"\n\n{SELECTOR_SCRIPT}\n"


def write(relative, text):
    path = common.CONTENT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def model_page(model, models, data, stat, pretuned, maps, runs_txt=None, refs=None, bounds=None):
    records = data.get(model["key"], [])
    own_maps = maps.get(model["key"], [])
    own_runs = (runs_txt or {}).get(model["key"], {})
    tab_keys = tabs_for(records, own_maps, own_runs)
    panels = bodies(model, records, stat, pretuned, own_maps, own_runs, (refs or {}).get(model["key"], []), (bounds or {}).get(model["key"], {}))
    head = common.header(model["name"], "Trackers", 3, f"{model['hf_id']}: measured throughput, latency, per-op and per-kernel time, "
                         "the fusion map, the reproduction recipe, and status.",
                         group=f"Scoreboard / {model['vendor']}", navtitle=model["name"], script="gen_board.py")
    write(model["path"].replace(".html", ".md"), head + f"# {model['hf_id']}\n\n" + tab_switch(model, models, tab_keys, panels))


def index_page(models, data, stat, pretuned):
    cards = [card(m["key"], data.get(m["key"], []), stat, pretuned, f"{m['path']}#{TAB_MODEL}").replace(
        f'<h3>{esc(m["key"])}</h3>', f'<h3><a href="{m["path"]}">{esc(m["hf_id"])}</a></h3>') for m in models]
    body = ["# Scoreboard", "", INDEX_INTRO, "", "## Models", ""] + (cards or ["No model has been measured yet."])
    head = common.header("Scoreboard", "Trackers", 2, "Headline throughput, latency and status per model, each linked to its model page.",
                         group="Scoreboard", script="gen_board.py")
    write("scoreboard.md", head + "\n".join(body) + "\n")


def redirects(models):
    """kernel-times.html and performance.html forward to the new locations (published links keep working)."""
    first = models[0]["path"] if models else "scoreboard.html"
    for old, target, why in (("kernel-times", f"{first}#{TAB_KERNEL}" if models else first, "Kernel Scoreboard tab"),
                             ("performance", "scoreboard.html", "Scoreboard index")):
        head = common.header("Moved", "Trackers", 99, f"Moved to the {why}.", script="gen_board.py").replace("---\n<!--", f"redirect: {target}\n---\n<!--", 1)
        write(f"{old}.md", head + f"This page moved to [{why}]({target}).\n")


def main():
    data, stat, pretuned, maps = perfdata.load(), perfdata.status(), perfdata.pretuned_index(), perfdata.fusion_maps()
    runs_txt = perfdata.run_records()
    refs, bounds = perfdata.references(), perfdata.bounds()
    models = perfdata.models_info(data, stat)
    index_page(models, data, stat, pretuned)
    for m in models:
        model_page(m, models, data, stat, pretuned, maps, runs_txt, refs, bounds)
    redirects(models)


if __name__ == "__main__":
    main()
