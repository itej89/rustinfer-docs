#!/usr/bin/env python3
"""Render the rustinfer documentation to static HTML.

No framework. Markdown in, one stylesheet, a nav built from the files
themselves. A documentation site for an inference engine should not need a
toolchain larger than the thing it documents, and a static tree can be
served by anything or read straight off the disk.

Pages live in content/ as Markdown with a small header:

    ---
    title: Design
    section: Design
    order: 10
    summary: One sentence for the index card.
    ---

No diagram is rendered by a script library: the UML diagrams are drawn as
HTML by scripts/reference/gen_diagrams.py from the Mermaid source in the
rustinfer checkout's docs/uml/, and the architecture diagram by c4.py from
data/c4/; a page that still holds a ```mermaid fence stops the build.

    ./build.py            build into out/
    ./build.py --serve    build, then serve on http://localhost:8080
"""
import functools
import html
import http.server
import os
import pathlib
import re
import shutil
import socketserver
import sys

import markdown
import subprocess

import c4
import progress

ROOT = pathlib.Path(__file__).resolve().parent
CONTENT = ROOT / "content"
THEME = ROOT / "theme"
OUT = ROOT / "out"

# The rustinfer checkout the pages describe; the footer names its commit.
RUSTINFER_SRC = pathlib.Path(os.environ.get("RUSTINFER_SRC", ROOT.parent / "rustinfer"))


def source_commit():
    try:
        return subprocess.check_output(
            ["git", "-C", str(RUSTINFER_SRC), "log", "-1", "--format=%h %ad", "--date=short"],
            text=True).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def source_branch():
    try:
        return subprocess.check_output(
            ["git", "-C", str(RUSTINFER_SRC), "branch", "--show-current"], text=True).strip() or "detached"
    except Exception:  # noqa: BLE001
        return "unknown"

SECTIONS = ["Introduction", "Standards", "Overview", "Design", "Compiler", "Runtime", "Hardware",
            "Development", "Trackers", "Reference"]

MD = dict(
    extensions=["extra", "tables", "fenced_code", "codehilite", "toc",
                "sane_lists", "attr_list"],
    extension_configs={"codehilite": {"guess_lang": False,
                                      "noclasses": False,
                                      "pygments_style": "default"}},
)


def parse(path):
    """Split the small header off a page and return (meta, body)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    meta = {}
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                v = v.strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                    v = v[1:-1]  # a quoted YAML scalar, as the standards pages write their group
                meta[k.strip()] = v
        text = text[m.end():]
    return meta, text


def first_heading(text):
    m = re.search(r"^#\s+(.+)$", text, re.M)
    return m.group(1).strip() if m else None


def content_files():
    """The top-level pages and the nested model pages under content/scoreboard/."""
    return sorted(CONTENT.glob("*.md")) + sorted(CONTENT.glob("scoreboard/**/*.md"))


def collect():
    pages = []
    for p in content_files():
        meta, text = parse(p)
        slug = p.relative_to(CONTENT).with_suffix("").as_posix()
        pages.append(dict(
            slug=slug,
            url=("index.html" if slug == "index" else f"{slug}.html"),
            title=meta.get("title") or first_heading(text) or p.stem,
            section=meta.get("section", "Overview"),
            order=int(meta.get("order", 100)),
            summary=meta.get("summary", ""),
            group=meta.get("group", ""),
            navtitle=meta.get("navtitle") or "",
            meta=meta,
            text=text,
        ))
    return pages


def nav_html(pages, current):
    """The sidebar: each section, and each group inside it, folds.

    Sections start open. Groups start closed, except the ones on the path to
    the current page, so a reader lands with their place already showing.
    """
    up = "../" * current["url"].count("/")

    def link(p):
        cls = ' class="here"' if p["url"] == current["url"] else ""
        label = p["navtitle"] or p["title"]
        return (f'<li><a href="{up}{p["url"]}"{cls}>'
                f'{html.escape(label)}</a></li>')

    def tree(items):
        node = {"pages": [], "groups": {}}
        for p in items:
            n = node
            for part in [g.strip() for g in p["group"].split("/") if g.strip()]:
                n = n["groups"].setdefault(part, {"pages": [], "groups": {}})
            n["pages"].append(p)
        return node

    def holds_current(n):
        return (any(p["url"] == current["url"] for p in n["pages"])
                or any(holds_current(c) for c in n["groups"].values()))

    def body(n):
        out = []
        n["pages"].sort(key=lambda p: (p["order"], p["title"].lower()))
        out.extend(link(p) for p in n["pages"])
        for name in sorted(n["groups"], key=str.lower):
            child = n["groups"][name]
            opened = " open" if holds_current(child) else ""
            out.append(f'<li><details class="nav-sub"{opened}>'
                       f'<summary>{html.escape(name)}</summary><ul>'
                       + "".join(body(child)) + "</ul></details></li>")
        return out

    out = []
    for section in SECTIONS:
        items = [p for p in pages if p["section"] == section and not p["meta"].get("redirect")]
        if not items:
            continue
        out.append(f'<details class="nav-group" open>'
                   f'<summary class="nav-head">{html.escape(section)}</summary><ul>'
                   + "".join(body(tree(items))) + "</ul></details>")
    return "\n".join(out)


def refuse_mermaid(page):
    """The site renders no Mermaid: every diagram is drawn as HTML, the UML
    ones by scripts/reference/gen_diagrams.py from the tree's Mermaid source.
    A fence left on a page would show as raw text, so the build stops."""
    if re.search(r"^```mermaid", page["text"], re.M):
        sys.exit(f"build: content/{page['slug']}.md holds a ```mermaid block; the site draws no Mermaid "
                 "(regenerate design-diagrams.md with scripts/reference/gen_diagrams.py)")


def render(pages, page, template):
    md = markdown.Markdown(**MD)
    # [[wiki links]] point at sibling pages by slug.
    body = re.sub(r"\[\[([a-z0-9-]+)\]\]",
                  lambda m: f'<a href="{m.group(1)}.html"><code>{m.group(1)}</code></a>',
                  page["text"])
    refuse_mermaid(page)
    content = md.convert(body)
    if "<!-- c4 -->" in content:
        views, asof = c4.render()
        content = content.replace("<p><!-- c4 --></p>", views).replace("<!-- c4 -->", views)
        content = content.replace("{{c4-date}}", html.escape(asof))
    up = "../" * page["url"].count("/")
    heads = re.findall(r'<h2[^>]*id="([^"]+)"[^>]*>(.*?)</h2>', content, re.S)
    toc_items = "".join(
        f'<li><a href="#{i}">{re.sub("<[^>]+>", "", t).strip()}</a></li>'
        for i, t in heads)
    aside = (f'<nav class="toc" aria-label="On this page"><p class="nav-head">On this page</p>'
             f'<ul>{toc_items}</ul></nav>') if len(heads) > 2 else ""
    return (template
            .replace("{{title}}", html.escape(page["title"]))
            .replace("{{tabtitle}}", html.escape(
                page["title"] if page["title"] == "rustinfer"
                else page["title"] + " — rustinfer"))
            .replace("{{summary}}", html.escape(page["summary"]))
            .replace("{{nav}}", nav_html(pages, page))
            .replace("{{content}}", content)
            .replace("{{aside}}", aside)
            .replace("{{commit}}", html.escape(source_commit()))
            .replace("{{branch}}", html.escape(source_branch()))
            .replace("{{cssv}}", stylesheet_version())
            .replace("{{up}}", up))


def stylesheet_version():
    """A short content hash of theme/style.css, appended to the stylesheet link so a published CSS change
    is never served from a browser's cache of the old file (the Fusion tab fix of 2026-12-11)."""
    import hashlib
    return hashlib.sha256((THEME / "style.css").read_bytes()).hexdigest()[:10]


def redirect_page(target):
    """A page that only forwards to `target` (a meta refresh and a visible link), so an old URL keeps working."""
    t = html.escape(target)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Moved</title>'
            f'<meta http-equiv="refresh" content="0; url={t}"><link rel="canonical" href="{t}"></head>'
            f'<body><p>This page moved to <a href="{t}">{t}</a>.</p></body></html>\n')


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    template = (THEME / "base.html").read_text(encoding="utf-8")
    pages = collect()
    # the Progress page: counted from the other pages' trackers
    pages.append(dict(
        slug="progress", url="progress.html", title="Progress",
        section="Overview", order=2,
        summary="Every tracked item on this site, counted by its state, in pies.",
        group="", navtitle="", meta={},
        text="# Progress\n\n" + progress.page(pages, SECTIONS),
    ))
    for page in pages:
        dest = OUT / page["url"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        if page["meta"].get("redirect"):
            dest.write_text(redirect_page(page["meta"]["redirect"]), encoding="utf-8")
            continue
        dest.write_text(render(pages, page, template), encoding="utf-8")
    shutil.copy(THEME / "style.css", OUT / "style.css")
    if (CONTENT / "images").is_dir():
        shutil.copytree(CONTENT / "images", OUT / "images")
    print(f"built {len(pages)} pages into {OUT}")
    missing = [p["title"] for p in pages if not p["summary"] and p["section"] != "Overview"]
    if missing:
        print(f"  {len(missing)} without a summary: {', '.join(missing[:4])}"
              + (" ..." if len(missing) > 4 else ""))


def serve(port=8080):
    # Serve by path rather than by changing directory: a rebuild replaces
    # out/, and a server whose working directory had been deleted answered
    # nothing at all with no error worth reading.
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=str(OUT))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", port), handler) as httpd:
        print(f"http://localhost:{port}  (ctrl-c to stop)")
        httpd.serve_forever()


if __name__ == "__main__":
    build()
    if "--serve" in sys.argv:
        serve(int(os.environ.get("PORT", 8080)))
