---
title: Llama-3.2-1B-Instruct-FP8
family: Llama
precision: FP8 per-tensor weights, static activation scales
parallelism: single GPU
status: supported
order: 20
model_type: llama
confs: llama-3.2-1b-fp8
issues: 608, 617, 533
evidence: reported on #608, #617 and #533, no saved report in the repository
summary: Build, tune, serve and verify the FP8 Llama-3.2-1B-Instruct from the original checkpoint on one gfx950 GPU.
---

## status

The original compressed-tensors FP8 checkpoint (per-tensor weights with static input scales) builds and runs on one gfx950 GPU and passes the fp8-class comparison with `transformers` and an lm-eval check through `serve` (issues #608, #617, #533).

## hardware

One GPU of the node; the row does not use tensor or expert parallelism.

## verification

The reference applies the checkpoint's static input scales (`--dequantize-fp8`); the lm-eval leg runs through our `serve` against `transformers` loading the original checkpoint. Numbers are on issues #617 and #533.

## limits

- Tensor-parallel FP8 dense rows have not been run.

