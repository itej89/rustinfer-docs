---
title: Qwen3-0.6B (bf16, FP8, FP8 dynamic)
family: Qwen
precision: bf16; FP8 block; FP8 per-channel dynamic
parallelism: single GPU (TP2 verified for bf16)
status: supported
order: 10
model_type: qwen3
primary: qwen3-0.6b
confs: qwen3-0.6b, qwen3-0.6b-fp8, qwen3-0.6b-fp8-dynamic
issues: 515, 533, 585, 738, 522
evidence: bf16 lm-eval: saved in docs/verification/qwen3-0.6b-lm-eval.md; the FP8 and TP2 rows reported on #533, #738 and #522, no saved report in the repository
summary: Build, tune, serve and verify Qwen3-0.6B in bf16 and in its two FP8 checkpoints on gfx950.
---

## status

All three rows pass on gfx950: the bf16 checkpoint (with an lm-eval check through `serve`, below), `Qwen/Qwen3-0.6B-FP8` (block 128x128 weights, dynamic per-token activations: every projection computes in FP8) and `RedHatAI/Qwen3-0.6B-FP8-dynamic` (per-channel weights, per-token activations), both at the fp8 class (issue #533). The bf16 model also runs at TP2 with logits and served text checked (issues #738 and #522).

## hardware

One GPU of the node; the row does not use tensor or expert parallelism. The bf16 row has also been run at TP2 (`--tp 2`).

## verification

lm-eval through `rustinfer serve` against `transformers` (the repository's `docs/verification/qwen3-0.6b-lm-eval.md`; 200 examples per task, zero-shot, the same checkpoint run by `transformers` in bf16 on the CPU as reference):

| task | metric | rustinfer | transformers |
|---|---|---:|---:|
| arc_challenge | acc | 0.275 | 0.275 |
| arc_challenge | acc_norm | 0.340 | 0.345 |
| arc_easy | acc | 0.605 | 0.580 |
| arc_easy | acc_norm | 0.575 | 0.570 |
| hellaswag | acc | 0.435 | 0.435 |
| hellaswag | acc_norm | 0.525 | 0.520 |
| piqa | acc | 0.665 | 0.665 |
| piqa | acc_norm | 0.685 | 0.685 |
| winogrande | acc | 0.605 | 0.620 |

Every metric is within two combined standard errors of the reference. With 200 examples the check is sensitive to gross errors (a wrong position, a mis-scored token), not to differences below about one point. The GSM8K row of this model is not recorded (issue #515).

## limits

- `--attention lowprec` over fp8 KV misses the fp8 class on this model (issue #585): the default dequantizing attention is the verified path.
- TP4 and TP8 rows are not run; TP of the FP8 rows is not run.

