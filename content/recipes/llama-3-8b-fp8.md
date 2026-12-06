---
title: Meta-Llama-3-8B-Instruct-FP8
family: Llama
precision: FP8 weights
parallelism: single GPU
status: supported
order: 21
model_type: llama
confs: llama-3-8b-fp8
issues: 550, 604
evidence: reported on #550 and #604, no saved report in the repository
summary: Build, tune, serve and verify the FP8 Llama-3-8B-Instruct from the original checkpoint on one gfx950 GPU.
---

## status

Recorded as a passing dense-FP8 row on one gfx950 GPU in the end-to-end audit on issue #533 (rows of issues #550 and #604).

## hardware

One GPU of the node; the row does not use tensor or expert parallelism.

## limits

- Tensor-parallel FP8 dense rows have not been run.

