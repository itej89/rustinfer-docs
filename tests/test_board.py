"""Controls of the performance board: an empty store gives empty states and no
figure, a record that is not a measurement is refused, the generators are
deterministic, the scan catches another system's name, and the delta words
are right. Run with the site's venv (the generators import `markdown`): .venv/bin/python -m unittest discover -s tests."""
import importlib
import json
import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "reference")]

import common  # noqa: E402
import perfdata  # noqa: E402
import scan_board  # noqa: E402

PROV = {"git_sha": "abcdef1234", "binary_sha256": "a" * 64, "catalog_sha256": "b" * 64, "artifact_sha256": "c" * 64,
        "llvm_identity": "llvm_identity 23.1.6 fork x", "box_class": "8xMI350X", "driver_rocm": "d"}
CONFIG = {"target": "gfx950", "gpus": 8, "parallelism": {"tp": 1, "ep": 8, "dp_attention": True}, "dispatch": "static",
          "profile": {"max_batch": 8, "bucket_policy": "b"}, "quantization": {"weights": "fp8", "kv_cache": "bf16"},
          "launches": "graphs", "artifact_profile": "p"}


def sweep(milestone, date, conc, tps, isl=128, osl=256):
    pct = {"p50": 100.0, "p90": 110.0, "p99": 120.0}
    return {"schema": perfdata.SCHEMA, "kind": "serve_sweep", "run_id": "0" * 16, "date_utc": date, "model": "m",
            "config_id": "c" * 12, "config": CONFIG, "milestone": milestone, "provenance": PROV, "concurrency": conc,
            "dataset": {"input_tokens": isl, "output_tokens": osl, "requests": 2 * conc}, "tokens_per_s_total": tps,
            "tokens_per_s_per_gpu": tps / 8, "ttft_ms": pct, "tpot_ms": pct, "failed_requests": 0, "wall_s": 10.0}


def store(records, models=("m",), status=True, refs=None, bounds=None):
    """A rustinfer checkout stand-in: history of model `m` (records None: no file), status files, and the model's
    reference series and bound documents when given."""
    src = pathlib.Path(tempfile.mkdtemp())
    hist, stat = src / "docs" / "perf" / "history", src / "docs" / "perf" / "status"
    hist.mkdir(parents=True)
    stat.mkdir(parents=True)
    if records is not None:
        (hist / "m.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    if refs is not None:
        refdir = src / "docs" / "perf" / "references"
        refdir.mkdir(parents=True)
        (refdir / "m.json").write_text(json.dumps({"schema": perfdata.REFERENCE_SCHEMA, "model": "m", "series": refs}), encoding="utf-8")
    for doc in bounds or ():
        bdir = src / "docs" / "perf" / "bounds" / doc["model"]
        bdir.mkdir(parents=True, exist_ok=True)
        (bdir / f'{doc["config_id"]}.json').write_text(json.dumps(doc), encoding="utf-8")
    if status:
        for name in models:
            doc = {"schema": "rustinfer-perf-status-v1", "model": name, "vendor": "org", "hf_id": f"org/{name.upper()}",
                   "accepted_by_owner": {"date": "2026-12-06", "evidence": "https://example.org/e", "scope": "s"}}
            (stat / f"{name}.json").write_text(json.dumps(doc), encoding="utf-8")
    return src


def launch(index, layer, generator, ops, cost=None, kind="kernel", version=6, fused=None, collective=None):
    """One launch of a fusion map: `ops` the operators of the nodes it runs (several: a fused node)."""
    prefix = f"layers.{layer}." if layer is not None else ""
    nodes = [{"name": f"{prefix}{op}", "op": op} for op in ops]
    fused = len(ops) > 1 if fused is None else fused
    name = f"fused.{nodes[0]['name']}" if fused else nodes[0]["name"]
    return {"index": index, "layer": layer, "node": name, "kind": kind, "collective": collective, "generator": generator,
            "fingerprint": "00aa", "kernel": f"gfx950.{generator}.00aa", "host_sync": False, "fused": fused, "nodes": nodes,
            "tuning": {"generator_version": f"{generator} v{version} passes v20", "version": version, "passes": 20, "key": "rows=64;"},
            "cost_us": cost}


def layer_launches(layer, base, moe):
    """The launches of one decoder layer: a fused norm, an attention, an exchange (collective), then the experts
    (`moe`) or a dense GEMM."""
    out = [launch(base, layer, "fusion", ["residual_add", "rmsnorm", "quantize"], 12.0),
           launch(base + 1, layer, "mla_decode_paged", ["mla_decode_paged"], 48.0),
           launch(base + 2, layer, "all_to_all", ["collective"], None, kind="collective", collective="ep_dispatch")]
    out.append(launch(base + 3, layer, "moe_gemm", ["moe_experts"], 96.0) if moe else launch(base + 3, layer, "gemm", ["matmul"], 30.0))
    return out


def fusion_map(sha, date, layers=(False, True, True)):
    """A fusion map document of one decode function: a head launch, the layers (dense or MoE), a tail launch."""
    launches = [launch(0, None, "embedding", ["embedding"], 5.0)]
    for i, moe in enumerate(layers):
        launches += layer_launches(i, 1 + 4 * i, moe)
    launches.append(launch(1 + 4 * len(layers), None, "logits_head", ["logits_head"], None))
    measured = [l["cost_us"] for l in launches if l["cost_us"] is not None]
    return {"schema": "rustinfer-fusion-map-v1",
            "provenance": {"target": "gfx950", "producer": "rustinfer 0.1.0", "build_timestamp": date, "git_sha": sha,
                           "config_id": "c" * 12, "run_id": None, "artifact_sha256": "c" * 64, "catalog_sha256": "b" * 64,
                           "date_utc": date},
            "functions": {"decode": {"entries": len(launches), "bucket": {"batch": 64, "num_tokens": 64},
                                     "buckets": [{"batch": 1, "num_tokens": 1, "graph": True, "launches": len(launches), "skipped": 0},
                                                 {"batch": 64, "num_tokens": 64, "graph": True, "launches": len(launches), "skipped": 0}],
                                     "decisions": {"fusion_prediction": "fused 3 of 3"}, "cost_us": sum(measured),
                                     "unmeasured": len(launches) - len(measured), "launches": launches}}}


def with_maps(src, maps):
    """Add fusion maps of model `m` to the store `src`: {git_sha: document}."""
    folder = src / "docs" / "perf" / "fusion-maps" / "m"
    folder.mkdir(parents=True, exist_ok=True)
    for sha, doc in maps.items():
        (folder / f"{sha}.json").write_text(json.dumps(doc), encoding="utf-8")
    return src


def ref_series(method="none", framework="sglang", dtype="fp8", points=((16, 80.0, 1000.0), (32, 50.0, 1600.0), (64, 30.0, 2200.0)),
               target=None, workload=(128, 256)):
    """A published reference series: points (concurrency, tok/s per user, total tok/s per GPU) with the output share at
    OSL / (ISL + OSL); the target at 50 tok/s per user unless given."""
    share = workload[1] / (workload[0] + workload[1])
    pts = [{"concurrency": c, "tokens_per_s_per_user": u, "total_tokens_per_s_per_gpu": t, "output_tokens_per_s_per_gpu": t * share,
            "frontier": True, "run": {"date": "2026-11-05", "gpus": 8, "tp": 8, "spec_method": method}} for c, u, t in points]
    spec = {"method": method}
    if method == "mtp":
        spec.update({"k": 3, "config": {"url": "https://example.invalid/recipe-mtp.yaml", "commit": "2b332612f0130a72a06b0b6175bd09287d400e44",
                                        "name": "dsr1-fp8-mi355x-sglang-mtp-8k1k"}})
    at50 = next((p for p in pts if p["tokens_per_s_per_user"] == 50.0), None)
    if target is None and at50:
        target = {"tokens_per_s_per_user": 50.0, "total_tokens_per_s_per_gpu": at50["total_tokens_per_s_per_gpu"],
                  "output_tokens_per_s_per_gpu": at50["output_tokens_per_s_per_gpu"], "between_concurrencies": [32, 32],
                  "method": "linear interpolation between the two published frontier points around the target"}
    return {"source": {"name": "InferenceX (SemiAnalysis InferenceMAX)", "url": "https://example.invalid/api/v1/benchmarks?model=x",
                       "retrieved_utc": "2026-12-12T01:00:00Z", "framework": framework, "framework_version": "img:v1", "run_date": "2026-11-05"},
            "device": "8xMI355X", "dtype": dtype, "workload": {"input_tokens": workload[0], "output_tokens": workload[1]},
            "speculation": spec, "results": {"url": "https://example.invalid/api"}, "target": target, "target_note": None, "points": pts}


def bound_doc(config_id="c" * 12, workload=(128, 256), concs=(1, 8, 16, 32, 64, 256), cut="ep-dp"):
    """A computed bound document: step floor 1 ms per 8 of concurrency plus 2 ms under ep-dp, 1.5 ms under tp (any
    monotone shape serves the tests); `cut` ep-dp or tp, with the configuration's parallelism rewritten for tp."""
    pts = []
    for c in concs:
        step = (2.0 if cut == "ep-dp" else 1.5) + c / 8.0
        out_total = c / (step / 1000.0)
        pts.append({"concurrency": c, "step_floor_ms": step, "tpot_floor_ms": step, "output_tokens_per_s_total": out_total,
                    "output_tokens_per_s_per_gpu": out_total / 8, "total_tokens_per_s_per_gpu": out_total / 8 * sum(workload) / workload[1],
                    "tokens_per_s_per_user": 1000.0 / step})
    config = CONFIG if cut == "ep-dp" else dict(CONFIG, parallelism={"tp": 8, "ep": 1, "dp_attention": False})
    key = "ep8-dp8" if cut == "ep-dp" else "tp8"
    return {"schema": perfdata.BOUND_SCHEMA, "kind": "bound", "computed": True, "model": "m", "config_id": config_id, "config": config,
            "date_utc": "2026-12-11", "formula": "decode-memory-floor-v2", "cut": key,
            "device": {"name": "MI350X", "gpus": 8, "hbm_bandwidth_bytes_per_s": 8e12, "fp8_dense_flops": 4.614e15,
                       "source": {"name": "datasheet", "url": "https://example.invalid/datasheet.pdf"}},
            "inputs": {"workload": {"input_tokens": workload[0], "output_tokens": workload[1]}, "ep": 8 if cut == "ep-dp" else 1, "cut": key,
                       "cut_kind": cut, "bytes_per_expert": 44040192.0, "kv_bytes_per_token_per_layer": 656.0},
            "points": pts}


def generate(src):
    """{relative page path: text} of every page gen_board.py writes for the store `src`."""
    out = pathlib.Path(tempfile.mkdtemp())
    os.environ["RUSTINFER_SRC"] = str(src)
    common.CONTENT = out
    importlib.import_module("gen_board").main()
    return {p.relative_to(out).as_posix(): p.read_text(encoding="utf-8") for p in out.rglob("*.md")}


MODEL_PAGE = "scoreboard/org/m.md"
TABS = ("model", "operator", "kernel")


class Board(unittest.TestCase):
    def recs(self, *concs, milestone="m1", date="2026-12-01T00:00:00Z"):
        return [sweep(milestone, date, c, 10.0 * c) for c in concs]

    def test_an_empty_store_gives_empty_states_and_no_figure(self):
        pages = generate(store(None, models=()))
        self.assertIn("No model has been measured yet", pages["scoreboard.md"])
        self.assertNotIn("pf-value", pages["scoreboard.md"])
        page = generate(store([]))[MODEL_PAGE]
        self.assertIn("not measured yet", page)
        self.assertNotIn("pf-value", page)
        self.assertIn("Operator Scoreboard: not measured yet", page)
        self.assertIn("Per-kernel time per decode step: not measured yet", page)

    def test_the_operator_tab_with_no_data_names_what_feeds_it_and_shows_no_table_or_number(self):
        import re
        panel = re.search(r'id="panel-operator".*?</section>', generate(store([]))[MODEL_PAGE], re.S).group(0)
        self.assertIn("rustinfer bench ops", panel)
        self.assertIn("ingest-op", panel)
        self.assertNotIn("<table", panel)
        self.assertEqual(re.findall(r"\d", re.sub(r"<[^>]+>", "", panel.split("</h2>")[1])), [])

    def test_the_operator_tab_renders_the_per_op_table_once_op_records_exist(self):
        def op(milestone, date, median):
            rec = dict(sweep(milestone, date, 1, 1.0), kind="op", op={"id": "gemm/m=1", "kernel": "k", "median_us": median, "min_us": median, "max_us": median})
            for key in ("concurrency", "dataset", "tokens_per_s_total", "tokens_per_s_per_gpu", "ttft_ms", "tpot_ms", "failed_requests", "wall_s"):
                del rec[key]
            return rec
        page = generate(store([op("a", "2026-12-01T00:00:00Z", 10.0), op("b", "2026-12-02T00:00:00Z", 8.0)]))[MODEL_PAGE]
        self.assertIn("gemm/m=1", page)
        self.assertIn("-20.0% better", page)

    def test_the_headline_is_the_recorded_number_and_the_change_is_computed(self):
        recs = [sweep("first", "2026-12-01T00:00:00Z", 4, 40.0), sweep("second", "2026-12-02T00:00:00Z", 4, 44.0)]
        pages = generate(store(recs))
        for page in (pages["scoreboard.md"], pages[MODEL_PAGE]):
            self.assertIn('<span class="pf-value">44.0</span>', page)
            self.assertIn("+10.0% better", page)
            self.assertIn("concurrency 4", page)

    def test_a_record_that_is_not_a_measurement_is_refused(self):
        rec = sweep("x", "2026-12-01T00:00:00Z", 1, 10.0)
        for bad in (dict(rec, estimated=True), {k: v for k, v in rec.items() if k != "provenance"}, dict(rec, kind="projection"),
                    dict(rec, schema="other")):
            os.environ["RUSTINFER_SRC"] = str(store([bad]))
            with self.assertRaises(SystemExit):
                perfdata.load()

    def test_a_status_file_without_vendor_or_hf_id_stops_the_build_by_name(self):
        src = store(self.recs(1))
        path = src / "docs" / "perf" / "status" / "m.json"
        doc = json.loads(path.read_text())
        for field in ("vendor", "hf_id"):
            broken = {k: v for k, v in doc.items() if k != field}
            path.write_text(json.dumps(broken))
            os.environ["RUSTINFER_SRC"] = str(src)
            with self.assertRaises(SystemExit) as caught:
                perfdata.status()
            self.assertIn("m.json", str(caught.exception))
        path.write_text(json.dumps(dict(doc, vendor="other")))
        with self.assertRaises(SystemExit):
            perfdata.status()
        with self.assertRaises(SystemExit) as caught:
            os.environ["RUSTINFER_SRC"] = str(store(self.recs(1), status=False))
            generate(store(self.recs(1), status=False))
        self.assertIn("model m has history but no", str(caught.exception))

    def test_without_a_fusion_map_the_page_has_no_fusion_tab(self):
        page = generate(store(self.recs(1, 2)))[MODEL_PAGE]
        self.assertNotIn('id="mt-fusion"', page)
        self.assertNotIn("Fusion Map", page)

    def test_the_fusion_tab_draws_the_latest_rows_map_open_and_collapses_identical_layers(self):
        import re
        recs = [sweep("W1", "2026-12-01T00:00:00Z", 4, 40.0), sweep("W2: later", "2026-12-02T00:00:00Z", 4, 44.0)]
        recs[1]["provenance"] = dict(PROV, git_sha="bbbbbbbbb")
        maps = {"abcdef1234": fusion_map("abcdef1234", "2026-12-01T01:00:00Z"),
                "bbbbbbbbb": fusion_map("bbbbbbbbb", "2026-12-02T01:00:00Z")}
        page = generate(with_maps(store(recs), maps))[MODEL_PAGE]
        self.assertIn('id="mt-fusion"', page)
        panel = re.search(r'id="panel-fusion".*?</section>\n</div>', page, re.S).group(0)
        runs = re.findall(r'<details class="fm-run"( open)?><summary>(.*?)</summary>', panel)
        self.assertEqual(len(runs), 2)
        self.assertEqual(runs[0][0], " open", runs)  # the newest map, of the latest row, is open
        self.assertIn("bbbbbbbbb", runs[0][1])
        self.assertIn("W2", runs[0][1])
        self.assertEqual(runs[1][0], "", runs)
        # The two MoE layers are one band; the dense layer, the head and the tail are their own.
        labels = re.findall(r'<span class="fm-band-label">(.*?)</span>', panel)
        self.assertEqual(labels[:4], ["head", "layer 0", "layers 1-2", "tail"], labels)
        self.assertIn("2 layers with the same launches", panel)
        # Cards in launch order with their nodes, the collective dashed, the fused chip, the cost bar and the unmeasured mark.
        first = panel.index('<span class="fm-index">1</span>')
        self.assertLess(panel.index('<span class="fm-index">0</span>'), first)
        self.assertIn("fm-collective", panel)
        self.assertIn("fused &times;3", panel)
        self.assertIn("residual_add", panel)
        self.assertIn('style="width:100.0%"', panel)  # the function's largest cost
        self.assertIn('style="width:12.5%"', panel)  # 12 of 96
        self.assertIn("unmeasured", panel)
        self.assertIn('class="c4-key"', panel)
        self.assertIn("exchange and collectives", panel)
        self.assertEqual(scan_board.scan(page), [])

    def test_a_latest_row_without_a_map_shows_the_newest_map_with_a_note(self):
        recs = [sweep("W1", "2026-12-01T00:00:00Z", 4, 40.0), sweep("W2", "2026-12-02T00:00:00Z", 4, 44.0)]
        recs[1]["provenance"] = dict(PROV, git_sha="bbbbbbbbb")
        page = generate(with_maps(store(recs), {"abcdef1234": fusion_map("abcdef1234", "2026-12-01T01:00:00Z")}))[MODEL_PAGE]
        self.assertIn("has no fusion map yet", page)
        self.assertIn('<details class="fm-run" open>', page)

    def test_a_file_that_is_not_a_fusion_map_stops_the_build_by_name(self):
        src = with_maps(store(self.recs(1)), {"zzz": {"schema": "other"}})
        os.environ["RUSTINFER_SRC"] = str(src)
        with self.assertRaises(SystemExit) as caught:
            perfdata.fusion_maps()
        self.assertIn("m/zzz.json", str(caught.exception))

    def test_the_generators_are_deterministic(self):
        src = store(self.recs(1, 2))
        self.assertEqual(generate(src), generate(src))

    def test_every_tab_has_a_radio_a_label_a_panel_and_a_hash_anchor(self):
        import re
        page = generate(store(self.recs(1, 2)))[MODEL_PAGE]
        self.assertEqual(re.findall(r'<div class="mt-tabs" role="tablist"', page).__len__(), 1)
        for key in TABS:
            self.assertIn(f'<input type="radio" class="mt-radio" name="mt" id="mt-{key}"', page)
            self.assertIn(f'<label for="mt-{key}" role="tab" id="tab-{key}" aria-controls="panel-{key}">', page)
            self.assertIn(f'role="tabpanel" id="panel-{key}" aria-labelledby="tab-{key}"', page)
            self.assertIn(f'<span class="mt-anchor" id="{key}"></span>', page)
            self.assertIn(f'<span class="mt-now mt-now-{key}">', page)
        self.assertEqual(page.count('id="mt-model" checked>'), 1)  # the default tab
        self.assertEqual(page.count('class="mt-radio" name="mt" id="mt-') - page.count('id="mt-model" checked>'), len(TABS) - 1)
        self.assertNotIn("mt-host", page)  # the Host tab only exists with host records
        # A deep link (`#model`) pins its panel through `:target`; a label click must move the hash to its own anchor.
        self.assertIn("querySelectorAll('.mt-tabs label[for]')", page)
        self.assertIn("location.hash='#'+k", page)

    def test_the_host_tab_is_added_when_host_records_exist(self):
        host = dict(sweep("h", "2026-12-01T00:00:00Z", 1, 1.0), kind="host_load")
        page = generate(store(self.recs(1) + [host]))[MODEL_PAGE]
        self.assertIn('id="panel-host"', page)
        self.assertIn('id="mt-host"', page)

    def test_the_model_page_path_nav_group_and_index_links(self):
        pages = generate(store(self.recs(1)))
        self.assertEqual(sorted(pages), sorted(["kernel-times.md", "performance.md", MODEL_PAGE, "scoreboard.md"]))
        page = pages[MODEL_PAGE]
        self.assertIn("group: Scoreboard / org\n", page)
        self.assertIn("navtitle: m\n", page)
        self.assertIn('href="scoreboard/org/m.html#model"', pages["scoreboard.md"])
        self.assertIn('<a href="../../scoreboard.html">Scoreboard</a> / org / m', page)

    def test_the_old_pages_are_redirects_with_a_visible_link(self):
        pages = generate(store(self.recs(1)))
        self.assertIn("redirect: scoreboard/org/m.html#kernel\n", pages["kernel-times.md"])
        self.assertIn("(scoreboard/org/m.html#kernel)", pages["kernel-times.md"])
        self.assertIn("redirect: scoreboard.html\n", pages["performance.md"])
        self.assertIn("(scoreboard.html)", pages["performance.md"])
        import build
        html = build.redirect_page("scoreboard/org/m.html#kernel")
        self.assertIn('<meta http-equiv="refresh" content="0; url=scoreboard/org/m.html#kernel">', html)
        self.assertIn('<a href="scoreboard/org/m.html#kernel">', html)

    def test_the_model_selector_lists_every_model_marks_the_current_one_and_its_links_resolve(self):
        import re
        src = store(self.recs(1), models=("m", "n"))
        pages = generate(src)
        page = pages[MODEL_PAGE]
        sel = re.search(r'<details class="mt-select">.*?</details>', page, re.S).group(0)
        self.assertIn('aria-current="page"><strong>m</strong> (current)', sel)
        self.assertEqual(sel.count("<a "), 2)
        base = pathlib.PurePosixPath(MODEL_PAGE).parent
        for href in re.findall(r'href="([^"]+)"', sel):
            target = os.path.normpath(str(base / href)).replace(".html", ".md")
            self.assertIn(target, pages, href)
        single = re.search(r'<details class="mt-select">.*?</details>', generate(store(self.recs(1)))[MODEL_PAGE], re.S).group(0)
        self.assertEqual(single.count("<a "), 1)
        self.assertIn("(current)", single)

    def test_the_only_script_is_the_small_hash_keeper_and_the_page_works_without_it(self):
        import re
        page = generate(store(self.recs(1)))[MODEL_PAGE]
        scripts = re.findall(r"<script>.*?</script>", page, re.S)
        self.assertEqual(len(scripts), 1)
        self.assertLess(len(scripts[0]), 520)  # the hash keeper and the tab-click hash mover, nothing else
        bare = page.replace(scripts[0], "")
        self.assertNotIn("<script", bare)
        for key in TABS:  # every panel and its selector are plain markup: nothing needs the script
            self.assertIn(f'id="panel-{key}"', bare)
        self.assertIn('<details class="mt-select">', bare)

    def test_the_concurrency_axis_is_logarithmic_and_the_zone_marks_points_above_the_max_batch(self):
        import re
        from sb_charts import chart
        series = [{"name": "s", "pts": [(1, 1.0), (4, 2.0), (16, 3.0)], "cls": "sb-s1", "xtext": {1: "a", 4: "b", 16: "c"}}]
        svg = chart("t", "u", [1, 4, 16], {1: "1", 4: "4", 16: "16"}, series, log=True)
        cx = [float(v) for v in re.findall(r'<circle class="sb-dot sb-s1" cx="([0-9.]+)"', svg)]
        self.assertAlmostEqual(cx[1], (cx[0] + cx[2]) / 2, places=1)  # log2 positions 0, 2, 4: 4 is the midpoint
        self.assertNotIn("sb-zone", svg)
        zoned = chart("t", "u", [1, 4, 16], {1: "1", 4: "4", 16: "16"}, series, log=True, zone=(8, "above max batch 8"))
        zx = float(re.search(r'<rect class="sb-zone" x="([0-9.]+)"', zoned).group(1))
        self.assertTrue(cx[1] < zx < cx[2])
        self.assertIn("above max batch 8", zoned)

    def test_a_sweep_to_1024_renders_the_zone_labels_per_point_flags_and_the_per_gpu_toggle(self):
        concs = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024]
        page = generate(store(self.recs(*concs)))[MODEL_PAGE]
        self.assertIn(">1024</text>", page)
        self.assertIn("above max batch 8: queue wait in TTFT", page)
        self.assertIn("max batch 8, EP8, DP attention on, static, graphs", page)
        self.assertIn("(queued)", page)
        self.assertIn('class="t-per"', page)
        low = generate(store(self.recs(1, 2, 4)))[MODEL_PAGE]
        self.assertNotIn('class="sb-zone"', low)
        self.assertNotIn("(queued)", low)

    def test_an_untuned_profile_is_marked_and_kept_out_of_the_tuned_view(self):
        def step(state, step_ms):
            rec = dict(sweep("x", "2026-12-01T00:00:00Z", 1, 1.0), kind="step_profile", batch=1, phase="decode", iterations=5,
                       step_ms=step_ms, device_busy_ms=step_ms, profile_method="event_pairs",
                       kernels=[{"name": "k", "launches_per_step": 1.0, "mean_us": 1.0, "ms_per_step": step_ms, "share_pct": 100.0}])
            for key in ("concurrency", "dataset", "tokens_per_s_total", "tokens_per_s_per_gpu", "ttft_ms", "tpot_ms",
                        "failed_requests", "wall_s"):
                del rec[key]
            if state:
                rec["catalog_state"] = state
            return rec
        os.environ["RUSTINFER_SRC"] = str(store([step("untuned-correctness", 99.0)]))
        recs = perfdata.load()["m"]
        self.assertEqual(perfdata.profile_runs(recs), [])
        self.assertEqual(len(perfdata.profile_runs(recs, untuned=True)), 1)
        page = generate(store([step("untuned-correctness", 99.0)]))[MODEL_PAGE]
        self.assertIn("Not a performance profile", page)
        self.assertNotIn("Iteration overlay", page)

    def test_the_scan_catches_other_systems_hosts_paths_and_credentials_and_passes_the_pages(self):
        for text in ("ratio against AITER", "vs vLLM", "host cv350-rck", "/home/someone/x", "token ghp_abcdefghij"):
            self.assertTrue(scan_board.scan(text), text)
        self.assertEqual(scan_board.scan("incumbent InferenceX: sglang, no MTP, 8xMI355X fp8 (published)"), [])
        self.assertTrue(scan_board.scan("sglang 8xMI355X fp8 (published)"))
        for name, text in generate(store(self.recs(1, 2, 4))).items():
            self.assertEqual(scan_board.scan(text), [], name)

    def test_the_scan_covers_the_nested_model_pages(self):
        out = pathlib.Path(tempfile.mkdtemp())
        (out / "scoreboard" / "org").mkdir(parents=True)
        (out / "scoreboard" / "org" / "m.md").write_text("x\n", encoding="utf-8")
        scan_board.CONTENT = out
        try:
            self.assertEqual([p.name for p in scan_board.board_files()], ["m.md"])
        finally:
            scan_board.CONTENT = ROOT / "content"

    def two_workloads(self, customer=True):
        recs = [sweep("m1", "2026-12-01T00:00:00Z", c, 10.0 * c, 64, 64) for c in (1, 8)]
        recs += [sweep("m2", "2026-12-02T00:00:00Z", c, 20.0 * c, 64, 64) for c in (1, 8)]
        if customer:
            recs += [sweep("m1", "2026-12-01T01:00:00Z", c, 3.0 * c, 8192, 1024) for c in (1, 8)]
            recs += [sweep("m2", "2026-12-02T01:00:00Z", c, 4.0 * c, 8192, 1024) for c in (1, 8)]
        return recs

    def test_the_loader_filters_and_groups_by_workload_and_the_default_is_the_customer_workload(self):
        os.environ["RUSTINFER_SRC"] = str(store(self.two_workloads()))
        recs = perfdata.load()["m"]
        self.assertEqual(perfdata.workloads(recs), [(64, 64), (8192, 1024)])
        self.assertEqual(perfdata.default_workload(recs), (8192, 1024))
        self.assertEqual({r["workload"] for r in perfdata.runs(recs)}, {(64, 64), (8192, 1024)})
        self.assertEqual(len(perfdata.runs(recs, only=(64, 64))), 2)  # m1 and m2 at 64/64 only
        os.environ["RUSTINFER_SRC"] = str(store(self.two_workloads(customer=False)))
        self.assertEqual(perfdata.default_workload(perfdata.load()["m"]), (64, 64))
        later = self.two_workloads() + [sweep("m3", "2026-12-03T00:00:00Z", 1, 1.0, 128, 256)]
        os.environ["RUSTINFER_SRC"] = str(store(later))
        self.assertEqual(perfdata.default_workload(perfdata.load()["m"]), (8192, 1024))  # customer data wins over a later routine run
        os.environ["RUSTINFER_SRC"] = str(store([sweep("a", "2026-12-01T00:00:00Z", 1, 1.0, 64, 64), sweep("b", "2026-12-02T00:00:00Z", 1, 1.0, 128, 256)]))
        self.assertEqual(perfdata.default_workload(perfdata.load()["m"]), (128, 256))  # no customer data: the latest

    def test_the_workload_selector_defaults_to_the_customer_workload_and_labels_every_point(self):
        import re
        page = generate(store(self.two_workloads()))[MODEL_PAGE]
        wl = re.search(r'<div class="wl">.*?<div class="wl-bar">(.*?)</div>', page, re.S)
        labels = re.findall(r"<label[^>]*>(.*?)</label>", wl.group(1))
        self.assertEqual(labels, ["ISL/OSL 8192/1024 (customer workload)", "ISL/OSL 64/64"])  # the default first
        self.assertEqual(page.count('class="wl-radio"'), 2)
        self.assertEqual(len(re.findall(r'class="wl-radio" name="wl" checked', page)), 1)
        self.assertEqual(len(re.findall(r'class="wl-radio"[^>]*checked[^>]*id="wl-0"|checked id="wl-0"', page)), 1)
        self.assertIn("ISL/OSL 8192/1024, max batch 8", page)  # the workload is the first label of a point
        self.assertIn("ISL/OSL 64/64, max batch 8", page)
        self.assertIn("<th>ISL/OSL</th>", page)
        single = generate(store(self.two_workloads(customer=False)))[MODEL_PAGE]
        self.assertNotIn('class="wl-radio"', single)  # one workload: no selector
        self.assertIn("**Workload:**".replace("**", ""), re.sub(r"<[^>]+>", "", single))

    def test_the_headline_and_the_index_card_state_the_workload_and_prefer_the_customer_one(self):
        pages = generate(store(self.two_workloads()))
        for page in (pages["scoreboard.md"], pages[MODEL_PAGE]):
            self.assertIn("ISL/OSL 8192/1024 tokens (the customer workload)", page)
            self.assertIn('<span class="pf-value">32.0</span>', page)  # 4.0 x 8 at 8K/1K, not 160 from 64/64
            self.assertNotIn('<span class="pf-value">160</span>', page)
        routine = generate(store(self.two_workloads(customer=False)))["scoreboard.md"]
        self.assertIn("ISL/OSL 64/64 tokens, ", routine)
        self.assertNotIn("customer workload)", routine)

    def test_the_overlay_and_deltas_never_mix_workloads(self):
        import re
        page = generate(store(self.two_workloads()))[MODEL_PAGE]
        self.assertIn("compares milestones at the same workload only: ISL/OSL 8192/1024", page)
        self.assertIn("compares milestones at the same workload only: ISL/OSL 64/64", page)
        sections = re.findall(r'<section class="wl-p">(.*?)</section>', page, re.S)
        self.assertEqual(len(sections), 2)
        self.assertIn("+33.3% better", sections[0])  # 3 -> 4 per C at 8K/1K
        self.assertNotIn("+100.0% better", sections[0])  # the 64/64 change (10 -> 20) is not in the 8K/1K section
        self.assertIn("+100.0% better", sections[1])
        self.assertNotIn("+33.3% better", sections[1])
        os.environ["RUSTINFER_SRC"] = str(store(self.two_workloads()))
        for run in perfdata.runs(perfdata.load()["m"]):
            self.assertEqual({workload for workload in [perfdata.workload(p) for p in run["points"]]}, {run["workload"]})

    def pareto_records(self, isl=128, osl=256):
        out = []
        for conc, tpot, per_gpu in ((1, 50.0, 2.0), (8, 100.0, 10.0), (16, 100.0, 12.0)):
            rec = sweep("m1", "2026-12-01T00:00:00Z", conc, per_gpu * 8, isl, osl)
            rec["tpot_ms"] = {"p50": tpot, "p90": tpot + 1, "p99": tpot + 2}
            out.append(rec)
        return out

    def test_the_pareto_chart_plots_per_gpu_throughput_against_interactivity_with_labels_and_a_queued_marker(self):
        import re
        from gen_scoreboard import pareto_view
        os.environ["RUSTINFER_SRC"] = str(store(self.pareto_records()))
        svg = pareto_view(perfdata.load()["m"], (128, 256))
        cs = re.findall(r'<circle class="([^"]+)" cx="([0-9.]+)" cy="([0-9.]+)" r="4.5"><title>([^<]*)</title></circle>', svg)
        self.assertEqual(len(cs), 3)
        (_, x1, y1, tip1), (_, x8, y8, tip8), (c16, x16, _, tip16) = cs
        self.assertIn("20.0 tok/s per user", tip1)  # 1000 / 50 ms, by hand
        self.assertIn("10.0 tok/s per user", tip8)  # 1000 / 100 ms
        self.assertGreater(float(x1), float(x8))  # more interactive is further right
        self.assertGreater(float(y1), float(y8))  # less throughput per GPU is lower: smaller y value is higher on screen
        self.assertEqual(x8, x16)  # same TPOT, same x
        self.assertIn("2.00 tok/s per GPU", tip1)
        self.assertEqual([label for label in re.findall(r'class="sb-plabel"[^>]*>([^<]*)<', svg)], ["1", "8", "16"])
        self.assertIn("sb-dot-q", c16)  # 16 is above the max batch of 8
        self.assertEqual([("sb-dot-q" in c) for c, *_ in cs], [False, False, True])
        self.assertIn("queued (above max batch", tip16)
        self.assertIn("1000 / TPOT p50", svg)
        self.assertIn("output tokens/s per GPU", svg)

    def test_the_pareto_chart_applies_the_workload_filter_and_the_model_tab_holds_the_headline(self):
        import re
        from gen_scoreboard import pareto_view
        recs = self.pareto_records(64, 64) + self.pareto_records(8192, 1024)
        os.environ["RUSTINFER_SRC"] = str(store(recs))
        loaded = perfdata.load()["m"]
        only_64 = pareto_view(loaded, (64, 64))
        self.assertIn("ISL/OSL 64/64", only_64)
        self.assertNotIn("8192", only_64)
        page = generate(store(recs))[MODEL_PAGE]
        model_tab = re.search(r'id="panel-model".*?</section>\s*<section[^>]*id="panel-operator"', page, re.S).group(0)
        self.assertNotIn('id="panel-performance"', page)  # folded into the Model tab (2026-12-11)
        self.assertIn('class="pf-strip"', model_tab)  # the headline strip
        self.assertIn("Status", model_tab)
        self.assertEqual(model_tab.count("Throughput per GPU against interactivity, ISL/OSL"), 4)  # a title, aria-label and svg title per workload

    def test_the_pareto_chart_has_no_series_without_data_and_names_only_our_own_configurations(self):
        from sb_charts import pareto
        empty = pareto("t", [], "x", "y")
        self.assertNotIn("<circle", empty)
        for name, text in generate(store(self.pareto_records())).items():
            self.assertEqual(scan_board.scan(text), [], name)

    def test_delta_words(self):
        from gen_scoreboard import delta
        self.assertIn("+10.0% better", delta(110.0, 100.0, True))
        self.assertIn("-10.0% better", delta(90.0, 100.0, False))
        self.assertIn("-10.0% worse", delta(90.0, 100.0, True))
        self.assertEqual(delta(5.0, None, True), "-")
        self.assertIn("same", delta(100.5, 100.0, False, within=1.0))


if __name__ == "__main__":
    unittest.main()

class StyleTabs(unittest.TestCase):
    def test_every_tab_has_its_show_rules_in_the_stylesheet(self):
        """A tab without its radio and hash rules renders a blank panel (the Fusion tab, 2026-12-11)."""
        css = (pathlib.Path(__file__).resolve().parents[1] / "theme" / "style.css").read_text()
        for t in ("model", "operator", "kernel", "performance", "fusion", "host", "recipe"):
            self.assertIn(f"#mt-{t}:checked ~ .mt-p-{t} {{ display: block; }}", css, t)
            self.assertIn(f".mt:has(#{t}:target) .mt-p-{t} {{ display: block !important; }}", css, t)


class RecipeAndBadges(unittest.TestCase):
    def test_the_recipe_tab_appears_with_a_run_record_and_renders_the_pins_steps_and_expected_rows(self):
        import re
        recs = [sweep("W1: first", "2026-12-01T00:00:00Z", c, 10.0 * c) for c in (1, 8)]
        src = store(recs)
        sha = recs[0]["provenance"]["git_sha"]
        runs = pathlib.Path(src) / "docs" / "perf" / "runs" / "m"
        runs.mkdir(parents=True)
        (runs / f"{sha[:9]}.txt").write_text("binary tree: abc pipeline 20\nbuild: rustinfer build --model M --ep 8\n"
                                              "serve: rustinfer serve m.rie --ep 8\nbench C=1: rustinfer bench throughput --concurrency 1\n"
                                              "accuracy: gsm8k --limit 20 0.95\nprofiles: graph mixed 1 ms\n", encoding="utf-8")
        page = generate(src)[MODEL_PAGE]
        self.assertIn('id="panel-recipe"', page)
        tab = re.search(r'id="panel-recipe".*?</section>', page, re.S).group(0)
        for text in ("Pinned inputs", "Steps", "Expected result", "rustinfer build --model M --ep 8", "rustinfer serve m.rie",
                     "rc-table", "Full run record"):
            self.assertIn(text, tab)
        self.assertNotIn('id="panel-recipe"', generate(store(recs))[MODEL_PAGE])  # no run record, no tab

    def test_accuracy_renders_as_badges_with_pass_and_fail_against_the_bar(self):
        from gen_performance import accuracy_badges
        latest = {"provenance": {"git_sha": "abcdef1234"}}
        rec = lambda v, metric="exact_match,flexible-extract": {"kind": "accuracy", "task": "gsm8k", "metric": metric,  # noqa: E731
                                                                "value": v, "samples": 20, "n_shot": 5, "tool": "lm-eval", "date_utc": "2026-12-11T00:00:00Z",
                                                                "provenance": {"git_sha": "abcdef1234"}}
        html_ = accuracy_badges("m", [rec(0.95)], {}, latest)
        self.assertIn('class="pf-badge pf-pass"', html_)
        self.assertIn("gsm8k 19/20 flexible-extract", html_)
        self.assertIn('class="pf-badge pf-fail"', accuracy_badges("m", [rec(0.45)], {}, latest))
        self.assertIn("owner accepted 2026-12-06", accuracy_badges("m", [], {"m": {"accepted_by_owner": {"date": "2026-12-06", "evidence": "x", "scope": "s"}}}, latest))


class SpeculationVariants(unittest.TestCase):
    def test_rows_differing_only_in_speculation_are_one_configuration_drawn_side_by_side(self):
        import copy
        import re
        plain = [sweep("W1: plain", "2026-12-01T00:00:00Z", c, 10.0 * c) for c in (1, 8, 64)]
        spec = []
        for mode, k in (("off", 0), ("on", 3), ("auto", 3)):
            for c in (1, 8, 64):
                r = copy.deepcopy(sweep(f"W1: speculation {mode}", "2026-12-02T00:00:00Z", c, 11.0 * c))
                r["config"] = dict(CONFIG, speculation={"mode": mode, "draft_tokens": k, "step": "host"})
                r["config_id"] = f"spec{mode}0000"[:12].ljust(12, "0")
                spec.append(r)
        self.assertEqual(perfdata.variant(plain[0]["config"]), "plain")
        self.assertEqual(perfdata.variant(spec[3]["config"]), "speculation on, k=3 (host step)")
        self.assertEqual(perfdata.base_config_id(plain[0]["config"]), perfdata.base_config_id(spec[0]["config"]))
        page = generate(store(plain + spec))[MODEL_PAGE]
        model_tab = re.search(r'id="panel-model".*?</section>\s*<section[^>]*id="panel-operator"', page, re.S).group(0)
        self.assertEqual(len(re.findall(r"Run configuration <code>", model_tab)), 1)  # one section, not four
        self.assertNotIn("sb-superseded", model_tab)
        for label in ("speculation off", "speculation on, k=3", "speculation auto, k=3"):
            self.assertIn(f"{label}", model_tab)
        self.assertIn("The latest run&rsquo;s points, speculation auto", model_tab.replace("'", "&rsquo;"))
        self.assertGreaterEqual(model_tab.count("(latest)"), 3)  # the variants' legend entries


class ReferenceAndBound(unittest.TestCase):
    """The published incumbent's series and the computed bound (#1920): loaders refuse malformed files; the Pareto view
    draws the paired series dashed with the target line read from the file; speculation never cross-pairs; the
    concurrency curves overlay the published points at the measured concurrencies; the Recipe tab names both."""

    def recs(self, *concs, spec=None, config_id="c" * 12):
        out = []
        for c in concs:
            rec = sweep("m1", "2026-12-01T00:00:00Z", c, 10.0 * c)
            rec["tpot_ms"] = {"p50": 1000.0 / (100.0 / c), "p90": 1.0, "p99": 1.0}  # c=2: 50 tok/s per user
            if spec is not None:
                rec["config"] = dict(CONFIG, speculation=spec)
                rec["config_id"] = config_id
            out.append(rec)
        return out

    def test_the_loaders_refuse_a_series_without_its_source_and_a_bound_that_is_not_computed(self):
        good = store([], refs=[ref_series()], bounds=[bound_doc()])
        self.assertEqual(len(perfdata.references(good)["m"]), 1)
        self.assertIn("c" * 12, perfdata.bounds(good)["m"])
        bad = ref_series()
        del bad["source"]["retrieved_utc"]
        with self.assertRaises(SystemExit):
            perfdata.references(store([], refs=[bad]))
        bad = ref_series()
        bad["target"] = {"tokens_per_s_per_user": 50.0, "total_tokens_per_s_per_gpu": 1.0}  # no derivation
        with self.assertRaises(SystemExit):
            perfdata.references(store([], refs=[bad]))
        bad = ref_series()
        bad["speculation"] = {"method": "eagle3"}
        with self.assertRaises(SystemExit):
            perfdata.references(store([], refs=[bad]))
        doc = bound_doc()
        doc["computed"] = False
        with self.assertRaises(SystemExit):
            perfdata.bounds(store([], bounds=[doc]))
        doc = bound_doc()
        doc["device"]["source"] = {}
        with self.assertRaises(SystemExit):
            perfdata.bounds(store([], bounds=[doc]))

    def test_the_pareto_view_draws_the_paired_series_dashed_with_the_bound_and_the_target_line_from_the_file(self):
        import re
        from gen_scoreboard import pareto_view
        refs = [ref_series("none"), ref_series("mtp"), ref_series("none", dtype="fp4"), ref_series("none", workload=(8192, 1024)),
                ref_series("none", framework="atom")]
        src = store(self.recs(2, 8), refs=refs, bounds=[bound_doc()])
        os.environ["RUSTINFER_SRC"] = str(src)
        svg = pareto_view(perfdata.load()["m"], (128, 256), perfdata.references(src)["m"], perfdata.bounds(src)["m"])
        dashed = re.findall(r'<polyline class="sb-line (sb-[a-z0-9]+) sb-dash"', svg)
        self.assertEqual(dashed, ["sb-r1", "sb-r2", "sb-bound"])  # ATOM first, then sglang, then the bound; not MTP, fp4 or another workload
        self.assertIn("incumbent InferenceX: atom, no MTP, 8xMI355X fp8", svg)
        self.assertIn("published InferenceX: sglang, no MTP, 8xMI355X fp8 (second published series)", svg)
        self.assertNotIn("MTP k=3", svg)
        self.assertIn("hardware bound (computed): decode-memory-floor-v2, ep8-dp8, 8xMI350X", svg)
        # The reference markers carry the output share (1600 * 256/384 = 1066.67 output tok/s per GPU at 50 tok/s per user).
        self.assertIn("50.0 tok/s per user, 1067 output tok/s per GPU (1600 total)", svg)
        # The target line stands at ATOM's target point (50 tok/s per user), labelled, at the same x as ATOM's marker.
        line = re.search(r'<line class="sb-target" x1="([0-9.]+)"', svg)
        self.assertIsNotNone(line)
        marker = re.search(r'<circle class="sb-dot sb-r1 sb-dot-ref" cx="([0-9.]+)" cy="[0-9.]+" r="3"><title>incumbent[^<]*50.0 tok/s per user', svg)
        self.assertEqual(line.group(1), marker.group(1))
        self.assertIn("target: 50.0 tok/s per user (ATOM no MTP: 1600 total tok/s per GPU, interpolated)", svg)
        self.assertIn("the incumbent to beat (owner decision 2026-12-11)", svg)
        # The provenance under the chart: the source link, retrieval, runs, version, the interpolated target, the datasheet.
        self.assertIn('href="https://example.invalid/api/v1/benchmarks?model=x"', svg)
        self.assertIn("retrieved 2026-12-12, runs 2026-11-05, img:v1", svg)
        self.assertIn("at 50.0 tok/s per user: 1600 total tok/s per GPU (1067 output), interpolated between C=32 and C=32 of the published points", svg)
        self.assertIn("computed, not measured", svg)
        self.assertIn('href="https://example.invalid/datasheet.pdf"', svg)
        self.assertIn("Published axis: total (input + output) tokens/s per GPU", svg)
        # Without files: no dashed series, no target line, no provenance.
        plain = pareto_view(perfdata.load()["m"], (128, 256))
        self.assertNotIn("sb-dash", plain)
        self.assertNotIn("sb-target", plain)
        self.assertNotIn("sb-prov", plain)

    def test_speculation_rows_pair_with_the_mtp_series_and_plain_rows_with_the_no_mtp_series_never_across(self):
        import re
        from gen_scoreboard import pareto_view
        refs = [ref_series("none"), ref_series("mtp")]
        on = self.recs(2, 8, spec={"mode": "on", "draft_tokens": 3}, config_id="spec00000000")
        off = self.recs(2, 8, spec={"mode": "off"}, config_id="specoff00000")
        for recs, expect in ((on, ["MTP k=3"]), (off, ["no MTP"]), (self.recs(2, 8) + on, ["no MTP", "MTP k=3"])):
            src = store(recs, refs=refs)
            os.environ["RUSTINFER_SRC"] = str(src)
            svg = pareto_view(perfdata.load()["m"], (128, 256), perfdata.references(src)["m"], {})
            names = re.findall(r"published InferenceX: sglang, (no MTP|MTP k=3), 8xMI355X fp8", svg)
            self.assertEqual(sorted(set(names)), sorted(expect), svg[:200])
        self.assertEqual(perfdata.speculation_method(CONFIG), "none")
        self.assertEqual(perfdata.speculation_method(dict(CONFIG, speculation={"mode": "auto"})), "mtp")
        self.assertEqual(perfdata.weights_dtype({"quantization": {"weights": "mxfp4 e2m1, 32-group scales"}}), "fp4")

    def test_the_concurrency_curves_overlay_the_published_points_at_the_measured_concurrencies_only(self):
        import re
        from gen_scoreboard import curves, overlays_for
        src = store(self.recs(8, 16), refs=[ref_series("none")], bounds=[bound_doc()])
        os.environ["RUSTINFER_SRC"] = str(src)
        records = perfdata.load()["m"]
        run = perfdata.runs(records)[-1]
        overlays = overlays_for(perfdata.references(src)["m"], perfdata.bounds(src)["m"], [run], (128, 256))
        self.assertEqual([o["cls"] for o in overlays], ["sb-r1", "sb-bound"])
        html = curves([run], (), overlays)
        per_gpu = html.split('aria-label="Output tokens/s per GPU')[1].split('aria-label="Time to first token')[0]
        tips = re.findall(r"<title>(published InferenceX[^<]*|hardware bound[^<]*)</title>", per_gpu)
        self.assertTrue(any("C=16, sglang no MTP (published): 667 tok/s" in t for t in tips), tips)  # 1000 * 256/384
        self.assertFalse(any("C=32" in t or "C=64" in t for t in tips), tips)  # only the measured concurrencies
        self.assertTrue(any(t.startswith("hardware bound (computed), C=8") or "C=8, hardware bound (computed)" in t for t in tips), tips)
        self.assertIn("sb-r1 sb-dash", per_gpu)
        self.assertIn("published InferenceX: sglang, no MTP, 8xMI355X fp8", per_gpu)  # the legend
        total = html.split('aria-label="Output tokens/s per GPU')[0]
        self.assertIn("C=16, sglang no MTP (published): 5333 tok/s", total)  # per GPU x 8 GPUs on the all-GPU chart

    def test_a_bound_computed_for_another_configuration_with_the_same_inputs_applies_and_says_so(self):
        from gen_scoreboard import pareto_view
        other = bound_doc(config_id="other0000000")
        on = self.recs(2, 8, spec={"mode": "on", "draft_tokens": 3}, config_id="spec00000000")
        src = store(on, bounds=[other])
        os.environ["RUSTINFER_SRC"] = str(src)
        run = perfdata.runs(perfdata.load()["m"])[-1]
        self.assertEqual(perfdata.bound_for(perfdata.bounds(src)["m"], run)["config_id"], "other0000000")
        svg = pareto_view(perfdata.load()["m"], (128, 256), (), perfdata.bounds(src)["m"])
        self.assertIn("sb-bound sb-dash", svg)
        self.assertIn("for configuration <code>other0000000</code> (it applies to every configuration with the same GPUs, EP cut and dtypes", svg)
        # Another EP cut or dtype is not the same bound.
        differs = dict(CONFIG, parallelism={"tp": 8, "ep": 1, "dp_attention": False})
        self.assertIsNone(perfdata.bound_for(perfdata.bounds(src)["m"], dict(run, config=differs, config_id="x" * 12)))
        fp4 = dict(CONFIG, quantization={"weights": "mxfp4", "kv_cache": "fp8"})
        self.assertIsNone(perfdata.bound_for(perfdata.bounds(src)["m"], dict(run, config=fp4, config_id="y" * 12)))
        # Another workload is not the same bound either.
        self.assertIsNone(perfdata.bound_for(perfdata.bounds(src)["m"], dict(run, workload=(8192, 1024))))

    def test_the_recipe_tab_names_the_paired_reference_and_the_bound(self):
        from gen_recipe import reference_lines
        src = store(self.recs(2, 8), refs=[ref_series("none"), ref_series("mtp")], bounds=[bound_doc(), bound_doc(config_id="tp8cut000000", cut="tp")])
        os.environ["RUSTINFER_SRC"] = str(src)
        run = perfdata.runs(perfdata.load()["m"])[-1]
        lines = reference_lines(run, perfdata.references(src)["m"], perfdata.bounds(src)["m"])
        self.assertEqual(len(lines), 3)
        self.assertIn("hardware bound, other cut (tp8), 8xMI350X", lines[2])
        self.assertIn("the other cut, dotted on the charts; computed, not measured", lines[2])
        self.assertIn("C=8: 2.50 ms, 400 tok/s per GPU", lines[2])
        self.assertIn("published InferenceX: sglang, no MTP, 8xMI355X fp8", lines[0])
        self.assertIn("3 published points, retrieved 2026-12-12, runs 2026-11-05, img:v1", lines[0])
        self.assertIn("at 50 tok/s per user: 1600 total tok/s per GPU (1067 output), interpolated between C=32 and C=32", lines[0])
        self.assertNotIn("MTP k=3", lines[0])
        self.assertIn("hardware bound (computed): decode-memory-floor-v2, ep8-dp8, 8xMI350X", lines[1])
        self.assertIn("computed, not measured", lines[1])
        self.assertIn("C=8: 3.00 ms, 333 tok/s per GPU", lines[1])
        self.assertIn("docs/perf/bounds/m/cccccccccccc.json", lines[1])
        page = generate(src)[MODEL_PAGE]
        self.assertIn("sb-prov", page)
        self.assertIn("published InferenceX: sglang, no MTP", page)

    def test_the_target_line_comes_from_the_incumbent_atom_only_and_sglang_stays_a_second_series(self):
        from gen_scoreboard import pareto_view
        src = store(self.recs(2, 8), refs=[ref_series("none")])  # SGLang only
        os.environ["RUSTINFER_SRC"] = str(src)
        svg = pareto_view(perfdata.load()["m"], (128, 256), perfdata.references(src)["m"], {})
        self.assertNotIn("sb-target", svg)
        self.assertIn("(second published series)", svg)
        src = store(self.recs(2, 8), refs=[ref_series("none"), ref_series("none", framework="atom", points=((8, 120.0, 30.0), (32, 50.0, 1200.0), (64, 30.0, 2000.0)))])
        os.environ["RUSTINFER_SRC"] = str(src)
        svg = pareto_view(perfdata.load()["m"], (128, 256), perfdata.references(src)["m"], {})
        self.assertEqual(svg.count('class="sb-target"'), 1)
        self.assertIn("target: 50.0 tok/s per user (ATOM no MTP: 1200 total tok/s per GPU, interpolated)", svg)

    def test_the_latest_points_table_rates_each_row_against_atom_at_the_same_concurrency(self):
        from gen_scoreboard import latest_table
        atom = ref_series("none", framework="atom", points=((8, 120.0, 30.0), (32, 50.0, 1200.0)))  # C=8: 30 * 256/384 = 20 output tok/s per GPU
        src = store(self.recs(2, 8), refs=[ref_series("none"), atom, ref_series("mtp", framework="atom")])
        os.environ["RUSTINFER_SRC"] = str(src)
        run = perfdata.runs(perfdata.load()["m"])[-1]
        table = latest_table(run, perfdata.references(src)["m"])
        self.assertIn("| vs ATOM (output tok/s per GPU) |", table)
        self.assertIn("| 10.0 | 0.50x (ATOM 20.0) |", table)  # C=8: ours 80 / 8 GPUs = 10 against ATOM's 20
        self.assertIn("| no ATOM point at C=2 |", table)
        self.assertIn("no ATOM series", latest_table(run, [ref_series("none")]))  # SGLang alone is not the incumbent
        on = self.recs(8, spec={"mode": "on", "draft_tokens": 3}, config_id="spec00000000")
        src = store(on, refs=[atom, ref_series("mtp", framework="atom", points=((8, 150.0, 60.0),))])
        os.environ["RUSTINFER_SRC"] = str(src)
        run = perfdata.runs(perfdata.load()["m"])[-1]
        self.assertIn("| 0.25x (ATOM 40.0) |", latest_table(run, perfdata.references(src)["m"]))  # the MTP series, never the no-MTP one

    def test_the_other_cut_s_bound_is_drawn_dotted_and_named(self):
        import re
        from gen_scoreboard import curves, overlays_for, pareto_view
        bounds = [bound_doc(), bound_doc(config_id="tp8cut000000", cut="tp")]
        src = store(self.recs(2, 8), bounds=bounds)
        os.environ["RUSTINFER_SRC"] = str(src)
        loaded = perfdata.bounds(src)["m"]
        run = perfdata.runs(perfdata.load()["m"])[-1]
        self.assertEqual(perfdata.bound_for(loaded, run)["config_id"], "c" * 12)  # the row's own cut (ep-dp)
        self.assertEqual(perfdata.other_cut_bound(loaded, run)["config_id"], "tp8cut000000")
        svg = pareto_view(perfdata.load()["m"], (128, 256), (), loaded)
        self.assertEqual(re.findall(r'<polyline class="sb-line (sb-bound(?: sb-dotted)?) sb-dash"', svg), ["sb-bound", "sb-bound sb-dotted"])
        self.assertIn("hardware bound (computed): decode-memory-floor-v2, ep8-dp8, 8xMI350X", svg)
        self.assertIn("hardware bound, other cut (tp8), 8xMI350X", svg)
        self.assertIn("the other cut, dotted; computed, not measured", svg)
        overlays = overlays_for((), loaded, [run], (128, 256))
        self.assertEqual([o["cls"] for o in overlays], ["sb-bound", "sb-bound sb-dotted"])
        html = curves([run], (), overlays)
        self.assertIn("sb-bound sb-dotted sb-dash", html)
        self.assertIn("hardware bound, other cut (tp8)", html)
        # A TP row sees the TP bound as its own and the EP one as the other cut.
        tp_run = dict(run, config=dict(CONFIG, parallelism={"tp": 8, "ep": 1, "dp_attention": False}), config_id="t" * 12)
        self.assertEqual(perfdata.bound_for(loaded, tp_run)["config_id"], "tp8cut000000")
        self.assertEqual(perfdata.other_cut_bound(loaded, tp_run)["config_id"], "c" * 12)
