#!/usr/bin/env python3
"""The Fusion Map tab of a model page: what the build decided for the artifact of
each published row, drawn in the site's diagram style (cards in bands, as
gen_diagrams.py draws the UML; no Mermaid, no script).

A fusion map is one JSON document per published row, written by
`rustinfer inspect <artifact> --fusion-map --catalog <catalog>` and kept at
docs/perf/fusion-maps/<model>/<git_sha>.json in the rustinfer checkout
(schema rustinfer-fusion-map-v1, documented beside the files). Per compiled
function it lists the launches of the profile's `opt` bucket in order, each with
the Model IR nodes it runs (a fused node's parts), its kind (kernel or
collective), the generator with its version and key, and the per-launch cost the
window's tuning catalog measured; `null` where the tuner measured nothing.

The drawing: one run per <details> block (the run of the latest published row
open, the others collapsed), one band per function, the launches as ordered
cards. The decoder layers whose launch sequence is the same (generator, version,
kind, fused operators) are drawn once with the span of layers they stand for,
so a 61-layer model shows its dense layers, its MoE layers and the head and
tail, not 61 copies. Cards are coloured by generator family; a collective is
dashed; the bar under a card is its measured cost against the function's
largest, and an unmeasured launch says so. Everything shown is read from the
file: nothing is estimated."""
import html
import re

SCHEMA = "rustinfer-fusion-map-v1"
e = html.escape

# The generator families, in legend order: (name, lane colour index, the generator prefixes).
# A `collective` launch is the exchange family whatever its generator.
FAMILIES = [
    ("attention", 0, ("mla_", "attention", "dsa_", "kv_cache", "rope", "mrope", "cross_attention")),
    ("gemm", 1, ("gemm", "matmul", "logits_head", "lora")),
    ("norm, quantize, elementwise, fused chains", 2, ("fusion", "rmsnorm", "layernorm", "quantize", "dequantize", "residual",
                                                       "silu", "gelu", "elementwise", "activation", "gated_rmsnorm")),
    ("mixture of experts", 3, ("moe_",)),
    ("exchange and collectives", 4, ("all_to_all", "all_reduce", "reduce_scatter", "all_gather", "ep_", "exchange", "tp_barrier",
                                     "a2a")),
    ("embedding, sampling, control", 5, ()),
]
# The functions in the order a step runs them; others follow alphabetically.
FUNCTION_ORDER = ["prefill", "mixed", "mixed_static", "decode", "spec_decode", "verify", "mtp_prefill", "mtp_mixed", "mtp_decode"]
LAYER = re.compile(r"^(?:fused\.)?layers\.\d+\.")


def family(launch):
    """(name, colour index) of a launch's generator family."""
    if launch.get("kind") == "collective":
        return FAMILIES[4][0], FAMILIES[4][1]
    gen = launch.get("generator", "").rsplit(".", 1)[-1]  # a kernel id with no generator component: `cpu.matmul`
    for name, idx, prefixes in FAMILIES:
        if any(gen.startswith(p) for p in prefixes):
            return name, idx
    return FAMILIES[-1][0], FAMILIES[-1][1]


def signature(launch):
    """What makes two layers' launches 'the same launch': generator, version, kind and the fused operators."""
    tuning = launch.get("tuning") or {}
    return (launch.get("generator"), tuning.get("version"), launch.get("kind"), launch.get("fused"),
            tuple(n.get("op") for n in launch.get("nodes", [])))


def segments(launches):
    """The bands of a function: [(label, launches, note)] in order. Consecutive launches of one decoder layer are
    a layer; consecutive layers with the same launch signatures are one band labelled with their span; the
    launches before the first layer are the head, those after the last the tail."""
    groups = []
    for launch in launches:
        layer = launch.get("layer")
        if groups and groups[-1][0] == layer:
            groups[-1][1].append(launch)
        else:
            groups.append([layer, [launch]])
    bands = []
    for layer, ls in groups:
        sig = tuple(signature(l) for l in ls)
        if layer is not None and bands and bands[-1]["sig"] == sig and bands[-1]["layers"] is not None:
            bands[-1]["layers"].append(layer)
            bands[-1]["totals"].append(measured_sum(ls))
        else:
            bands.append({"sig": sig, "layers": None if layer is None else [layer], "launches": ls, "totals": [measured_sum(ls)]})
    out = []
    for i, b in enumerate(bands):
        if b["layers"] is None:
            label = "head" if i == 0 else ("tail" if i == len(bands) - 1 else "between layers")
            note = ""
        else:
            lo, hi = b["layers"][0], b["layers"][-1]
            label = f"layer {lo}" if lo == hi else f"layers {lo}-{hi}"
            n = len(b["layers"])
            note = (f"{n} layers with the same launches; the cards and costs are layer {lo}'s" if n > 1 else "")
            tot = [t for t in b["totals"] if t is not None]
            if n > 1 and tot:
                note += f"; measured per layer {fmt_us(min(tot))} to {fmt_us(max(tot))}"
        out.append((label, b["launches"], note))
    return out


def measured_sum(launches):
    costs = [l["cost_us"] for l in launches if l.get("cost_us") is not None]
    return sum(costs) if costs else None


def fmt_us(us):
    if us is None:
        return "unmeasured"
    if us >= 1000:
        return f"{us / 1000:,.2f} ms"
    return f"{us:,.1f} us"


def short(name):
    """A node name without its layer prefix: `layers.3.q_proj` is `q_proj`, `fused.layers.3.input_norm` is `input_norm`."""
    return LAYER.sub("", name)


def card(launch, scale):
    """One launch as a card: index and generator, the kind and fusion chips, the nodes, the cost bar."""
    name, idx = family(launch)
    tuning = launch.get("tuning") or {}
    version = f' <span class="fm-ver">v{tuning["version"]}</span>' if tuning.get("version") is not None else ""
    cls = ["c4-box", "fm-card", f"ud-l{idx}"]
    if launch.get("kind") == "collective":
        cls.append("fm-collective")
    chips = []
    if launch.get("kind") == "collective":
        chips.append(f'<span class="fm-chip">{e(launch.get("collective") or "collective")}</span>')
    if launch.get("fused"):
        chips.append(f'<span class="fm-chip fm-chip-fused">fused &times;{len(launch.get("nodes", []))}</span>')
    if launch.get("host_sync"):
        chips.append('<span class="fm-chip">host sync</span>')
    nodes = "".join(f'<li><span class="fm-op">{e(n.get("op", ""))}</span> <code>{e(short(n.get("name", "")))}</code></li>'
                    for n in launch.get("nodes", []))
    cost = launch.get("cost_us")
    if cost is None:
        bar = '<div class="fm-cost fm-unmeasured">unmeasured</div>'
    else:
        width = 100.0 * cost / scale if scale else 0.0
        bar = (f'<div class="fm-cost"><span class="fm-bar" role="img" aria-label="{e(fmt_us(cost))}">'
               f'<span style="width:{width:.1f}%"></span></span>{e(fmt_us(cost))}</div>')
    key = f' title="{e(tuning["key"])}"' if tuning.get("key") else ""
    return (f'<div class="{" ".join(cls)}"{key}><div class="c4-box-head"><span class="fm-index">{launch.get("index", "")}</span>'
            f'<span class="c4-name">{e(launch.get("generator", ""))}{version}</span>{"".join(chips)}</div>'
            f'<ul class="fm-nodes">{nodes}</ul>{bar}</div>')


def function_block(name, fn):
    """One function: its summary line, then one band per segment of its launches."""
    launches = fn.get("launches", [])
    scale = max((l["cost_us"] for l in launches if l.get("cost_us") is not None), default=0.0)
    bucket = fn.get("bucket") or {}
    at = f' at batch {bucket["batch"]}, {bucket["num_tokens"]} tokens' if bucket else ""
    measured = len(launches) - fn.get("unmeasured", len(launches))
    total = fn.get("cost_us")
    summary = (f"{len(launches)} launches{at}; {measured} measured, {fn.get('unmeasured', len(launches))} unmeasured"
               + (f"; measured sum {fmt_us(total)}" if total is not None else ""))
    graph = [b for b in fn.get("buckets", []) if b.get("graph")]
    if fn.get("buckets"):
        summary += f"; {len(graph)} of {len(fn['buckets'])} buckets captured as graphs"
    decisions = fn.get("decisions") or {}
    dec = "".join(f'<li><span class="fm-op">{e(k)}</span> {e(v)}</li>' for k, v in sorted(decisions.items()))
    bands = ""
    for label, ls, note in segments(launches):
        cards = "".join(card(l, scale) for l in ls)
        bands += (f'<div class="fm-band"><div class="fm-band-head"><span class="fm-band-label">{e(label)}</span>'
                  f'<span class="fm-band-count">{len(ls)} launches</span>'
                  + (f'<span class="fm-band-note">{e(note)}</span>' if note else "")
                  + f'</div><div class="fm-row">{cards}</div></div>')
    return (f'<section class="fm-fn"><h4 class="fm-fn-title">{e(name)}</h4><p class="fm-fn-sub">{e(summary)}</p>'
            + (f'<ul class="fm-decisions">{dec}</ul>' if dec else "") + bands + "</section>")


def ordered_functions(functions):
    rank = {n: i for i, n in enumerate(FUNCTION_ORDER)}
    return sorted(functions, key=lambda n: (rank.get(n, len(FUNCTION_ORDER)), n))


def legend():
    items = [f'<span class="ud-lane ud-l{idx}">{e(name)}</span>' for name, idx, _ in FAMILIES]
    items.append('<span class="ud-lane fm-collective ud-l4">dashed: a collective launch</span>')
    items.append('<span class="fm-bar fm-key-bar"><span style="width:60%"></span></span> measured cost against the function\'s largest')
    items.append('<span class="fm-unmeasured">unmeasured</span> the tuner recorded no measurement (a collective\'s placeholder, an untuned pick)')
    return ('<div class="c4-key" aria-label="Key"><span class="c4-key-head">Key</span>'
            + "".join(f'<span class="c4-key-item">{i}</span>' for i in items) + "</div>")


def run_label(doc, milestone):
    p = doc.get("provenance", {})
    parts = []
    if milestone:
        parts.append(milestone.split(":")[0].strip())
    if p.get("git_sha"):
        parts.append(f'<code>{e(p["git_sha"][:9])}</code>')
    if p.get("config_id"):
        parts.append(f'config <code>{e(p["config_id"])}</code>')
    if p.get("date_utc"):
        parts.append(e(p["date_utc"][:10]))
    counts = ", ".join(f'{e(n)} {len(doc["functions"][n].get("launches", []))}' for n in ordered_functions(doc.get("functions", {})))
    if counts:
        parts.append(f"launches: {counts}")
    return " &middot; ".join(parts)


def fusion_body(maps, latest_sha, milestones):
    """The tab body: the intro, the legend, then one <details> per map, newest first; the map of the latest published
    row (by git sha) is open, else the newest map with a note that the latest row has none yet."""
    if not maps:
        return ("**Fusion map: not recorded yet.** It is fed by `rustinfer inspect <artifact> --fusion-map --catalog <catalog>` "
                "run on the artifact of a published row and committed under `docs/perf/fusion-maps/<model>/`.")
    newest = sorted(maps, key=lambda d: d.get("provenance", {}).get("date_utc", ""), reverse=True)
    opened = next((d for d in newest if latest_sha and (d.get("provenance", {}).get("git_sha") or "").startswith(latest_sha[:9])), None)
    note = ""
    if opened is None:
        opened = newest[0]
        if latest_sha:
            note = (f'<p class="pf-sub">The latest published row (<code>{e(latest_sha[:9])}</code>) has no fusion map yet; '
                    f'the newest recorded map is shown.</p>')
    intro = ("<p>What the build decided for the artifact of each published row: per compiled function, the launches in order, "
             "the Model IR nodes each one runs (a fused node's parts), its generator and version, and the per-launch cost the "
             "window's tuning catalog measured. Layers whose launches are the same are drawn once with their span. "
             "The map of the latest row is open; earlier rows are collapsed.</p>")
    blocks = []
    for doc in newest:
        sha = doc.get("provenance", {}).get("git_sha") or ""
        label = run_label(doc, milestones.get(sha) or milestones.get(sha[:9]))
        body = "".join(function_block(n, doc["functions"][n]) for n in ordered_functions(doc.get("functions", {})))
        blocks.append(f'<details class="fm-run"{" open" if doc is opened else ""}><summary>{label}</summary>{body}</details>')
    return re.sub(r"\n\s*\n", "\n", intro + note + legend() + "".join(blocks))
