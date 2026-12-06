---
title: DeepSeek-R1 (671B, FP8)
family: DeepSeek
precision: FP8 128x128 block weights, bf16 latent KV
parallelism: TP1 + EP8 + DP attention
status: supported
order: 1
model_type: deepseek_v3
primary: deepseek-r1-ep8
confs: deepseek-r1-l3, deepseek-r1-l4, deepseek-r1-l8-ep8, deepseek-r1-l16-ep8, deepseek-r1-l32-ep8, deepseek-r1-ep8
issues: 747, 748, 604, 664
evidence: accepted 2026-12-06; results reported on #747 and #748, no saved report in the repository; the confs and the reference loader are in the repository
scoreboard_model: deepseek-r1
serve_extra: --dp-attention --weights <checkpoint-dir>
matrix: mla
summary: Build, tune, serve and verify the full 61-layer DeepSeek-R1 on eight gfx950 GPUs from the original FP8 checkpoint, with the depth ladder that led to it.
---

## status

DeepSeek-R1 at full depth (61 layers: 3 dense and 58 mixture-of-experts layers, 256 routed experts each)
runs on eight GPUs with the experts split by expert parallelism (EP8) and the attention data-parallel
(DP attention), from the original FP8 checkpoint: the weights are streamed from the published shards,
no converted or dequantized copy exists anywhere in the recipe. It was accepted by the project owner on
2026-12-06 on the numbers of section 4 (issue #747, with the reference and results on #748).

Not done, said plainly: R1 is verified at TP1 + EP8 only, no tensor-parallel or hybrid TP + EP row of
this model has been run; throughput beyond the
measured 13 tokens/s of one request is not an acceptance item and is the performance work (section 5);
the compact dispatch (`--compact`, issue #664) is an option that was verified on the four-layer cut, not
on the full-depth acceptance run; a mixed (chunked-prefill) function of R1 is not on the verified path
(issues #663, #691).

## hardware

Eight MI350-series GPUs (gfx950), one process per rank, TP1 + EP8: each GPU holds one eighth of the
256 routed experts of every MoE layer (about 76 GiB of FP8 experts) plus the replicated attention,
shared-expert, embedding, head and dense-layer weights (about 18 GiB). The attention is data-parallel
(`--dp-attention`): every rank attends over its own requests and the ranks exchange the routed rows by
all-to-all (`--dispatch`, static slots; `--compact` is the compact variant).

Measured footprint (acceptance run, issue #747, host reading after load and smoke): 112.7 GiB in use
on each of the 8 GPUs (of about 288 GiB of device memory), with all HIP graphs captured. The load
(weights streamed from the checkpoint) took 85 s to a listening server. The checkpoint itself is 641 GiB
on disk; a 61-layer build ignores the multi-token-prediction layer that the checkpoint also carries.

The acceptance build used a profile (decode batch 1/1/8, tokens 1/256/2048, sequence 1/1024/8192) so the
KV pool holds a 5-shot prompt plus 4096 generated tokens; pass it with `--profile <profile.json>` to
`tune` and `build` when you need long sequences.

## recipe

The conf `deepseek-r1-ep8.conf` uses a bring-up tune (`--first 1 --validate none`): the first runnable
kernel point per key, validated end to end by the comparison with `transformers`. The acceptance
run used a validated catalog (a halving search whose finalists were checked against the CPU
reference) at the real expert shapes; its `tune` takes the shapes of the plan instead of the model
(`tune --shapes <shapes.json> --resume --devices 0,1,2,3,4,5,6,7`), as issue #747 describes. The
ladder rows used the bring-up catalog, which needs `--allow-unvalidated-kernels` on `build`
and `serve` warns that kernels are unvalidated.

Eight rank artifacts are written (`model.rie.rank0` to `model.rie.rank7`); `serve` reads them by the
one name `model.rie`. Chat endpoint example for this reasoning model (the answer is followed by its
reasoning in `reasoning_content`):

```bash
curl -s http://127.0.0.1:8000/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{"model": "DeepSeek-R1", "messages": [{"role": "user", "content": "Where is Paris?"}], "max_tokens": 512, "temperature": 0}'
```

The depth ladder (rows `l3`, `l4`, `l8-ep8`, `l16-ep8`, `l32-ep8`, `ep8`) uses the same checkpoint
directory with `--first-layers N` (the tensors of the other layers are ignored). Run the ladder
when bringing up a new machine or a new commit: each rung is a teacher-forced comparison with
`transformers` at that depth, so a defect shows at the shallowest rung that has the layer type.

## verification

Reference: `reference_logits.py --dequantize-fp8 [--layers N]`, the in-memory loader of issue #748:
every parameter is filled from the original shards one tensor at a time (E4M3 times the stored scale
in float32, rounded once to bf16; the fused expert tensors stacked; the router kept in float32), tensors
beyond layer N and the multi-token-prediction layer ignored, any unconsumed tensor an error. At four
layers every parameter and buffer is bit-equal to what `from_pretrained` loads from a dequantized copy,
and the logits of every case are byte-identical. The 61-layer reference took 1514 s and a peak of 1872 GB
of host memory, no disk.

Accepted results at full depth, through `serve --ep 8 --dp-attention` on 8 GPUs (issue #748, comment of
the acceptance on 2026-12-06):

| check | setting | result |
|---|---|---|
| GSM8K, flexible-extract | lm-eval 0.4.13, chat template, reasoning on, `max_gen_toks` 4096, 200 items, temperature 0, 5-shot | **0.965** (193 of 200) |
| GSM8K, strict-match | same run | 0.875 (175 of 200) |
| MMLU 5-shot | 15 questions per subject, 855 questions, loglikelihood through the completions endpoint | **0.8795** +/- 0.0108 (1 standard error) |
| MMLU zero-shot | lm-eval default for `mmlu`, same 855 questions | 0.8807 +/- 0.0107 |
| HIP graphs | captured at load | 136 captures, 0 eager buckets |
| text | smoke prompts through chat, greedy | correct answers read by hand (for example the capital of France) |
| decode speed | one request, 256 tokens, includes prefill | 13 tokens/s |
| clean-main rerun (window B9) | main binary with the artifacts rebuilt from main and the barrier key re-tuned; GSM8K as above | flexible-extract 0.96 +/- 0.0139, strict-match 0.87 +/- 0.0238: the same as the run above within the intervals; 136 captures, 0 eager buckets, 12 tokens/s for one request |

Why strict-match is lower: the strict filter reads the answer after `#### N`. A reasoning model often
writes `\boxed{N}` or `#### **N**`; reading the logged samples by hand, 18 of the 25 strict misses
were correct answers in those forms (193 of 200 are right by the flexible filter, and no item is right
by strict and wrong by flexible). The flexible-extract score is the acceptance metric for this reason.
The sample is 200 and 855 items, so the intervals are about 3 and 2 points wide: the checks find gross
errors, not differences below a point. An earlier GSM8K run on a different batch composition gave 0.96
(flexible) and 0.89 (strict): greedy outputs of a few near-tied items change with the neighbours in a
batch of ragged lengths (decode logprob differences of 0.15 to 0.31 at the first divergence).

The two MMLU settings differ in the shots: the lm-eval default for the `mmlu` task is zero-shot, so
the 5-shot run passes `--num_fewshot 5`. A serve rejects a loglikelihood request whose logprob bytes
exceed its bound (4 GiB by default; a 5-shot prompt of 2500 tokens costs about 1.3 GB): the MMLU 5-shot
run used `--max-logprob-bytes 17179869184` (16 GiB) on `serve` and a client concurrency of 8.

The full-depth teacher-forced logits row (`deepseek-r1-ep8`) is the diagnostic; the lm-eval numbers
above are the acceptance.

## limits

- Only TP1 + EP8 is verified. Do not use `--tp` for this model: no row of it has been run.
- The static dispatch holds `[ranks, tokens, top-k, hidden]` slots (1.75 GiB per slot at 2048 tokens): the
  largest prefill chunk is bounded by the profile's token bucket (2048 in the acceptance build).
- Do not run the full-depth row with `HIP_VISIBLE_DEVICES` narrowed below the eight GPUs: `--ep 8`
  needs all eight.
- Ragged decode batches can change greedy outputs at near-ties (see section 4); fixed-size batches and
  eight identical copies give identical outputs.
- Decode speed is not yet an optimized figure; do not quote 13 tokens/s as a performance result.
- Speculative decoding, guided decoding and beam search are not implemented for any model (the
  feature matrix marks them `-`).

## performance

Measured on the clean-main rerun (window B9, issue #747), eight GPUs, closed loop, streaming, synthetic
dataset with 128 input and 256 requested output tokens and 2C requests per row. The artifact was built
with the acceptance profile, whose decode batch maximum is 8, so rows above C=8 would only queue; C=8, 16
and 32 are not measured yet. Output tokens per run are below the requested number because the synthetic
prompts end the stream early on an end-of-sequence token: tokens/s counts the tokens actually produced.
No request failed.

| concurrency | tokens/s | tokens/s per GPU | TTFT p50 / p99 (ms) | TPOT p50 / p99 (ms) |
|---:|---:|---:|---:|---:|
| 1 | 12.96 | 1.62 | 323 / 325 | 75.6 / 75.9 |
| 2 | 20.01 | 2.50 | 436 / 558 | 77.0 / 79.0 |
| 4 | 42.16 | 5.27 | 432 / 563 | 78.9 / 80.8 |

Reading: the time per output token stays at 76 to 79 ms for concurrency up to 4 while the aggregate
throughput scales almost linearly, so at these batch sizes the engine is bound by the cost of one decode
step, not by throughput. Source: the issue comment of the B9 window; the per-run files are kept with the
window's results, not in the repository.
