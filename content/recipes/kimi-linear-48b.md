---
title: Kimi-Linear-48B-A3B-Instruct (hybrid linear attention)
family: Kimi
precision: bf16
parallelism: single GPU
status: not-verified
order: 60
model_type: kimi_linear
confs: kimi-linear-48b-a3b
issues: 500, 504
audit_only: yes
summary: Kimi-Linear-48B-A3B: hybrid linear attention, not supported by the frontend today.
---

## status

The hybrid linear-attention frontend of Kimi-Linear is tracked in issues #500 and #504; the model type is checked against the frontend's registry below. No passing verify row is recorded for this recipe, so it is **not verified**: the commands below are the conf's, not a claim that the row passes. Run `scripts/verify/verify_model.sh` on the conf to produce the row.

## limits

- The frontend refuses a model type it does not register, naming it (`model_type kimi_linear is not supported`).

