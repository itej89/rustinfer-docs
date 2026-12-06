---
title: Qwen3-Next-80B-A3B-Instruct (hybrid linear attention + MoE)
family: Qwen
precision: bf16
parallelism: not yet
status: not-verified
order: 14
model_type: qwen3_next
confs: qwen3-next-80b-a3b
issues: 500, 504, 780, 782, 800
audit_only: yes
summary: Qwen3-Next-80B-A3B: hybrid linear attention with a mixture of experts; frontend registered, no verified row.
---

## status

The model type is registered in the frontend. The end-to-end phase of this model (data-parallel, tensor- and expert-parallel rows, text, GSM8K) is tracked in issue #800. No passing verify row is recorded for this recipe, so it is **not verified**: the commands below are the conf's, not a claim that the row passes. Run `scripts/verify/verify_model.sh` on the conf to produce the row.

