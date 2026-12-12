"""The Recipe tab of a model page: the full reproduction of the latest published row from its run record
(docs/perf/runs/<model>/<git_sha>.txt, written by the window script), the pinned catalog (pretuned archive) and the
profile file. Nothing here is composed by hand: every line comes from the run record, the history row or the archive
manifest."""
import html
import re

import perfdata

REPO = "https://github.com/itej89/rustinfer"


def e(x):
    return html.escape(str(x))


def parse(text):
    """RUN.txt lines as (key, value) in order; a line without a colon is kept under the key ''."""
    out = []
    for line in text.splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        out.append((key.strip(), value.strip()) if sep else ("", line.strip()))
    return out


def first(items, key):
    return next((v for k, v in items if k == key), None)


def latest_row(records):
    runs = perfdata.runs(records, only=perfdata.default_workload(records))
    return runs[-1] if runs else None


def row_table(run):
    head = "<tr><th>C</th><th>output tok/s</th><th>tok/s per GPU</th><th>TPOT p50 (ms)</th><th>TTFT p50 (ms)</th></tr>"
    rows = "".join(f"<tr><td>{p['concurrency']}</td><td>{p['tokens_per_s_total']:.1f}</td><td>{p['tokens_per_s_per_gpu']:.1f}</td>"
                   f"<td>{p['tpot_ms']['p50']:.1f}</td><td>{p['ttft_ms']['p50']:.0f}</td></tr>"
                   for p in sorted(run["points"], key=lambda p: p["concurrency"]))
    return f'<table class="rc-table"><thead>{head}</thead><tbody>{rows}</tbody></table>'


def reference_lines(run, refs=(), bounds=None):
    """The Recipe tab's lines on the published reference and the computed bound of the latest row: the series the row
    pairs with (dtype and speculation matched) with source, retrieval, run date, framework version, recipe commit and the
    50 tok/s per user point; the bound with its formula, device figures and the floor at the row's concurrencies."""
    from gen_scoreboard import bound_name, paired_references, reference_name
    items = []
    for s in paired_references(refs, [run], tuple(run["workload"])):
        src, t = s["source"], s.get("target")
        cfg = (s.get("speculation") or {}).get("config") or {}
        line = (f'<strong>{e(reference_name(s))}</strong>: <a href="{e(src["url"])}">{e(src["name"])}</a>, '
                f'{len(s["points"])} published points, retrieved {e(src["retrieved_utc"][:10])}'
                + (f', runs {e(src["run_date"])}' if src.get("run_date") else "")
                + (f', {e(src["framework_version"])}' if src.get("framework_version") else "")
                + (f'; recipe <a href="{e(cfg["url"])}"><code>{e(cfg.get("name") or "config")}</code></a>' if cfg.get("url") else "")
                + (f' at <code>{e(cfg["commit"][:9])}</code>' if cfg.get("commit") else ""))
        if t:
            b = t.get("between_concurrencies")
            line += (f'; at {t["tokens_per_s_per_user"]:g} tok/s per user: {t["total_tokens_per_s_per_gpu"]:.0f} total tok/s per GPU'
                     + (f' ({t["output_tokens_per_s_per_gpu"]:.0f} output)' if t.get("output_tokens_per_s_per_gpu") else "")
                     + (f', interpolated between C={b[0]} and C={b[1]}' if b else ", interpolated") + " of the published points")
        elif s.get("target_note"):
            line += f'; no 50 tok/s per user point: {e(s["target_note"])}'
        items.append(f"<li>{line}.</li>")
    for doc, other in ((perfdata.bound_for(bounds, run), False), (perfdata.other_cut_bound(bounds, run), True)):
        if not doc:
            continue
        dev = doc["device"]
        concs = {p["concurrency"] for p in run["points"]}
        floors = ", ".join(f'C={p["concurrency"]}: {p["step_floor_ms"]:.2f} ms, {p["output_tokens_per_s_per_gpu"]:.0f} tok/s per GPU'
                           for p in doc["points"] if p["concurrency"] in concs)
        items.append(f'<li><strong>{e(bound_name(doc, other))}</strong>: {"the other cut, dotted on the charts; " if other else ""}computed, not measured; HBM {dev["hbm_bandwidth_bytes_per_s"] / 1e12:g} TB/s, '
                     f'dense FP8 {dev["fp8_dense_flops"] / 1e15:g} PFLOPS per GPU (<a href="{e(dev["source"]["url"])}">datasheet</a>); '
                     f'step floor at the row\'s concurrencies: {e(floors) or "none at these concurrencies"}; '
                     f'file <code>docs/perf/bounds/{e(doc["model"])}/{e(doc["config_id"])}.json</code> holds every input.</li>')
    return items


def recipe_body(model, records, pretuned, runs_txt, refs=(), bounds=None):
    run = latest_row(records)
    if not run:
        return "**Recipe: not measured yet.**"
    sha = run["provenance"]["git_sha"]
    text = next((t for s, t in runs_txt.items() if sha.startswith(s[:9]) or s.startswith(sha[:9])), None)
    if text is None:
        return (f"**Recipe: not recorded yet for the latest row (<code>{e(sha[:9])}</code>).** The window script writes "
                f"`RUN.txt`; the publish step commits it as `docs/perf/runs/{e(model)}/{e(sha[:9])}.txt`.")
    items = parse(text)
    cat_sha = run["provenance"]["catalog_sha256"]
    arch = pretuned.get(cat_sha)
    profile_name = run["config"].get("artifact_profile", "")
    commands = [(k, v) for k, v in items if k == "build" or k == "serve" or k.startswith("bench ")]
    out = []
    out.append(f"<p>Reproduction of the latest published row, <strong>{e(run['milestone'].split(':')[0])}</strong> "
               f"(git <code>{e(sha[:9])}</code>, measured {e(run['date_utc'][:10])}). Every value below is read from the "
               f"row's run record, its history row and the catalog archive.</p>")
    out.append("<h3>Pinned inputs</h3>")
    pins = [
        ("Source tree", f"<code>{e(first(items, 'binary tree') or sha)}</code> &middot; "
                        f'<a href="{REPO}/commit/{e(sha)}">commit</a>'),
        ("Binary", f"<code>{e(first(items, 'binary') or run['provenance']['binary_sha256'])}</code>"),
        ("Tuned catalog", (f"<code>{e(first(items, 'catalog') or cat_sha)}</code>" +
                           (f' &middot; archived as <a href="{REPO}/tree/main/{e(arch["path"])}"><code>{e(arch["config"])} / {e(arch["iteration"])}</code></a>'
                            f' ({e(arch.get("entries") or "?")} entries, {e(arch["file"])})' if arch else
                            " &middot; archive: not stored"))),
        ("Profile", (f'<a href="{REPO}/blob/main/docs/perf/configs/{e(profile_name)}"><code>{e(profile_name)}</code></a> &middot; '
                     f"{e(first(items, 'profile') or run['config']['profile']['bucket_policy'])}")),
        ("Serving configuration", f"{e(first(items, 'run configuration') or run['config']['dispatch'])} &middot; "
                                  f"config id <code>{e(run['config_id'])}</code>"),
        ("Artifact", f"<code>{e(run['provenance']['artifact_sha256'])}</code> (all ranks)"),
        ("Driver / LLVM", f"{e(first(items, 'driver') or run['provenance']['driver_rocm'])} &middot; "
                          f"{e(first(items, 'llvm identity') or run['provenance']['llvm_identity'])}"),
        ("Hardware", e(run["provenance"]["box_class"])),
    ]
    out.append('<table class="pf-tile rc-pins"><tbody>' + "".join(f"<tr><th>{e(k)}</th><td>{v}</td></tr>" for k, v in pins) + "</tbody></table>")
    out.append("<h3>Steps</h3>")
    steps = [f"Check out <code>{e(sha)}</code> of the repository and build <code>rustinfer</code> with the compiler fork the "
             f"tree pins (<code>scripts/llvm/FORK_COMMIT</code>); the binary's sha256 must match the pinned one above.",
             (f"Restore the tuned catalog from the archive: <code>xz -dk {e(arch['path'])}/{e(arch['file'])}</code> and check its "
              f"sha256 against the pin."
              if arch else "Restore the tuned catalog named above (its sha256 is the pin)."),
             f"Place the profile file <code>docs/perf/configs/{e(profile_name)}</code> beside it."]
    for k, v in commands:
        label = {"build": "Build the artifact", "serve": "Serve it"}.get(k, f"Measure {k.replace('bench ', 'at ')}")
        steps.append(f"{e(label)}:<pre class=\"rc-cmd\"><code>{e(v)}</code></pre>")
    acc = first(items, "accuracy")
    if acc:
        steps.append(f"Run the accuracy check; the row recorded: {e(acc)}.")
    out.append("<ol class=\"rc-steps\">" + "".join(f"<li>{s_}</li>" for s_ in steps) + "</ol>")
    out.append("<h3>Expected result</h3>")
    out.append(row_table(run))
    lines = reference_lines(run, refs, bounds)
    if lines:
        out.append("<h3>Published reference and hardware bound</h3>")
        out.append('<ul class="rc-refs">' + "".join(lines) + "</ul>")
    prof = first(items, "profiles")
    if prof:
        out.append(f"<p class=\"pf-sub\">Profiles: {e(prof)}</p>")
    out.append(f'<details class="rc-full"><summary>Full run record ({len(items)} lines)</summary><pre class="rc-raw">{e(text)}</pre></details>')
    return "\n".join(out)
