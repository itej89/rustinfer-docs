---
title: Release plan
section: Overview
order: 6
summary: The four releases the SRS tags its requirements with, what each proves, Release 1 as it was delivered on 2026-11-26, and where Release 2 is tracked.
---

# Release plan

Read from SRS §1.5 and the release tags on every requirement, the use-case to
release map in `docs/planning/use-cases.md`, and the Epic drafted in
`docs/planning/issues/01-epic-release-1.md` at commit `082df51`; the
counts and the Release 1 state re-read at `cf19e53d` (SRS v0.5.22) and from
GitHub on 2026-11-26. The requirement counts are from the
[generated requirements page](ref-requirements.html), counting each
requirement under the first release it names.

| release | name in the SRS | requirements | what it proves (from the use-case map) |
|---|---|---|---|
| R1 | foundation | 139 | the compiled engine exists end to end on one GPU and on the CPU reference: UC-01, 02, 03, 04, 20 (slot), 21, 22, 23 |
| R2 | production serving | 50 | production single-node serving characteristics: UC-05 to UC-13 (TP), 24 |
| R3 | industry-standard feature set | 32 | parity with the TensorRT-LLM functions a serving stack needs: UC-13 (EP), 14, 15, 16, 17, 18 |
| R4 | beyond | 8 | scale-out and breadth: UC-19, Helios racks, multi-node, DPU-resident functions, mesh lowering |

The use-case document predates the R-tags and uses `v0.1`, `v0.2`, `v1.0`
and `later`; they map one to one onto R1 to R4. The deadlines are the GitHub
milestones' due dates: R1 2026-11-27, R2 2026-12-09, R3 2026-12-22.

Of the 139 R1 requirements the test tags count 68 implemented, 56 partial
and 15 planned ([requirements](ref-requirements.html)): the release is
complete by the owner's acceptance, and the tags still mark what is only
groundwork. The Epic for Release 2 counts the requirements differently: it
says its issues cover "all 78 R2 requirements", every requirement that names
R2 in any clause, where the table above counts 50 whose first release is R2.

## Release 1: what done looks like — **done, 2026-11-26**

The Epic's acceptance criteria, verbatim from Epic #1 on GitHub (the draft's
list, extended by SRS v0.4 for MXFP4):

- A LLaMA-family HF checkpoint builds into a `.rie` for `cpu` and for `gfx950`.
- `inspect` describes it on a machine without a GPU.
- `run` generates tokens on the CPU reference and on an MI355X; outputs match.
- Every R1 generator is autotuned and validated against the CPU reference on
  `cpu` and gfx950; the gfx942 catalog waits for an MI300X-class device (SRS 2.4).
- An MXFP4 checkpoint (AMD Quark and compressed-tensors) and a bf16 checkpoint
  built with `--precision mxfp4` run on `cpu` and gfx950, with `--kv-dtype`
  `bf16`, `fp8` and `mxfp4` (SRS v0.4, ADR-010); for gfx942 they build and pass
  the offline checks, and the hardware run waits for an MI300X-class device
  (SRS 2.4).
- CI is green: fmt, clippy, rustdoc, unsafe budget, deny, audit, 80% coverage.

The owner declared Release 1 complete and closed Epic #1 on 2026-11-26, at
`main` `cf19e53`. The closing comment records, on gfx950 (8× MI350X): the full
R1 tune over devices 0 to 7 with 73 entries and no failed key or validation
rejection; the R1 acceptance (#120, TinyLlama-1.1B under the margin-aware
logits check of #176) passing all four sets, bf16, fp8 KV, MXFP4 KV and
`--precision mxfp4`; the GPU test lane; and CI on `main` passing with the
80 percent coverage gate. Its known limits: gfx942 is verified offline only,
since there is no MI300X (#61, parked), and the long tier of the GPU lane did
not complete in the closing run (#278). The work it carried forward has an
issue each in Release 2.

The topology planner's interfaces exist in R1; its implementation is R2.

## Release 1 sequence

From the Epic. The numbers are GitHub issue numbers, kept from Codeberg; the
Epic is #1. Every issue below is closed; the Epic's checklist grew to 42
issues as MXFP4 (#34 to #39), the AMD hardware features of SRS v0.5 and the
profiler joined it.

```text
#2 scaffold
 └─ #3 Model IR ── #4 artifact ── #5 target+cpu ── #6 frontend
                   #7 Kernel IR ── #8 AMD lowering ── #9 generators+tuner
                                   (#3,#5,#9) ── #10 graph compiler ── #11 build/inspect
                                   #12 ROCm target ─┐
                                   (#10,#12) ── #13 executor ── #14 run
                                   #15 planner interfaces (after #3)
```

The per-issue table, with status, is on the [issue tracker](issues.html).

## Release 2

Tracked by Epic [#255](https://github.com/itej89/rustinfer/issues/255) in
milestone R2, due 2026-12-09, opened on 2026-11-26. The Epic groups its
issues as the critical path to RI-NFR-003 (beat vLLM with AITER on
Llama-3-8B FP8 at batch 64, #246), own collectives and tensor parallelism
with no RCCL or NCCL (ADR-015), the persistent, megakernel and monokernel
execution forms, the sampler, the KV cache and scheduling, kernels and
precision, and observability, load, artifacts and frontends. The owner rules
it states: every kernel at least 1.00× AITER per bucket (RI-NFR-006), no
AITER kernels (ADR-011), no RCCL or NCCL (ADR-015), the profiler report on
every performance GPU test, and the margin-aware logits check (#180) as the
accuracy gate.

## What needs hardware

GitHub's runners have no AMD GPU: the hardware tests are `gpu-test` issues
the owner runs (`docs/gpu-testing.md`), and CI has run on the owner's
self-hosted runner since PR #122 (ADR-008 amendment). The R1 autotuning and
acceptance ran on the owner's MI350X node (gfx950). No MI300X is available,
so gfx942 is verified offline only (#61, parked; SRS v0.4.12 made gfx942
hardware verification not gate R1). OI-008 records that a gfx950 host with
vLLM and AITER is the baseline for the R2 performance targets: RI-NFR-003
asks for at least 100 percent of vLLM's output-token throughput with AITER,
and RI-NFR-006 for every kernel at least at parity with the best AITER kernel
per bucket (SRS v0.5.2). No RISC-V accelerator is on the bench (OI-003); the
RISC-V backends stay compile-tested stubs until one is.

## Versioning

The workspace version is `0.1.0`, declared once in `[workspace.package]`
(SWG-001 §11.3). `CHANGELOG.md` has one `[Unreleased]` entry and
`docs/api/CHANGELOG.md` one `[v0.1] — unreleased` entry; no tag exists,
including after Release 1 was declared complete (`cf19e53d`).
