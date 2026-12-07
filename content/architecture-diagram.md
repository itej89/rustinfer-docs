---
title: Architecture diagram
section: Design
order: 2
summary: rustinfer in the C4 model, from its context down to its code, with the layer stack, the standards, the build-tune-serve sequence and the deployment from one GPU to the eight-GPU node and the designed multi-node form; every status chip derived from the tracker.
---

# Architecture diagram

Three rules decide the shape.

**A checkpoint is compiled once, ahead of time.** Nothing that runs a model
reads a Model IR document or plans a kernel. The build writes one artifact
for one target and one checkpoint; every load after that verifies it and
streams the weights.

**Every kernel is generated.** Kernel IR, built by Rust generators, lowers
in process through the pinned LLVM 23. No vendor kernel library is linked,
and no kernel exists as text.

**A backend is a crate and one registry line.** The graph compiler, the
planner and the runtime see only the `Target` traits; adding hardware
changes nothing above them (RI-TGT-004).

Two more shape what was added since the first version of this page. **One
engine serves every shape of run:** the same runtime, scheduler and KV pool
run one GPU, tensor-parallel ranks, and expert-parallel ranks with
data-parallel attention, continuously batched and replayed from captured
HIP graphs. **A transport and a storage backend are contracts with a
conformance suite:** what moves tokens between nodes and what holds cold KV
blocks is written against an interface and accepted when the suite passes,
before any device is driven.

The diagrams follow Simon Brown's [C4 model](https://c4model.com): the
system in its context, its containers, their components, and their code,
each level a zoom into the one before. Beside them are the supplementary
views C4 allows: the layers in the Matins form, read from the bottom; the
mandatory standards on the element each applies to; the build, tune and serve
sequence; and the deployment, from one GPU to the eight GPUs of a node, with
the several-node form drawn as a design. A tab switches the
level, and each has its own link. **Show standards** puts each element's
standards on the first three levels.

The boxes, their relations and the issues behind them are data, in
`data/c4/*.json`; the dependency bands and the public items are read from
the tree's `Cargo.toml` files and `lib.rs`; the standards come from
`data/standards/` through `data/standards-placement.json`. No chip is typed:
each is derived from the issue tracker's last fetch. The shape is the
design; the chips are the truth as of {{c4-date}}.

Read the chips with one rule in mind. **Built** means every issue of the
element is closed. **Partly built** means some are open, or, where the code is
on `main` under an issue that is still open, that the element says so and
names the paths the build checks against the tree. **Later** means due in a
later release and drawn as designed: the plan switch between a tensor-parallel
and a data-parallel decode plan, the multi-node exchange and the remote KV
tiers are of that kind, and so is every hardware path of the NIC and NVMe
crates, whose encoders and software models are tested against vectors and
unverified on a device.

<!-- c4 -->
