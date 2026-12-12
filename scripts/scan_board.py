#!/usr/bin/env python3
"""The content scan of the performance board pages (own measurements, public
site): no other system's name except in a published reference series carrying
its source (a line that names InferenceX, the board's imported incumbent data,
#1920; the owner's 2026-12-11 decision), no host or user name, no home or
build-machine path, no credential. Exit 1 and the offending lines otherwise.
    python scripts/scan_board.py [content/page.md ...]   (default: every board page)"""
import pathlib
import re
import sys

CONTENT = pathlib.Path(__file__).resolve().parent.parent / "content"
BOARD_PAGES = ["performance", "scoreboard", "kernel-times", "per-op", "host-performance", "perf-board-design"]  # plus content/scoreboard/**
RULES = {
    "another system": r"\b(aiter|hipblas\w*|rccl|mori|vllm|sglang|tensorrt\w*|trt|nvidia|cublas|cutlass|triton)\b",
    "host or user name": r"(cv\d{3}-|\.dcgpu|\brck-g|vpolamre|@amd\.com)",
    "path": r"(/home/\w+|/workspace/|/mnt/|/root/|C:\\Users)",
    "credential": r"(ghp_\w+|gho_\w+|github_pat_\w+|Bearer\s+\w{12,}|-----BEGIN)",
}


REFERENCE_SOURCE = r"\bInferenceX\b"  # a published series line names its source; a bare incumbent name never passes


def scan(text):
    """[(line number, rule, line)] of the lines that break a rule."""
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        for rule, pattern in RULES.items():
            if rule == "another system" and re.search(REFERENCE_SOURCE, line):
                continue
            if re.search(pattern, line, re.I):
                hits.append((n, rule, line.strip()[:120]))
    return hits


def board_files():
    """Every board page: the named top-level pages, the redirects and the nested model pages."""
    named = [CONTENT / f"{p}.md" for p in BOARD_PAGES if (CONTENT / f"{p}.md").exists()]
    return named + sorted((CONTENT / "scoreboard").glob("**/*.md"))


def main(paths):
    bad = 0
    for path in paths:
        for n, rule, line in scan(path.read_text(encoding="utf-8")):
            print(f"{path.relative_to(CONTENT) if CONTENT in path.parents else path.name}:{n}: {rule}: {line}")
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    files = [pathlib.Path(a) for a in sys.argv[1:]] or board_files()
    sys.exit(main(files))
