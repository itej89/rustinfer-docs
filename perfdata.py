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
"""
import json
import os
import pathlib

SCHEMA = "rustinfer-perf-history-v1"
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
