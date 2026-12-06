---
title: Qwen3-30B-A3B (MoE, bf16 and FP8)
family: Qwen
precision: bf16; FP8 block
parallelism: single GPU
status: partly
order: 11
model_type: qwen3_moe
primary: qwen3-30b-a3b-fp8
confs: qwen3-30b-a3b, qwen3-30b-a3b-fp8
issues: 308, 315, 522, 783
evidence: reported on #308, no saved report in the repository
summary: Qwen3-30B-A3B, a mixture-of-experts model, in bf16 and in its FP8 checkpoint on gfx950.
---

## status

The FP8 row passes the fp8-class comparison with `transformers` on one gfx950 GPU, and a small lm-eval sample (three tasks, 40 examples each) through `serve` was within its standard errors (issue #308, bring-up kernels). The bf16 row has a conf and no posted result. EP and TP rows with real text are not run (issues #315, #522).

## hardware

One GPU of the node; the row does not use tensor or expert parallelism.

## limits

- TP4 and TP8 are refused for block-quantized expert stacks whose scale blocks do not divide (issue #783).
- The bf16 row: no result recorded.

