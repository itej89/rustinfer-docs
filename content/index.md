---
title: rustinfer
section: Introduction
order: 1
summary: The inference engine for AMD Instinct and RISC-V accelerators, read from its tree: what it is meant to be, what exists at Release 1 (2026-11-26), and where the work is tracked.
---

# rustinfer

rustinfer is a compiled inference engine for AMD Instinct GPUs and RISC-V
accelerators, written in Rust: the model is compiled once per target into a
semi-static artifact that is a cache, never an obligation. Its specification says the mission is to
be the engine the industry standardises on for those two families, by owning
the whole path from model file to machine code: a model is lowered into a
**Model IR**, compiled for one named target into an **engine artifact** whose
kernels rustinfer generates itself from a **Kernel IR**, and executed by a
runtime that makes no graph, kernel, layout or memory decision at inference
time. No kernel library, no vendor BLAS, no Python, no NVIDIA.

This site is a reading of the tree at commit `cf19e53d` on `main`, the merge
of GitHub PR #280 and the commit Release 1 was declared complete at, first
written on 2026-11-10, the day the project was specified and scaffolded, and
refreshed on 2026-11-11 to 2026-11-14 and on 2026-11-26. Everything on it was
read from the source, the SRS, the ADRs and the planning documents in
`docs/`, and from GitHub; this site ran nothing on a GPU, and the GPU results
it cites are the owner's, posted on the `gpu-test` issues: on gfx950 (MI350X)
the R1 acceptance (#120) passes, and gfx942 has not run (#61, parked: no
MI300X). Where a page describes behaviour that does not exist yet it says so
and names the issue that will add it.

## Where it stands

**Done** means the code is in the tree and exercised by a test; **done for
R1** that the area's R1 issues are closed, with the requirement counts the
test tags give, since a requirement whose tests are tagged `Groundwork for`
stays partial after the release shipped. **In progress** means a branch
exists and is not merged. **Planned** means an approved-for-draft
requirement and an issue exist. **Not started** means only the requirement
exists. The numbers behind this table, issues
closed, pull requests, the latest CI run, tests and coverage, are on the
[progress](progress.html) page, generated from GitHub and the tree; the
steps in order are the [roadmap](roadmap.html).

| Area | State |
|---|---|
| Release 1 | <span class="state-ok">done</span> — declared complete by the owner and Epic #1 closed on 2026-11-26 at `main` `cf19e53`: its 42 checklist issues closed; on gfx950 (8× MI350X) the full R1 tune with 73 catalog entries and no failed key, the R1 acceptance (#120, TinyLlama-1.1B, margin-aware logits check of #176) passing all four sets, bf16, fp8 KV, MXFP4 KV and `--precision mxfp4`, with every bucket replayed as HIP graphs; known limits: gfx942 verified offline only (#61, parked) and the long tier of the GPU test lane not completed (#278) ([release plan](release-plan.html)) |
| Release 2 | <span class="state-part">started</span> — Epic #255, milestone R2 due 2026-12-09 (49 issues on GitHub, 1 closed, read 2026-11-26): the critical path to RI-NFR-003, own collectives and tensor parallelism, execution forms, sampler, KV and scheduling, kernels and precision, observability and frontends; open PRs #281 to #292, none merged at `cf19e53d` |
| Specification: SRS-RI-v0.1 at version 0.5.22 (2026-11-25), 229 requirements, 28 groups, release tags R1 to R4 | <span class="state-ok">approved</span> — every version approved by merging its pull request; v0.2 on 2026-11-11 (PR #16) to v0.4.10 on 2026-11-14 (PR #62), then among others v0.4.11 with ADR-011 (PR #65), v0.4.12 making gfx942 hardware verification not gate R1 (PR #71), v0.5 the AMD hardware features (PR #80), v0.5.2 parity with AITER as the floor (PR #129) and v0.5.18 own collectives with ADR-015 (PR #186). The [requirements](ref-requirements.html) page derives each requirement's state from the test tags of `docs/testing.md`: 69 implemented, 57 partial, 1 reserved only, 102 planned; of the 139 R1 requirements 68 implemented, 56 partial and 15 planned |
| Standards: the 31 that SRS §1.4 marks mandatory (22 from R1, 3 from R2, 6 from R3); RCCL is no longer one since SRS v0.5.18 (ADR-015) and is listed among the informative references | <span class="state-part">in part</span> — as last audited, between 2026-11-13 and 2026-11-15 and not since: R1: 6 work (IEEE 754, FIPS 180-4, RFC 8259, ISO 8601, AMD Quark, compressed-tensors), 10 partly work, 6 are missing (AMD Instinct system acceptance, AMD SMI, HIP and ROCm environment variables, HIP memory management, AMDGPU DMA Operations, AMDGPU intrinsics); the R2 and R3 standards are not due yet. 32 gaps open, 31 of them against R1 standards. Most R1 code merged after these audits, so the states are not a reading of `cf19e53d` ([standards map](standards.html), [issues](issues.html#standards)) |
| Decisions: ADR-001 to ADR-015 | <span class="state-ok">recorded</span> — since 2026-11-14: ADR-011 a smart compiler, not hand-tuned kernels, no assembly (PR #65, accepted); ADR-012 the profiler (PR #168, accepted for PR 1, amended for PR 2 and PR 3 part 1; the counters part proposed); ADR-013 graph replay of prepared launches (PRs #174, #177), ADR-014 the tuner's search (PR #183) and ADR-015 own collectives, no RCCL or NCCL (PR #186), all three merged with their files still reading "Proposed"; ADR-007 amended on 2026-11-18 so the pinned LLVM may be a fork (PR #129) and ADR-008 for the owner's self-hosted CI runner (PR #122); OI-016 (minimum Vulkan and SPIR-V version) still open ([decisions](decisions.html)) |
| Workspace: 17 crates, dependency direction fixed, lints as design rules, toolchain pinned to Rust 1.100.0, MSRV 1.89 | <span class="state-ok">done</span> — `rustinfer-kir` and `rustinfer-generators` split out of the kernel compiler by PR #77 (#64); CI on the owner's self-hosted runner since PR #122; per-architecture host builds with a startup CPU guard (PR #220, RI-NFR-018). The owner's closing comment on Epic #1 says CI on `main` passes; on GitHub the runs on `main` read on 2026-11-26 show the last ones cancelled by the concurrency group and run 573 on `cf19e53d` queued ([crates](ref-crates.html), [build steps](build-steps.html)) |
| `rustinfer-core`: constants, settings, structured errors, `key=value` logging, version manifest | <span class="state-ok">done</span> — PR #17; the HIP and HSA environment and the device in the manifest since PRs #115 and #119 ([design](design.html)) |
| The `rustinfer` command: `build`, `inspect`, `run`, `tune`, `bench`, `serve`, `profile report` and `profile diff`, `compare-logits` | <span class="state-part">R1 subcommands done</span> — `tune` (PR #68, #9), `build` and `inspect` with the first-load build (PR #73, #11), `run` end to end (PR #119, #14), `profile` (PRs #168, #179), `compare-logits` (PR #180); `bench` (R2) and `serve` (R3) answer `not_implemented`. CLI R1 requirements: 6 implemented, 5 partial by the tags ([getting started](getting-started.html)) |
| Model IR: `rustinfer-mir` | <span class="state-ok">done for R1</span> — PR #19 (Codeberg) and the amendments through placement v2, grouped rmsnorm and the MXFP4 dtypes; R1 requirements 7 implemented, 5 partial ([design](design.html)) |
| Artifact: `rustinfer-artifact`, the `.rie` format | <span class="state-ok">done for R1</span> — PR #21 (Codeberg) and its later versions; `build` writes it since PR #73; split-K Plan entries (PRs #190, #211); R1 requirements 8 implemented, 4 partial ([artifact](artifact.html)) |
| Frontend: `rustinfer-frontend`, `llama`, `mistral`, `qwen2`, `qwen3`, with Quark and compressed-tensors MXFP4 | <span class="state-ok">done for R1</span> — PR #24, Qwen3 QK norm (PR #42), MXFP4 import (PR #49); called by `build` since PR #73; `llama3`, `yarn` and `dynamic` RoPE scaling refused until #31 (R2, PR #291 in review); R1 requirements 4 implemented, 1 partial ([frontend](frontend.html)) |
| Graph compiler (#10): `rustinfer-compiler`, the pass pipeline from Model IR to Plan | <span class="state-ok">done for R1</span> — PR #75 (2026-11-19), the MXFP4 precision pass (PR #76, #36), split-K and split-KV entries (PRs #190, #211, #269); R1 requirements 7 implemented, 4 partial ([graph compiler](graph-compiler.html)) |
| Kernel compiler: Kernel IR (`rustinfer-kir`), lowering and passes (`rustinfer-kc`), generators (`rustinfer-generators`), catalog and autotuner (#9) | <span class="state-part">done for R1, mostly partial by the tags</span> — the generators (PRs #63, #74), the catalog, autotuner and `tune` (PR #68), the optimisation passes and capability model (PR #77, #64; #81 to #96), the tuner search of ADR-014; no assembly anywhere (ADR-011); R1 requirements 5 implemented, 17 partial, 2 planned ([kernel compiler](kernel-compiler.html)) |
| Targets: `rustinfer-target`, the CPU reference, three stub backends | <span class="state-ok">done for R1</span> — PR #21; the device description (PR #112), pinned staging and copy classes (PR #110), the profiler contract; the RISC-V and Vulkan crates are still stubs; R1 requirements 3 implemented, 3 partial ([hardware](hardware.html)) |
| ROCm target (#12): `rustinfer-target-rocm` over the HIP 7 runtime | <span class="state-ok">done for R1 on gfx950</span> — PR #58, then the device description, priority streams, HIP graph replay (PRs #174, #177) and rocprofiler-sdk timing (PR #173); gfx942 offline only (#61); R1 requirements 8 implemented, 1 partial, 1 planned ([hardware](hardware.html)) |
| Planner: `rustinfer-planner`, the topology model, `Placement`, the single-device planner | <span class="state-ok">done for R1</span> — PR #20 and placement v2 (PR #32); topology version 2 with the v0.5 device fields (PR #112); called by the executor at load; discovery and the cost-model planner answer `not_implemented` until R2 (#249, #250); R1 requirements 3 implemented ([planner](planner.html)) |
| Sluice: `rustinfer-sluice`, the weight streamer | <span class="state-ok">done for R1</span> — PR #23, pinned staging with asynchronous uploads (PR #113, #94), MX conversions at load (PR #214); R1 requirements 4 implemented, 2 partial ([Sluice](sluice.html)) |
| Runtime: `rustinfer-runtime`, executor with static batch, KV block pool, sampler (#13), `run` (#14) | <span class="state-ok">done for R1</span> — PRs #72, #116 and #119, graph replay (PRs #174, #177), teacher forcing (PR #180); R1 requirements: executor 4 implemented, 4 partial; KV cache 2 and 2; scheduler and sampler 1 partial each ([runtime](runtime.html)) |
| MXFP4 in Release 1 (#34 to #39, ADR-010) | <span class="state-ok">done</span> — all six closed: dtypes and oracle (PR #43), frontend import (PR #49), precision pass (PRs #76, #271), KV dtypes (PR #48 and the GPU kernels), AMD lowering with W4A16 GEMM and the opt-in gfx950 scaled MFMA (PR #118), manifest and Sluice (PR #47); the accuracy of `--activations mxfp8/mxfp4` moved to R2 as #275 ([roadmap](roadmap.html)) |
| Profiler (#127, #166, ADR-012) | <span class="state-part">in part</span> — timeline, gap report, rocprofiler-sdk timing, diagnosis and `profile diff` merged (PRs #168, #173, #179, #188), the tuner's own profile (PR #182); the hardware counters (#166) and the on-hardware overhead check (#276) remain; RI-OBS-007 partial, RI-OBS-008 implemented ([profiler](profiler.html)) |
| Any model running on any device | <span class="state-ok">done on gfx950 and the CPU reference</span> — TinyLlama-1.1B in the R1 acceptance (#120); no server yet (R3) ([supported models](supported-models.html)) |
| Documentation in the tree: diagrams, entry points, observability, feature matrix, collectives design, API changelog, the schemas in `docs/api/` | <span class="state-ok">done</span> — kept current by the merged PRs; `docs/collectives.md` (2026-11-22) designs the R2 collectives and says nothing of it is implemented yet ([design diagrams](design-diagrams.html)) |

## Where things live

| What | Where |
|---|---|
| Repository | [`github.com/itej89/rustinfer`](https://github.com/itej89/rustinfer), private, since the move from Codeberg on 2026-11-12 (ADR-008); `main` at `cf19e53d` holds SRS v0.5.22, ADR-001 to ADR-015 and the seventeen-crate workspace that ran Release 1 (Codeberg PRs #16, #17, #19 and #21 before the move; 133 GitHub pull requests merged after it, the numbers coincide by accident). This site: [`github.com/itej89/rustinfer-docs`](https://github.com/itej89/rustinfer-docs), published at <https://itej89.github.io/rustinfer-docs/> |
| Tracker | [GitHub issues](https://github.com/itej89/rustinfer/issues), read on 2026-11-26: 140 issues, 58 open. Epic #1 (Release 1) closed on 2026-11-26 with its 42 checklist issues; milestone `R1 — foundation` (due 2026-11-27) has 118 issues closed and one open, the parked gfx942 GPU test #61. Epic #255 (Release 2) is open with milestone `R2` (due 2026-12-09: 49 issues, 1 closed) and milestone `R3` (due 2026-12-22) has 4 open issues. Hardware tests are `gpu-test` issues; #61 is the only one open. 133 pull requests merged; 12 open (#281 to #292), among them #291 (`llama3`, `yarn` and `dynamic` RoPE scaling, #31) and #281 and #282 (the R2 scheduler, #234) ([issues](issues.html)) |
| Specification | `docs/SRS-RI-v0.1.md` |
| Decisions | `docs/adr/ADR-001` to `ADR-015` |
| Planning | `docs/planning/`: the TensorRT-LLM feature inventory, 24 use cases, the device inventory, the issue drafts; `docs/collectives.md` for the R2 collectives |
| Rules | `CONTRIBUTING.md`, SWG-001 v4.0 as adapted by ADR-001 and, since the move, ADR-008 (ADR-004 until 2026-11-12) |

## The shape it is built into

Three decisions produce everything else; they are set out in full under
[design](design.html).

**Three representations and nothing else between a model file and the
device.** The Model IR is a typed SSA graph with profile-bounded dynamic
dimensions that every frontend lowers to and every backend consumes. The
Kernel IR is a tile-level MLIR dialect with explicit layouts and no thread
identity, emitted by Rust generator functions. Two of the three are in the
code: the Model IR as `rustinfer-mir` since Codeberg PR #19, and the Kernel
IR as the `kir` dialect, its own crate `rustinfer-kir` since PR #77 (first
in `rustinfer-kc` by GitHub PR #25); the launch form the Plan is made of,
`Launch` in `rustinfer-target`, since GitHub PR #21, and the Plan itself,
written by the graph compiler, since PR #75 (#10). The Plan is the static
schedule the executor runs verbatim. ADR-005 calls this Apple's arrangement applied to
data-centre inference.

**Every kernel is generated, autotuned and validated.** There is no kernel
library and no vendor BLAS. Generators emit Kernel IR; the kernel compiler
lowers it through MLIR to AMD code objects, through MLIR's `spirv` dialect for
Vulkan-class devices, and through rustinfer's own lowering to RISC-V vector and
mesh targets. No kernel enters the catalog without validation against the CPU
reference target. In the code since GitHub PR #21: the `Target` trait family,
the registry, the CPU reference with every R1 operator, and the catalog
selection that serves only an entry validated on the catalog's architecture.
Since PR #68 (#9) `rustinfer tune` fills the gfx950 catalog, 73 entries in
the final R1 tune; gfx942 has no catalog until an MI300X is available, and
the RISC-V and Vulkan catalogs are empty.

**The artifact is a cache, and strict mode makes it a requirement.** `build`
writes a `.rie` file; `run` and `serve` build the same file on first load and
reuse it; `--require-prebuilt` refuses to build at start. ADR-006 records why
the mandatory build step of the TensorRT engine model was dropped and its
properties kept.

<ul class="cards">
<li><a href="roadmap.html"><span class="card-title">Roadmap</span><span class="card-note">The steps to Release 1 in order, dated as they closed, with the defects met on the way; Release 1 complete on 2026-11-26.</span></a></li>
<li><a href="progress.html"><span class="card-title">Progress</span><span class="card-note">Issues closed, PRs, CI, requirements, tests, coverage: the roadmap's measure.</span></a></li>
<li><a href="design.html"><span class="card-title">Design</span><span class="card-note">The three representations, the crates, the error contract, logging, settings and constants.</span></a></li>
<li><a href="architecture-diagram.html"><span class="card-title">Architecture diagram</span><span class="card-note">rustinfer in the C4 model, context to code, with the layers, the standards, build-then-run and the deployment; every chip derived.</span></a></li>
<li><a href="design-diagrams.html"><span class="card-title">Design diagrams</span><span class="card-note">The six UML diagrams the tree keeps, drawn as cards and numbered steps from their source.</span></a></li>
<li><a href="features.html"><span class="card-title">Features</span><span class="card-note">Every feature with its release and its status today.</span></a></li>
<li><a href="supported-models.html"><span class="card-title">Supported models</span><span class="card-note">What runs in each release; TinyLlama-1.1B runs on gfx950 in Release 1.</span></a></li>
<li><a href="frontend.html"><span class="card-title">Frontend</span><span class="card-note">The LLaMA family and its MXFP4 checkpoints into Model IR; the Architecture seam; the gaps refused by name.</span></a></li>
<li><a href="kernel-compiler.html"><span class="card-title">Kernel compiler</span><span class="card-note">Generators, the Kernel IR, the lowerings, the catalog and the autotuner.</span></a></li>
<li><a href="runtime.html"><span class="card-title">Runtime and serving</span><span class="card-note">Executor, Sluice, scheduler, KV cache, sampler; what R1 has and what follows.</span></a></li>
<li><a href="hardware.html"><span class="card-title">Hardware</span><span class="card-note">The targets and the AMD and RISC-V device landscape the planner must describe.</span></a></li>
<li><a href="build-steps.html"><span class="card-title">Build steps</span><span class="card-note">Toolchain, the cargo gates, the CI scripts, coverage.</span></a></li>
<li><a href="deployment.html"><span class="card-title">Deployment</span><span class="card-note">One binary, one artifact, strict mode; what is not there yet.</span></a></li>
<li><a href="issues.html"><span class="card-title">Issue tracker</span><span class="card-note">Every issue and pull request with blockers, branches and status, generated from GitHub.</span></a></li>
<li><a href="decisions.html"><span class="card-title">Decisions</span><span class="card-note">The ADRs, the owner's decisions, and the conclusions this site had to retract.</span></a></li>
<li><a href="ref-requirements.html"><span class="card-title">Requirements</span><span class="card-note">All 229, generated from the SRS.</span></a></li>
</ul>

## Reading order

Start with the **roadmap** and its measure, **progress**, then **design** for the three representations and the rules the
compiler enforces, then the **architecture diagram** and the **design diagrams**. **Features** and **supported
models** say what each release delivers and what exists today. **Compiler**
takes the frontend, the graph compiler and the kernel compiler in turn; **Runtime** covers
the executor, Sluice, the artifact cache and the planner. **Hardware** lists the
targets and the devices. **Development** has the engineering rules, the build
and the deployment story. **Trackers** hold the issues, the open questions and
the decisions. **Reference** is generated from the tree: requirements,
constants, error codes and crates.
