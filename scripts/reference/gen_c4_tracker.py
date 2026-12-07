"""Write data/c4/tracker.json: the part of the tracker the architecture diagram's chips need.

The chips (c4.py) read only an issue's number, state and labels, the pull requests'
number, state, head branch and merge date, the branch names (as aliases), and which open gpu-test issue
waits on which pull request. The issue and pull request titles are left out on purpose: they
are free text of a private repository and the diagram never shows them.

    python3 scripts/reference/gen_c4_tracker.py [snapshot.json]

The snapshot is the file `gen_progress.py` writes (data/progress-snapshot.json by default);
run `gen_progress.py` first, or pass a snapshot fetched elsewhere, to refresh the chips.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "progress-snapshot.json"
OUT = ROOT / "data" / "c4" / "tracker.json"


def main():
    snap = json.loads(SRC.read_text(encoding="utf-8"))
    issues = []
    for i in snap["issues"]:
        item = {"number": i["number"], "state": i["state"], "labels": i.get("labels", [])}
        if i["state"] == "open" and "gpu-test" in i.get("labels", []):
            prs = [int(n) for n in re.findall(r"\(PR #(\d+)\)", i["title"])]
            if prs:
                item["gpu_test_for"] = prs
        issues.append(item)
    # a branch counts for an issue when it is named <kind>/<issue>-<slug>; the slug is free text,
    # so each such branch gets an alias <kind>/<issue>-<k>, the same in `branches` and in `pulls`
    alias, seen = {}, {}
    for name in sorted(set(snap.get("branches", [])) | {p["head"] for p in snap["pulls"]}):
        m = re.match(r"(feat|fix|docs|refactor|ci|chore|infra)/(\d+)-", name)
        if m:
            k = seen[m.group(2)] = seen.get(m.group(2), 0) + 1
            alias[name] = f"{m.group(1)}/{m.group(2)}-{k}"
    pulls = [{"number": p["number"], "state": p["state"], "head": alias[p["head"]],
              "merged_at": p.get("merged_at", "")} for p in snap["pulls"] if p["head"] in alias]
    branches = sorted(alias[b] for b in snap.get("branches", []) if b in alias)
    out = {"fetched_at": snap["fetched_at"], "source": snap.get("source", ""),
           "issues": issues, "pulls": pulls, "branches": branches}
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(issues)} issues, {len(pulls)} pulls")


if __name__ == "__main__":
    main()
