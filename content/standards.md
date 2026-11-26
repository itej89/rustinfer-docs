---
title: Standards map
navtitle: Standards map
section: Standards
order: 1
summary: Every standard rustinfer must conform to, by area, with how far each one is met today, its open gaps and its four pages; then the other documents the SRS references.
---

# Standards map

rustinfer reads and writes formats it did not invent: safetensors shards, OCP
microscaling blocks, AMD code objects, JSON sections, later an OpenAI-shaped HTTP
API. SRS §1.4 marks each reference it names: **mandatory R<n>** when a requirement
can be met only by conforming to it, from release *n*; *process*, *informative* or
*internal* otherwise. This map shows the mandatory ones, by area. A standard is
never met as a whole: rustinfer conforms to **the parts in its scope**, the scope its
§1.4 row names, and each standard's requirements page lists those parts one by one.

Two separate things are shown for each standard. The colour is its **state**, from
its audit:

- **works**: every in-scope item conforms on `main`; open gaps, if any, are in the
  tests, not the behaviour;
- **partly works**: some in-scope items conform, others are missing or wait in an
  open pull request;
- **missing**: nothing in scope conforms on `main` yet;
- **later release**: the standard is mandatory only from a release after the
  current one, so nothing is due yet; the work is recorded on its tracker.

The **assessed** tag appears when the standard has an audit page, dated, that checks
the implementation item by item against the specification's own text, downloaded
into the site's `specs/` folder (not published). Where the specification is sold
and could not be read (IEEE 754, ISO 8601), the tag adds **secondary**: the
audit used the named public sources its requirements page lists instead.

Each standard has four pages: the **overview** (what it is, its scope and how far
rustinfer meets it), the **requirements** (what the specification asks, in scope),
the **audit** (each requirement against the code, with the evidence and its date)
and the **tracker** (the gaps). A gap is **open** when its status is *Open* or
*In PR #N*; a *Later release R<n>* gap is recorded but not counted as open; an
*Out of scope* gap, one the owner removed from the §1.4 scope (OCP OFP8's
non-saturating mode, PR #50), is kept for the record and counted nowhere. The
same counts feed the [issue tracker](issues.html#standards) and the
[progress](progress.html#standards) page. The [standards diagram](architecture-diagram.html#c4-standards) of the
architecture diagram places the same standards on the parts of rustinfer that
implement them, and the *show standards* switch puts them on each C4 level.

<div class="std-legend" aria-hidden="true">
  <span class="std-key std-ok">works</span>
  <span class="std-key std-part">partly works</span>
  <span class="std-key std-gap">missing</span>
  <span class="std-key std-later">later release</span>
  <span class="std-tag">assessed</span>
</div>

<!-- begin generated map: scripts/reference/gen_standards.py from data/standards/*.json and the std-* pages; do not edit by hand -->
<div class="std-map" role="list" aria-label="Areas and the mandatory standards in each">

<section class="std-card" role="listitem">
  <h3 class="std-sys">Number formats</h3>
  <ul>
    <li class="std-ok"><span class="std-name"><a href="std-ieee-754.html">IEEE 754</a></span><span class="std-scope">754-2019</span><span class="std-scope">mandatory R1 · 0 open gaps</span><span class="std-pages"><a href="std-ieee-754.html">overview</a> · <a href="std-ieee-754-requirements.html">requirements</a> · <a href="std-ieee-754-audit.html">audit</a> · <a href="std-ieee-754-tracker.html">tracker</a></span><a class="std-tag" href="std-ieee-754-audit.html" title="audited 2026-11-13 against secondary sources: the specification is not freely available">assessed · secondary</a></li>
    <li class="std-part"><span class="std-name"><a href="std-ocp-ofp8.html">OCP OFP8</a></span><span class="std-scope">Revision 1.1</span><span class="std-scope">mandatory R1 · 1 open gap</span><span class="std-pages"><a href="std-ocp-ofp8.html">overview</a> · <a href="std-ocp-ofp8-requirements.html">requirements</a> · <a href="std-ocp-ofp8-audit.html">audit</a> · <a href="std-ocp-ofp8-tracker.html">tracker</a></span><a class="std-tag" href="std-ocp-ofp8-audit.html" title="audited 2026-11-14 against the downloaded specification">assessed</a></li>
    <li class="std-part"><span class="std-name"><a href="std-amd-fnuz.html">AMD FP8 FNUZ</a></span><span class="std-scope">CDNA3 ISA guide of 2025-08-05</span><span class="std-scope">mandatory R1 · 2 open gaps</span><span class="std-pages"><a href="std-amd-fnuz.html">overview</a> · <a href="std-amd-fnuz-requirements.html">requirements</a> · <a href="std-amd-fnuz-audit.html">audit</a> · <a href="std-amd-fnuz-tracker.html">tracker</a></span><a class="std-tag" href="std-amd-fnuz-audit.html" title="audited 2026-11-15 against the downloaded specification">assessed</a></li>
    <li class="std-part"><span class="std-name"><a href="std-ocp-mx.html">OCP MX</a></span><span class="std-scope">v1.1.0</span><span class="std-scope">mandatory R1 · 3 open gaps</span><span class="std-pages"><a href="std-ocp-mx.html">overview</a> · <a href="std-ocp-mx-requirements.html">requirements</a> · <a href="std-ocp-mx-audit.html">audit</a> · <a href="std-ocp-mx-tracker.html">tracker</a></span><a class="std-tag" href="std-ocp-mx-audit.html" title="audited 2026-11-14 against the downloaded specification">assessed</a></li>
  </ul>
</section>

<section class="std-card" role="listitem">
  <h3 class="std-sys">Model formats</h3>
  <ul>
    <li class="std-part"><span class="std-name"><a href="std-safetensors.html">safetensors</a></span><span class="std-scope">v0.8.0</span><span class="std-scope">mandatory R1 · 1 open gap</span><span class="std-pages"><a href="std-safetensors.html">overview</a> · <a href="std-safetensors-requirements.html">requirements</a> · <a href="std-safetensors-audit.html">audit</a> · <a href="std-safetensors-tracker.html">tracker</a></span><a class="std-tag" href="std-safetensors-audit.html" title="audited 2026-11-14 against the downloaded specification">assessed</a></li>
    <li class="std-part"><span class="std-name"><a href="std-hf-config.html">Transformers config</a></span><span class="std-scope">v5.23.0</span><span class="std-scope">mandatory R1 · 1 open gap, 1 later</span><span class="std-pages"><a href="std-hf-config.html">overview</a> · <a href="std-hf-config-requirements.html">requirements</a> · <a href="std-hf-config-audit.html">audit</a> · <a href="std-hf-config-tracker.html">tracker</a></span><a class="std-tag" href="std-hf-config-audit.html" title="audited 2026-11-14 against the downloaded specification">assessed</a></li>
    <li class="std-later"><span class="std-name"><a href="std-hf-tokenizer.html">Tokenizers</a></span><span class="std-scope">v0.23.3</span><span class="std-scope">mandatory R2 · 0 open gaps, 2 later</span><span class="std-pages"><a href="std-hf-tokenizer.html">overview</a> · <a href="std-hf-tokenizer-requirements.html">requirements</a> · <a href="std-hf-tokenizer-audit.html">audit</a> · <a href="std-hf-tokenizer-tracker.html">tracker</a></span><a class="std-tag" href="std-hf-tokenizer-audit.html" title="audited 2026-11-13 against the downloaded specification">assessed</a></li>
    <li class="std-ok"><span class="std-name"><a href="std-quark.html">AMD Quark MXFP4 export</a></span><span class="std-scope">as surveyed (313cb0b)</span><span class="std-scope">mandatory R1 · 0 open gaps</span><span class="std-pages"><a href="std-quark.html">overview</a> · <a href="std-quark-requirements.html">requirements</a> · <a href="std-quark-audit.html">audit</a> · <a href="std-quark-tracker.html">tracker</a></span><a class="std-tag" href="std-quark-audit.html" title="audited 2026-11-14 against the downloaded specification">assessed</a></li>
    <li class="std-ok"><span class="std-name"><a href="std-ct.html">compressed-tensors</a></span><span class="std-scope">0.13.0</span><span class="std-scope">mandatory R1 · 0 open gaps</span><span class="std-pages"><a href="std-ct.html">overview</a> · <a href="std-ct-requirements.html">requirements</a> · <a href="std-ct-audit.html">audit</a> · <a href="std-ct-tracker.html">tracker</a></span><a class="std-tag" href="std-ct-audit.html" title="audited 2026-11-14 against the downloaded specification">assessed</a></li>
    <li class="std-later"><span class="std-name"><a href="std-peft.html">PEFT</a></span><span class="std-scope">v0.21.3</span><span class="std-scope">mandatory R3 · 0 open gaps, 1 later</span><span class="std-pages"><a href="std-peft.html">overview</a> · <a href="std-peft-requirements.html">requirements</a> · <a href="std-peft-audit.html">audit</a> · <a href="std-peft-tracker.html">tracker</a></span><a class="std-tag" href="std-peft-audit.html" title="audited 2026-11-13 against the downloaded specification">assessed</a></li>
  </ul>
</section>

<section class="std-card" role="listitem">
  <h3 class="std-sys">Compiler and code generation</h3>
  <ul>
    <li class="std-part"><span class="std-name"><a href="std-llvm.html">LLVM</a></span><span class="std-scope">23.1.x</span><span class="std-scope">mandatory R1 · 1 open gap, 2 later</span><span class="std-pages"><a href="std-llvm.html">overview</a> · <a href="std-llvm-requirements.html">requirements</a> · <a href="std-llvm-audit.html">audit</a> · <a href="std-llvm-tracker.html">tracker</a></span><a class="std-tag" href="std-llvm-audit.html" title="audited 2026-11-14 against the downloaded specification">assessed</a></li>
    <li class="std-part"><span class="std-name"><a href="std-mlir.html">MLIR</a></span><span class="std-scope">LLVM 23 (23.1.x)</span><span class="std-scope">mandatory R1 · 2 open gaps, 1 later</span><span class="std-pages"><a href="std-mlir.html">overview</a> · <a href="std-mlir-requirements.html">requirements</a> · <a href="std-mlir-audit.html">audit</a> · <a href="std-mlir-tracker.html">tracker</a></span><a class="std-tag" href="std-mlir-audit.html" title="audited 2026-11-14 against the downloaded specification">assessed</a></li>
    <li class="std-part"><span class="std-name"><a href="std-amdgpu-abi.html">AMDGPU code object V5 (AMDGPUUsage)</a></span><span class="std-scope">code object V5, LLVM 23.1.0 text</span><span class="std-scope">mandatory R1 · 3 open gaps</span><span class="std-pages"><a href="std-amdgpu-abi.html">overview</a> · <a href="std-amdgpu-abi-requirements.html">requirements</a> · <a href="std-amdgpu-abi-audit.html">audit</a> · <a href="std-amdgpu-abi-tracker.html">tracker</a></span><a class="std-tag" href="std-amdgpu-abi-audit.html" title="audited 2026-11-15 against the downloaded specification">assessed</a></li>
    <li class="std-part"><span class="std-name"><a href="std-amd-cdna4-isa.html">AMD CDNA4 ISA</a></span><span class="std-scope">guide of 2025-08-05</span><span class="std-scope">mandatory R1 · 3 open gaps</span><span class="std-pages"><a href="std-amd-cdna4-isa.html">overview</a> · <a href="std-amd-cdna4-isa-requirements.html">requirements</a> · <a href="std-amd-cdna4-isa-audit.html">audit</a> · <a href="std-amd-cdna4-isa-tracker.html">tracker</a></span><a class="std-tag" href="std-amd-cdna4-isa-audit.html" title="audited 2026-11-15 against the downloaded specification">assessed</a></li>
    <li class="std-gap"><span class="std-name"><a href="std-llvm-amdgpu-dma.html">AMDGPU DMA Operations</a></span><span class="std-scope">LLVM 23.1.0 text</span><span class="std-scope">mandatory R1 · 3 open gaps</span><span class="std-pages"><a href="std-llvm-amdgpu-dma.html">overview</a> · <a href="std-llvm-amdgpu-dma-requirements.html">requirements</a> · <a href="std-llvm-amdgpu-dma-audit.html">audit</a> · <a href="std-llvm-amdgpu-dma-tracker.html">tracker</a></span><a class="std-tag" href="std-llvm-amdgpu-dma-audit.html" title="audited 2026-11-15 against the downloaded specification">assessed</a></li>
    <li class="std-later"><span class="std-name"><a href="std-spir-v.html">SPIR-V</a></span><span class="std-scope">1.6 Revision 8</span><span class="std-scope">mandatory R2 · 0 open gaps, 3 later</span><span class="std-pages"><a href="std-spir-v.html">overview</a> · <a href="std-spir-v-requirements.html">requirements</a> · <a href="std-spir-v-audit.html">audit</a> · <a href="std-spir-v-tracker.html">tracker</a></span><a class="std-tag" href="std-spir-v-audit.html" title="audited 2026-11-13 against the downloaded specification">assessed</a></li>
    <li class="std-gap"><span class="std-name"><a href="std-llvm-amdgpu-intrinsics.html">AMDGPU intrinsics (IntrinsicsAMDGPU.td)</a></span><span class="std-scope">LLVM 23.1.0 text</span><span class="std-scope">mandatory R1 · 2 open gaps, 1 later</span><span class="std-pages"><a href="std-llvm-amdgpu-intrinsics.html">overview</a> · <a href="std-llvm-amdgpu-intrinsics-requirements.html">requirements</a> · <a href="std-llvm-amdgpu-intrinsics-audit.html">audit</a> · <a href="std-llvm-amdgpu-intrinsics-tracker.html">tracker</a></span><a class="std-tag" href="std-llvm-amdgpu-intrinsics-audit.html" title="audited 2026-11-15 against the downloaded specification">assessed</a></li>
    <li class="std-later"><span class="std-name"><a href="std-rvv-1.0.html">RISC-V V vector extension</a></span><span class="std-scope">1.0</span><span class="std-scope">mandatory R3 · 0 open gaps, 3 later</span><span class="std-pages"><a href="std-rvv-1.0.html">overview</a> · <a href="std-rvv-1.0-requirements.html">requirements</a> · <a href="std-rvv-1.0-audit.html">audit</a> · <a href="std-rvv-1.0-tracker.html">tracker</a></span><a class="std-tag" href="std-rvv-1.0-audit.html" title="audited 2026-11-13 against the downloaded specification">assessed</a></li>
  </ul>
</section>

<section class="std-card" role="listitem">
  <h3 class="std-sys">Runtime</h3>
  <ul>
    <li class="std-part"><span class="std-name"><a href="std-hip.html">HIP runtime API</a></span><span class="std-scope">HIP runtime major 7 (ROCm 7.2.4 reference; verified on ROCm 10.1)</span><span class="std-scope">mandatory R1 · 1 open gap, 2 later</span><span class="std-pages"><a href="std-hip.html">overview</a> · <a href="std-hip-requirements.html">requirements</a> · <a href="std-hip-audit.html">audit</a> · <a href="std-hip-tracker.html">tracker</a></span><a class="std-tag" href="std-hip-audit.html" title="audited 2026-11-14 against the downloaded specification">assessed</a></li>
    <li class="std-gap"><span class="std-name"><a href="std-hip-mem.html">HIP memory management how-to</a></span><span class="std-scope">docs-7.2.4</span><span class="std-scope">mandatory R1 · 1 open gap, 2 later</span><span class="std-pages"><a href="std-hip-mem.html">overview</a> · <a href="std-hip-mem-requirements.html">requirements</a> · <a href="std-hip-mem-audit.html">audit</a> · <a href="std-hip-mem-tracker.html">tracker</a></span><a class="std-tag" href="std-hip-mem-audit.html" title="audited 2026-11-15 against the downloaded specification">assessed</a></li>
    <li class="std-gap"><span class="std-name"><a href="std-hip-env.html">HIP and ROCm environment variables</a></span><span class="std-scope">docs-7.2.4</span><span class="std-scope">mandatory R1 · 2 open gaps</span><span class="std-pages"><a href="std-hip-env.html">overview</a> · <a href="std-hip-env-requirements.html">requirements</a> · <a href="std-hip-env-audit.html">audit</a> · <a href="std-hip-env-tracker.html">tracker</a></span><a class="std-tag" href="std-hip-env-audit.html" title="audited 2026-11-15 against the downloaded specification">assessed</a></li>
    <li class="std-gap"><span class="std-name"><a href="std-amd-smi.html">AMD SMI</a></span><span class="std-scope">docs-7.2.4 (amdsmi.h at rocm-7.2.4)</span><span class="std-scope">mandatory R1 · 2 open gaps, 1 later</span><span class="std-pages"><a href="std-amd-smi.html">overview</a> · <a href="std-amd-smi-requirements.html">requirements</a> · <a href="std-amd-smi-audit.html">audit</a> · <a href="std-amd-smi-tracker.html">tracker</a></span><a class="std-tag" href="std-amd-smi-audit.html" title="audited 2026-11-15 against the downloaded specification">assessed</a></li>
    <li class="std-gap"><span class="std-name"><a href="std-amd-acc.html">AMD Instinct system acceptance guides</a></span><span class="std-scope">latest, accessed 2026-11-15</span><span class="std-scope">mandatory R1 · 1 open gap, 1 later</span><span class="std-pages"><a href="std-amd-acc.html">overview</a> · <a href="std-amd-acc-requirements.html">requirements</a> · <a href="std-amd-acc-audit.html">audit</a> · <a href="std-amd-acc-tracker.html">tracker</a></span><a class="std-tag" href="std-amd-acc-audit.html" title="audited 2026-11-15 against the downloaded specification">assessed</a></li>
    <li class="std-later"><span class="std-name"><a href="std-vulkan.html">Vulkan</a></span><span class="std-scope">1.4.368 text; no minimum core version (OI-016)</span><span class="std-scope">mandatory R2 · 1 open gap, 4 later</span><span class="std-pages"><a href="std-vulkan.html">overview</a> · <a href="std-vulkan-requirements.html">requirements</a> · <a href="std-vulkan-audit.html">audit</a> · <a href="std-vulkan-tracker.html">tracker</a></span><a class="std-tag" href="std-vulkan-audit.html" title="audited 2026-11-13 against the downloaded specification">assessed</a></li>
  </ul>
</section>

<section class="std-card" role="listitem">
  <h3 class="std-sys">Data and integrity</h3>
  <ul>
    <li class="std-ok"><span class="std-name"><a href="std-fips-180-4.html">FIPS PUB 180-4 Secure Hash Standard (SHA-256)</a></span><span class="std-scope">180-4</span><span class="std-scope">mandatory R1 · 0 open gaps</span><span class="std-pages"><a href="std-fips-180-4.html">overview</a> · <a href="std-fips-180-4-requirements.html">requirements</a> · <a href="std-fips-180-4-audit.html">audit</a> · <a href="std-fips-180-4-tracker.html">tracker</a></span><a class="std-tag" href="std-fips-180-4-audit.html" title="audited 2026-11-14 against the downloaded specification">assessed</a></li>
    <li class="std-ok"><span class="std-name"><a href="std-rfc-8259.html">RFC 8259 JSON</a></span><span class="std-scope">RFC 8259 (STD 90)</span><span class="std-scope">mandatory R1 · 0 open gaps</span><span class="std-pages"><a href="std-rfc-8259.html">overview</a> · <a href="std-rfc-8259-requirements.html">requirements</a> · <a href="std-rfc-8259-audit.html">audit</a> · <a href="std-rfc-8259-tracker.html">tracker</a></span><a class="std-tag" href="std-rfc-8259-audit.html" title="audited 2026-11-14 against the downloaded specification">assessed</a></li>
    <li class="std-ok"><span class="std-name"><a href="std-iso-8601.html">ISO 8601-1 Date and time (RFC 3339 profile)</a></span><span class="std-scope">ISO 8601-1:2019 with Amd 1:2022</span><span class="std-scope">mandatory R1 · 2 open gaps</span><span class="std-pages"><a href="std-iso-8601.html">overview</a> · <a href="std-iso-8601-requirements.html">requirements</a> · <a href="std-iso-8601-audit.html">audit</a> · <a href="std-iso-8601-tracker.html">tracker</a></span><a class="std-tag" href="std-iso-8601-audit.html" title="audited 2026-11-13 against secondary sources: the specification is not freely available">assessed · secondary</a></li>
  </ul>
</section>

<section class="std-card" role="listitem">
  <h3 class="std-sys">Serving</h3>
  <ul>
    <li class="std-later"><span class="std-name"><a href="std-openai-api.html">OpenAI API</a></span><span class="std-scope">2.3.0</span><span class="std-scope">mandatory R3 · 0 open gaps, 5 later</span><span class="std-pages"><a href="std-openai-api.html">overview</a> · <a href="std-openai-api-requirements.html">requirements</a> · <a href="std-openai-api-audit.html">audit</a> · <a href="std-openai-api-tracker.html">tracker</a></span><a class="std-tag" href="std-openai-api-audit.html" title="audited 2026-11-13 against the downloaded specification">assessed</a></li>
    <li class="std-later"><span class="std-name"><a href="std-rfc-9110.html">HTTP RFC 9110 and RFC 9112</a></span><span class="std-scope">RFC 9110, RFC 9112</span><span class="std-scope">mandatory R3 · 0 open gaps, 4 later</span><span class="std-pages"><a href="std-rfc-9110.html">overview</a> · <a href="std-rfc-9110-requirements.html">requirements</a> · <a href="std-rfc-9110-audit.html">audit</a> · <a href="std-rfc-9110-tracker.html">tracker</a></span><a class="std-tag" href="std-rfc-9110-audit.html" title="audited 2026-11-13 against the downloaded specification">assessed</a></li>
    <li class="std-later"><span class="std-name"><a href="std-sse.html">Server-sent events</a></span><span class="std-scope">WHATWG 2026-11-13</span><span class="std-scope">mandatory R3 · 0 open gaps, 3 later</span><span class="std-pages"><a href="std-sse.html">overview</a> · <a href="std-sse-requirements.html">requirements</a> · <a href="std-sse-audit.html">audit</a> · <a href="std-sse-tracker.html">tracker</a></span><a class="std-tag" href="std-sse-audit.html" title="audited 2026-11-13 against the downloaded specification">assessed</a></li>
    <li class="std-later"><span class="std-name"><a href="std-prom-text.html">Prometheus text format</a></span><span class="std-scope">0.0.4</span><span class="std-scope">mandatory R3 · 0 open gaps, 3 later</span><span class="std-pages"><a href="std-prom-text.html">overview</a> · <a href="std-prom-text-requirements.html">requirements</a> · <a href="std-prom-text-audit.html">audit</a> · <a href="std-prom-text-tracker.html">tracker</a></span><a class="std-tag" href="std-prom-text-audit.html" title="audited 2026-11-13 against the downloaded specification">assessed</a></li>
  </ul>
</section>

</div>
<!-- end generated map -->

## Other referenced documents

SRS §1.4 also names documents that are not standards rustinfer must conform to:
*process* (how the project is developed), *informative* (background, method,
evidence) and *internal* (the project's own decisions, on the
[decisions](decisions.html) page). None has a tracker.

<!-- begin generated references: scripts/reference/gen_standards.py from SRS §1.4; do not edit by hand -->

Read from the Conformance column of SRS §1.4 at `origin/main`.

| ID | Document | Conformance | Purpose |
|---|---|---|---|
| SWG-001 | Software Development Guidelines | process | The engineering standard the project is developed under: requirement format, reviews, logging, tests; adapted by ADR-001, ADR-004 and ADR-008. |
| AITER-DOCS | AITER read from the tree (`../aiter-docs`): the reference for tuned kernels on gfx942 and gfx950 and the benchmark baseline | informative | The kernels rustinfer's generated kernels are compared with, never linked: the GEMM baseline of RI-NFR-006. |
| AMD-CDNA3-WP | AMD, "Introducing AMD CDNA 3 Architecture" white paper, 8 XCDs per MI300X (p. 3); L1 32 KB with 128 B lines, LDS 64 KB (p. 9); L2 4 MB per XCD, 16-way, 16 channels of 256 KB, 128 B line reads, coherent within an XCD (p. 10); 256 MB Infinity Cache on the I/O dies (p. 11) | informative | The MI300X cache hierarchy behind the gfx942 memory-hierarchy values of RI-KC-015: 8 XCDs, L1 32 KB, L2 4 MB per XCD, 256 MB Infinity Cache. |
| AMD-CDNA4-WP | AMD, "Introducing AMD CDNA 4 Architecture" white paper, LDS 160 KB, loads directly from the L1 into LDS; L1 32 KB with 128 B lines; L2 4 MB per XCD, 16-way, 128 B line reads (p. 9); 256 MB Infinity Cache, a memory-side cache (p. 11); HBM3E 8 TB/s peak (p. 11); a fully connected 8-GPU node, Infinity Fabric links at 36 Gbps, "72GB/s in each direction" per link (p. 13); 7 x16 Infinity Fabric links and a 1,008 GB/s P2P ring aggregate on MI350X and MI355X (p. 19) | informative | The MI350 cache hierarchy behind the gfx950 memory-hierarchy values of RI-KC-015: LDS 160 KB, L1 32 KB, L2 4 MB per XCD, 256 MB Infinity Cache. |
| AMD-INV | `docs/planning/amd-feature-inventory.md`: the gfx942 and gfx950 hardware and runtime feature inventory behind v0.5 (143 rows, each with its primary source, its path through the stack, its use at b057ef5 and its home) | informative | The gfx942 and gfx950 feature inventory behind SRS v0.5: 143 rows, each with its primary source, its path through the stack, its use at b057ef5 and its home. |
| AMD-MI300-MODES | AMD ROCm blog, "Deep dive into the MI300 compute and memory partition modes", "In the SPX mode, workgroups launched to the device are distributed round-robin to the XCDs"; "Each XCD has its own L2 cache" | informative | Why work-group order decides L2 sharing on MI300X (RI-KC-016 (g)): in SPX mode work groups go round-robin to the XCDs, each with its own L2. |
| AMD-PART | AMD Instinct documentation, "GPU partitioning" (MI300X, MI355X) | informative | The compute and memory partition modes of MI300X and MI355X: how many devices one GPU is, behind the planner's partition fields (RI-PLN-001) and RI-PLN-007 (R3). |
| AMD-TDM | AMD ROCm blog, "Attention Decode on AMD MI450 GPUs: A Gluon Kernel Optimization Guide", AMD's name "Tensor Data Mover (TDM)" for the unit that moves structured tensor data between global memory and LDS | informative | AMD's name, Tensor Data Mover, for the gfx1250 descriptor-based tile mover that RI-KC-015's tensor mover describes. |
| AMD-WL | ROCm, "AMD Instinct MI300 Series and MI350 Series workload optimization" | informative | AMD's MI300 and MI350 workload tuning guide: QPX with NPS4 and DPX with NPS2 as the most efficient modes for some workloads, behind RI-PLN-007 (R3). |
| DEEPEP | DeepEP, expert-parallel communication, the v1.2.1 README (normal and low-latency kernels, the host-synchronised count path "not compatible with CUDA graph", the H800 performance tables) and `main` at f6aa38fe06cd (V2: one `EPBuffer` for both modes, GPU-side receive counts for decode) | informative | DeepSeek's expert-parallel all-to-all (normal and low-latency modes): the design the R3 expert-parallel collectives are compared with, never linked. |
| DEV | `docs/planning/datacenter-device-inventory.md` | informative | The datacenter GPUs and accelerators the targets are chosen from. |
| DSV2-MLA | DeepSeek-AI, "DeepSeek-V2: A Strong, Economical, and Efficient Mixture-of-Experts Language Model", arXiv 2405.04434, multi-head latent attention, section 2.1 | informative | Multi-head latent attention: the attention form the DeepSeek models after R3 need. |
| FA3 | Shah et al., "FlashAttention-3: Fast and Accurate Attention with Asynchrony and Low-precision", arXiv 2407.08608 | informative | Evidence for loop rotation, wave ping-pong and fp8 attention with block scales and a Hadamard rotation (RI-KC-016 (c), RI-KC-025, RI-KC-027), measured on H100. |
| FA4 | Zadouri, Hoehnerbach, Shah, Liu, Thakkar, Dao, "FlashAttention-4: Algorithm and Kernel Pipelining Co-Design for Asymmetric Hardware Scaling", arXiv 2603.05451 | informative | Evidence for the polynomial exponential, lazy rescaling with its threshold of 8 and the longest-first attention order (RI-KC-021, RI-KC-026 (d), RI-KC-016 (g)). |
| FD | Dao, Haziza, Massa, Sizov, "Flash-Decoding for long-context inference" | informative | Flash-Decoding: split-KV decode with a log-sum-exp merge, behind RI-KC-026 (c) and (e). |
| FD-PP | Hong et al., "FlashDecoding++: Faster Large Language Model Inference on GPUs", arXiv 2311.01282 | informative | FlashDecoding++: its unified-max softmax, reviewed in the inventory (row AA-22) and not pursued, since lazy rescaling (RI-KC-026 (d)) gets the benefit exactly. |
| FI | Ye et al., "FlashInfer: Efficient and Customizable Attention Engine for LLM Inference Serving", arXiv 2501.01005 | informative | FlashInfer: the attention-state merge, grouped-query packing and planned persistent kernels, behind RI-KC-026 (c), (e), (f) and RI-KC-029 (R2). |
| IEEE-29148 | ISO/IEC/IEEE 29148-2018 | informative | The requirements-engineering standard that succeeds IEEE 830; the SRS follows both. |
| IEEE-830 | IEEE Std 830-1998 | informative | The structure of the SRS and the qualities a requirement must have. |
| INV | `docs/planning/trt-llm-feature-inventory.md` | informative | The TensorRT-LLM feature inventory the scope of each release was drawn from. |
| IRIS | AMD Iris, a Triton multi-GPU symmetric heap with remote loads, stores and atomics, arXiv 2511.12500 | informative | AMD's Triton multi-GPU symmetric heap: prior art for peer-memory loads, stores and atomics in the own collectives. |
| LEAN | Sanovar et al., "LeanAttention: Hardware-Aware Scalable Attention Mechanism for the Decode-Phase of Transformers", arXiv 2405.10480 | informative | LeanAttention: stream-K decode attention, 1.73x over Flash-Decoding on average, behind the persistent kernels of RI-KC-029 (R2). |
| LINUX-AMDGPU | Linux `drivers/gpu/drm/amd` at v6.12 and v6.17: the SDMA engine split (`kfd_device.c`), the CU-mask bit order (`kfd_mqd_manager.c`), the VRAM fragment size (`gmc_v9_0.c`); upstream, not the ROCm DKMS driver | informative | Driver facts no AMD document states: the SDMA engine split, the CU-mask bit order and the 2 MiB VRAM fragment (RI-ROC-008, RI-ROC-011, RI-ROC-012). |
| MOE-MODELS | `config.json` and the model API of deepseek-ai/DeepSeek-V3 (e815299b0bcb), DeepSeek-V3.1 (c0781d039fb7), DeepSeek-V3.2 (a7e62ac04ecb), DeepSeek-V4-Pro (b5968e9190ef), DeepSeek-V4-Flash (60d8d70770c6), moonshotai/Kimi-K2-Instruct (fd1984e2b7a3), Kimi-K2-Thinking (a51ccc050d73) and Kimi-K3 (1f5d44f794ef), Scope: the expert, routing, attention and quantisation fields `docs/collectives.md` §14.1 lists | informative | The DeepSeek and Kimi model configurations the post-R3 mixture-of-experts scope was drawn from. |
| MORI | ROCm MORI, AMD's communication library for wide EP, KV-cache transfer and collectives, the backend of DeepEP's ROCm support | informative | AMD's ROCm communication library for wide expert parallelism: prior art for the expert-parallel collectives, never linked. |
| MXFP4-RTN | arXiv 2509.23202: weight-only MXFP4 RTN recovers about 95.6 percent on Llama-3.1-8B | informative | Evidence that weight-only MXFP4 round-to-nearest keeps about 95.6 percent of Llama-3.1-8B's accuracy, behind MXFP4 in Release 1. |
| NCCL-DEMYST | "Demystifying NCCL: An In-depth Analysis of GPU Communication Protocols and Algorithms", arXiv 2507.04786, the LL, LL128 and Simple protocols (Table I), channels and slots (section V), proxy threads (section IV) | informative | An analysis of NCCL's protocols and algorithms: the background the own collectives' protocol choices cite. |
| NCCL-TESTS | nccl-tests `doc/PERFORMANCE.md`, algbw = S/t; all-reduce busbw = algbw × 2(n−1)/n | informative | The bus-bandwidth definition the collectives' benchmarks report against. |
| NV-KV | NVIDIA, "Optimizing Inference for Long Context and Large Batch Sizes with NVFP4 KV Cache" | informative | Background for a low-precision KV cache (NVFP4 KV cache, long context and large batches). |
| OVERLAP | Fine-grained compute and communication overlap: Flux (arXiv 2406.06858), TileLink (arXiv 2503.20313), FlashOverlap (arXiv 2504.19519), T3 (arXiv 2401.16677, ASPLOS 2024), Triton-distributed (arXiv 2504.19442) | informative | Fine-grained compute and communication overlap (Flux, TileLink, FlashOverlap, T3, Triton-distributed): prior art for fused collectives. |
| QR-BLOG | AMD ROCm blogs on QuickReduce, (2025-08-26) and (MI355, FP4) | informative | AMD's QuickReduce posts (MI300X, MI355 with FP4): the quantized all-reduce baseline on AMD. |
| QR-REPO | mk1-project/quickreduce README, L61–75: RCCL 2.20.5 all-reduce latency on 8 MI300X under ROCm 6.2 | informative | QuickReduce's README: the RCCL all-reduce latency figures on 8 MI300X the collectives' targets start from. |
| RCCL | ROCm Communication Collectives Library (RCCL), its `CHANGELOG.md` (ROCm/rocm-systems `projects/rccl` at e9aa89dc453e) and source (ROCm/rccl at ddd4313e244c), and rccl-tests' `all_reduce_perf`; rustinfer neither loads, links nor calls it (ADR-015); Scope: the baseline the GPU tests of RI-ROC-006 measure against, and the facts ADR-015 cites (protocols, `NCCL_STEPS`, `NCCL_GRAPH_REGISTER`, RCCL 2.30.4's direct all-reduce, MSCCL removed in 2.28.3) | informative | ROCm's collectives library: a measured baseline only; rustinfer neither links nor falls back to it (ADR-015). |
| ROCM-SRC | ROCm `rocm-systems` source at tag `rocm-7.2.4` (`projects/clr`, `projects/rocr-runtime`): copy-path selection (`rocblit.cpp`), stream priorities (`hip_stream.cpp`), queue pools (`rocdevice.cpp`), peer copies and stream values (`rocvirtual.cpp`), ROCr flags (`flag.h`) | informative | The HIP and ROCr source at rocm-7.2.4, read where no document states the behaviour: copy-path selection, stream-priority queue pools, peer copies, stream values, ROCr flags. |
| TORCH-SYMM | PyTorch symmetric memory, and "Introducing Async Tensor Parallelism in PyTorch" | informative | PyTorch symmetric memory and async tensor parallelism: the peer-buffer and compute-overlap designs ADR-015 cites as prior art. |
| TRTLLM-AR | TensorRT-LLM custom and fused all-reduce (`cpp/tensorrt_llm/kernels/customAllReduceKernels.h`, `communicationKernels/allReduceFusionKernels.cu`, `thop/allreduceOp.cpp`, `customAllReduceUtils.h`) | informative | TensorRT-LLM's custom and fused all-reduce: the fused norm-and-all-reduce designs ADR-015 cites as prior art. |
| UC | `docs/planning/use-cases.md` | informative | The use cases the requirements trace back to. |
| VLLM-CAR | vLLM custom all-reduce (`csrc/custom_all_reduce.cuh`, `csrc/custom_collective_common.cuh`, `vllm/distributed/device_communicators/custom_all_reduce.py`) and QuickReduce (`csrc/rocm/quickreduce/`, `quick_all_reduce.py`) | informative | vLLM's custom all-reduce and QuickReduce: the one-shot and two-shot peer-memory all-reduces the own collectives of ADR-015 are measured against, never linked. |
| ADR-001 to ADR-006 | `docs/adr/` | internal | The founding decisions: Rust under SWG-001, the artifact format, the target abstraction, Codeberg rules, the three representations, the artifact as a cache. |
| ADR-007 | `docs/adr/ADR-007-pinned-llvm-and-mlir-link.md` | internal | The pinned LLVM 23 and the in-process MLIR link. |
| ADR-008 | `docs/adr/ADR-008-hosting-on-github.md` | internal | The move of the project to GitHub. |
| ADR-009 | `docs/adr/ADR-009-placement-names-devices-and-tiers.md` | internal | Placement names devices and tiers. |
| ADR-010 | `docs/adr/ADR-010-mxfp4-in-release-1.md` | internal | MXFP4 in Release 1. |
| ADR-011 | `docs/adr/ADR-011-compiler-not-kernels.md` | internal | A smart compiler, not hand-tuned kernels: architecture-agnostic generators, the capability query, optimisation passes and tuned compiler settings; no assembly in the tree. |
| ADR-014 | `docs/adr/ADR-014-tuner-search.md` | internal | The tuner's search: successive halving, shape rules, roofline and resource pruning, guard checks and the compile pipeline. |
| ADR-015 | `docs/adr/ADR-015-own-collectives.md` (design: `docs/collectives.md`) | internal | Own collectives, no RCCL or NCCL: generated, tuned all-reduce over xGMI peer memory and expert-parallel all-to-all. |

<!-- end generated references -->

## How a standard is added

1. **A row in SRS §1.4** through an SRS amendment: the ID, the exact title, the
   pinned version and its date, the scope, and the conformance `mandatory R<n>`. The
   version is the one the code is written against; "latest" is not a pin.
2. **Its four pages**, `content/std-<id>.md`, `-requirements`, `-audit` and
   `-tracker`, with `section: Standards`, `group: "<Area> / <Name> <version>"` and
   four consecutive orders; the specification downloaded into `specs/`.
3. **Its record**, `data/standards/<id>.json`: name, version, area, conformance,
   state, whether it is assessed, the audit date and the source of the
   specification (`downloaded` or `secondary`).
4. `.venv/bin/python scripts/reference/gen_standards.py`, which checks the pages
   against the record and the SRS, recomputes the gap counts from the tracker and
   rewrites the map above.
