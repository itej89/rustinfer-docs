---
title: Llama-3.1-8B-Instruct-FP8-KV
family: Llama
precision: FP8 weights, fp8 KV cache
parallelism: single GPU
status: not-verified
order: 22
model_type: llama
confs: llama-3.1-8b-fp8-kv
issues: 533
summary: The Llama-3.1-8B FP8 checkpoint with an fp8 KV cache.
---

## status

The conf builds with `--kv-dtype fp8`. No passing verify row is recorded for this recipe, so it is **not verified**: the commands below are the conf's, not a claim that the row passes. Run `scripts/verify/verify_model.sh` on the conf to produce the row.

## hardware

One GPU of the node; the row does not use tensor or expert parallelism.

