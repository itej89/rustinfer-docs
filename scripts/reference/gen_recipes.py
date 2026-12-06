#!/usr/bin/env python3
"""The Recipes section: one page per model (recipe-<slug>.md) and the index
(recipes.md), from the rustinfer repository's single source of truth.

Reads, from the checkout named by RUSTINFER_SRC:
  scripts/verify/models/*.conf   one file per verified model row: checkpoint repository and
                                 revision, class, parameters, BUILD_FLAGS, RUN_FLAGS, TUNE, the
                                 reference method, and the comments that give the context;
  docs/testing.md                the tolerance classes;
  docs/feature-matrix.md         the MLA/DSA rows quoted on the DeepSeek and GLM pages;
  crates/rustinfer-frontend/src/arch/mod.rs   the model types the frontend registers;
  git log of each conf           the change log of the recipe.
And, from this site, content/recipes/<slug>.md: the hand-written overlay of one page (a header
naming the conf basenames it covers, status, parallelism and the issues; the sections `status`,
`hardware`, `verification`, `limits` that the page appends to the generated ones). The live
performance block comes from perfdata.py (the scoreboard's history store) when it exists.

The commands are generated from the conf, so a page cannot disagree with the verified row. The
script stops when a conf has no overlay, an overlay names a conf that does not exist, or the
generated text names a host, a home path, a token or a vendor."""
import re
import subprocess
import sys

from common import CONTENT, RUSTINFER, SITE, WEB, commit, header, write

sys.path.insert(0, str(SITE))

OVERLAYS = CONTENT / "recipes"
CONFS = RUSTINFER / "scripts/verify/models"
SECTION = "Recipes"
STATUS_WORDS = {"supported": "Supported", "partly": "Partly supported",
                "not-verified": "Recipe not verified"}
BANNED = re.compile(
    r"(aiter|hipblaslt|rccl|\bmori\b|vllm|sglang|tensorrt|nvidia|google|\.dcgpu|\.rck\b|cv350|"
    r"vpolamre|/home/|/workspace|/tmp/|ghp_|hf_[A-Za-z0-9]{10}|token=|password)", re.I)


def fail(msg):
    sys.exit(f"gen_recipes: {msg}")


def clean(text, where):
    """Paths of the work area are generic; anything else banned stops the build."""
    text = re.sub(r"/workspace/[\w./-]*", "<work-dir>", text)
    m = BANNED.search(text)
    if m:
        fail(f"{where}: banned text {m.group(0)!r}")
    return text


# ---------------------------------------------------------------- the sources

def parse_conf(path):
    d = {"file": path.stem, "comments": []}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            d["comments"].append(line.lstrip("# ").rstrip())
        elif "=" in line:
            k, _, v = line.partition("=")
            d[k.strip()] = v.strip()
    return d


def parse_overlay(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        fail(f"{path.name}: no header")
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    sections, cur = {}, None
    for line in m.group(2).splitlines():
        h = re.match(r"## (\w+)\s*$", line)
        if h:
            cur = h.group(1)
            sections[cur] = []
        elif cur:
            sections[cur].append(line)
    meta["sections"] = {k: "\n".join(v).strip() for k, v in sections.items()}
    meta["slug"] = path.stem
    meta["confs"] = [c.strip() for c in meta["confs"].split(",") if c.strip()]
    return meta


def registered_model_types():
    src = (RUSTINFER / "crates/rustinfer-frontend/src/arch/mod.rs").read_text(encoding="utf-8")
    block = src.split("const REGISTRY", 1)[1].split("];", 1)[0]
    return set(re.findall(r'\(\s*"([a-z0-9_]+)"\s*,', block))


def tolerance_rows():
    rows = []
    for line in (RUSTINFER / "docs/testing.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"\| (bf16|fp8) \| (.*?) \| (<= [\d.e-]+) \| (>= [\d.]+) \| ([\d.]+) \|$", line)
        if m:
            rows.append(m.groups())
    return rows


def mla_bullets():
    lines = (RUSTINFER / "docs/feature-matrix.md").read_text(encoding="utf-8").splitlines()
    out, on = [], False
    for line in lines:
        if line.startswith("**MLA and DSA models"):
            on = True
            continue
        if on and line.startswith("- "):
            out.append(line)
        elif on and out and not line.strip():
            break
    return out


def conf_history(conf):
    try:
        out = subprocess.check_output(
            ["git", "-C", str(RUSTINFER), "log", "--follow", "--format=%h|%ad|%s", "--date=short",
             "--", f"scripts/verify/models/{conf}.conf"], text=True)
    except Exception:  # noqa: BLE001
        return []
    rows = []
    for line in out.splitlines():
        h, d, s = line.split("|", 2)
        rows.append((d, h, s))
    return rows


# ---------------------------------------------------------------- the commands

CKPT = "<checkpoint-dir>"


def tune_args(c):
    mode = c.get("TUNE", "first")
    extra = {"first": " --first 1", "full": "", "0": "", "none": " --first 1 --validate none"}[mode]
    return mode, extra


def commands(c, ov):
    mode, tune_extra = tune_args(c)
    layers = f" --first-layers {c['FIRST_LAYERS']}" if c.get("FIRST_LAYERS") else ""
    bflags = (" " + c["BUILD_FLAGS"]) if c.get("BUILD_FLAGS") else ""
    rflags = (" " + c["RUN_FLAGS"]) if c.get("RUN_FLAGS") else ""
    sextra = (" " + ov["serve_extra"]) if ov.get("serve_extra") else ""
    lines = ["# 1. the checkpoint, as published (no conversion, no copy)"]
    if c["REVISION"] == "local":
        lines.append("# synthetic checkpoint written by `rustinfer build --hf-config ... "
                     "--synthetic-weights`; see the conf comments below")
    else:
        rev = "" if c["REVISION"] == "main" else f" --revision {c['REVISION']}"
        lines.append(f"hf download {c['REPO']}{rev} --local-dir {CKPT}")
    lines += ["", "# 2. tune for the checkpoint's kernel keys"
              + (" (bring-up tune: the comparison with the reference is the validation)"
                 if mode == "none" else "")]
    if mode == "0":
        lines.append("# this row builds without a catalog (TUNE=0)")
    else:
        lines.append(f"rustinfer tune --target gfx950 --model {CKPT}{layers}{bflags}{tune_extra} "
                     "--out catalog-gfx950.json")
    allow = " --allow-unvalidated-kernels" if mode == "none" else ""
    cat = "" if mode == "0" else " --catalog catalog-gfx950.json"
    lines += ["", "# 3. build the artifact",
              f"rustinfer build --model {CKPT} --target gfx950{cat}{layers}{bflags}{allow} "
              "--out model.rie",
              "", "# 4. serve it",
              f"rustinfer serve model.rie --target gfx950 --port 8000{rflags}{sextra}"]
    return "\n".join(lines)


def curl_block(c):
    return ("curl -s http://127.0.0.1:8000/v1/completions -H 'Content-Type: application/json' \\\n"
            f"  -d '{{\"model\": \"{c['NAME']}\", \"prompt\": \"The capital of France is\", "
            "\"max_tokens\": 32, \"temperature\": 0}'")


def hardware_facts(c):
    f = c.get("BUILD_FLAGS", "") + " " + c.get("RUN_FLAGS", "")
    ep = re.search(r"--ep (\d+)", f)
    tp = re.search(r"--tp (\d+)", f)
    gpus = int(ep.group(1)) if ep else int(tp.group(1)) if tp else 1
    par = []
    if tp:
        par.append(f"TP{tp.group(1)}")
    if ep:
        par.append(f"EP{ep.group(1)}")
    if "--dispatch" in f:
        par.append("dispatch " + ("compact" if "--compact" in f else "static"))
    return gpus, " + ".join(par) or "single GPU"


def scoreboard_path(model):
    """The scoreboard's per-model page (site-root relative), from perfdata.models_info once the
    restructured scoreboard is on the branch; None before."""
    try:
        import perfdata
        if not hasattr(perfdata, "models_info"):
            return None
        for e in perfdata.models_info(perfdata.load(), perfdata.status()):
            if e["key"] == model:
                return e["path"]
    except ImportError:
        return None
    return None


def perf_block(ov):
    model = ov.get("scoreboard_model")
    try:
        import perfdata
        sweeps = perfdata.latest_sweeps(perfdata.load().get(model, [])) if model else {}
    except Exception:  # noqa: BLE001
        sweeps = {}
    if not sweeps:
        return ("Not measured yet. The scoreboard holds no serve sweep for this recipe; when one "
                "is recorded this block shows its concurrency, throughput, time to first token "
                "and time per output token.")
    out = []
    for cid, s in sorted(sweeps.items()):
        pts = s["points"]
        cfg = s["config"]
        ds = pts[0].get("dataset", {})
        out.append(f"Config `{cid}`, run {s['date_utc']}"
                   + (f", milestone {s['milestone']}" if s.get("milestone") else "") + ".")
        out.append("")
        out.append("| concurrency | tokens/s | tokens/s per GPU | TTFT p50 / p99 (ms) "
                   "| TPOT p50 / p99 (ms) | failed |")
        out.append("|---:|---:|---:|---:|---:|---:|")
        for p in pts:
            out.append(f"| {p['concurrency']} | {p['tokens_per_s_total']:.1f} "
                       f"| {p['tokens_per_s_per_gpu']:.1f} "
                       f"| {p['ttft_ms']['p50']:.0f} / {p['ttft_ms']['p99']:.0f} "
                       f"| {p['tpot_ms']['p50']:.1f} / {p['tpot_ms']['p99']:.1f} "
                       f"| {p.get('failed_requests', 0)} |")
        out.append("")
        out.append(f"Dataset: {ds.get('input_tokens')} input and {ds.get('output_tokens')} output "
                   f"tokens, {ds.get('requests')} requests; commit "
                   f"`{pts[-1]['provenance']['git_sha'][:9]}`. "
                   f"Command shape: `rustinfer bench throughput --url http://127.0.0.1:8000 "
                   f"--dataset synthetic:in={ds.get('input_tokens')},out={ds.get('output_tokens')},"
                   f"n={ds.get('requests') if len({p['dataset'].get('requests') for p in pts}) == 1 else '<requests>'} --concurrency <C> --json-out sweep-<C>.json`.")
        out.append("")
    path = scoreboard_path(model)
    if path:
        out.append(f"All records: [Scoreboard]({path}#model), per operator "
                   f"([#operator]({path}#operator)), per kernel ([#kernel]({path}#kernel)), "
                   f"executive view ([#performance]({path}#performance)).")
    elif (CONTENT / "scoreboard.md").exists():
        out.append(f"All records: [Scoreboard](scoreboard.html#{model}).")
    return "\n".join(out)


# ---------------------------------------------------------------- pre-tuned catalogs

def pretuned_entries():
    """pretuned/INDEX.md of the rustinfer checkout: a table with the header
    `model | target | config | CURRENT | status | identity | date | iterations | ... | freshness`,
    one row per config; absent until the first catalog is committed."""
    path = RUSTINFER / "pretuned/INDEX.md"
    if not path.exists():
        return []
    rows, head = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and cells[0].lower() == "model":
            head = [c.lower() for c in cells]
            continue
        if head is None or set("".join(cells)) <= set("-: "):
            continue
        r = dict(zip(head, cells))
        cur = r.get("current", "none")
        m = re.search(r"/(\d{4}-\d{2}-\d{2})_([^/\s]+)/?$", cur)
        r["current"] = cur
        r["iter_date"], r["label"] = (m.group(1), m.group(2)) if m else ("", "")
        rows.append(r)
    return rows


def pretuned_flag_exists():
    """`build --pretuned` is offered only once the CLI source has it."""
    return "pretuned" in (RUSTINFER / "crates/rustinfer-cli/src/cli.rs").read_text(encoding="utf-8")


def pretuned_line(confs, entries):
    repos = {c["REPO"] for c in confs}
    mine = [e for e in entries if e.get("model") in repos and e.get("target") == "gfx950"]
    if not mine:
        return "Pre-tuned: no pre-tuned catalog yet: run the tune above."
    out = []
    for e in sorted(mine, key=lambda e: e["config"]):
        if e["label"]:
            cur = (f"current iteration `{e['label']}` of {e['iter_date']}, **{e['status']}**"
                   f", {e.get('freshness', '')}; "
                   + (f"use it with `rustinfer build --model {CKPT} --target gfx950 "
                      f"--pretuned {e['config']} ...`" if pretuned_flag_exists() else
                      f"the catalog is in the rustinfer repository at `{e['current']}`; "
                      "`build --pretuned` is not available yet: decompress `catalog.json.xz` there "
                      "(`xz -dc catalog.json.xz > catalog-gfx950.json`) and pass the file with "
                      "`--catalog`"))
        else:
            cur = (f"no accepted iteration yet (**{e['status']}**, latest {e.get('date', '')}): "
                   "run the tune above")
        out.append(f"- config `{e['config']}`: {cur}.")
    return "Pre-tuned catalogs (from `pretuned/INDEX.md`):\n\n" + "\n".join(out)


# ---------------------------------------------------------------- one page

def conf_table(confs):
    rows = ["| conf | checkpoint | revision | class | params (B) | build flags | run flags | tune |",
            "|---|---|---|---|---:|---|---|---|"]
    for c in confs:
        flags = " ".join(x for x in (
            (f"--first-layers {c['FIRST_LAYERS']}" if c.get("FIRST_LAYERS") else ""),
            c.get("BUILD_FLAGS", "")) if x) or "none"
        rev = c["REVISION"] if len(c["REVISION"]) < 14 else c["REVISION"][:12] + "..."
        rows.append(f"| `{c['file']}` | `{c['REPO']}` | `{rev}` | {c.get('CLASS', 'bf16')} "
                    f"| {c['PARAMS_B']} | `{flags}` | `{c.get('RUN_FLAGS') or 'none'}` "
                    f"| {c.get('TUNE', 'first')} |")
    return "\n".join(rows)


REF_TEXT = {
    "1": "the reference decodes the FP8 weights times their stored scales in memory, one tensor "
         "at a time from the original shards (`reference_logits.py --dequantize-fp8`), and runs "
         "`transformers` on the CPU in bf16",
    "mx": "the reference decodes the packed MXFP4 weights from the OCP MX specification "
          "(`--dequantize-mx`) and runs `transformers` on the CPU in bf16",
    "0": "`transformers` loads the checkpoint as published and runs on the CPU in bf16",
}


def page(ov, confs, types, pretuned=()):
    primary = next(c for c in confs if c["file"] == ov.get("primary", ov["confs"][-1]))
    sec = ov["sections"]
    status = ov["status"]
    gpus, par = hardware_facts(primary)
    mt = ov.get("model_type", "")
    out = [header(ov["title"], SECTION, int(ov.get("order", 50)), ov["summary"],
                  group=ov["family"], script="gen_recipes.py"), f"# {ov['title']}", ""]
    out += [f"Generated from the verify confs of the rustinfer repository ({', '.join('`' + c['file'] + '.conf`' for c in confs)}) "
            f"at commit `{commit().split()[0]}`, with the hand-written overlay `content/recipes/{ov['slug']}.md`. "
            "Commands are placeholders: `<checkpoint-dir>` is the directory of the downloaded checkpoint.", ""]

    out += ["## 1. What it is and its status", "",
            f"**Status: {STATUS_WORDS[status]}**"
            + (f" ({ov['evidence']})" if ov.get("evidence") else "") + ". "
            + ("Status from the 2026-12-04 audit, not re-checked against current main. "
               if ov.get("audit_only") == "yes" else "")
            + f"Precision: {ov['precision']}. Parallelism: {ov['parallelism']}.", ""]
    if mt:
        ok = mt in types
        out += [f"Frontend: model type `{mt}` is "
                + ("registered in the frontend." if ok else
                   "**not registered in the frontend**: `build` refuses it by name "
                   "(`model_type {} is not supported`).".format(mt)), ""]
    if sec.get("status"):
        out += [sec["status"], ""]
    if ov.get("issues"):
        out += ["Tracking: " + ", ".join(f"#{n.strip()}" for n in ov["issues"].split(",")) + ".", ""]
    out += [conf_table(confs), ""]

    out += ["## 2. Hardware and parallelism", "",
            f"Target: gfx950 (AMD Instinct MI350 series). GPUs for the primary row "
            f"(`{primary['file']}`): {ov.get('gpus', gpus)}. Parallelism: {par}.", ""]
    if sec.get("hardware"):
        out += [sec["hardware"], ""]

    out += ["## 3. The recipe", "", pretuned_line(confs, pretuned), "",
            f"Checkpoint: `{primary['REPO']}`"
            + (f" at revision `{primary['REVISION']}`" if primary["REVISION"] not in ("main", "local")
               else " (the conf does not pin a revision)" if primary["REVISION"] == "main" else "")
            + ". The original checkpoint is read as published: no conversion, no dequantized or cast "
            "copy.", "", f"Commands for `{primary['file']}`, in order:", "",
            "```bash", commands(primary, ov), "```", "", "Ask the server:", "", "```bash",
            curl_block(primary), "```", "", "The throughput line recorded on the scoreboard "
            "(the dataset and the concurrency list of each recorded sweep are in section 5):", "",
            "```bash",
            "rustinfer bench throughput --url http://127.0.0.1:8000 \\\n"
            "  --dataset synthetic:in=<input-tokens>,out=<output-tokens>,n=<requests> \\\n"
            "  --concurrency <C> --json-out sweep-<C>.json", "```", ""]
    others = [c for c in confs if c is not primary]
    if others:
        out += ["Other rows of this page differ only in these flags (tune, build and serve lines "
                "as above):", "", "| conf | tune | build | serve |", "|---|---|---|---|"]
        for c in others:
            cmd = commands(c, ov).splitlines()
            pick = lambda key: next((x for x in cmd if x.startswith(key)), "-")  # noqa: E731
            out.append(f"| `{c['file']}` | `{pick('rustinfer tune').replace('rustinfer tune --target gfx950 --model <checkpoint-dir>', '...')}` "
                       f"| `{pick('rustinfer build').replace('rustinfer build --model <checkpoint-dir> --target gfx950', '...')}` "
                       f"| `{pick('rustinfer serve').replace('rustinfer serve model.rie --target gfx950 --port 8000', '...')}` |")
        out.append("")
    if sec.get("recipe"):
        out += [sec["recipe"], ""]
    comments = [x for c in confs for x in c["comments"]]
    if primary["comments"]:
        out += ["Context written in the conf of the primary row:", "", "> " +
                " ".join(primary["comments"]), ""]

    out += ["## 4. Verification", ""]
    tol = {r[0]: r for r in tolerance_rows()}
    for c in confs:
        cls = c.get("CLASS", "bf16")
        ref = REF_TEXT.get(c.get("REF_DEQUANTIZE", "0"), REF_TEXT["0"])
        t = tol.get(cls)
        tolt = (f"mean KL {t[2]}, margin-aware top-1 {t[3]}" if t else
                "the element-grid class of an MXFP4 pool (see the testing document)")
        out.append(f"- `{c['file']}`: class **{cls}** ({tolt}); {ref}"
                   + (f"; activations quantized like the build (`{c['REF_ACTIVATIONS']}`)"
                      if c.get("REF_ACTIVATIONS") else "") + ".")
    out += ["", "A row is the teacher-forced comparison of the gfx950 run against the reference's "
            "tokens: `short` (32 positions after \"The capital of France is\"), `long` (the next 64 "
            "tokens after a 1024-token prompt), `ppl` (320 positions) and `batch` (4 rows at once), "
            "reported as top-1 agreement, margin-aware agreement, mean and max KL and perplexity "
            "under both. Served text is read by hand; lm-eval runs through `serve` where a "
            "row says so.", ""]
    if sec.get("verification"):
        out += [sec["verification"], ""]

    live = perf_block(ov)
    if sec.get("performance"):
        live = "" if live.startswith("Not measured yet") else live
        out += ["## 5. Performance", "", live if live else sec["performance"], ""]
    else:
        out += ["## 5. Performance", "", live, ""]

    out += ["## 6. Known limits and refusals", ""]
    if sec.get("limits"):
        out += [sec["limits"], ""]
    if ov.get("matrix") == "mla":
        out += ["From the feature matrix, for MLA and DSA models:", ""] + mla_bullets() + [""]
    out += ["A combination the [feature matrix](features.html) does not mark supported is refused at "
            "build or at admission, never attempted; do not work around a refusal by casting or "
            "converting the checkpoint.", ""]

    out += ["## 7. Change log of this recipe", "",
            "Commits of the rustinfer repository that changed the conf of this recipe:", "",
            "| date | commit | change |", "|---|---|---|"]
    seen = set()
    hist = sorted({r for c in confs for r in conf_history(c["file"])}, reverse=True)
    for d, h, s in hist:
        if h in seen:
            continue
        seen.add(h)
        s = s.replace("|", "/")
        if BANNED.search(s):
            s = "(subject withheld)"
        out.append(f"| {d} | `{h}` | {s} |")
    if not hist:
        out.append("| - | - | no history available |")
    out.append("")
    text = "\n".join(out)
    return clean(text, ov["slug"])


def index(pages):
    out = [header("Recipes", SECTION, 1,
                  "One page per model: how to tune, build, serve and verify it on gfx950, what it "
                  "scored and what it does not do; generated from the verify confs.",
                  script="gen_recipes.py"), "# Recipes", "",
           "Each page answers one question: how do I tune, build, serve and verify this model on "
           "gfx950 with rustinfer, what do I get, and what are its limits. The commands come from "
           "the verify conf of each row (`scripts/verify/models/*.conf` in the rustinfer "
           "repository), so a recipe cannot differ from the row that was verified. Results come "
           "from saved reports and issue comments; where nothing is recorded the page says "
           "\"not measured yet\" or \"recipe not verified\". Throughput is on the "
           + ("[Scoreboard](scoreboard.html)" if (CONTENT / "scoreboard.md").exists() else "scoreboard")
           + ".", "",
           "Status: **Supported** (a verified row on gfx950), **Partly supported** (some rows "
           "verified, others not run or refused), **Recipe not verified** (no passing row; the "
           "commands are the conf's, not a claim).", ""]
    by_family = {}
    for ov, confs in pages:
        by_family.setdefault(ov["family"], []).append((ov, confs))
    for fam in sorted(by_family, key=lambda f: min(int(o["order"]) for o, _ in by_family[f])):
        out += [f"## {fam}", "", "| model | status | precision | parallelism | rows |", "|---|---|---|---|---:|"]
        for ov, confs in sorted(by_family[fam], key=lambda x: int(x[0]["order"])):
            out.append(f"| [{ov['title']}](recipe-{ov['slug']}.html) | {STATUS_WORDS[ov['status']]} "
                       f"| {ov['precision']} | {ov['parallelism']} | {len(confs)} |")
        out.append("")
    return clean("\n".join(out), "index")


def main():
    types = registered_model_types()
    confs = {p.stem: parse_conf(p) for p in sorted(CONFS.glob("*.conf"))}
    overlays = [parse_overlay(p) for p in sorted(OVERLAYS.glob("*.md"))]
    covered = {}
    for ov in overlays:
        for name in ov["confs"]:
            if name not in confs:
                fail(f"{ov['slug']}: names the conf {name}, which does not exist")
            if name in covered:
                fail(f"{name} is covered by {covered[name]} and {ov['slug']}")
            covered[name] = ov["slug"]
        if ov["status"] in ("supported", "partly") and not ov.get("evidence"):
            fail(f"{ov['slug']}: a verified status needs an evidence line")
        if ov["status"] not in STATUS_WORDS:
            fail(f"{ov['slug']}: status {ov['status']}")
    missing = sorted(set(confs) - set(covered))
    if missing:
        fail("confs without an overlay: " + ", ".join(missing))
    pages = []
    pretuned = pretuned_entries()
    for ov in overlays:
        cs = [confs[n] for n in ov["confs"]]
        write(f"recipe-{ov['slug']}.md", page(ov, cs, types, pretuned))
        pages.append((ov, cs))
    write("recipes.md", index(pages))


if __name__ == "__main__":
    main()
