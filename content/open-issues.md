---
title: Open issues and risks
navtitle: Open issues (OI)
section: Trackers
order: 2
summary: The open issues of SRS §4 with their status, impact and recorded resolution; what is undecided, what waits for hardware, and which requirements each one holds up.
---

# Open issues and risks

Read from SRS §4 at commit `082df51`; OI-013 updated from SRS v0.3 at commit `04a2a26`; OI-014 to OI-016 read from SRS v0.4.8 at commit `8c7d47e`; every row and §2.6 re-read from SRS v0.5.22 at `cf19e53d` on 2026-11-26. An open issue is a decision the SRS
could not make when it was written; each names the requirements it affects
and the resolution it expects. **Open** means a decision is due before the
release its requirements name; **Deferred** means it waits on hardware. The
table is a tracker the [progress](progress.html) page counts; a row closes
when the ADR or decision it asks for lands.

| id | issue | status | impact | resolution recorded |
|---|---|---|---|---|
| OI-001 | Generated kernels against hand-tuned ones. Triton and FlyDSL show a tile-level IR with explicit layouts reaches a large fraction of hand-written GEMM and attention performance on gfx950; the remainder is what AITER's assembly holds. | Open | RI-NFR-003, RI-NFR-006, RI-KC-016, RI-KC-017 | measure after the R1 generator set; close the gap with compiler passes and the settings search and, where a measured gap needs a compiler change, a patch to the pinned LLVM and MLIR fork (ADR-007 amendment of 2026-11-18); never with assembly (ADR-011, which withdrew RI-KC-009); the target is parity with AITER at least (RI-NFR-006, SRS v0.5.2) |
| OI-002 | Shape buckets and cost interpolation | Open | RI-GC-005, RI-KC-006 | start with padded-M buckets as AITER's tables use; revisit with data |
| OI-003 | RISC-V bench hardware. No RISC-V accelerator is on the bench; the lowering paths are chosen from documentation. | Deferred | RI-RV-001 to -004, RI-KC-004 | acquire a Tenstorrent p150 and a SpacemiT K3 board before R3 |
| OI-004 | Safetensors parsing: crate or in-tree | Open in the SRS (still at v0.5.22); in-tree in the code | RI-FE-002, RI-SEC-003 | an ADR through the new-dep process; the frontend (PR #24) and Sluice (PR #23) parsed the headers in Rust, in-tree; since PR #30 (2026-11-13) one shared reader, `rustinfer_artifact::safetensors`, serves both |
| OI-005 | Multi-rank artifact layout | Open | RI-ART-007, RI-DIST-001 | an ADR before R2; one file per rank provisionally |
| OI-006 | Grammar backend for guided decoding | Open | RI-SMP-006 | an ADR before R3; a Rust-native backend preferred over an FFI |
| OI-007 | Tokenizer | Open | RI-SRV-003, RI-CLI-006 | new-dep evaluation of the `tokenizers` crate before R2 |
| OI-008 | Reference hardware. Autotuning and the baselines need a gfx950 host with vLLM and AITER. | Open in the SRS. In the work: the owner has an MI350X node (gfx950); the R1 tune (#69) and the R1 acceptance (#120) ran on it. The vLLM and AITER baselines on it are R2 (#245, #246) | RI-KC-006, RI-NFR-003, RI-NFR-004, RI-NFR-006 | rent an MI355X node for R1 autotuning and the R2 acceptance run |
| OI-009 | MLIR and LLVM build and link. `melior` needs a pinned MLIR and LLVM; building in CI is slow. | Decided 2026-11-12 by ADR-007 | RI-KC-003, RI-NFR-012, RI-NFR-016 | LLVM 23.1 packages from `apt.llvm.org`, `melior` 0.29.1, static link, installed in CI by `scripts/ci/install_llvm.sh` ([kernel compiler](kernel-compiler.html)) |
| OI-010 | DPU agent ISA and deployment | Deferred | RI-PLN-006 | after a DPU is on the bench |
| OI-011 | Tensix mesh lowering: whether the mesh path targets TT-MLIR's dialects or emits its own kernels for the Tensix cores | Deferred | RI-KC-004, RI-RV-001 | decide with a Blackhole card in hand |
| OI-012 | Interfaces reserved by the 2026-11-11 review (vLLM V1, SGLang, Apple's stack), to be specified before their release: a `KvConnector` trait, a portable KV block layout, cache-aware admission, forced multi-token extension, a logical-to-physical expert table, multimodal placeholders, server parsers, KV events and load gauges, estimated cost per launch, a `batch_invariant` variant per reduction kernel | Open | RI-KVC, RI-SCH, RI-RT-004, RI-GC-011, RI-PLN-003, RI-DIST, RI-SRV, RI-OBS, RI-KC | specify each in the SRS version that opens its release: R2 for the connector, admission, expert table and extension; R3 for the rest |
| OI-013 | Implicit launch operands: the paged KV operators take the KV cache pools as operands that are not in the Model IR node; the CPU launcher appended them at launch | Done 2026-11-12 (resolved in the SRS by PR #30, merged 2026-11-13) | RI-MIR-004, RI-TGT-002, RI-TGT-003, RI-GC-006, RI-KVC-001 | `OperatorSpec::implicit_operands` (`ImplicitOperands`, `ImplicitOperand::{KeyCache, ValueCache}`) is a column of the operator registry; the CPU launcher's operand counts are the node arity plus that column, with no operator-specific override left (PR #30, #27). The requirement is deferred to the SRS version that adds a second target launcher |
| OI-014 | Quark MXFP4 nibble order: the low-nibble-first packing of RI-MIR-003 was confirmed for gpt-oss, vLLM and compressed-tensors but only inferred for AMD Quark's `pack_method: "reorder"` export | Done 2026-11-14 (resolved in SRS v0.4.8 by GitHub PR #49, 8c7d47e, #35) | RI-FE-006, RI-MIR-003 | low nibble first: Quark's `Pack_fp4.pack` and `Pack_fp4.unpack` (`quark/torch/utils/pack.py` at 313cb0b) fix the order and `reorder` is ignored for fp4; the frontend's Quark fixtures are decoded through a port of the unpacker and the CPU reference. Quark was not run and no real Quark checkpoint decoded |
| OI-015 | gfx950 MXFP4 activation operand: the scaled MFMA takes only 8-, 6- and 4-bit float operands, so native MXFP4 GEMMs need in-kernel activation quantization | Decided 2026-11-13 by the owner, following vLLM (SRS v0.4, GitHub PR #41) | RI-KC-003, RI-KC-005, RI-KC-007, RI-GC-004, RI-CLI-002, RI-CLI-003, RI-MIR-011, RI-FE-006 | bf16 activations by default on every target; `build --activations mxfp8\|mxfp4` opts in on gfx950; precision never changes with batch size (ADR-010) |
| OI-016 | Minimum Vulkan and SPIR-V version for spirv-vulkan (R2): the BXM-4-64 of the SpacemiT K3 is Vulkan 1.2 in Mesa, which accepts SPIR-V up to 1.5 | Open; the owner has not decided (SRS v0.4.3, GitHub PR #50) | RI-KC-004, RI-RV-001; the VULKAN and SPIR-V rows of §1.4 | (a) Vulkan 1.2 with SPIR-V 1.5, (b) Vulkan 1.3 with SPIR-V 1.6; until decided the rows record no minimum |

## Which ones gate Release 1

None any more: Release 1 was declared complete on 2026-11-26 (Epic #1).
OI-009 gated issue #7 and everything on the kernel-compiler path until
ADR-007 resolved it on 2026-11-12. OI-008 gated #9's autotuning and #12's
hardware validation; both ran on the owner's MI350X (#69, #59), so the R1
acceptance ran without the rented node the resolution names, and the SRS
still lists OI-008 as open for the R2 baselines. OI-002 is decided
provisionally and does not block.

## Which ones gate Release 2

OI-005 (multi-rank artifact layout) asks for an ADR before R2, which the
tensor-parallel issues of Epic #255 (#251, #252) need; OI-007 (tokenizer)
asks for a new-dep evaluation of the `tokenizers` crate before R2, which
`run --prompt` (#232) needs; OI-008 holds the vLLM and AITER baselines of
RI-NFR-003 and RI-NFR-006 (#245, #246); OI-012's R2 interfaces are to be
specified in the SRS version that opens R2; OI-016 is the spirv-vulkan
lowering's (#228). The rest are R3 or later, or deferred.

## Assumptions the SRS makes

§2.6 lists five assumptions and what happens if each is false, at SRS v0.5.22. They are
risks in the same sense as the open issues and are kept here with them.

| assumption | if false |
|---|---|
| A tile-level Kernel IR lowered through MLIR to ROCDL reaches a large fraction of hand-written GEMM and attention performance on gfx942 and gfx950 (Triton and FlyDSL evidence) | the optimisation passes (RI-KC-016) and the settings search (RI-KC-017) are extended; no assembly path exists (ADR-011) |
| Generated collectives over xGMI peer memory beat RCCL and AITER's custom all-reduce at every message size of the R2 grid (ADR-015) | a size bucket below either is a defect issue (RI-ROC-006), closed by widening the tuned space (RI-KC-031); RCCL is never a fallback |
| HF `config.json` plus safetensors is enough to lower the supported families | per-family adapters in the frontend |
| A RISC-V accelerator with a public driver exists when its backend is scheduled | the RISC-V backends stay compile-tested until one does |
| A pinned MLIR and LLVM can be built or fetched reproducibly in CI | ADR-005 names a vendored prebuilt with a recorded hash |
