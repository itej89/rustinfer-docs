---
title: Qwen1.5-MoE-A2.7B and OLMoE-1B-7B (refused)
family: Qwen
precision: bf16
parallelism: single GPU
status: not-verified
order: 17
model_type: qwen2_moe
primary: qwen1.5-moe-a2.7b
confs: qwen1.5-moe-a2.7b, olmoe-1b-7b
issues: 486
audit_only: yes
summary: Two text mixture-of-experts checkpoints whose model types the frontend does not register.
---

## status

`build` refuses these checkpoints by name (`model_type qwen2_moe is not supported`, and the same for `olmoe`): the registry check below is read from the frontend source. Tracking: issue #486. No passing verify row is recorded for this recipe, so it is **not verified**: the commands below are the conf's, not a claim that the row passes. Run `scripts/verify/verify_model.sh` on the conf to produce the row.

## limits

- Do not try these checkpoints: they are refused at build.

