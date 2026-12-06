---
title: Qwen3-VL-2B-Instruct (image + text)
family: Qwen
precision: bf16
parallelism: single GPU
status: supported
order: 15
model_type: qwen3_vl
confs: qwen3-vl-2b
issues: 488, 677, 699, 750
evidence: reported on #488, #677 and #699, no saved report in the repository; the image gate is scripts/verify/verify_image.sh
summary: Build, tune, serve and verify Qwen3-VL-2B-Instruct, text and images, on one gfx950 GPU.
---

## status

On one gfx950 GPU the text path (bf16 class) and the image path (`verify_image.sh`: pixels, vision embeddings and DeepStack features, teacher-forced logits) pass against `transformers`; served text, an HTTP image request and HIP graph capture (27 graphs, no eager bucket) were checked (issues #488, #677, #699). Tensor- and expert-parallel rows are tracked in issue #750.

## hardware

One GPU of the node; the row does not use tensor or expert parallelism.

## verification

Image checks (`docs/testing.md`, the image path): pixels within one 8-bit step, embeddings per row within 3% relative L2, logits at the bf16 class. Send an image as `media.image` (base64) in the request.

## limits

- The packed encoder handles one request at a time (issue #671).
- TP and EP: not run (issue #750).

