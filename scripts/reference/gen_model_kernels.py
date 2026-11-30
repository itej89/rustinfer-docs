#!/usr/bin/env python3
"""The model-to-kernel inventory: one page per model family plus the index,
copied from rustinfer's docs/planning/model-kernels/ with the links between
the pages pointed at the site's pages."""
import re

from common import RUSTINFER, commit, header, write

SRC = RUSTINFER / "docs/planning/model-kernels"
GROUP = "Model kernels"
# source file -> (site page, navigation title, order)
PAGES = {
    "README.md": ("ref-model-kernels.md", "Overview", 10),
    "text-moe-mla.md": ("ref-mk-text-moe-mla.md", "Text MoE and MLA", 11),
    "hybrid-linear-attention.md": ("ref-mk-hybrid-linear-attention.md", "Hybrid linear attention", 12),
    "dense-gqa.md": ("ref-mk-dense-gqa.md", "Dense and GQA", 13),
    "vision-understanding.md": ("ref-mk-vision-understanding.md", "Vision understanding", 14),
    "audio.md": ("ref-mk-audio.md", "Audio", 15),
    "image-generation.md": ("ref-mk-image-generation.md", "Image generation", 16),
    "video-generation.md": ("ref-mk-video-generation.md", "Video generation", 17),
    "multimodal-omni.md": ("ref-mk-multimodal-omni.md", "Multimodal and omni", 18),
}
found = {p.name for p in SRC.glob("*.md")}
missing = set(PAGES) - found
extra = found - set(PAGES)
if missing or extra:
    raise SystemExit(f"error: model-kernels pages differ from the table in gen_model_kernels.py: "
                     f"missing {sorted(missing)}, unlisted {sorted(extra)}")

for name, (page, nav, order) in PAGES.items():
    text = (SRC / name).read_text(encoding="utf-8")
    m = re.match(r"# (.+)\n", text)
    title = m.group(1).strip() if m else nav
    text = re.sub(r"\A# .+\n+", "", text)
    for other, (opage, _, _) in PAGES.items():
        text = text.replace(f"]({other})", f"]({opage[:-3]}.html)")
        text = re.sub(rf"\]\({re.escape(other)}#", f"]({opage[:-3]}.html#", text)
    summary = ("The model-to-kernel inventory per open-model family: the kernels each family needs, "
               "the verified model facts and the status in the repository." if name == "README.md"
               else f"Common operations of the {nav.lower()} family and the per-model deltas.")
    out = header(title, "Reference", order, summary, group=GROUP, navtitle=nav,
                 script="gen_model_kernels.py")
    out += f"# {title}\n\nCopied from `docs/planning/model-kernels/{name}` of the rustinfer repository at commit {commit()}.\n\n"
    out += text
    write(page, out)
