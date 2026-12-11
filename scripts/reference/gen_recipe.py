#!/usr/bin/env python3
"""The Recipe view of the Scoreboard (library of gen_board.py): the exact reproduction of a
run, generated from its recorded configuration and dataset in the order of the rustinfer
README quick start. The recipe names no machine: the checkpoint is <checkpoint-dir>, the
server is localhost, outputs are relative file names, and the milestone text is not copied.
Design: content/perf-board-design.md, "The recipe"."""
import html
import json
import re

CHECKPOINT = "<checkpoint-dir>"
PORT = 8000
SCHEDULER = "guaranteed_no_evict"  # DP attention serves in-flight batches with this scheduler; without it 8K prompts are refused
QUICK_START = "https://github.com/itej89/rustinfer#quick-start"

BUCKET = re.compile(r"(\w+)\s+(\d+)\.\.(\d+)\s+\(opt\s+(\d+)\)")


def profile_json(bucket_policy):
    """The shape profile of the quick start from a recorded bucket policy
    ("batch 1..128 (opt 64), num_tokens 1..2048 (opt 2048), seq_len 1..9216 (opt 8192)"); beam is 1 as the quick start writes it."""
    prof = {}
    for name, lo, hi, opt in BUCKET.findall(bucket_policy):
        prof[name] = {"min": int(lo), "opt": int(opt), "max": int(hi)}
    prof.setdefault("beam", {"min": 1, "opt": 1, "max": 1})
    order = ["batch", "num_tokens", "seq_len", "beam"]
    return json.dumps({k: prof[k] for k in order if k in prof} | {k: v for k, v in prof.items() if k not in order},
                      separators=(",", ":"))


def kv_flag(kv_text):
    """The `--kv-dtype` value a quantization field names: the word in parentheses ("fp8 e4m3, per-group scales (fp8-group)"
    -> fp8-group), else its first word (bf16)."""
    m = re.search(r"\(([a-z0-9-]+)\)\s*$", kv_text)
    return m.group(1) if m else kv_text.split()[0].rstrip(",")


def profile_name(cfg):
    """The profile file name: the recorded artifact profile (a file name only), else profile.json."""
    name = str(cfg.get("artifact_profile") or "profile.json").rsplit("/", 1)[-1]
    return name if re.fullmatch(r"[\w.-]+\.json", name) else "profile.json"


def parallel_flags(cfg):
    """The build flags of the parallel cut: `--ep N --dispatch [--compact]` or `--tp N`."""
    par = cfg["parallelism"]
    if par.get("ep", 1) > 1:
        flags = f"--ep {par['ep']} --dispatch"
        if cfg["dispatch"] == "compact":
            flags += " --compact"
        return flags
    return f"--tp {par.get('tp', 1)}" if par.get("tp", 1) > 1 else ""


def serve_flags(cfg):
    par = cfg["parallelism"]
    flags = []
    if par.get("ep", 1) > 1:
        flags.append(f"--ep {par['ep']}")
        if par.get("dp_attention"):
            flags.append("--dp-attention")
    elif par.get("tp", 1) > 1:
        flags.append(f"--tp {par['tp']}")
    flags += [f"--launches {cfg['launches']}", f"--scheduler {SCHEDULER}", f"--port {PORT}"]
    return " ".join(flags)


def steps(run, accuracy_samples=None):
    """[(title, note, code)] of the recipe of a run (perfdata.runs item): the commands, in quick-start order."""
    cfg = run["config"]
    target = cfg["target"]
    prof = profile_name(cfg)
    kv = kv_flag(cfg["quantization"]["kv_cache"])
    catalog = f"catalog-{target}.json"
    par = parallel_flags(cfg)
    isl, osl = run["workload"]
    ignore_eos = "ignore_eos" in run["milestone"].lower() or "ignore-eos" in run["milestone"].lower()
    bench = []
    for p in run["points"]:
        c, n = p["concurrency"], p["dataset"]["requests"]
        bench.append(f"rustinfer bench throughput --url http://localhost:{PORT} --dataset synthetic:in={isl},out={osl},n={n} "
                     f"--concurrency {c} --streaming" + (" --ignore-eos" if ignore_eos else ""))
    limit = accuracy_samples or 20
    out = [
        ("Build the binary",
         "The kernel compiler (`kc`) and the ROCm target; the pinned toolchain and LLVM are in the repository's quick start.",
         "cargo build --release --features kc,rocm"),
        ("Write the shape profile",
         f"The envelope the artifact is tuned and built for, read from the row's profile (max batch {cfg['profile']['max_batch']}; "
         f"{html.escape(cfg['profile']['bucket_policy'])}).",
         f"cat > {prof} <<'JSON'\n{profile_json(cfg['profile']['bucket_policy'])}\nJSON"),
        ("Tune the catalog on the device",
         f"Fills `{catalog}` with the measured best kernel per key for this envelope on {cfg['gpus']} GPUs; hours for a model of this "
         "size, resumable with `--resume`. The same KV dtype as the row, so the attention keys match.",
         f"rustinfer tune --target {target} --model {CHECKPOINT} --profile {prof} --kv-dtype {kv} "
         f"--devices 0-{cfg['gpus'] - 1} --out {catalog}"),
        ("Build the artifact",
         "One artifact per rank from the catalog; `build` refuses, naming the key, any kernel the catalog lacks. Weights stay in the "
         f"checkpoint's own format ({html.escape(cfg['quantization']['weights'])}).",
         f"rustinfer build --target {target} --model {CHECKPOINT} --profile {prof} --catalog {catalog} --kv-dtype {kv}"
         + (f" {par}" if par else "") + " --out model.rie"),
        ("Serve",
         f"{cfg['gpus']} ranks, rank 0 answers the OpenAI API; `--launches {cfg['launches']}` is what the row ran.",
         f"rustinfer serve model.rie --target {target} {serve_flags(cfg)}"),
        ("Check accuracy before any number",
         f"gsm8k through the server, {limit} samples, greedy, as the verification scripts run it; the row's own check is in the hero.",
         f"lm_eval --model local-chat-completions --model_args model=model,base_url=http://localhost:{PORT}/v1/chat/completions,"
         "num_concurrent=8,max_retries=5,tokenized_requests=False --apply_chat_template --fewshot_as_multiturn "
         f"--gen_kwargs max_gen_toks=4096,temperature=0 --tasks gsm8k --limit {limit}"),
        ("Run the sweep",
         f"One closed-loop run per measured point: ISL/OSL {isl}/{osl}, the request count of the row, streaming"
         + (", every request run to its full output (`--ignore-eos`)" if ignore_eos else "") + ".",
         "\n".join(bench)),
    ]
    return out


def inline(note):
    """Backticks in a step note become <code> (the note is HTML, not Markdown)."""
    return re.sub(r"`([^`]+)`", lambda m: f"<code>{m.group(1)}</code>", note)


def body(run, hf_id, accuracy_samples=None):
    """The Recipe view as HTML: an intro, numbered steps with copyable code blocks, and a note on the catalog."""
    cfg = run["config"]
    par = cfg["parallelism"]
    cut = (f"EP{par['ep']} with DP attention" if par.get("ep", 1) > 1 and par.get("dp_attention") else
           f"EP{par['ep']}" if par.get("ep", 1) > 1 else f"TP{par.get('tp', 1)}")
    intro = (f'<p class="sb-sub">Reproduces the hero run: <strong>{html.escape(hf_id)}</strong> on {cfg["gpus"]} x {html.escape(cfg["target"])}, '
             f'{html.escape(cut)}, {html.escape(cfg["dispatch"])} exchange, KV cache {html.escape(cfg["quantization"]["kv_cache"])}, '
             f'ISL/OSL {run["workload"][0]}/{run["workload"][1]}. The commands follow the '
             f'<a href="{QUICK_START}">rustinfer quick start</a> with the flags this row recorded; replace '
             f'<code>{html.escape(CHECKPOINT)}</code> with the downloaded checkpoint. Nothing here needs more than the binary, '
             f'the checkpoint and the GPUs.</p>')
    parts = [intro, '<ol class="sb-recipe">']
    for title, note, code in steps(run, accuracy_samples):
        parts.append(f'<li><h4>{html.escape(title)}</h4><p>{inline(note)}</p>'
                     f'<div class="sb-code"><button class="sb-copy" type="button" aria-label="Copy to clipboard">Copy</button>'
                     f'<pre><code>{html.escape(code)}</code></pre></div></li>')
    parts.append("</ol>")
    parts.append('<h4>What the catalog is</h4>'
                 '<p>The catalog is the tuner\'s record of the best kernel for every shape the profile needs: generator, version, '
                 'tuned point and code-object hash per key. <code>build</code> reads it to pick kernels and refuses a stale or missing '
                 'entry by name, so an artifact is reproducible from the catalog alone. The hash of the catalog each milestone ran on '
                 'is under Details, provenance.</p>')
    return "".join(parts)
