---
title: Qwen3-1.7B MXFP4 (W4A16, W4A8, W4A4)
family: Qwen
precision: MXFP4 weights; bf16, MXFP8 or MXFP4 activations
parallelism: single GPU
status: not-verified
order: 13
model_type: qwen3
primary: qwen3-1.7b-mxfp4-w4a8
confs: qwen3-1.7b-mxfp4-w4a16, qwen3-1.7b-mxfp4-w4a8, qwen3-1.7b-mxfp4-w4a4, qwen3-1.7b-mxfp4-bf16base
issues: 533, 275, 539
summary: Qwen3-1.7B in its Quark MXFP4 checkpoint with three activation recipes, and the bf16 checkpoint that supplies the reference cases.
---

## status

Four rows share one MXFP4 checkpoint: `W4A16` (bf16 activations, the reference mode), `W4A8` (`--activations mxfp8`), `W4A4` (`--activations mxfp4`) and the original bf16 checkpoint whose cases the others are scored against. The end-to-end audit on issue #533 records these rows as not run. No passing verify row is recorded for this recipe, so it is **not verified**: the commands below are the conf's, not a claim that the row passes. Run `scripts/verify/verify_model.sh` on the conf to produce the row.

## hardware

One GPU of the node; the row does not use tensor or expert parallelism.

## limits

- on gpt-oss W4A4 costs more accuracy than W4A8 (see its page): choose the activation recipe by its verified row.

