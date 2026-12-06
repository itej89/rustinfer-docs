---
title: GLM-5.1-FP8 (744B, MLA + DSA + MoE)
family: GLM
precision: FP8 128x128 block
parallelism: TP1 + EP8 + DP attention
status: not-verified
order: 50
model_type: glm_moe_dsa
primary: glm-5.1-fp8-ep8
confs: glm-5.1-fp8-l4, glm-5.1-fp8-ep8
issues: 829, 604
matrix: mla
serve_extra: --dp-attention --weights <checkpoint-dir>
audit_only: yes
summary: GLM-5.1-FP8: the four-layer cut on one GPU and the full 78-layer smoke on eight; bring-up catalogs, not acceptance.
---

## status

Two rows: the first four layers on one GPU (about 20 GB of FP8 weights), compared with `transformers`, and the full 78 layers at TP1 + EP8 + dispatch (a smoke through `serve` and an lm-eval gate through our server; the full-depth logits reference needs about 1.5 TB of host memory, so the logits row is the layer cut). Both conf files mark their catalog as a **bring-up catalog, not acceptance**: the kernels come from the first runnable point of each key without CPU-reference validation (issues #829 and #604). No passing verify row is recorded for this recipe, so it is **not verified**: the commands below are the conf's, not a claim that the row passes. Run `scripts/verify/verify_model.sh` on the conf to produce the row.

## hardware

The full row needs eight GPUs and runs with all eight visible; the checkpoint is about 750 GB of FP8 weights and scales, and the load reads each rank's share at the storage's rate.

## limits

- Bring-up catalog: the kernels are not validated or tuned; the acceptance row needs a validated tune.
- DSA models have no mixed (in-flight batching) function yet: refused by name (issue #797).
- `--tp` of DSA/MLA projections of GLM-5 is not classified: refused (issue #789).

