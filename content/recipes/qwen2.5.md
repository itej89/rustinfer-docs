---
title: Qwen2.5 (0.5B bf16, 1.5B Quark FP8 per-channel)
family: Qwen
precision: bf16; FP8 per-channel (Quark)
parallelism: single GPU
status: not-verified
order: 16
model_type: qwen2
primary: qwen2.5-0.5b
confs: qwen2.5-0.5b, qwen2.5-1.5b-ptpc-quark
issues: 533
summary: Qwen2.5-0.5B-Instruct and the Quark per-tensor-per-channel FP8 Qwen2.5-1.5B.
---

## status

No passing verify row is recorded for this recipe, so it is **not verified**: the commands below are the conf's, not a claim that the row passes. Run `scripts/verify/verify_model.sh` on the conf to produce the row.

## hardware

One GPU of the node; the row does not use tensor or expert parallelism.

