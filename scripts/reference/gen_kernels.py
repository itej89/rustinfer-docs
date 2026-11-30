#!/usr/bin/env python3
"""The kernel list, copied from rustinfer's docs/kernels.md: one row per
generator on main, the unmerged kernel work by PR, the precision forms, the
shape buckets, how to regenerate, and the LLVM fork tooling."""
import re

from common import RUSTINFER, commit, header, write

SRC = RUSTINFER / "docs/kernels.md"
text = SRC.read_text(encoding="utf-8")
# Drop the source's own H1 (the page title comes from the header) and point
# repository-relative links at GitHub.
text = re.sub(r"\A# Kernel list\n+", "", text)
text = text.replace("](collectives.md)",
                    "](https://github.com/itej89/rustinfer/blob/main/docs/collectives.md)")

out = header("Kernel list", "Reference", 5,
             "Every generator on main with its version, dtypes and forms, tuner axes, "
             "CPU reference and tests; the unmerged kernel work by PR; how to regenerate; "
             "the LLVM fork and tooling.",
             script="gen_kernels.py")
out += f"""# Kernel list

Copied from `docs/kernels.md` of the rustinfer repository at commit {commit()}.

"""
out += text
write("ref-kernels.md", out)
