"""Loader of the rustinfer perf history: docs/perf/history/<model>.jsonl in the
rustinfer checkout (RUSTINFER_SRC), schema rustinfer-perf-history-v1, written by
`xtask perfboard ingest-sweep|ingest-op` and checked by `xtask perfboard check`.

The files hold our own measurements only. This module is the one reader the
Scoreboard page and the Recipes share:

    load(src=None)            {model: [record, ...]} sorted by (date_utc, concurrency)
    models(data)              the model names
    latest_sweeps(records)    {config_id: {"milestone", "date_utc", "config", "points": [...]}}
    runs(records)             the runs (config_id + milestone) of the serve sweeps, oldest first
    pretuned_index(src=None)  {catalog_sha256: {"path", "config", "iteration"}} (from each manifest.json: sha256, config, iteration; empty until the store exists)
    fusion_maps(src=None)     {model: [fusion map document, ...]} of docs/perf/fusion-maps/<model>/*.json, oldest first
    references(src=None)      {model: [series, ...]} of docs/perf/references/<model>.json: the published incumbent's points
                              with their provenance (schema rustinfer-perf-reference-v1, written by `xtask perfboard reference import`);
                              drawn dashed beside the measured rows, never merged into the history
    bounds(src=None)          {model: {config_id: document}} of docs/perf/bounds/<model>/<config_id>.json: the computed hardware
                              floor (schema rustinfer-perf-bound-v1, `kind: bound, computed: true`, written by `xtask perfboard bound`)
"""
import json
import os
import pathlib

SCHEMA = "rustinfer-perf-history-v1"
REFERENCE_SCHEMA = "rustinfer-perf-reference-v1"
BOUND_SCHEMA = "rustinfer-perf-bound-v1"
SPECULATION_METHODS = ("none", "mtp")
INCUMBENT_FRAMEWORK = "atom"  # owner decision 2026-12-11: the incumbent to beat is ATOM; SGLang is a second published series
SITE = pathlib.Path(__file__).resolve().parent
KINDS = {"serve_sweep", "op", "step_profile", "accuracy", "host_load", "host_step", "host_kv", "host_router"}
UNMEASURED = {"estimated", "model_derived", "predicted", "projected"}  # never a field of a measured record


def source(src=None):
    return pathlib.Path(src or os.environ.get("RUSTINFER_SRC", SITE.parent / "rustinfer")).resolve()


def load(src=None):
    """The records of every history file; a line that is not a v1 record stops the build."""
    out = {}
    folder = source(src) / "docs" / "perf" / "history"
    for path in sorted(folder.glob("*.jsonl")):
        recs = []
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            rec = json.loads(line)
            if rec.get("schema") != SCHEMA or "provenance" not in rec:
                raise SystemExit(f"perfdata: {path.name}:{n}: not a {SCHEMA} record with provenance")
            if rec.get("kind") not in KINDS or UNMEASURED & set(rec):
                raise SystemExit(f"perfdata: {path.name}:{n}: kind {rec.get('kind')!r} or an estimate field is not a measurement")
            recs.append(rec)
        recs.sort(key=lambda r: (r["date_utc"], r.get("concurrency", 0)))
        out[path.stem] = recs
    return out


def models(data):
    return sorted(data)


def sweeps(records):
    return [r for r in records if r["kind"] == "serve_sweep"]


CUSTOMER_WORKLOAD = (8192, 1024)  # input and output tokens of the customer workload (8K/1K)


def workload(rec):
    """(input tokens, output tokens) of a serve_sweep record: a first-class filter key."""
    return (rec["dataset"]["input_tokens"], rec["dataset"]["output_tokens"])


def workloads(records):
    """The (ISL, OSL) pairs present in the sweeps, ascending."""
    return sorted({workload(r) for r in sweeps(records)})


def default_workload(records):
    """The customer workload (8K/1K) when it has data, otherwise the workload of the latest sweep; None without sweeps."""
    present = sweeps(records)
    if not present:
        return None
    if CUSTOMER_WORKLOAD in {workload(r) for r in present}:
        return CUSTOMER_WORKLOAD
    return workload(max(present, key=lambda r: r["date_utc"]))


def runs(records, only=None):
    """The serve sweeps grouped by (config_id, milestone, workload), oldest first; each is
    {"config_id", "milestone", "workload", "date_utc" (first point), "config", "points" (by concurrency),
    "provenance" (of the first point)}. Points of one run measured in several windows are one run; a workload is never
    merged with another (`only` keeps one workload)."""
    by = {}
    for r in sweeps(records):
        if only is not None and workload(r) != tuple(only):
            continue
        run = by.setdefault((r["config_id"], r["milestone"], workload(r)), {
            "config_id": r["config_id"], "milestone": r["milestone"], "workload": workload(r), "date_utc": r["date_utc"],
            "config": r["config"], "points": {}, "provenance": r["provenance"]})
        run["date_utc"] = min(run["date_utc"], r["date_utc"])
        run["points"][r["concurrency"]] = r
    out = list(by.values())
    for run in out:
        run["points"] = [run["points"][c] for c in sorted(run["points"])]
    return sorted(out, key=lambda x: x["date_utc"])


def latest_sweeps(records):
    """{config_id: the latest run of that configuration}."""
    latest = {}
    for run in runs(records):
        latest[run["config_id"]] = run
    return latest


def ops(records):
    return [r for r in records if r["kind"] == "op"]


def pretuned_index(src=None):
    """Which pretuned catalogue iteration a catalog sha256 belongs to. The store
    (pretuned/<target>/<vendor>/<model>/<config>/<date>_<label>/) is built by the
    acceptance work; until its manifests exist the index is empty and the page says so."""
    root = source(src) / "pretuned"
    index = {}
    for manifest in sorted(root.glob("*/*/*/*/*/manifest.json")) if root.is_dir() else []:
        try:
            doc = json.loads(manifest.read_text(encoding="utf-8"))
        except ValueError:
            continue
        sha = doc.get("sha256")  # of the uncompressed catalog: provenance.catalog_sha256
        if sha:
            rel = manifest.parent.relative_to(root.parent).as_posix()
            index[sha] = {"path": rel, "config": doc.get("config") or manifest.parent.parent.name,
                          "iteration": doc.get("iteration") or manifest.parent.name,
                          "entries": doc.get("entries"), "file": doc.get("file") or "catalog.json.xz"}
    return index


def profile_runs(records, phase="decode", untuned=False):
    """The step profiles of one phase (tuned catalogs, or with untuned=True only the untuned-correctness runs) grouped by (config_id, milestone), oldest first:
    {"config_id", "milestone", "date_utc", "config", "provenance", "batches": {batch: record}}."""
    by = {}
    for r in records:
        if r["kind"] != "step_profile" or r["phase"] != phase:
            continue
        if (r.get("catalog_state", "tuned") != "tuned") != untuned:
            continue  # an untuned-correctness run is never a performance profile
        run = by.setdefault((r["config_id"], r["milestone"]), {
            "config_id": r["config_id"], "milestone": r["milestone"], "date_utc": r["date_utc"],
            "config": r["config"], "provenance": r["provenance"], "batches": {}})
        run["date_utc"] = min(run["date_utc"], r["date_utc"])
        run["batches"][r["batch"]] = r
    return sorted(by.values(), key=lambda x: x["date_utc"])


def accuracy(records):
    """The accuracy records, latest first per (task, metric)."""
    latest = {}
    for r in sorted((r for r in records if r["kind"] == "accuracy"), key=lambda r: r["date_utc"]):
        latest[(r["task"], r["metric"])] = r
    return list(latest.values())


def status(src=None):
    """{model: status document} of docs/perf/status/<model>.json: the Hugging Face id and vendor (the model's page path),
    the owner's acceptance with date and evidence. A document without vendor and hf_id stops the build, by file name."""
    out = {}
    for path in sorted((source(src) / "docs" / "perf" / "status").glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc.get("schema") != "rustinfer-perf-status-v1":
            raise SystemExit(f"perfdata: {path.name}: not a rustinfer-perf-status-v1 document")
        org, _, name = str(doc.get("hf_id", "")).partition("/")
        if not doc.get("vendor") or not name or org != doc["vendor"]:
            raise SystemExit(f"perfdata: {path.name}: vendor and hf_id are required, and hf_id must be <vendor>/<model>")
        out[path.stem] = doc
    return out


def models_info(data, stat):
    """[{key, vendor, name, hf_id, path}] of every model with history or a status file, vendor then name order.
    A model with history and no status file stops the build, by name (its page path comes from the status file)."""
    out = []
    for key in sorted(set(data) | set(stat)):
        if key not in stat:
            raise SystemExit(f"perfdata: model {key} has history but no docs/perf/status/{key}.json with vendor and hf_id")
        vendor, name = stat[key]["hf_id"].lower().split("/", 1)
        out.append({"key": key, "vendor": vendor, "name": name, "hf_id": stat[key]["hf_id"],
                    "path": f"scoreboard/{vendor}/{name}.html"})
    return sorted(out, key=lambda m: (m["vendor"], m["name"]))


FUSION_SCHEMA = "rustinfer-fusion-map-v1"


def fusion_maps(src=None):
    """{model: [map document, ...]} of docs/perf/fusion-maps/<model>/*.json, oldest first by provenance.date_utc: what
    the build decided for the artifact of a published row (`rustinfer inspect --fusion-map`). A file that is not a v1
    map with provenance and functions stops the build, by name."""
    out = {}
    root = source(src) / "docs" / "perf" / "fusion-maps"
    for path in sorted(root.glob("*/*.json")) if root.is_dir() else []:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc.get("schema") != FUSION_SCHEMA or "provenance" not in doc or not isinstance(doc.get("functions"), dict):
            raise SystemExit(f"perfdata: {path.parent.name}/{path.name}: not a {FUSION_SCHEMA} document with provenance and functions")
        out.setdefault(path.parent.name, []).append(doc)
    for docs in out.values():
        docs.sort(key=lambda d: d["provenance"].get("date_utc", ""))
    return out


def host_kinds(records):
    """The host record kinds present (host_load, host_step, host_kv, host_router): they add the Host tab."""
    return sorted({r["kind"] for r in records if r["kind"].startswith("host_")})


def run_records(src=None):
    """{model: {git_sha: text}} of docs/perf/runs/<model>/<git_sha>.txt: the window's RUN.txt of a published row, as the
    window script wrote it (the row's reproduction recipe). Text only; nothing is parsed here."""
    out = {}
    root = source(src) / "docs" / "perf" / "runs"
    for path in sorted(root.glob("*/*.txt")) if root.is_dir() else []:
        out.setdefault(path.parent.name, {})[path.stem] = path.read_text(encoding="utf-8")
    return out


def variant(cfg):
    """The speculation variant of a serving configuration: "plain" without a speculation block, else
    "speculation off", "speculation on, k=N" or "speculation auto" (with the step kind when recorded). Rows that differ
    only in this block are one configuration on the board, drawn as variants side by side."""
    spec = cfg.get("speculation")
    if not spec:
        return "plain"
    mode = str(spec.get("mode", "?"))
    label = f"speculation {mode}"
    if mode != "off" and spec.get("draft_tokens"):
        label += f", k={spec['draft_tokens']}"
    if spec.get("step"):
        label += f" ({spec['step']} step)"
    return label


VARIANT_ORDER = ("plain", "speculation off", "speculation on", "speculation auto")


def variant_rank(label):
    for i, prefix in enumerate(VARIANT_ORDER):
        if label.startswith(prefix):
            return i
    return len(VARIANT_ORDER)


def base_config_id(cfg):
    """The configuration id without the speculation block: what the board groups by."""
    import hashlib
    base = {k: v for k, v in cfg.items() if k != "speculation"}
    return hashlib.sha256(json.dumps(base, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:12]


def references(src=None):
    """{model: [series, ...]} of docs/perf/references/<model>.json. A series without its source (name, url, retrieved_utc,
    framework), device, dtype, workload, speculation method or points, or with a target that does not say how it was
    derived, stops the build. A reference is the published incumbent's figure, never one of our rows."""
    out = {}
    folder = source(src) / "docs" / "perf" / "references"
    for path in sorted(folder.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc.get("schema") != REFERENCE_SCHEMA or doc.get("model") != path.stem:
            raise SystemExit(f"perfdata: {path.name}: not a {REFERENCE_SCHEMA} file of model {path.stem}")
        for n, s in enumerate(doc.get("series") or []):
            where = f"perfdata: {path.name}: series[{n}]"
            src_ = s.get("source") or {}
            if not all(src_.get(k) for k in ("name", "url", "retrieved_utc", "framework")):
                raise SystemExit(f"{where}: lacks its source (name, url, retrieved_utc, framework)")
            if not s.get("device") or not s.get("dtype") or not s.get("workload") or not s.get("points"):
                raise SystemExit(f"{where}: lacks device, dtype, workload or points")
            if (s.get("speculation") or {}).get("method") not in SPECULATION_METHODS:
                raise SystemExit(f"{where}: speculation.method is not one of {SPECULATION_METHODS}")
            if s.get("target") is not None and not (s["target"].get("method") and s["target"].get("tokens_per_s_per_user")):
                raise SystemExit(f"{where}: target does not say how it was derived")
            for p in s["points"]:
                if not (p.get("tokens_per_s_per_user", 0) > 0 and p.get("total_tokens_per_s_per_gpu", 0) > 0):
                    raise SystemExit(f"{where}: a point lacks tokens_per_s_per_user or total_tokens_per_s_per_gpu")
        out[path.stem] = doc.get("series") or []
    return out


def bounds(src=None):
    """{model: {config_id: document}} of docs/perf/bounds/<model>/<config_id>.json. A document that is not
    `kind: bound, computed: true` with its formula, its device's datasheet source and points stops the build."""
    out = {}
    folder = source(src) / "docs" / "perf" / "bounds"
    for path in sorted(folder.glob("*/*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        where = f"perfdata: {path.parent.name}/{path.name}"
        if doc.get("schema") != BOUND_SCHEMA or doc.get("kind") != "bound" or doc.get("computed") is not True:
            raise SystemExit(f"{where}: not a {BOUND_SCHEMA} document with kind bound and computed true")
        if doc.get("model") != path.parent.name or doc.get("config_id") != path.stem:
            raise SystemExit(f"{where}: model or config_id does not match the path")
        if not doc.get("formula") or not (doc.get("device") or {}).get("source", {}).get("url") or not doc.get("points"):
            raise SystemExit(f"{where}: lacks formula, device.source.url or points")
        out.setdefault(path.parent.name, {})[path.stem] = doc
    return out


def weights_dtype(cfg):
    """The weight dtype key of a configuration as the published series name it: the first token of quantization.weights
    (`fp8 e4m3, 128x128 block scales` -> fp8; mxfp4 -> fp4, InferenceX's key)."""
    words = str((cfg.get("quantization") or {}).get("weights", "")).lower().split()
    tok = words[0].rstrip(",") if words else ""
    return {"mxfp4": "fp4"}.get(tok, tok)


def speculation_method(cfg):
    """The published series a row pairs with: `none` for a plain or speculation-off row, `mtp` for speculation on or
    auto. Never a cross pair."""
    spec = cfg.get("speculation")
    if not spec or str(spec.get("mode", "off")) == "off":
        return "none"
    return "mtp"


def reference_series(series_list, workload, dtype, method):
    """The series of one workload, dtype and speculation method, in file order."""
    return [s for s in series_list
            if (s["workload"]["input_tokens"], s["workload"]["output_tokens"]) == tuple(workload)
            and {"mxfp4": "fp4"}.get(s["dtype"], s["dtype"]) == dtype
            and s["speculation"]["method"] == method]


def frontier(series):
    """The series' frontier points (every point when the file marks none), by interactivity."""
    pts = [p for p in series["points"] if p.get("frontier", True)]
    return sorted(pts, key=lambda p: p["tokens_per_s_per_user"])


def config_cut(cfg):
    """The bound's cut of a configuration: `ep-dp` (EP with DP attention) when ep > 1, else `tp`."""
    return "ep-dp" if (cfg.get("parallelism") or {}).get("ep", 1) > 1 else "tp"


def bound_cut(doc):
    """The cut a bound document was computed for (`inputs.cut_kind`, else from its configuration)."""
    return (doc.get("inputs") or {}).get("cut_kind") or config_cut(doc.get("config") or {})


def incumbent_series(series_list, workload, dtype, method):
    """The incumbent's series (INCUMBENT_FRAMEWORK) of the workload, dtype and speculation method, else None."""
    return next((s for s in reference_series(series_list, workload, dtype, method)
                 if s["source"]["framework"] == INCUMBENT_FRAMEWORK), None)


def incumbent_point(series, concurrency):
    """The incumbent's point at `concurrency` (the best output share when several), else None."""
    pts = [p for p in series["points"] if p.get("concurrency") == concurrency and p.get("output_tokens_per_s_per_gpu")]
    return max(pts, key=lambda p: p["output_tokens_per_s_per_gpu"]) if pts else None


def bound_inputs(cfg):
    """What the bound formula reads from a configuration: GPUs, the EP cut and the weight and KV dtypes. Two configurations
    equal here (profiles, dispatch and speculation differ) share one bound."""
    q = cfg.get("quantization") or {}
    return (cfg.get("gpus"), (cfg.get("parallelism") or {}).get("ep"), weights_dtype(cfg), str(q.get("kv_cache", "")).split()[:1])


def bound_for(bounds_of_model, run):
    """The bound of the run's configuration at the run's workload: the document of its config id, else of the id without
    the speculation block, else the one computed for a configuration with the same bound inputs (`bound_inputs`); None
    when there is none."""
    docs = bounds_of_model or {}
    at_workload = lambda doc: (doc["inputs"]["workload"]["input_tokens"], doc["inputs"]["workload"]["output_tokens"]) == tuple(run["workload"])  # noqa: E731
    for cid in (run["config_id"], base_config_id(run["config"])):
        doc = docs.get(cid)
        if doc and at_workload(doc):
            return doc
    same = [doc for cid, doc in sorted(docs.items()) if at_workload(doc) and bound_inputs(doc["config"]) == bound_inputs(run["config"])]
    return same[0] if same else None


def other_cut_bound(bounds_of_model, run):
    """The bound of the other cut for the run's GPUs, dtypes and workload (the TP8 floor beside an EP8-DP8 row), else None."""
    cfg = run["config"]
    q = cfg.get("quantization") or {}
    own = (cfg.get("gpus"), weights_dtype(cfg), str(q.get("kv_cache", "")).split()[:1])
    for cid, doc in sorted((bounds_of_model or {}).items()):
        w = doc["inputs"]["workload"]
        dq = doc["config"].get("quantization") or {}
        theirs = (doc["config"].get("gpus"), weights_dtype(doc["config"]), str(dq.get("kv_cache", "")).split()[:1])
        if (w["input_tokens"], w["output_tokens"]) == tuple(run["workload"]) and theirs == own and bound_cut(doc) != config_cut(cfg):
            return doc
    return None
