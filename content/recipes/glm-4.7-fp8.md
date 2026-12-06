---
title: GLM-4.7-FP8 (first 4 layers)
family: GLM
precision: FP8 per-channel weights
parallelism: single GPU
status: not-verified
order: 51
model_type: glm4_moe
confs: glm-4.7-fp8-l4
issues: 835
audit_only: yes
summary: The GLM-4.7-FP8 four-layer cut row: a bring-up catalog, not acceptance.
---

## status

Only a four-layer cut of the original checkpoint is a row (3 dense layers and the first mixture-of-experts layer, 160 routed experts, top 8). The conf marks its catalog as a **bring-up catalog, not acceptance**: the row does not count toward closing issue #835, whose acceptance row needs a validated tune and a gfx950 kernel for per-channel FP8 experts. The full model has no row. No passing verify row is recorded for this recipe, so it is **not verified**: the commands below are the conf's, not a claim that the row passes. Run `scripts/verify/verify_model.sh` on the conf to produce the row.

## hardware

One GPU of the node; the row does not use tensor or expert parallelism.

## limits

- Per-channel FP8 experts: the acceptance kernel is tracked in issue #835.
- Full depth: no row.

