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


def recipe_body(model, records, pretuned, runs_txt):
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
    prof = first(items, "profiles")
    if prof:
        out.append(f"<p class=\"pf-sub\">Profiles: {e(prof)}</p>")
    out.append(f'<details class="rc-full"><summary>Full run record ({len(items)} lines)</summary><pre class="rc-raw">{e(text)}</pre></details>')
    return "\n".join(out)
