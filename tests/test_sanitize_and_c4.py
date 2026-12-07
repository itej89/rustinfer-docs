"""Controls of the public-site rules: no numeric comparison against a named competitor in a
tracker title, and an architecture-diagram element naming a code path that is not in the tree
stops the build. Run: python -m unittest discover -s tests (the site's venv, for `markdown`)."""
import json
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "reference")]

import c4  # noqa: E402
import common  # noqa: E402

COMP = r"(?:AITER|vLLM|SGLang|TensorRT|hipBLASLt)"
LEAK = re.compile(rf"\d\s*(?:x|%|percent)?\s+(?:of|than|vs\.?|against)\s+(?:the\s+best\s+)?{COMP}|\dx\s+(?:slower|faster|the best)\b[^.;]*{COMP}", re.I)


class SanitizeTitles(unittest.TestCase):
    CASES = [
        "RI-NFR-006 defect: decode GEMM (m=1) at 0.28–0.74 of AITER",
        "Acceptance: Llama-3-8B FP8 at batch 64, 1k/1k, at least 100% of vLLM with AITER (RI-NFR-003)",
        "perf: fp8-KV paged GQA decode is 1.7-3.6x slower than AITER paged_attention_rocm (Llama buckets)",
        "perf: fp8 W8A8 dense gemm below 1.25x the best AITER/hipBLASLt kernel on the shapes",
        "a wording no rule knows: reaches 80% of AITER on decode",
    ]

    def test_no_ratio_against_a_competitor_survives(self):
        for t in self.CASES:
            self.assertIsNone(LEAK.search(common.sanitize_title(t)), common.sanitize_title(t))

    def test_the_neutral_title_keeps_the_subject(self):
        self.assertEqual(common.sanitize_title("RI-NFR-006 defect: rmsnorm at 0.41–0.64 of AITER"),
                         "RI-NFR-006 defect: rmsnorm: performance defect against the reference kernel")

    def test_a_title_without_a_number_is_left_alone(self):
        t = "bench kernels: per-bucket ratio against the best AITER kernel"
        self.assertEqual(common.sanitize_title(t), t)

    def test_the_committed_snapshot_is_clean(self):
        state = json.loads((ROOT / "data" / "progress-snapshot.json").read_text(encoding="utf-8"))
        for item in state["issues"] + state["pulls"]:
            self.assertIsNone(LEAK.search(item["title"]), item["title"])


class CodePaths(unittest.TestCase):
    def test_a_missing_code_path_stops_the_build_and_a_present_one_does_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "crates").mkdir()
            (root / "crates" / "x.rs").write_text("")
            saved = c4.RUSTINFER
            c4.RUSTINFER = root
            try:
                c4.check_code_paths([{"parts": [{"code": ["crates/x.rs"]}]}])
                with self.assertRaises(c4.C4Error):
                    c4.check_code_paths([{"parts": [{"code": ["crates/missing.rs"]}]}])
            finally:
                c4.RUSTINFER = saved


if __name__ == "__main__":
    unittest.main()
