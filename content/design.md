---
title: Design
section: Design
order: 1
summary: The three representations, the twenty-three crates and the direction their dependencies may point, the targets, the runtime that serves every shape of run, and the foundations every crate shares; the error contract, the log line, settings and constants.
---

# Design

Read from ADR-001, ADR-003, ADR-005, ADR-013, ADR-022, ADR-024, ADR-027, SRS §2, `docs/uml/component-diagram.md`,
the workspace `Cargo.toml`, the manifest of every crate under `crates/`, and the sources of `rustinfer-core`, `rustinfer-mir`,
`rustinfer-target`, `rustinfer-planner`, `rustinfer-runtime` and `rustinfer-cli/src/targets.rs` at commit `01c4ebe`. The system as a whole is drawn on the [architecture diagram](architecture-diagram.html), in the C4 model from its context down to its code, with the layer stack, the standards, the build-tune-serve sequence and the deployment; the tree's own UML diagrams are on [design diagrams](design-diagrams.html).

## Three representations

ADR-005 fixes three representations and says there is no other interface
between a model file and machine code.

| representation | what it is | who produces it | who consumes it | carried in the artifact as |
|---|---|---|---|---|
| **Model IR** | a typed SSA graph: each node applies one operator to named input tensors and defines named outputs; shapes mix static integers with the four named dynamic dimensions `batch`, `num_tokens`, `seq_len`, `beam`, bounded by a profile; every tensor has a placement slot and every node a device slot. In the code as `rustinfer-mir` (below) | the frontend | the graph compiler, the planner, every target | canonical JSON (sorted keys, compact, exact integers), versioned on its own (RI-MIR-007, -008) |
| **Kernel IR** | a tile-level MLIR dialect with explicit layouts: tiles, memory spaces (global, shared, register), barriers, a matrix-multiply op, masked loads and stores, reductions, structured control flow; thread identity does not appear | Rust generator functions, through a builder | the kernel compiler's lowerings | not carried; the lowered binaries are, in the `kernels` section |
| **Plan** | the static schedule: an ordered list of launches with kernel id, argument bindings, shape expressions over the dynamic dimensions, and a sub-plan per function and bucket: prefill, decode, a mixed iteration and the named functions of the multimodal and generation models. The launch itself, `Launch` in `rustinfer-target` (kernel id, operator, operand ranges with dtype and shape, a host-sync mark), is the target's; the schedule is the graph compiler's (`rustinfer-compiler`) | the graph compiler | the executor, verbatim | the `plan` section |

The SRS's §2.1 names the model: Core ML's MIL as the one graph contract, MLX's
fixed catalog of kernels plus a small fuser, Metal's AIR as portable IR
finalised on the device, Core ML's scheduler as the planner across units. The
rationale for a tile IR rather than a thread IR is RI-KC-002's: a tile IR
retargets to SIMT, vector and mesh devices; a thread IR does not.

## The Model IR in the code

Read from `crates/rustinfer-mir/src/` and `docs/api/model-ir.md` at `01c4ebe`. The crate's public API is
the `pub use` list of `lib.rs`: `Document`, `Function`, `KvGroup`, `Node`,
`Op` with its attribute structs, `OpKind` and the registry types, `Tensor`,
`DType`, `Shape`, `Dim`, `DynamicDim`, `Profile`, `Encoding`,
`PlacementSlot`, `Location`, `ShardSpec`, `MemoryTier`, `DeviceSlot`, `Limits` and `Error`.

**The document.** `Document` holds `ir_version`, one weight set, the
functions by name and the KV groups by name. A weight is a `Tensor`
descriptor and nothing more: name, dtype, shape, an `encoding` present
exactly when the dtype carries one (fp8, the block-scaled MX and int4 forms; RI-MIR-011), and a `PlacementSlot` whose
`location` is empty until the planner fills it with a device index, a
memory-tier index the device can use and an optional shard spec (RI-MIR-005,
ADR-009). The document never holds a weight byte; the bytes are the
weight manifest's and Sluice's business ([artifact](artifact.html),
[Sluice](sluice.html)). The dtypes are `bf16`, `fp16`, `fp32`, the fp8 formats
`e4m3`, `e4m3fnuz` and `e5m2`, the block-scaled `fp4x2` and `ue8m0`, `int4x2`,
`int8`, `int32`, `int64` and `bool`; the encodings are `linear`, `mx` and
`lookup_table`.

**Functions.** `prefill`, `decode` and `mixed` (the ragged iteration the
continuous-batching scheduler runs), plus the named functions of the
multimodal and generation models (`encoder`, `condition`, `denoise`, the VAE
and codec decoders, `vocoder`, `media_prefill`, `mtp_mixed`), at most eight per
document; `draft` and `adapter` stay reserved and are refused as a later
release, any other name as unknown. A `Function` is
its input tensors, its output names and its nodes in definition-before-use
order: a node reads only weights, function inputs and the outputs of earlier
nodes, a cycle is refused naming the first node on it, and an acyclic but
mis-ordered list is refused as `use_before_definition`. Every node carries
an `Op` and a `DeviceSlot`, empty until the planner fills it.

**KV groups.** A `KvGroup` is `kind`, `dtype`, `num_kv_heads`, `head_dim`, an
optional `window` and an optional `encoding`, at most eight per document. The
kinds are `paged` (token blocks through a block table, full attention or a
sliding window) and `latent` (MLA's latent cache, and the DSA indexer's keys);
the recurrent state of the linear-attention layers is a separate state pool
of the runtime. Every attention and KV-write node names its group in
`attrs.kv_group`; a missing or unknown name is refused naming the node.

**Operators.** The operators are one static registry in `registry.rs`, an
`OperatorSpec` of release, arity and dtype rules per operator, 62 of them,
kept in `OpKind::ALL` order by a unit test: the 17 dense and attention operators
of the first release, mixed attention, speculative `verify` and `advance_spec` and the
`collective` of the second (4), and the MoE, MLA, linear-attention, vision, audio, diffusion
and adapter operators of the third (41). One `operators!` list generates `Op`,
`OpKind`, `COUNT` and `ALL`, the two enums are not `#[non_exhaustive]` so a
new operator fails to compile until every match handles it, and the registry
has an `implicit_operands` column naming the operands a launcher adds beyond
the node's arity (the KV cache pools of the paged operators);
`docs/api/model-ir.md` "Adding an operator" lists every place. An operator of
a release later than the one the build accepts is refused with
`error=unsupported` naming the node, the operator and the release, unless the
registry marks it available.

**The validator.** `Document::validate` refuses the first fault it meets,
and the error names the function, the node and the field: a cycle, an
undefined input, use before definition, a duplicate definition, an arity or
dtype-rule breach, a non-finite attribute, a missing or unknown KV group, an
encoding fault, or a later-release operator or feature (RI-MIR-006). Every
`Error` maps to the code `invalid` or `unsupported` under `component=mir`,
following the [error contract](#the-error-contract).

**Canonical JSON.** `to_json` validates first, then writes sorted keys,
compact, exact integers, shortest round-trip reals, and empty slots and
absent encodings as explicit `null`. `from_json(to_json(d)) == d` and
`to_json(from_json(text)) == text` for any text the writer produced, under
`ir_version` 2 since PR #32; the reader also accepts a version 1 document
whose slots are all empty, reads it as version 2, and refuses a filled
version 1 slot as `FilledLegacySlot` because it must be re-planned
(RI-MIR-007, -008). The
schema is `docs/api/model-ir.md` in the tree and the format has its own
changelog line in `docs/api/CHANGELOG.md`.

**The bounded reader.** `from_json` caps the text length, parses, and then
reads in three phases: an untyped scan of the version, the counts and every
name (operator, dtype, dimension, encoding, KV group) that refuses naming
the node or tensor; typed construction that refuses a missing, unknown or
mistyped field as `malformed`; then validation. The bounds are the
`MODEL_IR_MAX_*` constants in `rustinfer-core` ([constants](ref-constants.html)),
and every refusal is logged once at `error` as
`stage=read boundary=model_ir_json reason=...` (RI-SEC-003).

**What is not in it.** The `Profile` is a type of the crate but not part of
the document: the artifact carries it as its own section (ADR-002) and the
graph compiler resolves dimensions against it (RI-GC-002). The reserved
functions `draft` and `adapter` and any encoding or dtype the registry does not
name are refused naming the tensor.

## The crates and the direction of dependencies

One crate per box of the component diagram; the source tree mirrors the
diagram (SWG-001 §5.9.3) and Cargo refuses a cycle, so the direction is
enforced by the build, not by review. There are twenty-three crates in the
workspace, in nine bands computed from the `[dependencies]` tables: a crate
sits one band above the highest crate it depends on. The full table with sizes
and tests is generated on the [crates](ref-crates.html) page.

| band | crates | depends on |
|---|---|---|
| 8 | `rustinfer-cli` (the one binary: build, inspect, run, tune, bench, serve, profile, logs, catalog) | every crate of the engine; it names no communication or NIC crate, and reaches the storage crate only through `rustinfer-sluice` |
| 7 | `rustinfer-compiler` (graph compiler) | core, mir, artifact, target, kc |
| 6 | `rustinfer-kc` (kernel compiler, autotuner) | core, mir, target, kir, generators |
| 5 | `rustinfer-generators`; `rustinfer-runtime` | generators: core, mir, kir; runtime: core, mir, artifact, planner, sluice, target |
| 4 | `rustinfer-frontend`; `rustinfer-kir`; `rustinfer-sluice`; `rustinfer-target-rocm`, `-riscv-vector`, `-riscv-mesh`, `-spirv-vulkan` | frontend: core, mir, artifact; kir: core, target; sluice: core, mir, artifact, storage, target; each backend: core, target (rocm also mir) |
| 3 | `rustinfer-artifact`; `rustinfer-planner`; `rustinfer-target`; `rustinfer-nic-ainic`, `-nic-mlx5` | artifact, planner, target: core, mir; the NIC providers: core, net |
| 2 | `rustinfer-mir`; `rustinfer-net`; `rustinfer-storage` | core |
| 1 | `rustinfer-core` | ringmap |
| 0 | `rustinfer-ringmap`; `rustinfer-xtask` | nothing in the workspace |

Four things in the table differ from what one might expect. The kernel IR sits
above the target traits because its host-side value model reuses the target's
numeric conversions and references, so the bit patterns agree (`kir` depends on
`target`, not the other way round). The runtime does not
depend on the kernel compiler, the frontend or any backend: it loads what the
artifact carries and reaches a device only through the `Target` trait, so the
binary is the one place that names them. The communication layer
(`rustinfer-net`) and the two NIC providers are not depended on by the runtime
or any backend yet: the collectives of the ROCm target run over peer memory,
and the transport contract, its simulated backends and the providers'
encoders are written and tested against it first (ADR-022). The storage crate
is reached by Sluice for direct checkpoint reads. `rustinfer-xtask` is the
repository's own tooling; no product crate depends on it, and it depends on no
workspace crate.

A backend crate implements `Target`; the three that are not ROCm are stubs
with an empty catalog and no device. The public API of a crate is the `pub use`
list in its `lib.rs`; everything else is crate-private. `missing_docs = deny`
makes every public item a documented decision.

## Targets in the code

Read from `crates/rustinfer-target/src/`, the four backend crates and
`crates/rustinfer-cli/src/targets.rs` at `01c4ebe`. ADR-003's one trait composed
of three capabilities is the `pub use` list of `lib.rs`:

| trait | what it carries | notes |
|---|---|---|
| `Target` | `architecture`, `configure`, `catalog`, `devices`, `device(index)`, `launcher(index)`, work-group limits, profiler hooks | `NoDevice` for an index the host does not have (RI-NFR-016); `configure` runs before any device opens |
| `Catalog` | `architecture`, `entries`, `select(node, query)`, compositions for fused kernels | device-free; `select` returns the cheapest entry matching operator, every operand's dtype and the encoding, layout and bucket among those whose `Validation` names this architecture (RI-GC-005, RI-KC-013); `CatalogEmpty` naming the target when there are no entries (RI-RV-002), `NoKernel` naming the query when nothing matches |
| `Device` | allocation, pinned staging and metadata buffers, mapped files, streams by class, events, copies in every direction, `synchronize`, `capture` and `replay` of a graph, event timing, the profiler, and the counters of host synchronisations and copies | every method takes `&self`, a backend serialises its own state; `wait` makes a stream wait on the device without the host; the host synchronisations are counted (`SyncCounters`) so a test can prove a path performs none (RI-RT-010); `capture` splits a sub-plan into graph segments at the host-synchronising launches, keyed by a batch bucket (RI-TGT-005, RI-GC-015) |
| `Launcher` | `load(binary)`, `unload`, `launch(launch, stream)`, and the prepared form: `prepare`, `launch_prepared`, `capture_prepared`, `replay_prepared`, `reserve_collectives` | executes one resolved `Launch` against bound buffers; refuses an unknown kernel, a mismatched operand, an unsupported dtype or a range outside a live buffer before any byte is read; a prepared launch is resolved once so the hot path makes one HIP call per launch |

All four are object-safe and `Send + Sync`, so the runtime holds
`Box<dyn Target>` (one indirect call per launch, ADR-003's price) and the
compiler `&dyn Catalog`, which is why `build` runs on any host. A
`KernelEntry` is a kernel id, the operator, its dtypes, a layout, shape rules,
a `KernelCost` (measured, or `Untuned`), an optional `Validation` record
(architecture, driver version, date) and tuned parameters; a `KernelBinary`
carries the bytes, their `BinaryFormat` and the Kernel IR beside them,
required and refused when empty (RI-ART-013). A `Launch` is the kernel id, the
operator, input and output `Operand`s (a buffer range with dtype and shape) and
a `HostSync` mark; `segments` splits a launch list at the marks.

A backend exposes one `TargetEntry` (its architecture strings and a
constructor) and the `Registry` resolves a target from an architecture string
only, validated at the boundary (non-empty, at most 64 bytes, `[A-Za-z0-9_-]`)
and never mapped from a product name (RI-TGT-001); the refusal is logged once
as `stage=resolve boundary=architecture_string`. The composition root is
`rustinfer-cli/src/targets.rs`, one line per backend crate, and a unit test
there asserts the registry lists exactly `cpu`, `gfx942`, `gfx950`,
`riscv-vector`, `riscv-mesh` and `spirv-vulkan`; adding a target is a new
crate and one line there, nothing in the compilers, planner or runtime
(RI-TGT-004). `build` and `tune` resolve `--target` before any component
runs.

**The CPU reference** `CpuTarget` registers `cpu`: a `reference` module of
plain functions over `f32` slices with `f32` accumulation, the correctness
oracle of every other target (RI-TGT-003, RI-KC-007). It covers the dense
operators and attention, the MX and low-precision forms, MLA and the DSA
indexer, the MoE and expert-exchange operators, linear attention, the vision,
audio and diffusion operators, the speculative-decoding operators, sampling,
and the collectives, which on `cpu` run over a socket group of processes. The
`numeric` module converts `bf16`, `fp16` and the fp8 formats, round to nearest
even and saturating. The catalog lists one `Untuned` native kernel per compute
operator, validated on `cpu`.

**The ROCm backend** `RocmTarget` registers `gfx942` and `gfx950` and
is the only backend with a device. The HIP runtime major version 7 is opened
with `dlopen` behind one FFI module, so nothing else calls the driver
(RI-ROC-001); the architecture comes from `gcnArchName`, and a code object's
resources are checked against the device before it loads. It owns the
prepared launches, the graph capture and replay of ADR-013, priority streams,
pinned staging, peer mappings between the GPUs of a node, the cross-process
collectives (generated kernels over peer memory, ordered by signal words; no
RCCL, ADR-015), a dispatch tracer and the rocprofiler hook. gfx950 has been run
on an MI350X; gfx942 has not been run on hardware yet. The three other
backends (`RiscvVectorTarget`, `RiscvMeshTarget`, `SpirvVulkanTarget`)
implement `Target` with an `EmptyCatalog` and no device, so a build for one
fails at kernel selection with `catalog empty` naming the target, which
RI-RV-002 keeps as the proof that the abstraction holds end to end.

## The runtime

Read from `crates/rustinfer-runtime/src/` and `docs/design/` at `01c4ebe`. One
`Engine` loads an artifact on a device of a `Target`, and one `Executor` runs it
on its own thread behind `enqueue`, `cancel`, `await_responses` and
`await_stream` (RI-RT-003); the CLI and the HTTP server are clients of that API.

- **Load.** The engine verifies the target, runs the planner, selects each function by name, loads its
  kernels, allocates the activation arena, the KV pool of every KV group and the device-resident slot table once,
  has Sluice stream the weights into device memory, resolves every launch of every bucket, and captures one HIP graph per
  bucket of every function. Capture is bounded by a budget past which the remaining buckets stay eager by name, and
  `--require-graphs` refuses the load naming the first bucket that is not captured. After load an iteration looks up its bucket and
  replays: no kernel selection, shape inference or allocation (RI-RT-002, RI-GC-015).
- **Scheduler.** A pure, deterministic library with no device and no threads, one token-level model for every phase:
  a request is its token counters, so a prefill, a decode, a chunk, a recompute after a pause and a verify row of
  speculation are the same thing counted differently. Decode tokens are claimed first, then the prefill of running
  requests, then resumes and admissions, each prefill a block-aligned chunk of what the token budget leaves;
  `max_prefill_tokens` caps the prompt tokens of one iteration without changing any captured shape. The policy is one of
  `static_batch`, `guaranteed_no_evict` and `max_utilization`; a paused request is recomputed, or with the tier manager
  swapped to a lower KV tier. The overlap scheduler plans iteration n+1 while n is on the device, so the inputs that depend on n's tokens never cross the host.
- **KV cache.** One fixed pool per KV group, an O(1) LRU block pool with reference counts, and a prefix cache of
  chain-hashed full blocks whose hits are token-verified. The tier manager (`tier/`) sits between the scheduler and the
  pool: a tier table that records where each block's valid copies live, a spill-and-restore state machine that keeps a
  block unreachable from any device table while it moves, a copy-engine trait with a fake and a simulated implementation,
  and `TieredPool`. The engine attaches a host tier only on the CPU target today: the device copy path (#1070), the NVMe tier and the remote tiers are designed in
  `docs/design/kv-tier-manager.md`, not built.
- **Parallel runs.** `--tp N` and `--ep N` start one process per rank, each with its own artifact (`<out>.rank<r>`). The ranks run in
  lockstep: for data-parallel attention every rank sends in one exchange what it wants to run next, and all derive the same
  agreement from the same bytes, so no rank can disagree on an iteration; a rank with nothing to run executes the iteration on padding rows so
  its collectives still happen. Tensor-parallel and expert-parallel plans exist for the DeepSeek-class MLA with MoE models
  and the dense families; expert parallelism with data-parallel attention is the layout of the eight-GPU target,
  and a flagged, count-driven expert exchange is designed, not built (`docs/collectives.md` section 14).
- **Two decode plans, one weight set.** The build can write the weights twice over one checkpoint, the expert-parallel layout whole and a
  tensor-parallel slice per rank (`--weight-layout resident`, weights named `<weight>@tp<N>`). The runtime switch between a
  `decode.tp` and a `decode.dp` plan at a drain point (#1026, #1027) is designed and not built.
- **Speculative decoding.** The MTP head lowers in the frontend (`lower_mtp`), the verify and advance-step generators exist, and
  `runtime::spec` holds the exact rejection-sampling rule, the committed-length and rollback rules, the survival estimates and
  `SpecController`, which picks the drafts per request by a marginal-cost rule. The engine does not drive the controller yet (#1043, #1047).
- **Sampling and the rest.** The sampler is the Plan's one `sample` launch per iteration, its per-row parameters bound from the slot table;
  guided decoding and beam search are libraries whose engine integration is still open (#854), and LoRA adapters, logprobs, the profiler and the statistics board live in the same crate.

## The communication and storage layers

Two crates hold contracts written before any device is driven. `rustinfer-net` (ADR-022, `docs/comm.md`) is the
transport interface under the collectives and the expert exchange: one-sided `put`, `put_signal`, `get`, `signal`,
`wait`, `fence`, `quiet` and atomics over a symmetric heap with stated ordering and completion rules. It holds three simulated backends, an
IBGDA-style backend over a software NIC and the conformance suite a backend must pass; a real provider is refused by name
(`unverified: no device`) until a device run has passed. `rustinfer-nic-ainic` and `rustinfer-nic-mlx5` are those providers' pure parts, encoders and decoders of
queue entries tested against vectors assembled by hand from public layouts. `rustinfer-storage` (ADR-027, `docs/design/storage-transport.md`)
is the storage backend contract with an `O_DIRECT` pool, an io_uring backend, a software NVMe controller and the NVMe command layer written from the specification,
the KV cold store, and NVMe-oF over TCP with a software target; Sluice reads checkpoints through it when `RUSTINFER_STORAGE_IO=direct`.
Multi-node execution, GPU-initiated RDMA, the remote KV tiers and prefill-to-decode KV handoff are designed (R6) and not built.

## Tooling

`rustinfer-xtask` holds the repository's own tools in Rust: the staged gate (S0 static checks, S1 the changed tests, S2 every affected crate, S3 the
device tests) and its leak check, the parallel test runner, the performance board (own measurements only, with provenance), the pretuned-catalog archive and the
fixture and model-verification generators. No product crate depends on it, and the rule that the repository has no Python outside the oracles is enforced there.

## The error contract

Every crate defines one error enum with `thiserror` and implements the
`StructuredError` trait from `rustinfer-core::error`: `component()` returns
the crate's name and `code()` one of eleven `ErrorCode` values whose `snake_case`
string is the wire value. The entry point prints any failure as one line,

```text
error=<code> component=<name> detail="<text>" [status=<path>]
```

with the detail quoted and `"`, `\` and newlines escaped so the line stays
one line and parses. The `status` field is appended only when an error carries a nested device or
host status code (ADR-023): a 64-bit code whose category tree, with its table of stable names, severities and
default recoveries, lives in `rustinfer-core::status`; the flat `code` is derived from it. The codes are `config`, `usage`, `not_found`, `io`,
`invalid`, `unsupported`, `not_implemented`, `artifact`, `device`,
`internal` and `incomplete` (the command did part of its work and wrote it); the enum is `#[non_exhaustive]` and the source says a class may be
added but never renamed. The CLI's own enum wraps every component's enum and
delegates component and code to it, so `inspect` on an existing file reports
`component=artifact`, not `cli`. The generated list is on
[error codes](ref-error-codes.html).

What the lints forbid is as much a part of the contract: `unwrap_used`,
`expect_used`, `panic`, `todo`, `unimplemented` and `dbg_macro` are denied
workspace-wide, with `clippy.toml` allowing `unwrap` and `expect` in tests
only. Every error path in production code is a typed value.

## The log line

`rustinfer-core::logging` installs one `tracing` subscriber with a custom
event formatter. Every line is `key=value` text on stderr (RI-CLI-011):

```text
ts=<ISO-8601, millisecond, Z> level=<level> component=<target> [msg="<quoted>"] <field>=<value>...
```

The timestamp is produced without a date crate, by Howard Hinnant's
`civil_from_days` in `logging.rs`. `configure(level)` is idempotent through a
`OnceLock`, and the order at start is fixed by `main.rs`: parse arguments,
read settings, configure logging, emit the version manifest, dispatch. The
manifest (RI-CLI-010) is one `info` line per entry under `component=manifest`
with `startup="version_manifest"`: the software, the `rustc` that built it,
the host OS and architecture, and each direct dependency. Dependency versions
are read from `Cargo.lock` by `build.rs` at compile time and baked in, so the
list cannot drift from the lock file. stdout carries only results.

Beside it is the multi-threaded logger of the runtime (`rustinfer-core::logger`, ADR-024),
for the processes that serve: each thread owns a single-producer ring of fixed 64-byte records
in one store per process, a memory-mapped ring file on a memory file system that survives a killed
process and so is also the flight recorder (the mapping is `rustinfer-ringmap`'s). One flusher thread drains the
rings to a GUID-named append-only history file and prints warnings and above to stderr; a full ring drops the newest
record and says exactly how many. `rustinfer logs merge` reads the files later in timestamp order, and
`logs prune` removes old ones. Every recording part is behind a `diag-*` Cargo feature, and a build without one contains none of its code.

The observability document in the tree (`docs/observability.md`) records the tiers: structured logging, the metrics the server exports in the
Prometheus text format, and the profiler; see [runtime](runtime.html).

## Settings and constants

Two files under `rustinfer-core::config` divide configuration the way SWG-001
§13.6 asks.

**`constants.rs`** is the single definition of every domain string and
threshold: environment variable names, the default log level and cache
directory name, the artifact magic `RIE\0`, extension, format version and
weight alignment, the KV block size, memory fraction and block priority
defaults, the two exit codes, and the three field names of the error line.
The file's header says a literal that encodes a concept appears there and
nowhere else. The generated table is on [constants](ref-constants.html).

**`settings.rs`** reads the environment once, at the process boundary, into a
typed `Settings`: the log level and the cache directory, the Sluice staging size,
copy streams and read threads, registered upload, the storage I/O mode (`buffered`
or `direct`), the HIP library path, the reproducible-build epoch, the host-wait
mode and the metadata path. `Settings::from_env` is the only reader of the environment in the workspace;
`from_lookup` takes a closure so tests inject values. An invalid
`RUSTINFER_LOG` is `SettingsError::InvalidLogLevel` and a host with neither
`XDG_CACHE_HOME` nor `HOME` is `NoCacheDir`, both reported as `error=config
component=core` before any work starts. Downstream code receives typed values
and never a raw string.

## Rules the compiler enforces

ADR-001 maps every SWG-001 rule to Rust tooling; `CONTRIBUTING.md` lists each
rule beside what enforces it. The ones enforced by the build rather than by
review: `missing_docs`, `unsafe_code` and `unused_must_use` denied;
`rust_2018_idioms` denied; clippy `pedantic` as warnings promoted to errors by
`-D warnings` in CI; `print_stdout` and `print_stderr` denied, with one
`#[allow]` on the entry point's error path; `missing_errors_doc` and
`missing_panics_doc` denied. `unsafe` is allowed only in the `ffi` modules of the backends, the
storage crate, the ring map and the CLI, and in the MLIR binding layer, each block with a `// SAFETY:` comment,
and `scripts/ci/check_unsafe_budget.sh` fails CI if the count grows past
`scripts/ci/unsafe_budget.txt`, which holds the count of occurrences in those places. The rest of the rules, and
how to contribute, are on [engineering rules](engineering-rules.html).
