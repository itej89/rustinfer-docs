"""Loader of the rustinfer perf history: docs/perf/history/<model>.jsonl in the
rustinfer checkout (RUSTINFER_SRC), schema rustinfer-perf-history-v1, written by
`xtask perfboard ingest-sweep|ingest-op` and checked by `xtask perfboard check`.

The files hold our own measurements only. This module is the one reader the
Scoreboard page and the Recipes share:

    load(src=None)            {model: [record, ...]} sorted by (date_utc, concurrency)
    models(data)              the model names
    runs(records)             the runs (config_id + milestone + workload) of the serve sweeps, oldest first
    superseded(run)           the word that marks a run superseded ("defective", "informational"), else None
    primary(records)          (workload, deployment id) of the latest published run: what the hero and tracker show
    milestones(records)       the published runs of the primary workload and deployment, oldest first
    other_groups(records)     the published runs of every other (workload, deployment), for the drill-down
    superseded_runs(records)  the runs a milestone text marks defective or informational, with their reason
    accuracy_of(run, records) the run's accuracy check: an `accuracy` record of its milestone, else the count in its text
    summary(milestone)        the short "what changed" of a milestone label
    pretuned_index(src=None)  {catalog_sha256: {"path", "config", "iteration"}} (from each manifest.json: sha256, config, iteration; empty until the store exists)

The row policy (content/perf-board-design.md, "Which rows a reader sees"): every record stays in the store and on the
page; the policy only decides where. A run whose milestone text contains a word of SUPERSEDED_WORDS is shown in the
collapsed "superseded measurements" list with that text as its reason, never in the hero, the tracker or the other
workloads. Of the remaining (published) runs, the latest one names the primary workload and deployment; its milestones
feed the hero and the tracker; every other (workload, deployment) group is in the drill-down under "other workloads".
"""
import json
import os
import pathlib
import re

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


SUPERSEDED_WORDS = ("defective", "informational")  # in a milestone text: the run is listed, not published


def superseded(run):
    """The word of the run's milestone text that marks it superseded (a defective catalog, an informational run), else None."""
    text = run["milestone"].lower()
    return next((w for w in SUPERSEDED_WORDS if w in text), None)


DEPLOYMENT_KEYS = ("target", "gpus", "parallelism", "dispatch", "launches", "quantization")


def deployment(config):
    """The deployment shape of a run configuration: target, GPUs, parallelism, dispatch, launches and quantization. The
    profile and the artifact profile are left out on purpose: a retune under a new bucket policy continues the same
    story, while TP against EP, compact against static or another KV dtype is another deployment with its own rows."""
    return {k: config[k] for k in DEPLOYMENT_KEYS if k in config}


def deployment_id(config):
    return json.dumps(deployment(config), sort_keys=True)


def deployment_label(config):
    """'EP8, DP attention, static exchange, graphs' (TP first when it is above 1)."""
    par = config["parallelism"]
    parts = []
    if par.get("tp", 1) > 1:
        parts.append(f"TP{par['tp']}")
    if par.get("ep", 1) > 1 or not parts:
        parts.append(f"EP{par.get('ep', 1)}")
    if par.get("dp_attention"):
        parts.append("DP attention")
    parts.append(f"{config['dispatch']} exchange")
    parts.append(config["launches"])
    return ", ".join(parts)


def published(records):
    """The runs no milestone text supersedes, oldest first."""
    return [r for r in runs(records) if not superseded(r)]


def groups(records):
    """{(workload, deployment id): [run, ...] oldest first} of the published runs."""
    by = {}
    for run in published(records):
        by.setdefault((run["workload"], deployment_id(run["config"])), []).append(run)
    return by


def primary(records):
    """(workload, deployment id) of the latest published run: the primary workload the hero and the tracker show; None
    without a published run."""
    runs_ = published(records)
    if not runs_:
        return None
    latest = max(runs_, key=lambda r: max(p["date_utc"] for p in r["points"]))
    return (latest["workload"], deployment_id(latest["config"]))


def milestones(records):
    """The published runs of the primary workload and deployment, oldest first: the tracker's points."""
    key = primary(records)
    return groups(records).get(key, []) if key else []


def other_groups(records):
    """[(workload, deployment id, [run, ...])] of every published group that is not the primary, oldest group first."""
    key = primary(records)
    out = [(w, d, rl) for (w, d), rl in groups(records).items() if (w, d) != key]
    return sorted(out, key=lambda g: g[2][0]["date_utc"])


def superseded_runs(records):
    """The runs a milestone text marks superseded, oldest first, each with its "reason" (the word and the text)."""
    out = []
    for run in runs(records):
        word = superseded(run)
        if word:
            out.append(dict(run, reason=word))
    return out


def headline_concurrency(run):
    """The headline concurrency of a run: the highest it published."""
    return max(p["concurrency"] for p in run["points"])


def point_at(run, concurrency):
    return next((p for p in run["points"] if p["concurrency"] == concurrency), None)


ACCURACY_IN_TEXT = re.compile(r"gsm8k\s+--limit\s+(\d+)\s+(\d+)\s*/\s*(\d+)", re.I)


def accuracy_of(run, records):
    """The accuracy check that ran with a run: the `accuracy` record of its milestone (flexible-extract when both are
    recorded; the latest by date), or until one exists the gsm8k count its milestone text records ("gsm8k --limit 20
    19/20"). {"task", "value", "samples", "text", "source"}; None when there is neither."""
    recs = [r for r in records if r["kind"] == "accuracy" and r["milestone"] == run["milestone"]]
    if recs:
        recs.sort(key=lambda r: ("flexible" not in r["metric"], r["date_utc"]))
        pick = next((r for r in recs if "flexible" in r["metric"]), None) or max(recs, key=lambda r: r["date_utc"])
        return {"task": pick["task"], "value": pick["value"], "samples": pick["samples"], "text": f"{pick['value']:.3f}",
                "source": f"{pick['task']} {pick['metric'].split(',')[-1]}, {pick['samples']} samples, {pick['tool']}"}
    m = ACCURACY_IN_TEXT.search(run["milestone"])
    if m:
        _, right, total = (int(x) for x in m.groups())
        return {"task": "gsm8k", "value": right / total, "samples": total, "text": f"{right}/{total}", "right": right,
                "source": f"gsm8k, {total}-sample check recorded in the milestone note"}
    return None


def summary(milestone):
    """The short "what changed" of a milestone label: its first clause (up to the first ';'), cut at its first ': ' when
    that clause is longer than 90 characters."""
    first = milestone.split(";")[0].strip()
    if len(first) > 90 and ": " in first:
        first = first.split(": ")[0].strip()
    return first.rstrip(" ,:")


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
                          "iteration": doc.get("iteration") or manifest.parent.name}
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
    """[{key, vendor, name, hf_id, anchor, path}] of every model with history or a status file, vendor then name order;
    `anchor` is the model's id on the Scoreboard page, `path` the old per-model page that now redirects to it.
    A model with history and no status file stops the build, by name (its vendor and name come from the status file)."""
    out = []
    for key in sorted(set(data) | set(stat)):
        if key not in stat:
            raise SystemExit(f"perfdata: model {key} has history but no docs/perf/status/{key}.json with vendor and hf_id")
        vendor, name = stat[key]["hf_id"].lower().split("/", 1)
        out.append({"key": key, "vendor": vendor, "name": name, "hf_id": stat[key]["hf_id"],
                    "anchor": f"{vendor}--{name}", "path": f"scoreboard/{vendor}/{name}.html"})
    return sorted(out, key=lambda m: (m["vendor"], m["name"]))


def host_kinds(records):
    """The host record kinds present (host_load, host_step, host_kv, host_router): they add the Host tab."""
    return sorted({r["kind"] for r in records if r["kind"].startswith("host_")})
