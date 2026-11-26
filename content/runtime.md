---
title: Runtime and serving
section: Runtime
order: 1
summary: The executor, scheduler, KV cache and sampler as the SRS specifies them, the high-concurrency serving workload they are tuned for, and the line between Release 1's static batch and the serving features of Release 2 and 3.
---

# Runtime and serving

Read from SRS §3.2.11 to §3.2.19 and §3.2.21, `docs/observability.md`, and
the state, sequence and concurrency diagrams, and `crates/rustinfer-target/`
and `crates/rustinfer-planner/` at commit `f039b4d`; the executor re-read
from `crates/rustinfer-runtime/` at `cf19e53d` (2026-11-26). The R1 executor
is in the code: PR #72 (#13, 2026-11-15) added the `Engine` and `Executor`
with static batches, the KV block pool and the sampler; PR #116 binds every
launch from the Plan's ABI arguments; PR #119 (#14, 2026-11-19) wires `run`
through it end to end; PR #174 replays each bucket's launches as captured HIP
graphs on ROCm and PR #177 makes a decode step one graph launch and its
readback; PR #180 (#176) adds teacher forcing and logits capture for the
margin-aware R1 acceptance (#120), which passes its four sets on gfx950.
Issues #13 and #14 closed on 2026-11-26. No server exists (R3); requests
come from `run`. By the test tags, of the R1 executor requirements four are
implemented and four partial; the R1 scheduler, KV-cache and sampler
requirements are below ([requirements](ref-requirements.html)).

## The first-class workload

SRS §2.5: the first-class workload is high-concurrency API serving, and
defaults and the first benchmark follow it. Concretely, from R2 the default
scheduler policy is `max_utilization` with chunked prefill on (RI-SCH-003),
prefix reuse is on by default (RI-KVC-005), the overlap scheduler is on by
default (RI-SCH-005), and the acceptance benchmark is Llama-3-8B in FP8 at
batch 64 with 1k input and 1k output tokens on gfx950 against vLLM with the
AITER backend (RI-NFR-003).

## The executor

The executor loads an artifact, verifies the target, runs the planner,
allocates the arena, the KV pool and the per-sequence state once, and has
[Sluice](sluice.html) stream every weight the rank needs into device memory in
its target layout, all before the first request; no device allocation happens on the
request path (RI-RT-001). Each iteration executes the Plan's launches in
order with no kernel selection, shape inference or allocation (RI-RT-002).
RI-NFR-001 makes that testable: zero heap allocations on the decode path
after warm-up, verified by an allocation-counting test on the CPU target.
Two of the instruments exist in the code: the `Device` trait counts stream
synchronisations, event synchronisations and readbacks (`SyncCounters`) so a
test can prove a decode path performs no host synchronisation (RI-RT-010,
partial by its tags), and `capture` and `replay` take a sub-plan keyed by a
batch bucket as graph segments split at the host-synchronising launches
(RI-TGT-005, RI-GC-015), eager on the CPU reference and HIP graphs on ROCm
since PR #174. RI-NFR-001 is partial by its tags. The planner call is `rustinfer_planner::place`,
which validates the document, the profile and the topology, fills every
placement and device slot and refuses a document with one left empty.

| API verb | release |
|---|---|
| `enqueue(Request) -> RequestId`, `await_responses(timeout)` | R1: in the code (`Executor` and `Engine`, PR #72) |
| `cancel(RequestId)`, `iteration_stats()`, `request_stats()`, streaming responses | R2: #238, #239 |

A `Request` carries prompt tokens, `SamplingConfig`, `max_new_tokens` and,
for teacher forcing, `forced_tokens` (RI-RT-011) in R1;
`OutputConfig` (logprobs, logits, streaming), stop and bad words in R2; LoRA
id, guided-decoding spec, priority and deadline in R3 (RI-RT-004). A launch
failure aborts its batch naming the Plan entry and kernel id, marks those
requests failed, frees their KV blocks, and leaves the executor serving the
next iteration (RI-RT-006). One iteration runs per device stream and an
activation arena is never shared between concurrent iterations (RI-RT-008).

The concurrency rules are RI-CON-002 and the concurrency diagram: one device
context per rank, submissions from many threads through one bounded queue,
device buffers touched only by the executor thread. In R1 an `Executor` runs
its engine on one thread of its own, and `enqueue` and `await_responses` may
be called from any thread (RI-RT-003); the diagram records the R2 design so
the R1 types are shaped for it.

## The scheduler

R1 has one policy, `static_batch`, in the code since PR #72: a batch is
admitted when none runs, its requests prefilled one by one and then decoded
together, padded to their bucket (RI-SCH-003, partial by its tags). The R2
scheduler is #234 to #236 in Epic #255; PRs #281 and #282 (the token-level
core and in-flight batching) were in review on 2026-11-26. R2 brings in-flight batching with
prefill requests first in a padding-free iteration (RI-SCH-001), decode
tokens scheduled before prefill tokens within `max_batch_size` and
`max_num_tokens` (RI-SCH-002), chunked prefill in KV-block-aligned chunks
(RI-SCH-004), the overlap scheduler running the host work of iteration *n*
during the device work of *n+1* (RI-SCH-005), pause and resume of the
lowest-priority most-recent decode request under KV pressure (RI-SCH-006),
iteration statistics (RI-SCH-009), and one uniform token-level state for
every phase rather than queues per phase (RI-SCH-010, vLLM V1's lesson). R3
adds priorities and deadlines (RI-SCH-007) and LoRA batching (RI-SCH-008).

The request lifecycle the state diagram draws: Queued → Prefill (chunk by
chunk) → Decode ⇄ Paused → Finished, with Cancelled reachable from the first
three and Failed from Prefill and Decode.

## The KV cache

A pool of fixed-size token blocks, power of two, default 32 and recorded in
the Plan, with a block table per sequence (RI-KVC-001). Allocation and
release are O(1) from one pre-allocated pool with an LRU free list and no
per-block heap allocation at run time (RI-KVC-002). A sequence longer than
the profile's `max_seq_len` is refused at admission (RI-KVC-004). Those
three are R1 and in the code since PR #72 (`BlockPool`); by the tags
RI-KVC-002 and -004 are implemented and RI-KVC-001 is partial. The R1 KV
dtypes bf16, fp8 with a per-tensor scale and MXFP4 (RI-KVC-008, `--kv-dtype`)
run on the CPU reference (PR #48) and on gfx950, where fp8 KV and MXFP4 KV
are two of the four R1 acceptance sets of #120 (MXFP4 KV by PRs #118 and
#215); RI-KVC-008 is partial by its tags, its int8 and
per-block fp8 part being R2 (#226). R2 sizes the pool as the smaller of `free_gpu_memory_fraction`
(default 0.9) and an explicit `max_tokens` after weights and arena
(RI-KVC-003), indexes filled blocks in a radix tree by prefix with reuse on
by default and hits and misses counted (RI-KVC-005), stores FP8 and INT8
with per-block scales where the attention kernels read them (RI-KVC-008), and
supports per-layer windows with a circular buffer, refusing beam search with
them (RI-KVC-009). R3 adds prioritised LRU eviction with priority 0 to 100,
default 35, and retention windows, where only unreferenced leaf blocks are
evictable (RI-KVC-006), and offload of evicted blocks to DRAM and NVMe under
the planner's policy (RI-KVC-007); CXL and remote tiers are R4.

## The sampler

Greedy, temperature, top-k and top-p run per request on device for the whole
batch in one launch in R1, the Plan's one `sample` launch per iteration with
its per-row parameters bound from the slot table (PR #72; the sampler
generator reworked by PR #156, its barrier fixed by PR #196); min-p, top-p decay
and seeds follow in R2 (RI-SMP-001, partial by its tags; #241). R2 also brings repetition, presence and frequency penalties,
`no_repeat_ngram_size`, embedding bias, min and max tokens, stop and bad
words (RI-SMP-002), logprobs from the same logits the sample was drawn from
(RI-SMP-003), a caller-supplied host post-processor (RI-SMP-004) and
reproducibility for the same seed, request, artifact and target
(RI-SMP-007). Beam search (RI-SMP-005) and guided decoding from a JSON
schema, regex or grammar with masks applied on device each step (RI-SMP-006)
are R3; the grammar backend is open issue OI-006.

## Speculation, LoRA, distribution, the server

All R2 or later and all Not started at `cf19e53d`. Draft/target speculation with rejection
sampling and MTP for DeepSeek and Qwen MoE families, with acceptance metrics
and the matrix refusals (RI-SPD-001 to -004); EAGLE-3 in R4. Run-time LoRA
adapters with host and device caches, `max_loras` in flight, a request that
waits for its adapter or fails and never runs without it (RI-LORA-001 to
-003). Tensor parallelism on one node with one process per rank and a shared
build id check in R2 (RI-DIST-001, -004), over rustinfer's own collectives
with no RCCL or NCCL (RI-ROC-006, ADR-015; #185, #251, #252); expert and
attention data parallelism in R4 (RI-DIST-002, -003, SRS v0.5.22); pipeline, context, multi-node over Ultra Ethernet, Helios
scale-up and disaggregated prefill and decode designed for and implemented
in R4 (RI-DIST-005). The server (RI-SRV-001 to -006) implements the OpenAI
chat-completions and completions shapes with SSE, `/v1/models`, `/health`
answering 200 only when a request can be admitted, `/version`, `/metrics`,
`/prometheus/metrics`, chat templates, a UUID v4 request id at every
boundary, size limits, 400 on malformed JSON, 429 or 503 under overload, no
stack traces, and profiling toggles.

## Observability

`docs/observability.md` holds the tier assessment SWG-001 §15.1 asks for and
a signal inventory, and since PR #133 the R1 log events by component and
stage (RI-OBS-004). Structured logging is R1 and on `main` since the
scaffold. The profiler (RI-OBS-007, ADR-012) is R1 and has its own
[page](profiler.html).
Metrics are R2 (RI-OBS-001): `rustinfer_requests_total{status}`,
`rustinfer_iteration_duration_seconds`, `rustinfer_ttft_seconds`,
`rustinfer_tpot_seconds`, `rustinfer_tokens_total{phase}`,
`rustinfer_kv_blocks{state}`, `rustinfer_kv_reuse_total{result}`,
`rustinfer_errors_total{error_type}`, with no high-cardinality labels and
never a prompt. Health checks and `request_id` propagation are R3; OTLP
export is not before multi-node. Every request is logged at admission and
completion with id, lengths, finish reason and latency, never with text
(RI-OBS-002).
