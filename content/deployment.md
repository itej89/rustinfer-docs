---
title: Deployment
section: Development
order: 3
summary: How a release is deployed as of Release 1 (2026-11-26); one static binary, one artifact per model and target, strict mode for production starts, the environment variables and two exit codes; and what does not exist yet.
---

# Deployment

Read from `README.md`, `.env.example`, `docs/entry-points.md`,
`docs/api/CHANGELOG.md`, `Cargo.toml`, `ci.yml` and ADR-006 at commit
`082df51`, re-read at `cf19e53d` (2026-11-26) with
`crates/rustinfer-core/src/config/`. **Nothing here has been deployed**
beyond the owner's GPU tests. The steps are the ones the tree's design
commits to, each marked with what is in the code and, where the test tags
mark it partial, saying so.

## No packaging exists

There is no container image, no Dockerfile, no package, no release tag and
no install script. The CI `build` job builds the release binary, smoke-tests
`--version` and the per-architecture host builds (`scripts/build/host.sh`,
RI-NFR-018, PR #220), and since PR #181 uploads no binary; the only workflow
artifact is the coverage report, kept 7 days. Publishing prebuilt artifacts
for the reference models is an R2 issue (#230). The PR template's deployment
audit step is answered "N/A, deployment not yet
enabled" until one of those appears. The standard's deployment section
activates when a Dockerfile, a publishable package version or a release job
exists; none does.

## The steps

| step | command or setting | status |
|---|---|---|
| 1. Build the binary | `cargo build --release --workspace`; the release profile is `lto = "thin"`, `codegen-units = 1`; the output is `target/release/rustinfer`, one static binary with no runtime interpreter (ADR-001) | <span class="state-ok">done</span> — built and smoke-tested by every CI run on `main`; `scripts/build/host.sh --cpu <cpu>` builds for a named host CPU, and a binary built for a newer CPU refuses to start naming what the host lacks (RI-NFR-018, PR #220) |
| 2. Produce an artifact in CI | `rustinfer build --model <dir> --target gfx950 --out model.rie`; runs on any host, no GPU needed; byte-identical for identical inputs (RI-GC-009); input hashes recorded (RI-SEC-004) | <span class="state-ok">done</span> — PR #73 (#11, 2026-11-19); `--precision`, `--kv-dtype` and `--activations` by PRs #76 and #118; byte-identical with `SOURCE_DATE_EPOCH` set (RI-GC-009 implemented by its tags); RI-CLI-002 is partial by its tags and RI-SEC-004 planned |
| 3. Check it | `rustinfer inspect model.rie`, under one second, no device | <span class="state-part">done, partial by the tags</span> — PR #73 (#11); RI-CLI-005 is partial |
| 4. Ship binary and artifact to the node | the artifact built on one host loads on any host with the same architecture and HIP runtime major version (RI-NFR-017) | <span class="state-part">done, partial by the tags</span> — `run` loads an artifact (PR #119, #14); RI-NFR-017 is partial |
| 5. Run in production with strict mode | `rustinfer run model.rie --require-prebuilt` (R1) or `rustinfer serve model.rie --require-prebuilt` (R3); a model directory is refused, no compile at start (ADR-006, RI-CLI-004) | `run` with the refusal: <span class="state-part">done, partial by the tags</span> (PR #119; RI-CLI-004 partial); `serve`: Not started, R3 |
| 6. Or let the node build on first load | `rustinfer run <dir>` builds into `RUSTINFER_CACHE_DIR` and reuses; for development and for fleets that accept a minutes-long first load | <span class="state-ok">done</span> — the first-load build of PR #73 (`first_load.rs`); RI-CLI-003 implemented by its tags |
| 7. Observe | stderr `key=value` logs; `run --profile-out` and `rustinfer profile report` ([profiler](profiler.html)); from R2 Prometheus metrics; from R3 `/health` and `/metrics` | logs and the profiler: <span class="state-ok">done</span> (RI-CLI-011 implemented; RI-OBS-007 partial by its tags); metrics Not started (R2, #240) |

## Configuration

`.env.example` is committed and `.env` never is (SWG-001 §13.3). The
example lists `RUSTINFER_LOG` and `RUSTINFER_CACHE_DIR` only; the settings
type (`crates/rustinfer-core/src/config/settings.rs`) reads the other five
below as well, so the example's claim that it lists every variable is no
longer true at `cf19e53d`.

| variable | values | default | reads |
|---|---|---|---|
| `RUSTINFER_LOG` | `error`, `warn`, `info`, `debug`, `trace` | `info` | the log level (RI-CLI-011) |
| `RUSTINFER_CACHE_DIR` | a directory | `$XDG_CACHE_HOME/rustinfer`, else `$HOME/.cache/rustinfer` | where first-load artifacts go (RI-CLI-003) |
| `RUSTINFER_HIP_LIBRARY` | an absolute path to a `libamdhip64.so.7` | unset: the system library search | the HIP runtime to load, validated at startup (RI-SEC-001) |
| `RUSTINFER_STAGING_BYTES` | bytes, at least 64 KiB | 1 GiB | the weight streamer's host staging budget (RI-WST-002) |
| `RUSTINFER_READ_THREADS` | 1 to 32 | 8 | reader threads of a weight load (RI-WST-006) |
| `RUSTINFER_COPY_STREAMS` | 1 to 4 | 1 | copy streams of a weight load (RI-WST-006) |
| `SOURCE_DATE_EPOCH` | seconds since the Unix epoch | unset: the current time | the build timestamp, so a build is byte-identical for identical inputs (RI-ART-008, RI-GC-009) |

No variable is required. All are read once at start into typed settings; an
invalid value stops the process with `error=config component=core` before
any work. The server's YAML configuration with `--set` overrides is R3 and
undesigned beyond RI-CLI-009.

## Exit codes and the error line

| code | meaning | constant |
|---|---|---|
| 0 | success; `--help` and `--version` also exit 0 | |
| 1 | any failure reported as a structured error | `EXIT_CODE_FAILURE` |
| 2 | invalid command-line usage | `EXIT_CODE_USAGE` |

On failure the last line of stderr is `error=<code> component=<name>
detail="<text>"` and stdout is empty, so a supervisor or a script can parse
the failure without reading the log. The codes are on
[error codes](ref-error-codes.html). The entry-point registry records:
`build` and `inspect` have no side effects; `run`, `tune`, `bench` and
`serve` initialise a device; `build` is idempotent; `tune` appends catalog
entries and re-runs replace by key; there is no timeout, with `bench` and
`serve` bounded by their configuration.

## Multi-GPU and multi-node

Tensor parallelism on one node runs one process per rank with
environment-variable rendezvous and collectives through the target, all ranks
verifying a shared build id, world size and activation-arena layout at start
(RI-DIST-001, -004, R2). On ROCm the collectives are rustinfer's own,
generated kernels over xGMI peer memory; rustinfer loads, links and calls
neither RCCL nor NCCL and has no fallback to either (RI-ROC-006, ADR-015,
SRS v0.5.18). The work is in Epic #255 (#185, #100, #221, #251, #252).
Multi-node and rack scale-up are R4 in the SRS; issue #254, in milestone
R3, tracks GPU-initiated RDMA (IBGDA-style) for multi-node collectives and
expert-parallel all-to-all. Not started.
