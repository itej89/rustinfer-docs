---
title: Features
section: Overview
order: 5
summary: Every feature of the engine by component with its release tag and its status at `cf19e53d` (2026-11-26, Release 1 complete), and the feature combination matrix the tree refuses unlisted pairs against.
---

# Features

Read from the SRS by component and from `docs/feature-matrix.md` at commit
`082df51`; every status re-read at `cf19e53d` (SRS v0.5.22, 2026-11-26), the
day the owner declared Release 1 complete with every R1 issue of Epic #1
closed. **done** means the issue that carries the row is closed with its
pull request merged; the requirement state after it is the one the test tags
give on the [requirements](ref-requirements.html) page (*implemented*, or
*partial* while any test is tagged `Groundwork for`), and a row is
<span class="state-part">in part</span> where the tags say partial or
nothing tags the requirement. **Planned R*n*, #N** means a requirement and
an issue in that release's milestone exist (Release 2: Epic #255); **Not
started** means only the requirement exists.

## By component

| component | feature | requirement | release | status |
|---|---|---|---|---|
| CLI | six subcommands, exit codes, one structured error line | RI-CLI-001 | R1 | <span class="state-ok">done</span> — `build` and `inspect` (#11, PR #73), `run` (#14, PR #119), `tune` (#9, PR #68); `bench` and `serve` answer `not_implemented` until R2 and R3; RI-CLI-001 implemented; `profile` and `compare-logits` added (PRs #168, #180) |
| CLI | path validation before any work | RI-CLI-012 | R1 | <span class="state-ok">done</span> — implemented |
| CLI | version manifest at start; `key=value` logs with ISO-8601, level, component | RI-CLI-010, -011 | R1 | <span class="state-ok">done</span> — both implemented; the HIP and HSA environment and the device in the manifest (#95, PR #115) |
| CLI | `--require-prebuilt` refusal | RI-CLI-004 | R1 | <span class="state-part">in part</span> — `run` and `serve` refuse a model directory; RI-CLI-004 partial by the tags (the `strict_artifact` server key is R3) |
| CLI | `build`, `inspect` | RI-CLI-002, -005 | R1 | <span class="state-part">in part</span> — #11 closed (PR #73, 2026-11-19), `--precision mxfp4` and `--activations` (#36, PR #76); both partial by the tags |
| CLI | `run` with token ids, teacher forcing, logits out; `compare-logits` | RI-CLI-006, -013 | R1 | <span class="state-part">in part</span> — #14 closed (PR #119), forcing and logits (#176, PR #180); RI-CLI-013 implemented, RI-CLI-006 partial (`--prompt` text is R2, #232) |
| CLI | `tune`, on several devices | RI-CLI-007 | R1 | <span class="state-part">in part</span> — #9 closed (PR #68), `--devices` (#123, PR #125); RI-CLI-007 partial by the tags |
| CLI | build on first load into the cache | RI-CLI-003 | R1 | <span class="state-ok">done</span> — PR #73; implemented |
| CLI | `bench` with TTFT, TPOT, ITL percentiles | RI-CLI-008 | R2 | Planned R2, #244 (PR #283 in review) |
| CLI | `serve` with YAML config and `--set` | RI-CLI-009 | R3 | Not started |
| Frontend | LLaMA family (`llama`, `mistral`, `qwen2`, `qwen3`) from HF | RI-FE-001 to -004 | R1 | <span class="state-ok">done</span> — GitHub PR #24 merged 2026-11-12; per-tensor dtypes since PR #33; Qwen3 QK norm since PR #42 (#26); RI-FE-001 to -004 implemented; `llama3` RoPE scaling refused until #31 (R2, PR #291 in review) ([frontend](frontend.html)) |
| Frontend | Model IR JSON input, FP8 pre-quantized import | RI-FE-006, -008 | R2 | Planned R2, #227 and #231 |
| Frontend | MXFP4 dense checkpoints from AMD Quark and compressed-tensors | RI-FE-006 | R1 | <span class="state-part">in part</span> — GitHub PR #49 (8c7d47e, #35 closed 2026-11-14) imports them with their scales and KV scales; moved to R1 by SRS v0.4 (ADR-010); decompressed to bf16 at load where no kernel decompresses them (#36, PR #271); RI-FE-006 partial by the tags |
| Frontend | MoE and MLA families, AWQ, GPTQ, gpt-oss MXFP4, LoRA adapters | RI-FE-005 to -007 | R3 | Not started |
| Model IR | typed SSA graph, profile-bounded dims, R1 dtypes, operator set, slots, validation, canonical JSON, own version, named functions, KV groups, encodings | RI-MIR-001 to -012 | R1 | <span class="state-part">in part</span> — PR #19 merged 2026-11-12 and its amendments since; 7 implemented, 5 partial (RI-MIR-004, -009 to -012) |
| Graph compiler | logged pass pipeline, shape inference, fusion against the catalog, bf16, fp8 and MXFP4 precision, kernel selection, arena planning, Plan, layouts, determinism, matrix refusal, graph segments | RI-GC-001 to -009, -014, -015 | R1 | <span class="state-part">in part</span> — #10 closed (PR #75, 2026-11-19), split-K Plan entries (PRs #190, #211); 7 implemented, 4 partial (RI-GC-004, -005, -008, -015) |
| Graph compiler | tensor parallel sharding, mixed iteration sub-plan | RI-GC-010, -007 | R2 | Planned R2, #251 and #233 (PR #292 in review) |
| Graph compiler | expert parallel, LoRA points, speculative verification sub-plan | RI-GC-011 to -013 | R3, R4 | Not started |
| Kernel compiler | Rust generators, tile-level MLIR dialect, in-process LLVM and `lld`, determinism | RI-KC-001, -002, -008, -011 | R1 | <span class="state-part">in part</span> — the `kir` dialect and MLIR link (PR #25), the generator framework and generators (#9, PRs #63, #67 and #74); all four partial by the tags |
| Kernel compiler | AMD lowering with MFMA, LDS, bounds-checked loads | RI-KC-003 | R1 | <span class="state-part">in part</span> — #8 closed (PR #44), MXFP4 on AMD (#38, PR #118); RI-KC-003 partial by the tags |
| Kernel compiler | R1 generator set, autotuner, CPU validation, validated-hardware records | RI-KC-005 to -007, -013 | R1 | <span class="state-part">in part</span> — #9 closed 2026-11-26 (PRs #63, #67, #74, #68; tuner search ADR-014); all four partial by the tags |
| Kernel compiler | optimisation passes, capability model, the AMD hardware features of SRS v0.5 | RI-KC-014 to -030 | R1 | <span class="state-part">in part</span> — #64 (PR #77) and its follow-ups closed; of the R1 rows, 5 implemented (RI-KC-014, -018, -021, -025, -030), RI-KC-022 and -023 untagged, the rest partial |
| Kernel compiler | SPIR-V lowering, elementwise fuser, resource reports | RI-KC-004, -010, -012 | R2 | Planned R2, #228, #222 and #223 (PR #286 in review) |
| Kernel compiler | own collectives as tuned generators | RI-KC-031 (a) to (d) | R2 | Planned R2, #185 |
| Kernel compiler | RISC-V vector lowering; MoE, MLA, LoRA, verification generators; GEMM-epilogue and compressed collective transfers | RI-KC-004, -005, -031 (e), (f) | R3 | Not started |
| Kernel compiler | RISC-V mesh lowering | RI-KC-004 | R4 | Not started; the assembly generator (RI-KC-009) was withdrawn by SRS v0.4.11 (ADR-011) |
| Planner | topology model, reserved artifact sections, placement v2 checked at load | RI-PLN-001, -003, -005 | R1 | <span class="state-ok">done</span> — GitHub PR #20 merged 2026-11-12; placement v2 and `check_pinned` by PR #32; the ROCm device description (#92, PR #112); all three implemented ([planner](planner.html)) |
| Planner | discovery, placement over GPU, host, DRAM, NVMe, RDMA; cached and pinnable | RI-PLN-002 to -004 | R2 | Planned R2, #249 and #250 |
| Planner | CXL tier, expert placement | RI-PLN-003 | R3 | Not started |
| Planner | DPU-resident serving functions | RI-PLN-006 | R4 | Not started |
| Artifact | header, sections, verifying reader, atomic writer, alignment, versions, metadata | RI-ART-001 to -006, -008 | R1 | <span class="state-part">in part</span> — Codeberg PR #21 merged 2026-11-12; written by `build` since PR #73; implemented but RI-ART-005 (partial) |
| Artifact | one artifact per rank | RI-ART-007 | R2 | Planned R2, #251 |
| Artifact | per-tensor digest in the manifest, per-section versions | RI-ART-005, -014 | R1 | <span class="state-part">in part</span> — `--hash-weights` records the digest (PR #73); RI-ART-014 implemented, RI-ART-005 partial ([artifact](artifact.html)) |
| Sluice | weight streaming from the manifest: byte-range reads, bounded staging, device-side transforms, overlap, verification, pinned staging | RI-WST-001 to -006 | R1 | <span class="state-part">in part</span> — GitHub PR #23 merged 2026-11-12; pinned staging with asynchronous uploads (#94, PR #113); 4 implemented, RI-WST-003 and -005 partial ([Sluice](sluice.html)) |
| Targets | architecture strings, the `Target` trait, CPU reference operators, one-crate backends, stub targets that fail with `catalog empty` | RI-TGT-001 to -004, RI-RV-001, -002 | R1 | <span class="state-part">in part</span> — GitHub PR #21 merged 2026-11-12; RI-TGT-001 to -003 and RI-RV-001 implemented, RI-TGT-004 and RI-RV-002 partial |
| Targets | graph capture and replay of the prefill and decode buckets | RI-TGT-005 | R1 | <span class="state-part">in part</span> — HIP graph replay of each bucket (PRs #174, #177), graphs match eager (#178); partial by the tags |
| Targets | CPU collectives | RI-TGT-003 | R2 | Planned R2, #221 |
| ROCm | HIP binding, typed errors, `gcnArchName` check, module loading with resource checks, `unsafe` confined to `ffi` | RI-ROC-001 to -005 | R1 | <span class="state-part">in part</span> — #12 closed (PR #58, 2026-11-14); RI-ROC-001 to -004 implemented, RI-ROC-005 untagged |
| ROCm | own collectives: all-reduce, reduce-scatter and all-gather generated through the Kernel IR over xGMI peer memory, graph-capturable; RCCL and NCCL never loaded and no fallback (ADR-015) | RI-ROC-006, -013 | R2 | Planned R2, #185 and #100 |
| ROCm | every sub-plan captured into HIP graphs per bucket | RI-ROC-007 | R2 | Planned R2, #233 |
| Executor | load once, static execution, `enqueue` and `await_responses`, core `Request`, failure isolation, one stream per iteration, teacher forcing | RI-RT-001 to -004, -006, -008, -010, -011 | R1 | <span class="state-part">in part</span> — #13 closed (PRs #72, #116); RI-RT-004, -006, -008, -011 implemented, RI-RT-001 to -003 and -010 partial |
| Executor | streaming, cancel, stats, one process per rank | RI-RT-003, -005, -007, -009 | R2 | Planned R2, #238, #239 and #252 |
| Scheduler | static batch | RI-SCH-003 | R1 | <span class="state-part">in part</span> — PR #72; partial by the tags |
| Scheduler | in-flight batching, decode before prefill, `max_utilization` default, chunked prefill, overlap scheduler, pause and resume, iteration stats, uniform token-level state | RI-SCH-001 to -006, -009, -010 | R2 | Planned R2, #234 to #236 (PRs #281 and #282 in review) |
| Scheduler | priorities and deadlines, LoRA batching | RI-SCH-007, -008 | R3 | Not started |
| KV cache | fixed-size block pool, O(1) LRU free list, admission refusal above `max_seq_len` | RI-KVC-001, -002, -004 | R1 | <span class="state-part">in part</span> — PR #72; RI-KVC-002 and -004 implemented, RI-KVC-001 partial |
| KV cache | bf16, fp8 (per-tensor scale) and MXFP4 storage selected by `--kv-dtype` | RI-KVC-008, RI-CLI-002 | R1 | <span class="state-part">in part</span> — #37 closed (PR #48 on the CPU reference), the GPU kernels (#38, PRs #118, #215); all three KV dtypes pass on gfx950 (#120); RI-KVC-008 partial by the tags |
| KV cache | memory fraction, radix-tree prefix reuse on by default, INT8 and per-block fp8 storage, sliding windows | RI-KVC-003, -005, -008, -009 | R2 | Planned R2, #237, #226 and #224 (RI-KVC-003 already partial by the tags) |
| KV cache | prioritised eviction, offload to DRAM and NVMe | RI-KVC-006, -007 | R3 | Not started |
| KV cache | offload to CXL and remote tiers | RI-KVC-007 | R4 | Not started |
| Sampling | greedy, temperature, top-k, top-p on device in one launch | RI-SMP-001 | R1 | <span class="state-part">in part</span> — PR #72, the sampler generator (PRs #156, #196); partial by the tags |
| Sampling | min-p, top-p decay, seeds, penalties, stop and bad words, logprobs, host post-processor, reproducibility | RI-SMP-001 to -004, -007 | R2 | Planned R2, #241 to #243 |
| Sampling | beam search, guided decoding | RI-SMP-005, -006 | R3 | Not started |
| Speculative decoding | draft/target, MTP, acceptance metrics, matrix refusals | RI-SPD-001 to -004 | R3 | Not started |
| Speculative decoding | EAGLE-3 linear and dynamic tree | RI-SPD-005 | R4 | Not started |
| LoRA | run-time adapters with host and device caches, waits and refusals | RI-LORA-001 to -003 | R3 | Not started |
| Distributed | tensor parallel on one node, shared build id check | RI-DIST-001, -004 | R2 | Planned R2, #251 and #252 |
| Distributed | expert parallel, attention data parallel | RI-DIST-002, -003 | R4 | Not started |
| Distributed | pipeline and context parallel, multi-node, Helios scale-up, disaggregated prefill and decode | RI-DIST-005, -006 | R4 | Not started |
| Server | OpenAI-compatible endpoints, health and metrics, chat templates, request ids, limits, profiling toggles | RI-SRV-001 to -006 | R3 | Not started |
| Observability | `docs/observability.md` tier assessment and signal inventory | RI-OBS-004 | R1 | <span class="state-part">in part</span> — the file is on `main`, the R1 log events by component and stage added by PR #133; no test tags RI-OBS-004 |
| Observability | the profiler and the tuner's profile | RI-OBS-007, -008 | R1 | <span class="state-part">in part</span> — PRs #137, #168, #173, #179, #182; RI-OBS-008 implemented, RI-OBS-007 partial; #166 open ([profiler](profiler.html)) |
| Observability | Prometheus metrics, request logs, bench datasets | RI-OBS-001 to -003 | R2 | Planned R2, #240 and #244 |
| Security | canonical paths, only the HIP runtime loaded, bounded artifact reader, bounded file parsing, input hashes, matrix refusal | RI-SEC-001 to -005 | R1 | <span class="state-part">in part</span> — RI-SEC-002 and -003 implemented, RI-SEC-001 partial, RI-SEC-004 and -005 untagged |
| Security | time budgets for grammars and post-processors | RI-SEC-006 | R3 | Not started |
| Concurrency | single-threaded compiler, one device context per rank, sequential autotuner | RI-CON-001, -002, -005 | R1 | <span class="state-part">in part</span> — the executor runs on its own thread (PR #72); no test tags the three |
| Concurrency | overlap channel, async server with backpressure | RI-CON-003, -004 | R2, R3 | Planned R2 for RI-CON-003 (#236); RI-CON-004 not started |

## The feature combination matrix

`docs/feature-matrix.md` is kept from the first release (RI-NFR-015). Its
rule, from the file: a combination not marked **S** is refused at build or at
admission, never attempted (RI-SEC-005, RI-GC-014). **U** is unsupported by
design, **T** untested, and **–** not yet implemented in any release. A cell
moves from `–` to `S` only with a test that exercises the pair.

At `cf19e53d` (the file last updated 2026-11-26) the **S** cells are static
batch with itself, with FP8 KV and with MXFP4 KV, each KV dtype with
itself, and HIP graph with static batch, with each of those KV dtypes and
with itself: the R1 rows, tested through the executor and the command on
`cpu` and on gfx950 hardware by the margin-aware acceptance (#120), with
graphs and eager launches giving the same tokens (#178). FP8 KV and MXFP4
KV are two values of one `--kv-dtype` and are **U** together. Every other
pair is `–`, except the decisions carried from the TensorRT-LLM inventory:

| pair | marking | reason recorded |
|---|---|---|
| in-flight batching, chunked prefill × static batch | U | the policies exclude each other |
| tree speculation × sliding window | U | carried from the inventory; also refused with MLA (RI-SPD-004) |
| beam search × sliding window | U | carried from the inventory (RI-KVC-009) |
| speculation × pipeline parallelism | U | not a column until R4 (RI-SPD-004) |
| LoRA × TP, LoRA × EP, speculation × LoRA | T | combinations to be tested, not assumed |
| FP8 KV × MXFP4 KV | U | two values of one `--kv-dtype` (RI-KVC-008, ADR-010) |

The columns are static batch, IFB, chunked prefill, prefix reuse, FP8 KV,
MXFP4 KV, sliding window, TP, EP, LoRA, linear speculation, tree
speculation, guided decoding, beam search, overlap scheduler, HIP graph,
FP8 attention (RI-KC-027 (a), R2) and GPU partitions (RI-PLN-007, R3). The lower triangle is
authoritative; the graph compiler refuses an unlisted pair naming it
(RI-GC-014, implemented by the tags). PR #290, in review, adds HIP graph
replay with static batch to the compiler's own matrix.
