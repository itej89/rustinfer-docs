---
title: Performance board design
section: Development
order: 40
summary: The one-page Scoreboard: its three layers (hero, tracker, drill-down with recipe), which rows a reader sees where, how the recipe is generated, the data flow and the controls.
---
# Performance board design

## Purpose and audience

The Scoreboard is one page. It answers, for each model, *how fast is it, has it improved, and how do I reproduce the
number*, in that order and in three layers: a reader in a hurry gets the answer in the first screen (the **hero**), a
reader with a minute sees the story over time (the **tracker**), and an engineer finds the evidence and the exact
reproduction one click below (the **drill-down** and the **recipe**). It records our own measurements only: no other
system is measured, named or compared, and no figure is estimated.

The page presents a number the way a product page does: one idea per screen, generous whitespace, no chart junk, the
detail one click away. Nothing on the page is written by hand; everything is generated from the history store.

## Data flow

```
window outputs on the build machine          (bench-C<N>.json, RUN.txt, profile report lines, lm-eval results, bench ops runs)
        |   xtask perfboard ingest-sweep | ingest-profile | ingest-op | ingest-accuracy   (Rust, refuses by name)
        v
docs/perf/history/<model>.jsonl              (one canonical line per measured point, with provenance)
docs/perf/status/<model>.json                (hf_id, vendor, the owner's acceptance: date, evidence link)
        |   xtask perfboard check (gate S0)
        v
perfdata.py                                  (the one loader: strict, refuses anything that is not a measurement; the row policy)
        |   scripts/reference/gen_board.py   (the page), gen_scoreboard.py (curves, tables), gen_recipe.py (the recipe),
        |   gen_kernel_times.py (kernels), sb_charts.py (the SVG)   - format and compare recorded numbers, never compute new ones
        v
content/scoreboard.md  ->  build.py  ->  the site
```

The store is the interface. A generator reads it through `perfdata.py` and writes the page; it never reaches the build
machine, and a number appears on the page only if a record holds it.

## Record kinds (schema `rustinfer-perf-history-v1`)

| kind | one record is | where it shows |
|---|---|---|
| `serve_sweep` | one concurrency point of a serve sweep: tokens/s (total, per GPU), TTFT and TPOT p50/p90/p99, workload, failures, wall time | hero, tracker, Details |
| `step_profile` | one phase at one decode batch: per-kernel ms per step, share of the step, roofline percent where recorded | Kernels |
| `op` | one catalog entry timed alone: median, min, max microseconds, TFLOP/s, GB/s | Kernels (operators) |
| `accuracy` | one lm-eval score with its standard error, samples and shots | hero (when its milestone matches), Details (accuracy records) |
| host kinds (`host_load`, `host_step`, `host_kv`, `host_router`) | defined as their runtime counters exist | Host (joins when records exist) |

Every record carries the run configuration (target, parallelism, dispatch, profile, quantization, launches) and
provenance (git sha, binary, catalogue, artifact, LLVM identity, box class, driver and ROCm). A record without
provenance is refused. The decision is ADR-025 of the repository; the field list is `docs/dev/perfboard.md`.

## The page

`scoreboard.html` holds every model. Two switches at the top, both CSS-only radio groups (the same mechanism the site
uses elsewhere; no JavaScript is needed): a **vendor** switch (every vendor with history or a status file) and under it
a **model** switch for that vendor's models. The first vendor and its first model are selected when the page opens.
Each model has an anchor (`#<vendor>--<model>`, lower-cased from the Hugging Face id, e.g. `#deepseek-ai--deepseek-r1`),
and each of its views has one too (`#<vendor>--<model>-details`, `-kernels`, `-recipe`, `-host`), so a link opens a
specific model and view; a link with such a hash selects the vendor, the model and the view through `:target` and
`:has()` (where `:has()` is unsupported the defaults open and the switches still work). The old per-model pages
(`scoreboard/<vendor>/<model>.html`), `kernel-times.html` and `performance.html` are redirects to these anchors, so
published links keep working.

Inside a model, top to bottom:

1. **Hero.** The model's primary workload (the latest published run: today ISL/OSL 8192/1024, EP8 with DP attention,
   static exchange, 8xMI350X) in one line, then four large numbers with one-line captions: output tokens/s at the
   headline concurrency (the highest concurrency the latest milestone published), time to first token p50, time per
   output token p50, and the accuracy check of that run. Under each number its change against the previous milestone,
   as an arrow, a signed percentage and the word *better* or *worse* (never colour alone), and the measurement date.
   One sentence closes the hero: what changed in this milestone, in plain language, derived from the milestone label
   (its first clause; PR numbers link to the repository). Seconds replace milliseconds in the hero only, above one
   second; the tracker and every table stay in milliseconds.
2. **Tracker.** Three small charts side by side, one per metric (tokens/s, TTFT p50, TPOT p50) at the headline
   concurrency across the primary workload's milestones: a stepped line, dates on the x axis, a faint baseline and no
   other gridline, the first and the latest value as direct labels, the latest point in the accent colour and the
   history in neutral grey, a native tooltip per point. No target line and no other system's number.
3. **Drill-down**, as views under a third switch (Details selected first):
   - **Details**: the concurrency curves of the latest milestone with the earlier ones faint (tokens/s all GPUs or per
     GPU, TTFT and TPOT at p50 and p99, a log concurrency axis with a shaded zone above the profile's max batch), the
     latest run's points, the change against the previous milestone and the first, the milestone key, the accuracy
     records, then collapsed: **other workloads** (every published group that is not the primary), **superseded
     measurements** (with their reason) and **provenance** (git sha, binary, catalog, artifact hashes, LLVM identity,
     driver, box class, the catalogue iteration where the pretuned store names it, and the run ids of every point).
   - **Kernels**: the per-kernel time per decode step from the step profiles (table, share chart, overlay, provenance)
     and the operator table from the `op` records; each with its empty state naming what feeds it.
   - **Recipe**: the exact reproduction of the hero's run (below).
   - **Host** joins when `host_*` records exist: the view list is data driven.

## Which rows a reader sees where

The policy is code (`perfdata.py`: `superseded`, `primary`, `milestones`, `other_groups`, `superseded_runs`), not an
edit of the store: no record is deleted or hidden; the policy decides where each one shows.

- A run whose milestone text contains **defective** or **informational** (`SUPERSEDED_WORDS`) is superseded: it is
  listed only under *superseded measurements*, collapsed, with its milestone text as the reason. Today that is the
  2026-12-08 quick 8K series at ISL/OSL 8192/200, whose catalog timed `attention_mixed` on random rows (fixed by #1310).
- The remaining runs are published. They are grouped by **workload** (ISL/OSL) and **deployment**: target, GPUs,
  parallelism, dispatch, launches and quantization, but not the profile or the artifact profile, so a retune under a
  new bucket policy continues the same story, while TP against EP, compact against static or another KV dtype is a
  separate group with its own rows.
- The group of the **latest published run** is the primary: its runs are the milestones of the hero and the tracker,
  oldest first; the hero compares the latest with the one before it at the same concurrency.
- Every other group is under *other workloads* in Details, with its own milestone key, curves and latest points. The
  routine ISL/OSL 128/256 runs of 2026-12-06 to 12-08 are there today.
- A milestone that lacks the headline concurrency leaves a gap in the tracker rather than a substituted value.
- The accuracy figure of a run is its `accuracy` record (same milestone text; flexible-extract when both are recorded)
  or, until one exists, the count its milestone note records (`gsm8k --limit 20 19/20`); the hero says which. A run
  with neither says *not recorded*.

## The recipe

`gen_recipe.py` writes the Recipe view from the hero run's `config` and the points' `dataset`, in the order of the
rustinfer README quick start: the shape profile JSON (`batch`, `num_tokens`, `seq_len` as min/opt/max read from the
profile's `bucket_policy`; `beam` 1 as the quick start writes it), then `cargo build`, `rustinfer tune`, `rustinfer
build`, `rustinfer serve`, the accuracy check (lm-eval gsm8k through the server, as the verification scripts run it,
with the sample count of the row's check) and one `rustinfer bench throughput` line per measured point with its
request count, concurrency, streaming and `--ignore-eos` when the milestone note recorded it. The flags come from the
record: `--target`, `--ep` and `--dispatch` (with `--compact` for the compact plan) or `--tp`, `--dp-attention`,
`--kv-dtype` (the flag value the quantization field names in parentheses), `--launches`, `--profile`, `--catalog`,
and `--scheduler guaranteed_no_evict` for serve. A short note says what the catalog is and how long `tune` takes. The
recipe names no machine: the checkpoint is `<checkpoint-dir>`, the server is `localhost`, outputs are relative file
names; the milestone text is not copied into it. Code blocks have a copy button where a script runs and are plain
`<pre>` blocks without it.

## Charts and colour

Inline SVG from `sb_charts.py`, deterministic, responsive by `viewBox`. The site theme supplies every colour in light
and dark: one accent (the validated categorical slot 1 blue, `--sb-1`) for the latest milestone, a neutral grey
(`--sb-prev`) for the history, text in the ink tokens, never in the series colour. The accent and the grey were run
through the data-viz palette validator in both modes: they pass the colour-vision separation (worst pair 15.9),
normal-vision separation (17.0 to 17.8) and contrast checks; the grey fails only the chroma floor, which is the point
of a de-emphasis neutral. Lines are 2 px with ringed markers, charts with two or more series carry a legend, change
words (*better*, *worse*) accompany every arrow. Where several series share a chart they take the validated
categorical order (blue, orange, aqua); nothing is coloured by rank.

## Rules the generators follow

- Units are fixed per metric (tok/s, tok/s per GPU, ms) and every figure states its workload and concurrency.
- A field with no record says *not measured yet* or *not recorded*; there is no placeholder number.
- Output is deterministic: the same store gives the same page.
- The page carries no host name, no path of any machine, no credential and no other system's name; `scripts/scan_board.py`
  checks that over every board page and is part of `publish.sh`.
- Controls (`tests/test_board.py`): empty store gives empty states and no figure; a record that is not a measurement is
  refused; the row policy (superseded rows listed, not published; the primary is the latest published group; other
  groups in the drill-down); the hero selection (headline concurrency, deltas at the same concurrency, the accuracy
  source); the tracker's stepped line and emphasised latest point; the recipe from a record and that no host name,
  path or token can reach it; the nested switches and anchors; the redirects; determinism; the scan.

## Update flow

At the end of a window the owner of the sweep runs `ingest-sweep` (and `ingest-profile`, `ingest-accuracy`,
`ingest-op` for the other artefacts) and opens a small data PR in the repository; `xtask perfboard check` gates it.
The site owner regenerates the page (`gen_board.py`) from the checkout and publishes. A row that turns out defective is
not deleted: its milestone text says so and the policy moves it to the superseded list.

## Out of scope

Comparisons with other systems (kept in an internal view, never on this site); targets; estimates and model-derived
figures; diffusion axes; anything not backed by a saved run.
