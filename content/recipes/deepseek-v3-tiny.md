---
title: DeepSeek-V3 tiny (synthetic FP8 test checkpoints)
family: DeepSeek
precision: FP8 128x128 block
parallelism: single GPU
status: not-verified
order: 3
model_type: deepseek_v3
confs: deepseek-v3-tiny-fp8, deepseek-v3-tiny-fp8-ue8m0
issues: 556, 558
summary: The synthetic DeepSeek-V3-form FP8 checkpoints (with and without ue8m0 activation scales) that test the FP8 MLA and expert chain; not a model to deploy.
---

## status

These are **synthetic** test checkpoints of real DeepSeek-V3 dimensions and few layers, written by `rustinfer build --hf-config ... --synthetic-weights`; there is nothing to download. They exercise the FP8 MLA projections and the FP8 expert chain (and, in the second row, the power-of-two `ue8m0` activation scale format of V3.2 and V4). They are test rows, so this is not a deployment recipe. No passing verify row is recorded for this recipe, so it is **not verified**: the commands below are the conf's, not a claim that the row passes. Run `scripts/verify/verify_model.sh` on the conf to produce the row.

## hardware

One GPU of the node; the row does not use tensor or expert parallelism.

