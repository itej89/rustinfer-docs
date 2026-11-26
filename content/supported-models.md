---
title: Supported models
section: Overview
order: 4
summary: Which model families each release lowers and serves, from the SRS frontend requirements and the use cases; since Release 1 (2026-11-26) the LLaMA family runs end to end on `cpu` and `gfx950`.
---

# Supported models

Read from SRS §3.2.2 (`RI-FE`), §2.4, the feature inventory and the use cases
at commit `082df51`; the status column, the SRS release tags and
`docs/feature-matrix.md` re-read at `cf19e53d` (SRS v0.5.22, 2026-11-26).

**What runs.** Release 1 is complete (owner, 2026-11-26). A Hugging Face
checkpoint of the LLaMA family is lowered by the [frontend](frontend.html),
compiled by `rustinfer build` (#11, PR #73; the graph compiler #10, PR #75)
for `cpu` or `gfx950`, and run by `rustinfer run` (#14, PR #119) on the
executor (#13, PRs #72 and #116). The acceptance model is
TinyLlama-1.1B-Chat-v1.0 (a `llama` checkpoint): on an MI350X (gfx950), GPU
test [#120](https://github.com/itej89/rustinfer/issues/120) passes all four
sets of `scripts/gpu/r1_acceptance.sh` (bf16, fp8 KV, MXFP4 KV and MXFP4
weights by `--precision mxfp4`) under the margin-aware logits gate against
the `cpu` run, every gfx950 run replaying its buckets as HIP graphs; the
final run was at `d4c08ef`, 16 steps. Static batch is the only scheduling
policy (`docs/feature-matrix.md`). No other family has run on a GPU; the
`mistral`, `qwen2` and `qwen3` lowerings are tested against golden graphs
on the host. gfx942 has not run (#61, parked: no MI300X).

## Input format

The only input is a Hugging Face model directory: `config.json`,
`*.safetensors` with an optional index, `generation_config.json` and the
tokenizer files (SRS §3.1.3). There is no intermediate checkpoint format, by
decision: the feature inventory marks TensorRT-LLM's `convert_checkpoint` step
as adopted without the intermediate. From R2 a model may also be given as a
Model IR JSON document (RI-FE-008). Safetensors headers are parsed in Rust,
in-tree, by one reader in `rustinfer-artifact` that the frontend and Sluice
share since PR #30 (OI-004).

## Families by release

| family | `model_type` | what the frontend reads | release | status |
|---|---|---|---|---|
| LLaMA | `llama` | layers, hidden size, attention and KV heads, intermediate size, vocabulary, RoPE parameters and scaling, norm epsilon, tied embeddings (RI-FE-001) | R1 | <span class="state-ok">runs</span> — PR #24 lowers it; TinyLlama-1.1B runs end to end on `cpu` and gfx950 (#120); `llama3` RoPE scaling (Llama 3.1 and later) refused until a frequency-table attribute, issue #31 (R2, PR #291 in review) |
| Mistral, Qwen2, Qwen3 | `mistral`, `qwen2`, `qwen3` | the same lowering, with biases, QK norm and sliding-window keys; R1 since SRS v0.3 (was R2) | R1 | <span class="state-part">lower to Model IR</span> — PR #24, golden graphs on the host; `qwen3` with its QK norm since PR #42 (#26); none of the three has a GPU test; an active sliding window refused as R2 (#224) |
| MoE families: DeepSeek-V3 with MLA, Qwen MoE, GPT-OSS | | router, experts, shared experts, MLA latent projections (RI-FE-005) | R3 | <span class="state-no">not started</span> |
| Pre-quantized checkpoints: FP8 per-tensor and block-scale | | imported with their scales; refused when the target has no catalog kernel for the scheme (RI-FE-006) | R2 | <span class="state-no">not started</span> — #227 (R2) |
| Pre-quantized checkpoints: dense MXFP4 from AMD Quark and compressed-tensors | `quantization_config` | the producer's scheme, exclusions and algorithms, the packed `U8` data and `ue8m0` scales of each projection, and the checkpoint's fp8 KV scales (RI-FE-006) | R1 | <span class="state-part">imported</span> — GitHub PR #49 (8c7d47e, #35), moved to R1 by SRS v0.4 (ADR-010); W4A4-calibrated checkpoints run with bf16 activations and the deviation is logged; the AMD MXFP4 kernels merged (#38, PR #118) and an imported weight no kernel decompresses is decompressed to bf16 at load (#36, PR #271); RI-FE-006 is partial by the test tags (`Groundwork for` only); the GPU acceptance's MXFP4 set quantizes a bf16 checkpoint by `--precision mxfp4`, not an imported one |
| Pre-quantized checkpoints: AWQ, GPTQ, gpt-oss MXFP4 | | as above | R3 | <span class="state-no">not started</span> — refused naming the field and the release |
| LoRA adapters, PEFT layout | | `adapter_config.json` plus safetensors, keyed by target module, rank checked against `max_lora_rank` (RI-FE-007) | R3 | <span class="state-no">not started</span> |
| Model IR JSON as input | | accepted in place of an HF directory (RI-FE-008) | R2 | <span class="state-no">not started</span> — #231 (R2) |
| Multimodal, encoder-decoder, Mamba and hybrid | | the feature inventory marks these *later*, after R4; no requirement exists | after R4 | <span class="state-no">not started</span> |
| Diffusion and visual generation | | out of scope: the SRS says rustinfer does not generate images or video | never | — |

## What a model needs from the rest of the engine

A family is supported when every operator its lowering emits has a catalog
kernel on the target. The R1 operator set (RI-MIR-004) is the LLaMA subset:
embedding, matmul, rmsnorm, rope, attention prefill, paged attention decode,
KV cache write, `silu_and_mul`, residual add, quantize, logits head and
sample. `collective` arrives in R2 and `moe_route`, `moe_experts` and
`lora_apply` in R3, which is why the MoE and LoRA rows above cannot come
earlier.

Refusals are typed and happen before any device work (goal 6 of the SRS): an
unsupported `model_type` is rejected naming it and the supported list
(RI-FE-003); a checkpoint with a missing or unexpected parameter fails naming
the first one (RI-FE-002), because the SRS's rationale is that a silent weight
mismatch is wrong output, not an error.

## Precision per release

The formats follow the AMD matrix cores (RI-MIR-003, RI-GC-004): bf16, fp16,
fp32, fp8 (OCP e4m3 on gfx950, FNUZ e4m3 on gfx942), MXFP4 (`fp4x2` with
`ue8m0` scales, SRS v0.4) and the fp8, MXFP4 and bf16 KV cache in R1, plus
OCP E5M2 (`fp8_e5m2`, SRS v0.4.6, PR #55), which only `quantize` and
`dequantize` take; int8 in R2; int4 weight-only in R3.
