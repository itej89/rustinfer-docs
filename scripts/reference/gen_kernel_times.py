#!/usr/bin/env python3
"""The Kernel times page: time per kernel per decode step, from the step_profile
records of docs/perf/history/<model>.jsonl (`xtask perfboard ingest-profile`, from
`rustinfer profile report`). Per model and run configuration: kernels as rows,
decode batch sizes as columns (ms per step), the share of the step and the gap to
the hardware roofline where the profile recorded one, a stacked share chart, and
the iteration overlay against the previous milestone and the baseline. Own
measurements only."""
import html
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent))

import perfdata  # noqa: E402
from common import header, write  # noqa: E402
from gen_scoreboard import delta, esc, code  # noqa: E402
from sb_charts import fmt  # noqa: E402

PHASE = "decode"
PROFILE_NOISE_PCT = 1.0  # one profile per milestone: a change under 1 percent is shown as same, not as better or worse


# Kernels whose launch reports the nominal bytes of the whole expert table, not what the routing reads:
# their achieved bandwidth and roofline percent are not meaningful.
NOMINAL_BYTES = ("moe_gemm",)


def short(name):
    """The kernel name without the target prefix (the hash stays: it names the compiled variant)."""
    return name.split(".", 1)[1] if name.startswith("gfx950.") else name


def kernel_table(run):
    batches = sorted(run["batches"])
    top = run["batches"][batches[-1]]
    names = []
    for b in batches:
        for k in run["batches"][b]["kernels"]:
            if k["name"] not in names:
                names.append(k["name"])
    head = "| Kernel | " + " | ".join(f"B={b} ms/step" for b in batches) + f" | Share at B={batches[-1]} | Roofline at B={batches[-1]} | Bound |"
    rows = [head, "|---|" + "---:|" * len(batches) + "---:|---:|---|"]
    by_top = {k["name"]: k for k in top["kernels"]}
    for n in sorted(names, key=lambda n: -by_top.get(n, {"ms_per_step": 0})["ms_per_step"]):
        cells = []
        for b in batches:
            k = next((k for k in run["batches"][b]["kernels"] if k["name"] == n), None)
            cells.append(fmt(k["ms_per_step"]) if k else "-")
        t = by_top.get(n)
        roof = f"{fmt(t['roofline_pct'])}%" if t and "roofline_pct" in t else "no floor"
        if t and short(n).startswith(NOMINAL_BYTES):
            roof = "n/a (nominal bytes)"
        rows.append(f"| `{esc(short(n))}` | " + " | ".join(cells) + f" | {fmt(t['share_pct']) + '%' if t else '-'} | {roof} | {'-' if not t or short(n).startswith(NOMINAL_BYTES) else esc(t.get('bound', '-'))} |")
    listed = top.get("listed_share_pct")
    if listed is not None and listed < 99.9:
        rows.append(f"| device idle and kernels not in the report's lists | " + " | ".join("-" for _ in batches)
                    + f" | {fmt(100 - listed)}% | | |")
    rows.append("| **Step (wall)** | " + " | ".join(f"**{fmt(run['batches'][b]['step_ms'])}**" for b in batches)
                + " | | | |")
    rows.append("| device busy | " + " | ".join(fmt(run["batches"][b]["device_busy_ms"]) for b in batches) + " | | | |")
    return "\n".join(rows)


def share_chart(run):
    """One stacked bar per batch: each kernel's share of the step, others folded."""
    batches = sorted(run["batches"])
    top = sorted(run["batches"][batches[-1]]["kernels"], key=lambda k: -k["share_pct"])[:5]
    names = [k["name"] for k in top]
    w, bar, gap = 430, 34, 14
    h = 24 + len(batches) * (bar + gap) + 8
    out = [f'<svg class="sb-svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Share of the step per kernel by batch">']
    for i, b in enumerate(batches):
        y = 20 + i * (bar + gap)
        out.append(f'<text class="sb-tick" x="4" y="{y + bar / 2 + 4:.1f}">B={b}</text>')
        x = 52.0
        scale = (w - 60) / 100
        shown = 0.0
        for n in names:
            k = next((k for k in run["batches"][b]["kernels"] if k["name"] == n), None)
            if not k:
                continue
            width = k["share_pct"] * scale
            slot = names.index(n) + 1
            out.append(f'<rect class="sb-bar sb-f{slot}" x="{x:.1f}" y="{y}" width="{max(width - 2, 0):.1f}" height="{bar}"><title>'
                       f'{esc(n)}, B={b}: {fmt(k["share_pct"])}% of the step</title></rect>')
            x += width
            shown += k["share_pct"]
        rest = 100 - shown
        if rest > 0.05:
            out.append(f'<rect class="sb-bar sb-fo" x="{x:.1f}" y="{y}" width="{max(rest * scale - 2, 0):.1f}" height="{bar}"><title>other kernels and gaps, B={b}: {fmt(rest)}%</title></rect>')
    out.append("</svg>")
    legend = "".join(f'<span class="sb-key"><span class="sb-sw sb-f{i + 1}"></span> {esc(n)}</span>' for i, n in enumerate(names))
    return "".join(out) + f'<div class="sb-legend">{legend}<span class="sb-key"><span class="sb-sw sb-fo"></span> other kernels and idle</span></div>'


def family(name):
    """The generator family of a kernel (`quantize`, `gemm`, `moe_gemm`): a re-tuned variant has a new hash, so a delta by
    full name would miss it."""
    return short(name).split(".")[0]


def family_ms(record):
    totals = {}
    for k in record["kernels"]:
        totals[family(k["name"])] = totals.get(family(k["name"]), 0.0) + k["ms_per_step"]
    return totals


def overlay(run_list):
    """Step time, device busy time and each kernel family's time per step across milestones, at the largest common batch."""
    common = set.intersection(*[set(r["batches"]) for r in run_list])
    if len(run_list) < 2 or not common:
        return "One milestone recorded so far: the overlay starts with the second."
    b = max(common)
    recs = [r["batches"][b] for r in run_list]
    fams = [family_ms(r) for r in recs]
    names = sorted(fams[-1], key=lambda n: -fams[-1][n])[:8]
    rows = [f"Decode batch {b}, ms per step (a change under 1 percent shows as same); kernels are summed by generator family because a re-tuned variant has a new name.", "",
            "| | Latest | Previous milestone | vs previous | Baseline | vs baseline |", "|---|---:|---:|---|---:|---:|"]
    series = [("Step (wall)", [r["step_ms"] for r in recs]), ("Device busy", [r["device_busy_ms"] for r in recs])]
    series += [(f"`{esc(n)}`", [f.get(n) for f in fams]) for n in names]
    for label, vals in series:
        prev, base = vals[-2], vals[0]
        rows.append(f"| {label} | {fmt(vals[-1])} | {'-' if prev is None else fmt(prev)} | {delta(vals[-1], prev, False, within=PROFILE_NOISE_PCT)} | "
                    f"{'-' if base is None else fmt(base)} | {delta(vals[-1], base, False, within=PROFILE_NOISE_PCT)} |")
    return "\n".join(rows)


def provenance(run_list, pretuned):
    rows = ["| | Date | Milestone | Git | Binary | Catalog | Which catalogue | Method |", "|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(run_list):
        p = r["provenance"]
        hit = pretuned.get(p["catalog_sha256"])
        which = f"`{esc(hit['path'])}`" if hit else "not in the pretuned store yet"
        method = next(iter(r["batches"].values()))["profile_method"]
        rows.append(f"| M{i + 1} | {r['date_utc'][:10]} | {esc(r['milestone'])} | {code(p['git_sha'], 10)} | {code(p['binary_sha256'])} | "
                    f"{code(p['catalog_sha256'])} | {which} | {esc(method)} |")
    return "\n".join(rows)


UNTUNED_NOTE = ("**Not a performance profile.** These traces ran an untuned correctness catalog: their kernel times show "
                "correctness-path kernels, not tuned ones. They are kept out of the headline numbers and of the overlay baselines above.")


def untuned_section(runs):
    out = ["### Untuned correctness traces", "", UNTUNED_NOTE, ""]
    for run in runs:
        out += [f"Milestone: {esc(run['milestone'])} ({run['date_utc'][:10]}), catalog state: untuned-correctness.", "", kernel_table(run), ""]
    return "\n".join(out)


def section(model, records, pretuned):
    runs = perfdata.profile_runs(records, PHASE)
    untuned = perfdata.profile_runs(records, PHASE, untuned=True)
    if not runs and not untuned:
        return ""
    out = [f"## {model} {{#{model}}}", ""]
    if untuned:
        out += [untuned_section(untuned), ""]
    by_config = {}
    for r in runs:
        by_config.setdefault(r["config_id"], []).append(r)
    for cid, run_list in by_config.items():
        cfg, last = run_list[-1]["config"], run_list[-1]
        out += [f"### Run configuration `{cid}`", "",
                f"{esc(cfg['target'])}, {cfg['gpus']} GPUs, TP{cfg['parallelism']['tp']} EP{cfg['parallelism']['ep']}, "
                f"dispatch {esc(cfg['dispatch'])}, launches {esc(cfg['launches'])}, weights {esc(cfg['quantization']['weights'])}, "
                f"KV cache {esc(cfg['quantization']['kv_cache'])}. Latest milestone: {esc(last['milestone'])} ({last['date_utc'][:10]}).", "",
                "#### Time per kernel per decode step", "", kernel_table(last), "",
                "Roofline is shown where the launch's byte and FLOP counts describe the work; *n/a (nominal bytes)* marks the MoE GEMMs, which report the bytes of the whole local expert table rather than the experts the routing reads.", "",
                "#### Share of the step", "", share_chart(last), "",
                "#### Iteration overlay", "", overlay(run_list), "",
                "#### Provenance", "", provenance(run_list, pretuned), ""]
    return "\n".join(out)


INTRO = """Where a decode step's time goes, kernel by kernel, from our own profile reports (`rustinfer profile report`
on a trace of the serving run, eager launches so each kernel is timed on its own). Each column is the decode batch the
trace was recorded at; times are milliseconds per step, summed over the launches of one kernel name across all layers.
*Share* is the kernel's part of the step's wall time, and *roofline* is its achieved fraction of the hardware peak
(bytes or FLOPs, whichever binds) where the trace recorded the work; kernels without a recorded work show *no floor*.
Every number is a measurement; the page compares only with our own earlier milestones."""


def main():
    data = perfdata.load()
    pretuned = perfdata.pretuned_index()
    body = ["# Kernel times", "", INTRO, ""]
    sections = [s for s in (section(m, data[m], pretuned) for m in perfdata.models(data)) if s]
    body += sections or ["No per-kernel profiles have been recorded yet: `xtask perfboard ingest-profile` appends one per decode batch from a `profile report`."]
    head = header("Kernel times", "Trackers", 4, "Time per kernel per decode step by batch size, share of the step and the gap to the hardware roofline, from our own profiles.",
                  script="gen_kernel_times.py")
    write("kernel-times.md", head + "\n".join(body) + "\n")


if __name__ == "__main__":
    main()
