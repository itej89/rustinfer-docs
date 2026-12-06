---
title: Performance board design
section: Development
order: 40
summary: Purpose, audience, data flow, record kinds, page map, empty states and update flow of the performance board; what it does not do.
---
# Performance board design

## Purpose and audience

The board answers, for each model, *how fast is it, has it improved, and what do we know about it*. The first
audience is a reader who wants the answer in one screen (the **Performance** page: headline per model, trend per
metric, a status tile); the second is an engineer who wants the evidence one click down (the **Scoreboard**,
**Kernel times**, **Per-op** and **Host performance** pages). It records our own measurements only: no other
system is measured, named or compared, and no figure is estimated.

## Data flow

```
window outputs on the build machine          (bench-C<N>.json, RUN.txt, profile report lines, lm-eval results, bench ops runs)
        |   xtask perfboard ingest-sweep | ingest-profile | ingest-op | ingest-accuracy   (Rust, refuses by name)
        v
docs/perf/history/<model>.jsonl              (one canonical line per measured point, with provenance)
docs/perf/status/<model>.json                (the owner's acceptance: date, evidence link)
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
| `serve_sweep` | one concurrency point of a serve sweep: tokens/s (total, per GPU), TTFT and TPOT p50/p90/p99, workload, failures, wall time | Performance, Scoreboard |
| `step_profile` | one phase at one decode batch: per-kernel ms per step, share of the step, roofline percent where recorded | Kernel times |
| `op` | one catalog entry timed alone: median, min, max microseconds, TFLOP/s, GB/s | Per-op |
| `accuracy` | one lm-eval score with its standard error, samples and shots | Performance status tile |
| host kinds (`host_load`, `host_step`, `host_kv`, `host_router`) | defined as their runtime counters exist | Host performance |

Every record carries the run configuration (target, parallelism, dispatch, profile, quantization, launches) and
provenance (git sha, binary, catalogue, artifact, LLVM identity, box class, driver and ROCm). A record without
provenance is refused. The decision is ADR-025 of the repository; the field list is `docs/dev/perfboard.md`.

## Page map

- **Performance** (landing): one card per model with the best measured output throughput at a stated concurrency and
  workload, TTFT p50, TPOT p50, throughput per GPU, the change since the previous milestone as an arrow and a plain
  percentage; a status tile (serves and measured, accuracy, tuned, pretuned catalogue stored, last measured date and
  git sha); one trend chart per headline metric over milestones. Every headline links to its detail page.
- **Scoreboard**: per model and configuration, the concurrency curves, the fixed-concurrency time series, the delta
  tables against the previous milestone and the baseline, and the provenance table with the catalogue iteration.
- **Kernel times**, **Per-op**, **Host performance**: one click down, same axes and units.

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
The site owner regenerates the pages (`gen_performance.py`, `gen_scoreboard.py`, `gen_kernel_times.py`) from the
checkout and publishes.

## Out of scope

Comparisons with other systems (kept in an internal view, never on this site); estimates and model-derived figures;
diffusion axes; anything not backed by a saved run.
