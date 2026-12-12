---
title: Performance board design
section: Development
order: 40
summary: Purpose, audience, data flow, record kinds, page map, empty states and update flow of the performance board; what it does not do.
---
# Performance board design

## Purpose and audience

The board answers, for each model, *how fast is it, has it improved, and what do we know about it*. The first
audience is a reader who wants the answer in one screen (the **Scoreboard** index: a headline card per model, and the model's **Performance** tab: trend per metric, status tiles); the second is an engineer who wants the evidence one tab away on the same model page (the Model, Operator, Kernel and
Host tabs). It records our own measurements only: no other
system is measured, named or compared, and no figure is estimated.

## Data flow

```
window outputs on the build machine          (bench-C<N>.json, RUN.txt, profile report lines, lm-eval results, bench ops runs)
        |   xtask perfboard ingest-sweep | ingest-profile | ingest-op | ingest-accuracy   (Rust, refuses by name)
        v
docs/perf/history/<model>.jsonl              (one canonical line per measured point, with provenance)
docs/perf/status/<model>.json                (hf_id, vendor, the owner's acceptance: date, evidence link)
        |   xtask perfboard check (gate S0)
        v
perfdata.py                                  (the one loader: strict, refuses anything that is not a measurement)
        |   scripts/reference/gen_*.py       (format and compare recorded numbers, never compute new ones)
        v
content/*.md  ->  build.py  ->  the site
```

The store is the interface. A generator reads it through `perfdata.py` and writes a page; it never reaches the
build machine, and a number appears on a page only if a record holds it.

## Record kinds (schema `rustinfer-perf-history-v1`)

| kind | one record is | read by |
|---|---|---|
| `serve_sweep` | one concurrency point of a serve sweep: tokens/s (total, per GPU), TTFT and TPOT p50/p90/p99, workload, failures, wall time | Scoreboard index, Model and Performance tabs |
| `step_profile` | one phase at one decode batch: per-kernel ms per step, share of the step, roofline percent where recorded | Kernel Scoreboard tab |
| `op` | one catalog entry timed alone: median, min, max microseconds, TFLOP/s, GB/s | Operator Scoreboard tab |
| `accuracy` | one lm-eval score with its standard error, samples and shots | Performance tab, status tile |
| host kinds (`host_load`, `host_step`, `host_kv`, `host_router`) | defined as their runtime counters exist | Host tab |

Every record carries the run configuration (target, parallelism, dispatch, profile, quantization, launches) and
provenance (git sha, binary, catalogue, artifact, LLVM identity, box class, driver and ROCm). A record without
provenance is refused. The decision is ADR-025 of the repository; the field list is `docs/dev/perfboard.md`.

## Page map

- **Scoreboard** (`scoreboard.html`, the index): the executive headline cards of every model (best measured output
  throughput at a stated concurrency and workload, TTFT p50, TPOT p50, throughput per GPU, the change since the previous
  milestone as an arrow and a plain percentage) and one status line each; every card links to its model page.
- **Model page** (`scoreboard/<vendor>/<model>.html`, vendor and model from the Hugging Face id in the model's status
  file, lower-cased; sidebar: Scoreboard, then vendor, then model): everything about one model on one page, with a
  switch between tabs.
  - **Model Scoreboard**: concurrency against throughput (all GPUs or per GPU), TTFT and TPOT (p50 and p99), a log
    concurrency axis with a shaded zone above the profile's max batch, the iteration overlay and the fixed-concurrency
    time series, the delta tables and the provenance.
  - **Operator Scoreboard**: the `op` records (catalog entries timed alone). With none recorded the panel says *not
    measured yet* and names what feeds it (`rustinfer bench ops`, `xtask perfboard ingest-op`) and what it will show; with
    records it shows the per-op table with deltas against the previous milestone and the baseline.
  - **Kernel Scoreboard**: time per kernel per decode step by batch, share of the step, roofline where recorded, the
    overlay by generator family.
  - **Performance**: the model's executive view: headline strip, one trend chart per metric over milestones, status
    tiles (serves and measured, accuracy, tuned, pretuned catalogue stored).
  - **Host** (Sluice, KV manager, scheduler, router) joins when `host_*` records exist: the tab list is data driven.
- **Model selector** on every model page, beside the tabs: a menu of links, vendor then model, every model that has
  history, the current one marked; with a script it keeps the current tab when you switch.
- **Old pages**: `kernel-times.html` and `performance.html` are redirects (meta refresh and a visible link) to the new
  locations, so published links keep working.

## The tab switch

No JavaScript is needed. The tabs are radio inputs and their labels (a segmented control); arrow keys move between
radios natively, so the control is keyboard operable; roles are `tablist`, `tab` and `tabpanel` with `aria-controls`
and `aria-labelledby`. A link with a hash (`#model`, `#operator`, `#kernel`, `#performance`) opens that tab through a
`:target` anchor and `:has()`. Where `:has()` is not supported the default tab (Model Scoreboard) opens and the radio
switch still works. Printing shows every panel with its heading. The selected tab's name is repeated in the title area by
the same CSS. The only script on the page is a small enhancement of the model selector (it appends the current hash to
the links), and the page works with it removed.

## The published reference and the hardware bound

Two dashed series sit beside the measured rows on every concurrency chart and
on the Pareto view, read from two more files of the rustinfer checkout and
never merged into the history (`perfdata.references`, `perfdata.bounds`):

- `docs/perf/references/<model>.json` (schema `rustinfer-perf-reference-v1`,
  written by `xtask perfboard reference import`): the published incumbent's
  points, one series per source, device, dtype, workload, framework and
  speculation method, each with its provenance (URL, retrieval date, run date,
  framework version, the published recipe and its commit) and its target: the
  50 tok/s per user point interpolated between the two published frontier
  points around it. The published axis is total (input + output) tokens per
  second per GPU; the board draws the output share of the same rows, which is
  what its own axes show. A series pairs with a row by dtype and by
  speculation: plain and speculation-off rows against the no-MTP series,
  speculation-on and auto rows against the MTP series, never across. The
  target line is the file's target point, and the legend says it is
  interpolated.
- `docs/perf/bounds/<model>/<config_id>.json` (schema
  `rustinfer-perf-bound-v1`, `kind: bound`, `computed: true`, written by
  `xtask perfboard bound`): the decode step's floor for the row's
  configuration on the datasheet device, every input in the file. The board
  labels it computed, not measured, and names the formula and the datasheet.

The incumbent to beat is ATOM (owner decision, 2026-12-11): the target line is
ATOM's 50 tok/s per user point of the paired series, and the latest run's points
table carries a "vs ATOM" column (our output tok/s per GPU over ATOM's at the
same concurrency, dtype and speculation matched); InferenceX's SGLang series
stays drawn as a second published series and is labelled so. The hardware bound stays the
ceiling above both: the row's own cut dashed, the other cut (the TP8 floor
beside an EP8-DP8 row, where every InferenceX MI355X point is TP8) dotted,
both named in the legend.

The provenance of both appears under the Pareto chart and in the Recipe tab.

## Rules the generators follow

- Units are fixed per metric (tok/s, tok/s per GPU, ms) and every figure states its workload.
- A field with no record says *not measured yet*; there is no placeholder number.
- Colours: one validated categorical palette (blue, orange, aqua), a neutral grey for earlier milestones, light and
  dark variants from the site theme; lines are 2 px with ringed markers, a legend on every chart and a native
  tooltip per marker; change words (*better*, *worse*) accompany every arrow, so colour is never the only cue.
- Output is deterministic: the same store gives the same pages.
- Controls (`tests/test_board.py`): empty store gives empty states, a record that is not a measurement is refused, the
  scan catches another system's name, a host or user name, a path or a credential, output is deterministic, the
  change words are right. `scripts/scan_board.py` runs over every board page and is part of `publish.sh`.

## Update flow

At the end of a window the owner of the sweep runs `ingest-sweep` (and `ingest-profile`, `ingest-accuracy`,
`ingest-op` for the other artefacts) and opens a small data PR in the repository; `xtask perfboard check` gates it.
The site owner regenerates the pages (`gen_board.py`) from the
checkout and publishes.

## Out of scope

Comparisons with other systems (kept in an internal view, never on this site); estimates and model-derived figures;
diffusion axes; anything not backed by a saved run.
