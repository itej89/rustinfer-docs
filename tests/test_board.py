"""Controls of the performance board: an empty store gives empty states and no
figure, a record that is not a measurement is refused, the row policy puts every run
where the design says, the hero picks the headline concurrency and compares at it, the
tracker is a stepped line with the latest point emphasised, the recipe comes from the
record and cannot carry a host name, a path or a token, the nested switches and the
redirects are in place, the generators are deterministic and the scan catches another
system's name. Run with the site's venv (the generators import `markdown`):
.venv/bin/python -m unittest discover -s tests."""
import importlib
import json
import os
import pathlib
import re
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
          "profile": {"max_batch": 8, "bucket_policy": "batch 1..8 (opt 1), num_tokens 1..2048 (opt 256), seq_len 1..8192 (opt 1024)"},
          "quantization": {"weights": "fp8 e4m3, 128x128 block scales", "kv_cache": "fp8 e4m3, per-group scales (fp8-group)"},
          "launches": "graphs", "artifact_profile": "p.profile.json"}


def sweep(milestone, date, conc, tps, isl=128, osl=256, config=None, ttft=100.0, tpot=100.0, requests=None):
    cfg = config or CONFIG
    return {"schema": perfdata.SCHEMA, "kind": "serve_sweep", "run_id": f"{conc:016x}", "date_utc": date, "model": "m",
            "config_id": "c" * 12 if cfg is CONFIG else "d" * 12, "config": cfg, "milestone": milestone, "provenance": PROV,
            "concurrency": conc, "dataset": {"input_tokens": isl, "output_tokens": osl, "requests": requests or 2 * conc},
            "tokens_per_s_total": tps, "tokens_per_s_per_gpu": tps / 8, "ttft_ms": {"p50": ttft, "p90": ttft * 1.1, "p99": ttft * 1.2},
            "tpot_ms": {"p50": tpot, "p90": tpot * 1.1, "p99": tpot * 1.2}, "failed_requests": 0, "wall_s": 10.0}


def accuracy_record(milestone, date, value, metric="exact_match,flexible-extract"):
    rec = dict(sweep(milestone, date, 1, 1.0), kind="accuracy", task="gsm8k", metric=metric, value=value, samples=200,
               tool="lm-eval 0.4.13", n_shot=5, stderr=0.01)
    for key in ("concurrency", "dataset", "tokens_per_s_total", "tokens_per_s_per_gpu", "ttft_ms", "tpot_ms", "failed_requests", "wall_s"):
        del rec[key]
    return rec


def store(records, models=("m",), status=True, vendors=None):
    """A rustinfer checkout stand-in: history of model `m` (records None: no file) and a status file per model
    (vendor "org" unless `vendors` names another)."""
    src = pathlib.Path(tempfile.mkdtemp())
    hist, stat = src / "docs" / "perf" / "history", src / "docs" / "perf" / "status"
    hist.mkdir(parents=True)
    stat.mkdir(parents=True)
    if records is not None:
        (hist / "m.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    if status:
        for name in models:
            vendor = (vendors or {}).get(name, "org")
            doc = {"schema": "rustinfer-perf-status-v1", "model": name, "vendor": vendor, "hf_id": f"{vendor}/{name.upper()}",
                   "accepted_by_owner": {"date": "2026-12-06", "evidence": "https://example.org/e", "scope": "s"}}
            (stat / f"{name}.json").write_text(json.dumps(doc), encoding="utf-8")
    return src


def generate(src):
    """{relative page path: text} of every page gen_board.py writes for the store `src`."""
    out = pathlib.Path(tempfile.mkdtemp())
    os.environ["RUSTINFER_SRC"] = str(src)
    common.CONTENT = out
    importlib.import_module("gen_board").main()
    return {p.relative_to(out).as_posix(): p.read_text(encoding="utf-8") for p in out.rglob("*.md")}


def loaded(records):
    os.environ["RUSTINFER_SRC"] = str(store(records))
    return perfdata.load()["m"]


def panel(page, anchor):
    """The HTML of the switch panel that opens with the anchor id."""
    i = page.index(f'<span class="tabs-a" id="{anchor}"></span>')
    return page[i:page.index("</section>", i)]


def hero_of(page):
    return re.search(r'<header class="sb-hero">.*?</header>', page, re.S).group(0)


VIEWS = ("details", "kernels", "recipe")


class Board(unittest.TestCase):
    def recs(self, *concs, milestone="m1", date="2026-12-01T00:00:00Z"):
        return [sweep(milestone, date, c, 10.0 * c) for c in concs]

    # ---------------------------------------------------------------- empty states and refusals

    def test_an_empty_store_gives_empty_states_and_no_figure(self):
        pages = generate(store(None, models=()))
        self.assertIn("No model has been measured yet", pages["scoreboard.md"])
        self.assertNotIn("sb-num", pages["scoreboard.md"])
        page = generate(store([]))["scoreboard.md"]
        self.assertIn("not measured yet", hero_of(page))
        self.assertNotIn("sb-num", page)
        self.assertNotIn("sb-step-path", page)
        self.assertIn("Operators: not measured yet", page)
        self.assertIn("Per-kernel time per decode step: not measured yet", page)
        self.assertIn("Recipe: not measured yet", page)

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
            path.write_text(json.dumps({k: v for k, v in doc.items() if k != field}))
            os.environ["RUSTINFER_SRC"] = str(src)
            with self.assertRaises(SystemExit) as caught:
                perfdata.status()
            self.assertIn("m.json", str(caught.exception))
        path.write_text(json.dumps(dict(doc, vendor="other")))
        with self.assertRaises(SystemExit):
            perfdata.status()
        with self.assertRaises(SystemExit) as caught:
            generate(store(self.recs(1), status=False))
        self.assertIn("model m has history but no", str(caught.exception))

    def test_the_generators_are_deterministic(self):
        src = store(self.policy_records())
        self.assertEqual(generate(src), generate(src))

    # ---------------------------------------------------------------- the one page and its switches

    def test_the_page_has_nested_vendor_model_and_view_switches_with_anchors(self):
        pages = generate(store(self.recs(1, 2), models=("m", "n", "q"), vendors={"q": "acme"}))
        self.assertEqual(sorted(pages), ["kernel-times.md", "performance.md", "scoreboard.md", "scoreboard/acme/q.md",
                                         "scoreboard/org/m.md", "scoreboard/org/n.md"])
        page = pages["scoreboard.md"]
        vendor_radios = re.findall(r'<input type="radio" class="tabs-r" name="sb-v" id="sb-v-([\w.-]+)"( checked)?>', page)
        self.assertEqual(vendor_radios, [("acme", " checked"), ("org", "")])  # vendors in order, the first selected
        self.assertEqual(re.findall(r'name="sb-m-org" id="sb-m-org-(\w+)"( checked)?>', page), [("m", " checked"), ("n", "")])
        self.assertEqual(re.findall(r'name="sb-m-acme" id="sb-m-acme-(\w+)"( checked)?>', page), [("q", " checked")])
        for anchor in ("acme", "org", "acme--q", "org--m", "org--n") + tuple(f"org--m-{v}" for v in VIEWS):
            self.assertEqual(page.count(f'<span class="tabs-a" id="{anchor}"></span>'), 1, anchor)
        self.assertEqual(re.findall(r'name="sb-t-org--m" id="sb-t-org--m-(\w+)"( checked)?>', page),
                         [("details", " checked"), ("kernels", ""), ("recipe", "")])
        self.assertNotIn("-host", page)  # the Host view only exists with host records
        self.assertNotIn("<script", page)  # nothing on the page needs a script
        # every switch is radios, then one bar, then panels: the CSS counts them by type among siblings
        for m in re.finditer(r'<div class="tabs tabs-(\w+)">((?:<input [^>]+>)+)<div class="tabs-bar" role="tablist">', page):
            self.assertGreaterEqual(m.group(2).count("<input"), 1)
        self.assertEqual(page.count('<div class="tabs tabs-vendor">'), 1)
        self.assertEqual(page.count('<div class="tabs tabs-model">'), 2)
        self.assertEqual(page.count('<div class="tabs tabs-view">'), 3)
        self.assertEqual(len(re.findall(r'role="tab" id="tab-sb-v-\w+" aria-controls="panel-sb-v-\w+"', page)), 2)

    def test_the_host_view_is_added_when_host_records_exist(self):
        host = dict(sweep("h", "2026-12-01T00:00:00Z", 1, 1.0), kind="host_load")
        page = generate(store(self.recs(1) + [host]))["scoreboard.md"]
        self.assertIn('<span class="tabs-a" id="org--m-host"></span>', page)
        self.assertIn('id="sb-t-org--m-host"', page)

    def test_the_old_pages_are_redirects_with_a_visible_link(self):
        pages = generate(store(self.recs(1), models=("m", "n")))
        self.assertIn("redirect: ../../scoreboard.html#org--m\n", pages["scoreboard/org/m.md"])
        self.assertIn("(../../scoreboard.html#org--m)", pages["scoreboard/org/m.md"])
        self.assertIn("redirect: ../../scoreboard.html#org--n\n", pages["scoreboard/org/n.md"])
        self.assertIn("redirect: scoreboard.html#org--m-kernels\n", pages["kernel-times.md"])
        self.assertIn("redirect: scoreboard.html\n", pages["performance.md"])
        self.assertIn("(scoreboard.html)", pages["performance.md"])
        import build
        html = build.redirect_page("../../scoreboard.html#org--m")
        self.assertIn('<meta http-equiv="refresh" content="0; url=../../scoreboard.html#org--m">', html)
        self.assertIn('<a href="../../scoreboard.html#org--m">', html)

    # ---------------------------------------------------------------- the row policy

    def policy_records(self):
        """Routine 64/64 runs, a defective 8K/200 run, an informational run, then the published 8K/1K milestones."""
        recs = [sweep("m1 routine", "2026-12-01T00:00:00Z", c, 10.0 * c, 64, 64) for c in (1, 8)]
        recs += [sweep("m2 routine", "2026-12-02T00:00:00Z", c, 20.0 * c, 64, 64) for c in (1, 8)]
        recs += [sweep("defective catalog baseline (timed on random rows): quick 8K series", "2026-12-03T00:00:00Z", c, 1.0 * c, 8192, 200)
                 for c in (1, 8)]
        recs += [sweep("informational: host load 40 during the run", "2026-12-04T00:00:00Z", 8, 3.0, 8192, 1024)]
        recs += [sweep("#10 first 8K/1K; gsm8k --limit 20 18/20", "2026-12-05T00:00:00Z", c, 10.0 * c, 8192, 1024, ttft=8000.0, tpot=50.0)
                 for c in (1, 4, 8)]
        recs += [sweep("#11 kernel v2 + #12 exchange v3 (catalog5), static exchange: 8K series; gsm8k --limit 20 19/20", "2026-12-06T00:00:00Z",
                       c, 11.0 * c, 8192, 1024, ttft=6998.0, tpot=40.0) for c in (1, 4, 8)]
        return recs

    def test_superseded_rows_are_listed_with_their_reason_and_never_published(self):
        recs = loaded(self.policy_records())
        sup = perfdata.superseded_runs(recs)
        self.assertEqual([(r["reason"], r["workload"]) for r in sup], [("defective", (8192, 200)), ("informational", (8192, 1024))])
        self.assertEqual([r["milestone"][:3] for r in perfdata.milestones(recs)], ["#10", "#11"])  # the informational 8K/1K run is not a milestone
        page = generate(store(self.policy_records()))["scoreboard.md"]
        self.assertNotIn("defective", hero_of(page))
        self.assertNotIn("informational", hero_of(page))
        self.assertNotIn("8192/200", hero_of(page))
        sup_block = re.search(r'<details class="sb-more"><summary>Superseded measurements \(2\)</summary>.*?</details>', page, re.S).group(0)
        self.assertIn("Reason (defective)", sup_block)
        self.assertIn("Reason (informational)", sup_block)
        self.assertIn("timed on random rows", sup_block)
        self.assertEqual(page.count("timed on random rows"), 1)  # the defective text is in the superseded list only
        track = re.search(r'<section class="sb-track">.*?</section>', page, re.S).group(0)
        self.assertNotIn("defective", track)

    def test_the_primary_is_the_latest_published_group_and_the_others_are_in_the_drill_down(self):
        recs = loaded(self.policy_records())
        self.assertEqual(perfdata.primary(recs), ((8192, 1024), perfdata.deployment_id(CONFIG)))
        self.assertEqual([r["milestone"][:3] for r in perfdata.milestones(recs)], ["#10", "#11"])
        others = perfdata.other_groups(recs)
        self.assertEqual([(w, [r["milestone"] for r in rl]) for w, _, rl in others], [((64, 64), ["m1 routine", "m2 routine"])])
        page = generate(store(self.policy_records()))["scoreboard.md"]
        self.assertIn("Other workloads (1)", page)
        other = re.search(r'<details class="sb-more"><summary>Other workloads \(1\)</summary>.*?</details>', page, re.S).group(0)
        self.assertIn("ISL/OSL 64/64", other)
        self.assertIn("+100.0% better", other)  # 10 -> 20 at 64/64 is compared inside its own group only
        self.assertNotIn("+100.0% better", hero_of(page))
        self.assertIn("ISL/OSL 8192/1024", hero_of(page))

    def test_a_profile_change_continues_the_story_and_a_deployment_change_starts_another_group(self):
        retuned = dict(CONFIG, profile={"max_batch": 128, "bucket_policy": "batch 1..128 (opt 64), num_tokens 1..2048 (opt 2048), seq_len 1..9216 (opt 8192)"},
                       artifact_profile="other.profile.json")
        compact = dict(CONFIG, dispatch="compact")
        recs = [sweep("a", "2026-12-01T00:00:00Z", 8, 80.0, 8192, 1024), sweep("b", "2026-12-02T00:00:00Z", 8, 90.0, 8192, 1024, config=retuned)]
        loaded_recs = loaded(recs)
        self.assertEqual([r["milestone"] for r in perfdata.milestones(loaded_recs)], ["a", "b"])  # same deployment, two milestones
        self.assertEqual(perfdata.other_groups(loaded_recs), [])
        loaded_recs = loaded(recs + [sweep("c", "2026-12-03T00:00:00Z", 8, 95.0, 8192, 1024, config=compact)])
        self.assertEqual([r["milestone"] for r in perfdata.milestones(loaded_recs)], ["c"])  # the latest published run names the primary
        self.assertEqual([[r["milestone"] for r in rl] for _, _, rl in perfdata.other_groups(loaded_recs)], [["a", "b"]])
        self.assertEqual(perfdata.deployment_label(compact), "EP8, DP attention, compact exchange, graphs")
        self.assertEqual(perfdata.deployment_label(dict(CONFIG, parallelism={"tp": 8, "ep": 1, "dp_attention": False})),
                         "TP8, static exchange, graphs")

    # ---------------------------------------------------------------- the hero

    def test_the_hero_uses_the_highest_published_concurrency_and_compares_at_it(self):
        page = generate(store(self.policy_records()))["scoreboard.md"]
        hero = hero_of(page)
        self.assertIn("8 concurrent requests", hero)
        self.assertIn('<p class="sb-num">88.0<span class="sb-unit">tok/s</span>', hero)  # 11 x 8 at C=8, not 11 at C=1
        self.assertIn("+10.0% better</span> vs previous milestone", hero)  # 80 -> 88 at C=8
        self.assertIn('<p class="sb-num">7.0<span class="sb-unit">s</span>', hero)  # 6998 ms reads as seconds in the hero only
        self.assertIn("-12.5% better</span> vs previous milestone", hero)  # TTFT 8000 -> 6998
        self.assertIn('<p class="sb-num">40.0<span class="sb-unit">ms</span>', hero)
        self.assertIn("-20.0% better", hero)  # TPOT 50 -> 40
        self.assertIn("Measured 2026-12-06.", hero)
        self.assertIn("This milestone: ", hero)
        self.assertIn('<a href="https://github.com/itej89/rustinfer/issues/11">#11</a> kernel v2 + <a href="https://github.com/itej89/rustinfer/issues/12">#12</a> exchange v3 (catalog5), static exchange', hero)
        self.assertNotIn("gsm8k --limit", hero.split('<p class="sb-what">')[1])  # the sentence is the first clause only
        self.assertIn("8192/1024 &middot; EP8, DP attention, static exchange, graphs", hero)
        self.assertIn("6998", panel(page, "org--m-details"))  # the drill-down stays in milliseconds

    def test_the_hero_without_a_previous_point_at_its_concurrency_says_so(self):
        recs = [sweep("a", "2026-12-01T00:00:00Z", 4, 40.0), sweep("b", "2026-12-02T00:00:00Z", 8, 90.0)]
        hero = hero_of(generate(store(recs))["scoreboard.md"])
        self.assertIn("no previous point at concurrency 8", hero)
        single = hero_of(generate(store(self.recs(1, 8)))["scoreboard.md"])
        self.assertIn("first milestone", single)
        self.assertNotIn("vs previous", single)

    def test_the_accuracy_figure_comes_from_the_milestone_note_until_a_record_exists(self):
        page = generate(store(self.policy_records()))["scoreboard.md"]
        hero = hero_of(page)
        self.assertIn('<p class="sb-num">19/20<span class="sb-unit"></span>', hero)
        self.assertIn("20-sample check recorded in the milestone note", hero)
        self.assertIn("+1 of 20 better</span> vs previous milestone", hero)  # 18/20 -> 19/20
        recs = self.policy_records() + [accuracy_record(self.policy_records()[-1]["milestone"], "2026-12-06T01:00:00Z", 0.96),
                                        accuracy_record(self.policy_records()[-1]["milestone"], "2026-12-06T01:00:00Z", 0.87, "exact_match,strict-match")]
        hero = hero_of(generate(store(recs))["scoreboard.md"])
        self.assertIn('<p class="sb-num">0.960<span class="sb-unit"></span>', hero)  # the record wins over the note
        self.assertIn("gsm8k flexible-extract, 200 samples, lm-eval 0.4.13", hero)
        self.assertNotIn("0.870", hero)
        none = hero_of(generate(store(self.recs(1, 8)))["scoreboard.md"])
        self.assertIn("accuracy check: not recorded for this run", none)
        acc = perfdata.accuracy_of(perfdata.milestones(loaded(self.policy_records()))[-1], loaded(self.policy_records()))
        self.assertEqual((acc["text"], acc["samples"], acc["right"]), ("19/20", 20, 19))

    def test_the_milestone_summary_is_the_first_clause(self):
        self.assertEqual(perfdata.summary("baseline: clean main, acceptance profile max batch 8"), "baseline: clean main, acceptance profile max batch 8")
        self.assertEqual(perfdata.summary("#1482 moe_permute v2 + #1483 attention_mixed v20 key-only ABI; gemm re-tuned (catalogB6), static exchange: 8K series; gsm8k --limit 20 19/20"),
                         "#1482 moe_permute v2 + #1483 attention_mixed v20 key-only ABI")
        long = "#1465 decode o_proj split-K + #1466 all_to_all_blocks v3 (catalog5), static exchange: 8K series, ISL 8192 / OSL 1024, ignore_eos, 2xC requests per point; gsm8k --limit 20 19/20"
        self.assertEqual(perfdata.summary(long), "#1465 decode o_proj split-K + #1466 all_to_all_blocks v3 (catalog5), static exchange")

    # ---------------------------------------------------------------- the tracker

    def test_the_tracker_is_a_stepped_line_per_metric_with_the_latest_point_emphasised_and_dates_on_the_axis(self):
        page = generate(store(self.policy_records()))["scoreboard.md"]
        track = re.search(r'<section class="sb-track">.*?</section>', page, re.S).group(0)
        paths = re.findall(r'class="sb-line sb-prev sb-step-path" d="([^"]+)"', track)
        self.assertEqual(len(paths), 3)  # tokens/s, TTFT p50, TPOT p50
        self.assertRegex(paths[0], r"^M[\d.]+,[\d.]+H[\d.]+V[\d.]+$")  # a step: horizontal then vertical
        self.assertEqual(track.count('class="sb-dot sb-s1 sb-last"'), 3)  # one emphasised latest point per chart
        self.assertEqual(track.count('class="sb-dot sb-prev"'), 3)
        self.assertEqual(track.count('class="sb-grid"'), 0)  # a baseline and nothing else
        self.assertEqual(track.count('class="sb-axis"'), 3)
        self.assertIn(">12-05</text>", track)
        self.assertIn(">12-06</text>", track)
        self.assertIn("M2 2026-12-06: 88.0 tok/s; #11 kernel v2", track)  # the tooltip
        self.assertIn('class="sb-step-val sb-step-last"', track)
        self.assertIn("At concurrency 8, ISL/OSL 8192/1024", track)
        self.assertNotIn("sb-legend", track)  # a single series needs no legend

    def test_a_milestone_without_the_headline_concurrency_leaves_a_gap(self):
        recs = [sweep("a", "2026-12-01T00:00:00Z", 8, 80.0), sweep("b", "2026-12-02T00:00:00Z", 4, 40.0), sweep("c", "2026-12-03T00:00:00Z", 8, 90.0)]
        track = re.search(r'<section class="sb-track">.*?</section>', generate(store(recs))["scoreboard.md"], re.S).group(0)
        first = track[:track.index("</svg>")]
        self.assertEqual(first.count("<circle"), 2)
        self.assertEqual(first.count("<text class=\"sb-tick\""), 3)  # all three dates stay on the axis
        two = generate(store(recs[:1] + recs[2:]))["scoreboard.md"]
        self.assertIn("12-01", two)
        same_day = generate(store([sweep("a", "2026-12-01T10:00:00Z", 8, 80.0), sweep("b", "2026-12-01T20:00:00Z", 8, 90.0)]))["scoreboard.md"]
        self.assertIn(">12-01 20h</text>", same_day)

    # ---------------------------------------------------------------- the recipe

    def recipe_of(self, records):
        import gen_recipe
        recs = loaded(records)
        run = perfdata.milestones(recs)[-1]
        acc = perfdata.accuracy_of(run, recs)
        return gen_recipe.body(run, "org/M", acc["samples"] if acc else None)

    def test_the_recipe_is_generated_from_the_record(self):
        import gen_recipe
        recipe = self.recipe_of(self.policy_records())
        self.assertIn("cargo build --release --features kc,rocm", recipe)
        self.assertIn('{&quot;batch&quot;:{&quot;min&quot;:1,&quot;opt&quot;:1,&quot;max&quot;:8},&quot;num_tokens&quot;:{&quot;min&quot;:1,&quot;opt&quot;:256,&quot;max&quot;:2048},'
                      '&quot;seq_len&quot;:{&quot;min&quot;:1,&quot;opt&quot;:1024,&quot;max&quot;:8192},&quot;beam&quot;:{&quot;min&quot;:1,&quot;opt&quot;:1,&quot;max&quot;:1}}', recipe)
        self.assertIn("rustinfer tune --target gfx950 --model &lt;checkpoint-dir&gt; --profile p.profile.json --kv-dtype fp8-group --devices 0-7 --out catalog-gfx950.json", recipe)
        self.assertIn("rustinfer build --target gfx950 --model &lt;checkpoint-dir&gt; --profile p.profile.json --catalog catalog-gfx950.json --kv-dtype fp8-group --ep 8 --dispatch --out model.rie", recipe)
        self.assertIn("rustinfer serve model.rie --target gfx950 --ep 8 --dp-attention --launches graphs --scheduler guaranteed_no_evict --port 8000", recipe)
        self.assertIn("--tasks gsm8k --limit 20", recipe)
        self.assertIn("synthetic:in=8192,out=1024,n=16 --concurrency 8 --streaming", recipe)
        self.assertIn("synthetic:in=8192,out=1024,n=2 --concurrency 1 --streaming", recipe)
        self.assertNotIn("--ignore-eos", recipe)  # the note of this run does not say ignore_eos
        self.assertEqual(recipe.count('<button class="sb-copy"'), 7)
        self.assertIn("What the catalog is", recipe)
        eos = self.recipe_of([sweep("8K, ignore_eos on", "2026-12-01T00:00:00Z", 8, 80.0, 8192, 1024)])
        self.assertIn("--concurrency 8 --streaming --ignore-eos", eos)
        compact = self.recipe_of([sweep("a", "2026-12-01T00:00:00Z", 8, 80.0, config=dict(CONFIG, dispatch="compact"))])
        self.assertIn("--ep 8 --dispatch --compact --out model.rie", compact)
        tp = self.recipe_of([sweep("a", "2026-12-01T00:00:00Z", 8, 80.0, config=dict(CONFIG, parallelism={"tp": 8, "ep": 1, "dp_attention": False},
                                                                                     quantization={"weights": "bf16", "kv_cache": "bf16"}))])
        self.assertIn("--kv-dtype bf16 --tp 8 --out model.rie", tp)
        self.assertIn("rustinfer serve model.rie --target gfx950 --tp 8 --launches graphs", tp)
        self.assertNotIn("--dp-attention", tp)
        self.assertEqual(gen_recipe.kv_flag("fp8 e4m3, per-group scales (fp8-group)"), "fp8-group")
        self.assertEqual(gen_recipe.kv_flag("bf16"), "bf16")

    def test_no_host_name_path_or_token_can_reach_the_recipe(self):
        poison = dict(CONFIG, artifact_profile="/workspace/saved/cv350-rck/r1.profile.json")
        prov = dict(PROV, box_class="8xMI350X")
        rec = sweep("/home/user/run on cv350-rck with ghp_abcdefghij at 10.0.0.1, ignore_eos", "2026-12-01T00:00:00Z", 8, 80.0, 8192, 1024, config=poison)
        rec["provenance"] = prov
        recipe = self.recipe_of([rec])
        self.assertEqual(scan_board.scan(recipe), [])
        self.assertIsNone(re.search(r"(?<![\w:/])/(home|workspace|mnt|root|tmp|data|opt|var|usr|scratch)/", recipe))
        self.assertIsNone(re.search(r"\w@\w", recipe))
        self.assertIsNone(re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", recipe))
        self.assertNotIn("ghp_", recipe)
        self.assertIn("--profile r1.profile.json", recipe)  # a file name only
        self.assertNotIn("cv350", recipe)
        self.assertIn("http://localhost:8000", recipe)
        self.assertIn("&lt;checkpoint-dir&gt;", recipe)

    # ---------------------------------------------------------------- the drill-down

    def test_the_details_view_holds_the_curves_the_tables_and_the_disclosures(self):
        page = generate(store(self.policy_records()))["scoreboard.md"]
        details = panel(page, "org--m-details")
        for text in ("Concurrency curves", "Change against the previous milestone and the first", "Milestones", "Accuracy records",
                     'class="t-per"', "<summary>Other workloads (1)</summary>", "<summary>Superseded measurements (2)</summary>",
                     "<summary>Provenance</summary>", "Owner acceptance recorded 2026-12-06"):
            self.assertIn(text, details, text)
        self.assertIn("C8 <code title=\"0000000000000008\">00000000</code>", details)  # run ids in the provenance
        self.assertIn("No `accuracy` record ingested yet".replace("`", "<code>").split("<code>")[0], details)

    def test_the_operators_table_renders_once_op_records_exist(self):
        def op(milestone, date, median):
            rec = dict(sweep(milestone, date, 1, 1.0), kind="op", op={"id": "gemm/m=1", "kernel": "k", "median_us": median, "min_us": median, "max_us": median})
            for key in ("concurrency", "dataset", "tokens_per_s_total", "tokens_per_s_per_gpu", "ttft_ms", "tpot_ms", "failed_requests", "wall_s"):
                del rec[key]
            return rec
        page = generate(store([op("a", "2026-12-01T00:00:00Z", 10.0), op("b", "2026-12-02T00:00:00Z", 8.0)]))["scoreboard.md"]
        kernels = panel(page, "org--m-kernels")
        self.assertIn("gemm/m=1", kernels)
        self.assertIn("-20.0% better", kernels)

    def test_an_untuned_profile_is_marked_and_kept_out_of_the_tuned_view(self):
        def step(state, step_ms):
            rec = dict(sweep("x", "2026-12-01T00:00:00Z", 1, 1.0), kind="step_profile", batch=1, phase="decode", iterations=5,
                       step_ms=step_ms, device_busy_ms=step_ms, profile_method="event_pairs",
                       kernels=[{"name": "k", "launches_per_step": 1.0, "mean_us": 1.0, "ms_per_step": step_ms, "share_pct": 100.0}])
            for key in ("concurrency", "dataset", "tokens_per_s_total", "tokens_per_s_per_gpu", "ttft_ms", "tpot_ms", "failed_requests", "wall_s"):
                del rec[key]
            if state:
                rec["catalog_state"] = state
            return rec
        recs = loaded([step("untuned-correctness", 99.0)])
        self.assertEqual(perfdata.profile_runs(recs), [])
        self.assertEqual(len(perfdata.profile_runs(recs, untuned=True)), 1)
        page = generate(store([step("untuned-correctness", 99.0)]))["scoreboard.md"]
        self.assertIn("Not a performance profile", page)
        self.assertNotIn("Iteration overlay", page)

    def test_the_concurrency_axis_is_logarithmic_and_the_zone_marks_points_above_the_max_batch(self):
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

    def test_a_sweep_to_1024_renders_the_zone_the_per_point_flags_the_toggle_and_the_queued_note(self):
        concs = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024]
        page = generate(store(self.recs(*concs)))["scoreboard.md"]
        self.assertIn(">1024</text>", page)
        self.assertIn("above max batch 8: queue wait in TTFT", page)
        self.assertIn("max batch 8, EP8, DP attention on, static, graphs", page)
        self.assertIn("(queued)", page)
        self.assertIn('class="t-per"', page)
        self.assertIn("Concurrency 1024 is above the profile's max batch (8 per rank)", hero_of(page))
        low = generate(store(self.recs(1, 2, 4)))["scoreboard.md"]
        self.assertNotIn('class="sb-zone"', low)
        self.assertNotIn("(queued)", low)

    # ---------------------------------------------------------------- the scan and the words

    def test_the_scan_catches_other_systems_hosts_paths_and_credentials_and_passes_the_pages(self):
        for text in ("ratio against AITER", "vs vLLM", "host cv350-rck", "/home/someone/x", "token ghp_abcdefghij", "saved under /tmp/run",
                     "at 10.20.30.40"):
            self.assertTrue(scan_board.scan(text), text)
        self.assertEqual(scan_board.scan("ROCm 10.1.0, amdgpu 6.16.13, lm-eval 0.4.13"), [])  # version numbers are not addresses
        for name, text in generate(store(self.policy_records())).items():
            self.assertEqual(scan_board.scan(text), [], name)

    def test_the_scan_covers_the_nested_pages(self):
        out = pathlib.Path(tempfile.mkdtemp())
        (out / "scoreboard" / "org").mkdir(parents=True)
        (out / "scoreboard" / "org" / "m.md").write_text("x\n", encoding="utf-8")
        scan_board.CONTENT = out
        try:
            self.assertEqual([p.name for p in scan_board.board_files()], ["m.md"])
        finally:
            scan_board.CONTENT = ROOT / "content"

    def test_delta_words(self):
        from gen_scoreboard import delta
        self.assertIn("+10.0% better", delta(110.0, 100.0, True))
        self.assertIn("-10.0% better", delta(90.0, 100.0, False))
        self.assertIn("-10.0% worse", delta(90.0, 100.0, True))
        self.assertEqual(delta(5.0, None, True), "-")
        self.assertIn("same", delta(100.5, 100.0, False, within=1.0))


if __name__ == "__main__":
    unittest.main()
