---
title: TinyLlama-1.1B-Chat (the acceptance model: bf16, KV storage, MXFP4)
family: TinyLlama
precision: bf16; fp8 and MXFP4 KV; MXFP4 weights
parallelism: single GPU
status: partly
order: 30
model_type: llama
primary: tinyllama-1.1b
confs: tinyllama-1.1b, tinyllama-1.1b-kv-fp8-tensor, tinyllama-1.1b-kv-fp8-group, tinyllama-1.1b-kv-fp8-tensor-lowprec, tinyllama-1.1b-kv-mxfp4, tinyllama-1.1b-kv-mxfp4-lowprec, tinyllama-1.1b-mxfp4-bf16base, tinyllama-1.1b-mxfp4-w4a16, tinyllama-1.1b-mxfp4-w4a8, tinyllama-1.1b-mxfp4-w4a4
issues: 120, 14, 176, 178, 601, 585
evidence: the four acceptance sets: docs/feature-matrix.md and docs/gpu-testing.md (#120); the MXFP4 weight rows reported on #601, no saved report in the repository
summary: TinyLlama-1.1B as the small acceptance model: bf16, fp8 and MXFP4 KV storage, the low-precision attention and MXFP4 weights with three activation recipes.
---

## status

TinyLlama is the model of the Release 1 acceptance run (`scripts/gpu/r1_acceptance.sh`, issue #120): bf16, fp8 KV, MXFP4 KV and `--precision mxfp4` all pass on gfx950 with HIP graph replay of the static batch's buckets (issue #178). The verify confs add the KV storage variants (per-tensor and group-scaled fp8, MXFP4, and the low-precision attention over the fp8-tensor and MXFP4 pools) and the dense MXFP4 recipes: the bf16 and W4A16 rows are recorded as passing and W4A8 as passing on an older tree, W4A4 has not been run (the end-to-end audit on issue #601 and #533), and the low-precision attention is an option, not the default.

## hardware

One GPU of the node; the row does not use tensor or expert parallelism.

## verification

The acceptance gate is margin-aware: the cpu run writes its greedy tokens and every step's logits, a gfx950 run teacher-forced on those tokens writes its logits, and `compare-logits` at the KV dtype's tolerance gives PASS or FAIL per step. Free-running token equality is reported, not gated. The tolerances and their derivation are in the repository's `docs/testing.md`.

## limits

- fp8 KV and MXFP4 KV are two values of one `--kv-dtype` and never combine.
- `--attention lowprec` is an option over fp8 and MXFP4 KV and not the default (issue #585).
- In-flight batching, chunked prefill and these KV dtypes: the feature matrix marks the pair `-`.

