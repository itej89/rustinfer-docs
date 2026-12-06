---
title: DeepSeek-V2-Lite (15.7B, MLA + MoE)
family: DeepSeek
precision: bf16 (fp8 latent KV verified)
parallelism: single GPU
status: supported
order: 2
model_type: deepseek_v2
confs: deepseek-v2-lite
issues: 487, 309, 399, 663, 691
matrix: mla
evidence: reported on #487, #399 and #309, no saved report in the repository
audit_only: yes
summary: Build, tune, serve and verify DeepSeek-V2-Lite on one gfx950 GPU, the smallest real MLA + MoE model.
---

## status

The bf16 real-path row passes against `transformers` on one gfx950 GPU (issues #487 and #399). The latent KV cache stored as fp8 with group scales also passes its fp8-class row on this model (issue #309). The mixed (in-flight batching) function is merged and has text and divergence gaps recorded on issues #663 and #691.

## hardware

One GPU of the node; the row does not use tensor or expert parallelism. Tensor-parallel and expert-parallel rows of this model have not been run; it is the cheapest MLA + MoE model to run them on.

## verification

Per-row numbers are on the issues named above.

## limits

- TP and EP rows of V2-Lite: not run.
- Add `--kv-dtype fp8` to store the latent cache as fp8 (class fp8); the dequantizing path is the default.

