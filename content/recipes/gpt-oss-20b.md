---
title: gpt-oss-20b (MXFP4 mixture of experts)
family: gpt-oss
precision: MXFP4 experts; bf16, MXFP8 or MXFP4 activations
parallelism: single GPU
status: supported
order: 40
model_type: gpt_oss
primary: gpt-oss-20b-w4a8
confs: gpt-oss-20b-w4a16, gpt-oss-20b-w4a8, gpt-oss-20b-w4a4
issues: 605, 533, 565, 687, 749
evidence: reported on #605 and #533, no saved report in the repository
summary: gpt-oss-20b from its published MXFP4 checkpoint with three activation recipes on one gfx950 GPU.
---

## status

One published checkpoint, three activation recipes, each its own row. W4A16 (bf16 activations) passes the bf16 class and W4A8 (`--activations mxfp8`, native block-scaled compute) passes the fp8 class with lm-eval through `serve` within 0.02 and 0.04 on four metrics (50 examples); W4A4 (`--activations mxfp4`) passes the fp8 class borderline, with a perplexity cost of 29% on the prompt set, and its lm-eval row is pending (issues #605, #533). W4A8 is the recipe with the largest margin. Numbers are on issue #605.

## hardware

One GPU of the node; the row does not use tensor or expert parallelism. Tensor- and expert-parallel rows of gpt-oss and the 120b model are not run (issue #749).

## verification

The checkpoint is read as published (the original shards, the MXFP4 experts native, the gate and up scales regrouped with their data rows by the build). The reference is `transformers` on the CPU in bf16; the logits comparison is also the validation of the bring-up kernels (`TUNE=none`).

## limits

- W4A4 is borderline against its class: choose W4A8 unless the footprint decides otherwise.
- fp8 and MXFP4 KV with the sliding-window layers: not on the verified path (open work).
- TP, EP and the 120b model: not run.

