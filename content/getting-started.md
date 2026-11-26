---
title: Getting started
section: Overview
order: 3
summary: Install the toolchain, build and test the workspace, and run the rustinfer command; what each of its subcommands does at `cf19e53d` (2026-11-26), after Release 1.
---

# Getting started

Read from `README.md`, `CONTRIBUTING.md`, `Cargo.toml` and
`crates/rustinfer-cli/` at commit `082df51`; the build and the command
re-read at `cf19e53d` (2026-11-26). The full gate list is on
[build steps](build-steps.html).

## Toolchain

Re-read at `81fbcba` (2026-11-14), after PR #60. The toolchain is pinned in
`rust-toolchain.toml`: Rust **1.100.0** with `rustfmt`, `clippy` and
`llvm-tools-preview`, profile `minimal` (owner decision of 2026-11-14,
ADR-001). rustup reads the file and installs that release on the first
`cargo` command in the checkout, so nothing but rustup needs installing by
hand; do not override it with `+stable`, the gates must run on the pinned
release. The workspace's MSRV stays `rust-version = "1.89"` (edition 2021,
ADR-007), which CI's `msrv` job checks; locally that is
`cargo +1.89 check --workspace --all-features`. No ROCm is needed to build
or test: the ROCm backend sits behind the `rocm` feature of
`rustinfer-target-rocm`, which opens the HIP runtime only at run time, and
the SRS requires every non-device test to pass on a host without ROCm
(RI-NFR-016).

```sh
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --no-modify-path --profile minimal
export PATH="$HOME/.cargo/bin:$PATH"     # --no-modify-path leaves your shell files alone
# optional: fetch the pinned release ahead of the first cargo command
rustup toolchain install 1.100.0 --profile minimal --component rustfmt,clippy,llvm-tools-preview
```

The `--no-modify-path` form is how the toolchain was installed on the
development host; with it, every new shell needs the `export` line. Building
with `--all-features` also needs the pinned LLVM 23 with MLIR and `lld`
(`scripts/ci/install_llvm.sh`, ADR-007; see [build steps](build-steps.html#the-pinned-llvm)).

## Build and test

```sh
git clone git@github.com:itej89/rustinfer.git
cd rustinfer
cargo build
cargo test --workspace
cargo clippy --workspace --all-targets --all-features -- -D warnings
cargo fmt --all --check
target/debug/rustinfer --version
```

`cargo build` compiles the 17 workspace crates against the exactly pinned
dependencies of `[workspace.dependencies]` in `Cargo.toml` (`clap`, `serde`,
`serde_json`, `sha2`, `regex`, `thiserror`, `tracing`, `tracing-subscriber`,
`quanta`, `raw-cpuid`, and behind features `melior`, `mlir-sys`, `cc` and
`tracy-client`; `allocation-counter` for tests). The default build has
neither the kernel compiler's MLIR link nor HIP: the command's `kc` feature
links the pinned LLVM 23 (without it `tune` answers `not_implemented`),
`rocm` opens the HIP runtime for `gfx942` and `gfx950` (without it an AMD
device is `unsupported`), and `tracy` compiles in the Tracy client
(`crates/rustinfer-cli/Cargo.toml`). A build for the GPU host is
`scripts/build/host.sh --cpu "$(scripts/build/host.sh --detect)" --features kc,rocm`,
which compiles the host code for that CPU and checks at startup that the
running CPU has every feature it was built for (`README.md`, PR #220). The
test count per crate is on the [crates](ref-crates.html) page.

## The command

`rustinfer` has eight subcommands at `cf19e53d`
(`crates/rustinfer-cli/src/cli.rs`): the six of SRS §3.2.1, plus `profile`
(RI-OBS-007) and `compare-logits` (RI-CLI-013). Each validates its paths at
the boundary first (RI-CLI-012: inputs must exist, outputs must have a
writable parent, paths are canonicalised). The four Release 1 subcommands do
their work; `bench` (R2) and `serve` (R3) still answer `not_implemented`
after validation (`crates/rustinfer-cli/src/commands.rs`).

| subcommand | arguments at `cf19e53d` | what happens | merged with |
|---|---|---|---|
| `build` | `--model <dir> --target <arch> --out <file> [--precision bf16\|fp8\|mxfp4] [--kv-dtype] [--activations] [--profile <file>] [--catalog <file>] [--hash-weights]` | lowers the checkpoint, runs the graph compiler against the target's catalog and writes the `.rie` atomically | #11, PR #73 (2026-11-19); the pass pipeline #10, PR #75; `--precision mxfp4` #36, PR #76 |
| `inspect` | `<artifact> [--json]` | describes the artifact without a device | #11, PR #73 |
| `run` | `<artifact or dir> --prompt-tokens <ids> [--require-prebuilt] [--target] [sampling flags] [--launches graphs\|eager] [--force-tokens] [--logits-out] [--profile-out] [--tracy] [--weights] [--verify-weights]` | a directory is built on first load into `RUSTINFER_CACHE_DIR` and reused (RI-CLI-003), or refused with `--require-prebuilt` (RI-CLI-004); the executor generates tokens, replaying each bucket as captured graphs by default; `--prompt`, `--min-p`, `--top-p-decay` and `--seed` are refused as R2 | #14, PR #119 (2026-11-19); graph replay PRs #174 and #177; teacher forcing and logits PR #180 |
| `tune` | `--target <arch> [--generator] [--shapes <file> \| --model <dir>] [--devices <list>] [--out] [--resume] [--profile-out] [--reference] …` | autotunes the generators on the listed devices into one catalog; needs the `kc` feature | #9, PR #68 (2026-11-16); several GPUs PR #125; the search ADR-014, PRs #183, #184, #187 |
| `profile` | `report <trace> [--rocprof] [--peaks] [--reference] …`, `diff <a> <b>` | the gap report and diagnosis of a saved trace or tune profile; two traces compared | PRs #168, #173, #179 (#166) |
| `compare-logits` | `<reference> <candidate> [--kv-dtype] [--atol] [--kl]` | the margin-aware per-step verdict between two `run --logits-out` files | PR #180 (#176) |
| `bench` | `--engine <file> [--profile-out]` | artifact read; `error=not_implemented` naming RI-CLI-008 | R2 (#244) |
| `serve` | `<artifact or dir> [--require-prebuilt]` | first-load build as `run`; `error=not_implemented` naming RI-CLI-009 | R3 |

What is already real, and covered by the integration tests in
`crates/rustinfer-cli/tests/cli.rs`:

- `rustinfer --version` prints the name and version on stdout and exits 0.
- No subcommand, or a bad one, exits 2; any other failure exits 1
  (constants `EXIT_CODE_USAGE`, `EXIT_CODE_FAILURE`).
- A failure is one line on stderr, `error=<code> component=<name> detail="<text>"`,
  and stdout is empty. A missing file gives `error=not_found component=cli`.
- The first thing on stderr is the version manifest: one `info` line per entry
  for the software, the `rustc` that built it, the host, and each direct
  dependency with the version read from `Cargo.lock` at build time.
- `RUSTINFER_LOG` selects the level (`error`, `warn`, `info`, `debug`,
  `trace`; default `info`); an invalid value is `error=config component=core`.
  `RUSTINFER_CACHE_DIR` names the artifact cache, defaulting to
  `$XDG_CACHE_HOME/rustinfer` or `$HOME/.cache/rustinfer`.

A session with the binary built from `e91e002` on 2026-11-11, before any
subcommand had behaviour, run for this page on the development host (the
only thing on this site that was executed); the contract it shows is
unchanged:

```text
$ target/debug/rustinfer inspect /nonexistent.rie
ts=2026-11-11T05:34:31.420Z level=info component=manifest startup="version_manifest" kind="software" name="rustinfer-cli" version="0.1.0"
ts=2026-11-11T05:34:31.421Z level=info component=manifest startup="version_manifest" kind="toolchain" name="rustc" version="rustc 1.99.1 (58cf8f9c3 2026-10-13)"
ts=2026-11-11T05:34:31.421Z level=info component=manifest startup="version_manifest" kind="host" name="linux" version="x86_64"
ts=2026-11-11T05:34:31.421Z level=info component=manifest startup="version_manifest" kind="dependency" name="clap" version="4.5.60"
ts=2026-11-11T05:34:31.421Z level=info component=manifest startup="version_manifest" kind="dependency" name="thiserror" version="2.0.17"
ts=2026-11-11T05:34:31.421Z level=info component=manifest startup="version_manifest" kind="dependency" name="tracing" version="0.1.41"
ts=2026-11-11T05:34:31.421Z level=info component=manifest startup="version_manifest" kind="dependency" name="tracing-subscriber" version="0.3.20"
ts=2026-11-11T05:34:31.421Z level=error component=cli msg="/nonexistent.rie: No such file or directory (os error 2)" code="not_found"
error=not_found component=cli detail="/nonexistent.rie: No such file or directory (os error 2)"
$ echo $?
1
$ target/debug/rustinfer run /tmp --require-prebuilt 2>&1 | tail -1
error=invalid component=cli detail="/tmp is a model directory and --require-prebuilt forbids building"
```

The last line is the contract; the `error` log line above it is the same
failure through `tracing`. The detail is the error type's `Display` string and
may change; the `error=` and `component=` fields may not
([error codes](ref-error-codes.html)).

## What to do next

Release 1 is complete (owner, 2026-11-26): a LLaMA-family checkpoint builds
for `cpu` and `gfx950` and `run` generates tokens on both. On `cpu`,
`build` then `run` of the executor's fixture model prints exactly the
reference tokens for each KV dtype (`crates/rustinfer-cli/tests/commands/run.rs`).
On a gfx950 host, `scripts/gpu/r1_acceptance.sh` tunes, builds and runs
TinyLlama-1.1B-Chat-v1.0 for `gfx950` and `cpu` and gates them with
`compare-logits`; all four sets (bf16, fp8 KV, MXFP4 KV, MXFP4 weights) pass
(GPU test [#120](https://github.com/itej89/rustinfer/issues/120); process in
`docs/gpu-testing.md`). Release 2 is tracked by Epic
[#255](https://github.com/itej89/rustinfer/issues/255); the order and
blockers are on the [issue tracker](issues.html).
