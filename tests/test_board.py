"""Controls of the performance board: an empty store gives empty states and no
figure, a record that is not a measurement is refused, the generators are
deterministic, the scan catches another system's name, and the delta words
are right. Run: python -m unittest discover -s tests (from the repository root)."""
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


def sweep(milestone, date, conc, tps):
    pct = {"p50": 100.0, "p90": 110.0, "p99": 120.0}
    return {"schema": perfdata.SCHEMA, "kind": "serve_sweep", "run_id": "0" * 16, "date_utc": date, "model": "m",
            "config_id": "c" * 12, "config": CONFIG, "milestone": milestone, "provenance": PROV, "concurrency": conc,
            "dataset": {"input_tokens": 128, "output_tokens": 256, "requests": 2 * conc}, "tokens_per_s_total": tps,
            "tokens_per_s_per_gpu": tps / 8, "ttft_ms": pct, "tpot_ms": pct, "failed_requests": 0, "wall_s": 10.0}


def store(records):
    src = pathlib.Path(tempfile.mkdtemp())
    hist = src / "docs" / "perf" / "history"
    hist.mkdir(parents=True)
    if records is not None:
        (hist / "m.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return src


def generate(src, names=("performance", "scoreboard", "kernel-times")):
    """The text of the named generators' pages for the store `src`."""
    out = pathlib.Path(tempfile.mkdtemp())
    os.environ["RUSTINFER_SRC"] = str(src)
    common.CONTENT = out
    pages = {}
    for name in names:
        module = importlib.import_module({"performance": "gen_performance", "scoreboard": "gen_scoreboard", "kernel-times": "gen_kernel_times"}[name])
        module.main()
        pages[name] = (out / f"{name}.md").read_text(encoding="utf-8")
    return pages


class Board(unittest.TestCase):
    def test_an_empty_store_gives_empty_states_and_no_figure(self):
        pages = generate(store(None))
        self.assertIn("No model has been measured yet", pages["performance"])
        self.assertNotIn("pf-value", pages["performance"])
        self.assertIn("No measurements have been recorded yet", pages["scoreboard"])
        self.assertIn("No per-kernel profiles", pages["kernel-times"])
        card = generate(store([]))["performance"]
        self.assertIn("not measured yet", card)
        self.assertNotIn("pf-value", card)

    def test_the_headline_is_the_recorded_number_and_the_change_is_computed(self):
        recs = [sweep("first", "2026-12-01T00:00:00Z", 4, 40.0), sweep("second", "2026-12-02T00:00:00Z", 4, 44.0)]
        page = generate(store(recs))["performance"]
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

    def test_the_generators_are_deterministic(self):
        src = store([sweep("first", "2026-12-01T00:00:00Z", 1, 10.0), sweep("first", "2026-12-01T00:00:00Z", 2, 19.0)])
        self.assertEqual(generate(src), generate(src))

    def test_the_scan_catches_other_systems_hosts_paths_and_credentials_and_passes_the_pages(self):
        for text in ("ratio against AITER", "vs vLLM", "host cv350-rck", "/home/someone/x", "token ghp_abcdefghij"):
            self.assertTrue(scan_board.scan(text), text)
        pages = generate(store([sweep("first", "2026-12-01T00:00:00Z", 1, 10.0)]))
        for name, text in pages.items():
            self.assertEqual(scan_board.scan(text), [], name)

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
        page = generate(store([step("untuned-correctness", 99.0)]), ("kernel-times",))["kernel-times"]
        self.assertIn("Not a performance profile", page)
        self.assertNotIn("Iteration overlay", page)

    def test_delta_words(self):
        from gen_scoreboard import delta
        self.assertIn("+10.0% better", delta(110.0, 100.0, True))
        self.assertIn("-10.0% better", delta(90.0, 100.0, False))
        self.assertIn("-10.0% worse", delta(90.0, 100.0, True))
        self.assertEqual(delta(5.0, None, True), "-")


if __name__ == "__main__":
    unittest.main()
