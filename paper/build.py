"""Render the Markdown drafts in this directory to print-ready single-file HTML.

Usage: python paper/build.py
Output: paper/paper.html, paper/摘要-中文.html
"""

from __future__ import annotations

import pathlib
import re

import markdown

HERE = pathlib.Path(__file__).resolve().parent

CSS = """
:root { --ink:#1a1a1a; --muted:#5b5b5b; --rule:#d8d8d8; --accent:#8c2f39; --code:#f5f5f2; }
* { box-sizing: border-box; }
body {
  margin: 0 auto; padding: 56px 40px 96px; max-width: 820px;
  background: #fff; color: var(--ink);
  font-family: Georgia, "Times New Roman", "Songti SC", "SimSun", serif;
  font-size: 16.5px; line-height: 1.72;
  -webkit-font-smoothing: antialiased;
}
h1 { font-size: 27px; line-height: 1.3; margin: 0 0 6px; letter-spacing: -0.01em; }
h2 { font-size: 20px; margin: 40px 0 10px; padding-bottom: 6px; border-bottom: 1px solid var(--rule); }
h3 { font-size: 16.5px; margin: 26px 0 8px; }
h4 { font-size: 15px; margin: 20px 0 6px; color: var(--muted); }
p { margin: 10px 0; text-align: justify; hyphens: auto; }
em { color: #333; }
strong { font-weight: 700; }
a { color: var(--accent); text-decoration: none; border-bottom: 1px dotted var(--accent); }
hr { border: 0; border-top: 1px solid var(--rule); margin: 34px 0; }
blockquote {
  margin: 16px 0; padding: 10px 18px; border-left: 3px solid var(--rule);
  color: var(--muted); background: #fafaf7;
}
code {
  font-family: "SFMono-Regular", Consolas, "Liberation Mono", monospace;
  font-size: 0.86em; background: var(--code); padding: 1px 5px; border-radius: 3px;
}
pre {
  background: var(--code); padding: 14px 16px; border-radius: 4px; overflow-x: auto;
  border: 1px solid #e7e7e1;
}
pre code { background: none; padding: 0; font-size: 0.82em; line-height: 1.55; }
table {
  width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 0.86em;
  font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}
th, td { border: 1px solid var(--rule); padding: 6px 9px; text-align: left; vertical-align: top; }
th { background: #f4f4ef; font-weight: 600; }
tbody tr:nth-child(even) { background: #fbfbf8; }
ul, ol { margin: 10px 0; padding-left: 26px; }
li { margin: 4px 0; }
figure { margin: 24px 0 26px; }
figure svg { display: block; width: 100%; height: auto; }
figcaption {
  margin-top: 10px; font-size: 12.5px; line-height: 1.55; color: var(--muted);
  font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}
.title-meta { color: var(--muted); font-size: 13px; margin-bottom: 28px;
  font-family: -apple-system, "Segoe UI", "PingFang SC", sans-serif; }
@media print {
  @page { margin: 18mm 20mm; }
  body { padding: 0; font-size: 10.8pt; line-height: 1.58; max-width: none; }
  h1 { font-size: 17pt; }
  h2 { font-size: 13pt; page-break-after: avoid; }
  h3 { font-size: 11.5pt; page-break-after: avoid; }
  table, pre, blockquote, figure { page-break-inside: avoid; }
  a { color: inherit; border-bottom: none; }
}
"""

TEMPLATE = """<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{css}</style>
</head>
<body>
{body}
</body>
</html>
"""


IMG_BLOCK = re.compile(r"<p>\s*<img[^>]*src=\"fig/([^\"]+)\"[^>]*>\s*</p>")
ALT = re.compile(r"alt=\"([^\"]*)\"")


def inline_figures(body: str) -> str:
    """Replace `![caption](fig/x.svg)` blocks with self-contained <figure> markup."""

    def repl(match: re.Match[str]) -> str:
        name = match.group(1)
        source = HERE / "fig" / name
        if not source.is_file():
            return match.group(0)
        svg = source.read_text(encoding="utf-8")
        svg = svg.replace("<svg ", '<svg class="fig" ', 1)
        alt = ALT.search(match.group(0))
        caption = alt.group(1) if alt else name
        return f"<figure>{svg}<figcaption>{caption}</figcaption></figure>"

    return IMG_BLOCK.sub(repl, body)


def render(source: pathlib.Path, target: pathlib.Path, lang: str) -> None:
    text = source.read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    body = inline_figures(body)
    title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), source.stem)
    target.write_text(TEMPLATE.format(lang=lang, title=title, css=CSS, body=body), encoding="utf-8")
    print(f"{source.name} -> {target.name} ({len(text)} chars, {body.count('<figure>')} figures)")


def main() -> None:
    render(HERE / "main.md", HERE / "paper.html", "en")
    chinese = HERE / "摘要-中文.md"
    if chinese.is_file():
        render(chinese, HERE / "摘要-中文.html", "zh-CN")


if __name__ == "__main__":
    main()
